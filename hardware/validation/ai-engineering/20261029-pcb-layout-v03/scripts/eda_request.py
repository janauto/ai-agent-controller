#!/usr/bin/env python3
"""Execute explicitly saved EasyEDA API scripts via the private local gateway."""
import argparse
import datetime
import hashlib
import json
import pathlib
import socket

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROJECT = 'fcdb968b44ed42aea16e526ed94a0932'

def request(payload):
    wire=json.dumps(payload).encode()+b'\n'
    if len(wire)>60*1024:
        return {'type':'error','error':'Local preflight: request exceeds 60 KiB gateway budget',
                'request_bytes':len(wire),'executed':False}
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(40)
        sock.connect(str(pathlib.Path.home()/'.local/share/ai-controller-eda/bridge.sock'))
        sock.sendall(wire)
        data = bytearray()
        while not data.endswith(b'\n'):
            chunk = sock.recv(1024*1024)
            if not chunk:
                raise RuntimeError('Gateway closed before returning a complete reply')
            data.extend(chunk)
    return json.loads(data)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('script', type=pathlib.Path)
    parser.add_argument('output', type=pathlib.Path)
    parser.add_argument('--cache-output', type=pathlib.Path, help='Optional identical local cache for iCloud read timeouts')
    args = parser.parse_args()
    script = args.script.read_text()
    guard = "const identity = await eda.dmt_SelectControl.getCurrentDocumentInfo(); if(identity?.parentProjectUuid !== '%s') throw Error('Wrong project: '+JSON.stringify(identity));\n" % PROJECT
    result = request({'action':'execute','code':guard+script})
    serialized=json.dumps(result, ensure_ascii=False, indent=2)
    if args.cache_output:
        args.cache_output.parent.mkdir(parents=True, exist_ok=True)
        args.cache_output.write_text(serialized)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(serialized)
    with (ROOT/'snapshots/api-execution.jsonl').open('a') as log:
        log.write(json.dumps({'time':datetime.datetime.now(datetime.timezone.utc).isoformat(),'project':PROJECT,'script':str(args.script),'sha256':hashlib.sha256(script.encode()).hexdigest(),'output':str(args.output),'type':result.get('type'),'error':result.get('error')},ensure_ascii=False)+'\n')
    print(json.dumps({'output':str(args.output),'type':result.get('type'),'error':result.get('error'),'result_keys':list(result.get('result',{})) if isinstance(result.get('result'),dict) else None}, ensure_ascii=False))
    if result.get('error') or result.get('type') != 'result':
        raise SystemExit(1)
