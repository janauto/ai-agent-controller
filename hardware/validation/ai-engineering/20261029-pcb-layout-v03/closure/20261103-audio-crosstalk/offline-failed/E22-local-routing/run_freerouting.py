import json,subprocess,re
from pathlib import Path
C=Path('/tmp/pack-v03-e21-cache');meta=json.loads((C/'freerouting/installation-evidence.json').read_text());r=json.loads((C/'E22-open.json').read_text())['result'];rows=[[json.loads(l)for l in row.split('||',1)]for row in r['source'].split('|\n')if row.strip()];nets=set(json.loads((C/'E22-stage-plan.json').read_text())['nets']);allnets={b.get('netName')for h,b in rows if h['type']in ['LINE','VIA']and b.get('netName')};ignored=sorted(allnets-nets)
cmd=[meta['java_paths'][0],'-Xmx4g','-jar',str(C/'freerouting/freerouting-2.5.0.jar'),'--gui.enabled=false','--api_server.enabled=false','-da','--user_data_path='+str(C/'freerouting/user_data'),'-de',str(C/'E22-freerouting-input.dsn'),'-do',str(C/'E22-freerouting-output.ses'),'-inc',','.join(ignored),'--router.fanout.enabled=false','--router.optimizer.max_threads=2','--router.autorouter.max_passes=40','--router.optimizer.max_passes=10']
(C/'freerouting-command.json').write_text(json.dumps(cmd,indent=2));print('Starting local routing',flush=True)
with(C/'freerouting-run.log').open('w')as f:r=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,timeout=1800)
print('exit',r.returncode,flush=True)
