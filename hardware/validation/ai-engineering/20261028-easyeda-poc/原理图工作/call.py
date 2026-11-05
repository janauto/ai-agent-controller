#!/usr/bin/env python3
import socket,json,sys,pathlib
s=socket.socket(socket.AF_UNIX);s.settimeout(45)
s.connect(str(pathlib.Path.home()/'.local/share/ai-controller-eda/bridge.sock'))
code=pathlib.Path(sys.argv[1]).read_text() if len(sys.argv)>1 else sys.stdin.read()
s.sendall((json.dumps({'action':'execute','code':code},ensure_ascii=False)+'\n').encode()); reply=json.loads(s.makefile().readline()); print(json.dumps(reply,ensure_ascii=False,indent=2));s.close()
