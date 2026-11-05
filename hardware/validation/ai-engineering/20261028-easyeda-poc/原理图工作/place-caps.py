import json,pathlib,socket
root=pathlib.Path(__file__).parent
specs=[{'ref':'C6','search':'CL10A106KP8NNNC','c':'C19702','x':1040,'y':1060},{'ref':'C7','search':'CL10A106KP8NNNC','c':'C19702','x':300,'y':350},{'ref':'C8','search':'CL10B104KB8NNNC','c':'C1591','x':650,'y':350}]
for sp in specs:
 code=(root/'02-放置主芯片.js').read_text().replace('SPEC_JSON',json.dumps(json.dumps(sp)));s=socket.socket(socket.AF_UNIX);s.settimeout(40);s.connect(str(pathlib.Path.home()/'.local/share/ai-controller-eda/bridge.sock'));s.sendall((json.dumps({'action':'execute','code':code})+'\n').encode());res=json.loads(s.makefile().readline());s.close();(root/(sp['ref']+'-readback.json')).write_text(json.dumps(res,ensure_ascii=False,indent=2));print(sp['ref'],res.get('type'),res.get('error',''),flush=True)
 if res.get('type')!='result':break
