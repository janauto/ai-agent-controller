import json,pathlib,socket
root=pathlib.Path(__file__).parent
specs=[{'ref':'C3','search':'CL10B104KB8NNNC','c':'C1591','x':1750,'y':490},{'ref':'R3','search':'0603WAF1003T5E','c':'C25803','x':2050,'y':490}]
for sp in specs:
 code=(root/'02-放置主芯片.js').read_text().replace('SPEC_JSON',json.dumps(json.dumps(sp)))
 s=socket.socket(socket.AF_UNIX);s.settimeout(40);s.connect(str(pathlib.Path.home()/'.local/share/ai-controller-eda/bridge.sock'));s.sendall((json.dumps({'action':'execute','code':code})+'\n').encode());res=json.loads(s.makefile().readline());s.close();(root/(sp['ref']+'-readback.json')).write_text(json.dumps(res,ensure_ascii=False,indent=2)); print(sp['ref'],res.get('type'),res.get('error',''),flush=True)
 if res.get('type')!='result':break
