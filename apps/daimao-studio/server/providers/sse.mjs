// SSE 两头：读上游（百炼流式返回）和写下游（给浏览器推 tag / delta / done / error）。

// 把字节流切成 SSE 事件。source：Web ReadableStream 或任意 AsyncIterable<Uint8Array|string>
// 产出 { event, data, id }；data 是多行 data: 拼起来的原文（不做 JSON 解析）
export async function* parseSSE(source) {
  const decoder = new TextDecoder('utf-8');
  let buffer = '';
  let event = '';
  let data = [];
  let id = '';

  const flush = function* () {
    if (data.length) {
      yield { event: event || 'message', data: data.join('\n'), id };
    }
    event = '';
    data = [];
  };

  const handleLine = function* (line) {
    if (line === '') { yield* flush(); return; }
    if (line.startsWith(':')) return; // 注释 / 心跳
    const colon = line.indexOf(':');
    const field = colon === -1 ? line : line.slice(0, colon);
    let value = colon === -1 ? '' : line.slice(colon + 1);
    if (value.startsWith(' ')) value = value.slice(1);
    if (field === 'data') data.push(value);
    else if (field === 'event') event = value;
    else if (field === 'id') id = value;
  };

  const iterable = source && typeof source[Symbol.asyncIterator] === 'function'
    ? source
    : readableToIterable(source);

  for await (const chunk of iterable) {
    buffer += typeof chunk === 'string' ? chunk : decoder.decode(chunk, { stream: true });
    let idx;
    while ((idx = buffer.search(/\r\n|\n|\r/)) !== -1) {
      const line = buffer.slice(0, idx);
      const sepLen = buffer.startsWith('\r\n', idx) ? 2 : 1;
      // \r 恰好落在块尾时，下一块可能以 \n 开头：等下一块再判断
      if (buffer[idx] === '\r' && idx === buffer.length - 1) break;
      buffer = buffer.slice(idx + sepLen);
      yield* handleLine(line);
    }
  }
  buffer += decoder.decode();
  if (buffer) {
    for (const line of buffer.split(/\r\n|\n|\r/)) yield* handleLine(line);
  }
  yield* flush();
}

async function* readableToIterable(stream) {
  if (!stream || typeof stream.getReader !== 'function') return;
  const reader = stream.getReader();
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) return;
      yield value;
    }
  } finally {
    try { reader.releaseLock(); } catch { /* 已经释放 */ }
  }
}

// 往浏览器写 SSE。返回 send(event, data) / comment() / end()；连接断开后 send 变成空操作
export function openSSE(res, { heartbeatMs = 15000 } = {}) {
  res.writeHead(200, {
    'Content-Type': 'text/event-stream; charset=utf-8',
    'Cache-Control': 'no-store',
    Connection: 'keep-alive',
    'X-Accel-Buffering': 'no',
  });
  if (typeof res.flushHeaders === 'function') res.flushHeaders();
  let closed = false;
  const timer = heartbeatMs > 0 ? setInterval(() => { if (!closed) res.write(': ping\n\n'); }, heartbeatMs) : null;
  timer?.unref?.();
  res.on('close', () => { closed = true; if (timer) clearInterval(timer); });
  return {
    get closed() { return closed || res.writableEnded; },
    send(event, data) {
      if (closed || res.writableEnded) return false;
      res.write(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`);
      return true;
    },
    end() {
      if (timer) clearInterval(timer);
      if (!res.writableEnded) res.end();
      closed = true;
    },
  };
}
