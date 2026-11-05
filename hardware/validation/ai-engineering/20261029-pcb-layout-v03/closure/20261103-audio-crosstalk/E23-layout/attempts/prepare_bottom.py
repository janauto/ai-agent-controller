import json,hashlib
from pathlib import Path
C=Path('/tmp/pack-v03-e21-cache');r=json.loads((C/'E23-geometry-readback.json').read_text())['result']
source=r['source'];sha=hashlib.sha256('|\n'.join(s for s in source.split('|\n')if s.strip()and json.loads(s.split('||')[0])['type']!='DOCHEAD').encode()).hexdigest()
poses={'U4':(11.5,64.8,0,2),'C14':(14.9,63.9,0,2),'C15':(14.9,61.3,0,2),'R5':(11.5,59,0,2),'R20':(19.2,64,0,2)}
plan=[{'ref':c['designator'],'id':c['primitiveId'],'from':[c['x'],c['y'],c['rotation'],c['layer']],'to':poses[c['designator']]}for c in r['components']if c['designator']in poses]
script=(C/'E23-r20-reposition.js').read_text();beg=script[:script.index('const plan=')];import re
beg=re.sub(r'if\(hash!=="[0-9a-f]+"\)',f'if(hash!=="{sha}")',beg)
end='''const cs=JSON.parse(JSON.stringify(await eda.pcb_PrimitiveComponent.getAll()));for(const m of plan){const c=cs.find(c=>c.primitiveId===m.id&&c.designator===m.ref);if(!c||Math.abs(c.x-m.from[0])>1e-5||Math.abs(c.y-m.from[1])>1e-5||c.rotation!==m.from[2]||c.layer!==m.from[3])throw Error("pose drift "+m.ref);}for(const m of plan){if(!await eda.pcb_PrimitiveComponent.modify(m.id,{x:m.to[0]/.0254,y:m.to[1]/.0254,rotation:m.to[2],layer:m.to[3]}))throw Error("move failed "+m.ref);}await eda.pcb_Document.save();return{id,plan,beforeSource:source};'''
(C/'E23-bottom-placement.js').write_text(beg+'const plan='+json.dumps(plan)+';'+end)
print('prepared',len(plan),'guarded moves')
