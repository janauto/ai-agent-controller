import json,pathlib,socket,sys
p=pathlib.Path(__file__).parent
spec=json.loads(sys.argv[1]);code=(p/'13-连接模块电源.js').read_text().replace('SPEC_JSON',json.dumps(json.dumps(spec)))
s=socket.socket(socket.AF_UNIX);s.settimeout(40);s.connect(str(pathlib.Path.home()/'.local/share/ai-controller-eda/bridge.sock'));s.sendall((json.dumps({'action':'execute','code':code})+'\n').encode());print(s.makefile().readline())
