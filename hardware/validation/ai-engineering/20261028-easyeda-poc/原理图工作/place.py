import json,pathlib,socket
root=pathlib.Path(__file__).parent
specs=[{'ref':'U1','search':'ESP32-S3-WROOM-1-N8R8','c':'C2913201','x':500,'y':550},{'ref':'U2','search':'BMI270','c':'C2836813','x':1200,'y':550},{'ref':'U3','search':'SPH0645LM4H-B','c':'C19190864','x':1900,'y':550},{'ref':'U4','search':'MAX98357A','c':'C910544','x':2600,'y':550},{'ref':'U5','search':'BQ25180','c':'C3682423','x':500,'y':1250},{'ref':'U6','search':'DRV2605L','c':'C527464','x':1900,'y':1250}]
for sp in specs:
 code=(root/'02-放置主芯片.js').read_text().replace('SPEC_JSON',json.dumps(json.dumps(sp)))
 s=socket.socket(socket.AF_UNIX);s.settimeout(40);s.connect(str(pathlib.Path.home()/'.local/share/ai-controller-eda/bridge.sock'));s.sendall((json.dumps({'action':'execute','code':code})+'\n').encode());res=json.loads(s.makefile().readline());s.close(); (root/(sp['ref']+'-readback.json')).write_text(json.dumps(res,ensure_ascii=False,indent=2)); print(sp['ref'],res.get('type'),res.get('error',''),flush=True)
 if res.get('type')!='result':break
