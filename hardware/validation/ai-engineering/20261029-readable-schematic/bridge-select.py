#!/usr/bin/env python3
"""Local-only EasyEDA gateway bridge; requests use a user-private Unix socket."""
import asyncio, json, os, pathlib, sys, uuid
from aiohttp import web, WSMsgType

ROOT = pathlib.Path.home() / '.local' / 'share' / 'ai-controller-eda'
ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
os.chmod(ROOT, 0o700)
SOCKET = ROOT / 'bridge.sock'
clients = set()
pending = {}
selected = None
client_ids = {}

async def gateway(request):
    origin = request.headers.get('Origin', '')
    if origin not in ('https://pro.lceda.cn', 'https://pro.easyeda.com'):
        print(f'Rejected websocket origin: {origin!r}', flush=True)
        raise web.HTTPForbidden()
    ws = web.WebSocketResponse(heartbeat=30)
    await ws.prepare(request)
    clients.add(ws)
    client_ids[ws] = str(uuid.uuid4())
    await ws.send_json({'type': 'handshake', 'service': 'easyeda-bridge'})
    try:
        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            try:
                data = json.loads(msg.data)
                if data.get('type') == 'ping':
                    await ws.send_json({'type': 'pong', 'id': data.get('id')})
                elif data.get('type') in ('result', 'error'):
                    future = pending.pop(data.get('id'), None)
                    if future and not future.done():
                        future.set_result(data)
                elif data.get('type') == 'register':
                    print('Gateway connected', flush=True)
            except (ValueError, TypeError):
                continue
    finally:
        clients.discard(ws)
        client_ids.pop(ws, None)
    return ws

async def run_on(ws, code):
    request_id = str(uuid.uuid4())
    future = asyncio.get_running_loop().create_future()
    pending[request_id] = future
    await ws.send_json({'type':'execute','id':request_id,'code':code})
    try:
        return await asyncio.wait_for(future, 30)
    finally:
        pending.pop(request_id, None)

async def handler(reader, writer):
    global selected
    try:
        request = json.loads(await asyncio.wait_for(reader.readline(), 5))
        live = [c for c in clients if not c.closed]
        if request.get('action') == 'status':
            result = {'connections': len(live)}
        elif request.get('action') == 'inspect_windows':
            result = []
            for ws in live:
                info = await run_on(ws, 'return await eda.dmt_SelectControl.getCurrentDocumentInfo();')
                result.append({'connection_id':client_ids[ws], 'document':info.get('result'), 'error':info.get('error')})
        elif request.get('action') == 'select_window':
            matches = [ws for ws in live if client_ids[ws] == request.get('connection_id')]
            if len(matches) != 1:
                raise ValueError('Selected connection no longer exists')
            selected = matches[0]
            result = {'selected':client_ids[selected]}
        elif request.get('action') == 'execute':
            if selected is not None:
                if selected not in live:
                    raise ValueError('Selected connection disconnected; inspect and select again')
                live = [selected]
            if len(live) != 1:
                raise ValueError('Expected exactly one connected EDA window')
            request_id = str(uuid.uuid4())
            future = asyncio.get_running_loop().create_future()
            pending[request_id] = future
            await live[0].send_json({'type': 'execute', 'id': request_id, 'code': request['code']})
            try:
                result = await asyncio.wait_for(future, 30)
            finally:
                pending.pop(request_id, None)
        else:
            raise ValueError('Unknown action')
    except Exception as exc:
        result = {'error': str(exc)}
    writer.write((json.dumps(result, ensure_ascii=False) + '\n').encode())
    await writer.drain()
    writer.close()
    await writer.wait_closed()

async def main():
    if SOCKET.exists():
        raise SystemExit(f'Socket already exists: {SOCKET}; check existing bridge first')
    app = web.Application()
    app.router.add_get('/eda', gateway)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '127.0.0.1', 49620)
    await site.start()
    server = await asyncio.start_unix_server(handler, path=SOCKET)
    os.chmod(SOCKET, 0o600)
    print('Bridge ready: loopback 49620; private Unix control socket', flush=True)
    try:
        async with server:
            await server.serve_forever()
    finally:
        await runner.cleanup()
        SOCKET.unlink(missing_ok=True)

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
