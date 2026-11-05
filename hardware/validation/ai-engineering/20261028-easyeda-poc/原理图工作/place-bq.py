import json,pathlib,socket
root=pathlib.Path(__file__).parent
specs=[{'ref':'C9','search':'CL10A105KA8NNNC','c':'C5673','x':300,'y':1090},{'ref':'C10','search':'CL10A106KP8NNNC','c':'C19702','x':500,'y':1090},{'ref':'C11','search':'CL10A105KA8NNNC','c':'C5673','x':700,'y':1090},{'ref':'R4','search':'0603WAF1003T5E','c':'C25803','x':300,'y':1400}]
for sp in specs:
 code=(root/'02-放置主芯片.js').read_text().replace('SPEC_JSON',json.dumps(json.dumps(sp)));s=socket.socket(socket.AF_UNIX);s.settimeout(40);s.connect(str(pathlib.Path.home()/'.local/share/ai-controller-eda/bridge.sock'));s.sendall((json.dumps({'action':'execute','code':code})+'\n').encode());res=json.loads(s.makefile().readline());s.close();(root/(sp['ref']+'-readback.json')).write_text(json.dumps(res,ensure_ascii=False,indent=2));print(sp['ref'],res.get('type'),res.get('error',''),flush=True)
 if res.get('type')!='result':break
