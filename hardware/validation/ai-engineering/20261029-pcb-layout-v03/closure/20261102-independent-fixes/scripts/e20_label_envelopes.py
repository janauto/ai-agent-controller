from pathlib import Path
import json
P=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');C=Path('/tmp/pack-v03-e20-cache');plan=json.loads((P/'snapshots/main-r7-silkscreen-plan-r2.json').read_text());src=json.loads((C/'E20-R17R18-label-size-restore.json').read_text())['result']['source'];attrs={}
for l in src.splitlines():
 h,b=l.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'))
 if h['type']=='ATTR'and b.get('key')=='Designator':assert b['value']not in attrs;attrs[b['value']]=(h,b)
out=[];mismatches=[]
for q in plan['changes']:
 h,a=attrs[q['ref']]
 if a['fontSize']!=q['property']['fontSize']or a['angle']!=q['property']['rotation']or a['layerId']!=q['side']+2:mismatches.append({'ref':q['ref'],'expected':q['property'],'actual':a});continue
 dx=(a['x']-q['property']['x'])*.0254;dy=(a['y']-q['property']['y'])*.0254;b=q['bounds_mm'];out.append({'ref':q['ref'],'id':h['id'],'side':q['side'],'bounds_mm':[b[0]+dx,b[1]+dy,b[2]+dx,b[3]+dy],'delta_from_r7_plan_mm':[dx,dy],'attribute':a})
(C/'E20-final-silkscreen-envelopes.json').write_text(json.dumps(out,ensure_ascii=False,indent=2));print('references',len(out),'moved',[(q['ref'],q['delta_from_r7_plan_mm'])for q in out if max(map(abs,q['delta_from_r7_plan_mm']))>.001]);print('mismatches',mismatches);assert not mismatches
