import json,pathlib,socket
root=pathlib.Path(__file__).parent
specs=[{'ref':'C1','search':'CL10B104KB8NNNC','c':'C1591','x':1000,'y':490},{'ref':'C2','search':'CL10B104KB8NNNC','c':'C1591','x':1350,'y':490},{'ref':'R1','search':'0603WAF4701T5E','c':'C23162','x':1000,'y':670},{'ref':'R2','search':'0603WAF4701T5E','c':'C23162','x':1100,'y':670}]
for sp in specs:
 code=(root/'02-放置主芯片.js').read_text().replace('SPEC_JSON',json.dumps(json.dumps(sp)))
 s=socket.socket(socket.AF_UNIX);s.settimeout(40);s.connect(str(pathlib.Path.home()/'.local/share/ai-controller-eda/bridge.sock'));s.sendall((json.dumps({'action':'execute','code':code})+'\n').encode());res=json.loads(s.makefile().readline());s.close();(root/(sp['ref']+'-readback.json')).write_text(json.dumps(res,ensure_ascii=False,indent=2)); print(sp['ref'],res.get('type'),res.get('error',''),flush=True)
 if res.get('type')!='result':break
