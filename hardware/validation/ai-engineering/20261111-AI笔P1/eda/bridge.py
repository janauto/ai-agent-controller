#!/usr/bin/env python3
import sys, json, urllib.request, urllib.error
code = open(sys.argv[1]).read() if len(sys.argv) > 1 and sys.argv[1] != '-' else sys.stdin.read()
req = urllib.request.Request('http://localhost:49620/execute', data=json.dumps({'code': code}).encode(), headers={'Content-Type': 'application/json'})
try:
    r = urllib.request.urlopen(req, timeout=60).read().decode()
except urllib.error.HTTPError as e:
    print('ERR', e, e.read().decode(errors='replace')[:800]); sys.exit(1)
except Exception as e:
    print('ERR', e); sys.exit(1)
try:
    j = json.loads(r); print(json.dumps(j, ensure_ascii=False, indent=1))
except Exception:
    print(r)
