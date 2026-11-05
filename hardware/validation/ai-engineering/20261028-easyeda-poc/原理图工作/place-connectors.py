import json,pathlib,socket
root=pathlib.Path(__file__).parent
specs=[{'ref':'J1','search':'USB4105-GF-A','c':'C5184243','x':180,'y':1250},{'ref':'J2','search':'SM03B-SRSS-TB','c':'C160403','x':700,'y':1370},{'ref':'J3','search':'SM02B-SRSS-TB','c':'C160402','x':2850,'y':550},{'ref':'J4','search':'SM02B-SRSS-TB','c':'C160402','x':2200,'y':1250}]
for sp in specs:
 code=(root/'02-放置主芯片.js').read_text().replace('SPEC_JSON',json.dumps(json.dumps(sp)));s=socket.socket(socket.AF_UNIX);s.settimeout(40);s.connect(str(pathlib.Path.home()/'.local/share/ai-controller-eda/bridge.sock'));s.sendall((json.dumps({'action':'execute','code':code})+'\n').encode());res=json.loads(s.makefile().readline());s.close();(root/(sp['ref']+'-readback.json')).write_text(json.dumps(res,ensure_ascii=False,indent=2));print(sp['ref'],res.get('type'),res.get('error',''),flush=True)
 if res.get('type')!='result':break
