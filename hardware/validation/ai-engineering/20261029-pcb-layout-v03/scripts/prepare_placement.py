#!/usr/bin/env python3
"""Generate a reversible placement using native footprint origins, not body centers."""
import json,math,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
PCB='0133d0f8cb5cbe71'
# x, y are mechanical-body centres in the PACK V0.3 DXF frame, mm.
# Each choice is provisional until independent copper/body/height checking.
plan={
 'U1':(12,88.45,1,0),'U2':(19,41.5,2,0),'U3':(4,68.5,1,0),
 'U4':(12,67.5,1,180),'U5':(6,61.5,1,0),'U6':(19,67.5,1,180),
 'U8':(12,60.5,1,180),'U9':(14,10,1,0),'L1':(17.8,60.5,1,270),
 'J1':(12,3.7,2,180),'J2':(4.5,54.5,1,0),'J3':(12,53.5,1,0),'J4':(19.5,53.5,1,0),
 'SW5':(5,50.5,2,90),'SW6':(12,50.5,2,90),'SW7':(19,50.5,2,90),
 'C1':(16,40.8,2,180),'C2':(19.5,38.8,2,270),'C3':(3.6,71,1,0),
 'C4':(6,59,2,90),'C5':(4,85,2,90),'C6':(6,57,2,0),
 'C7':(3.4,92.8,2,90),'C8':(5.4,92.8,2,90),'C9':(3.5,61.5,1,90),
 'C10':(5.2,64.2,1,0),'C11':(7.2,63,1,90),'C12':(20.8,71.7,1,0),
 'C13':(17,64.5,1,180),'C14':(9,67.5,1,90),'C15':(9,65,1,0),
 'C16':(3.5,90,2,270),'C17':(14.6,63.4,1,90),'C18':(14,57.6,1,270),
 'C19':(11.1,57.9,1,0),'C20':(8.8,60.8,1,90),
 'R1':(15.6,70,2,90),'R2':(18,70,2,90),'R3':(4,66,1,0),
 'R4':(3,58,2,0),'R5':(15,69.5,1,90),'R6':(5.5,89,2,90),
 'R7':(8.2,10.5,2,90),'R8':(15.8,10.5,2,90),'R9':(8.8,58.5,1,90),
 'R10':(7.5,77,2,90),'R11':(10.5,77,2,90),'R12':(13.5,77,2,90),
 'R13':(16.5,77,2,90),'R14':(21,78,2,90),'F1':(10,11.4,1,90),'D1':(12,10.5,2,0),
 # Staged outside MAIN; these are separate key PCBs, not routed across air.
 'SW1':(39,82,1,0),'SW2':(39,70,1,0),'SW3':(39,58,1,0),'SW4':(39,46,1,0),
}
def footprint_bbox(ref):
    d=json.loads((ROOT/'sources'/('footprint-'+ref+'.json')).read_text())
    pts=[]
    for h,b in d['records']:
        if b.get('layerId')==48 and isinstance(b.get('path'),list):
            vals=[n for n in b['path'] if isinstance(n,(int,float))]
            pts += list(zip(vals[::2],vals[1::2]))
    if not pts: raise RuntimeError('Missing mechanical outline: '+ref)
    return min(p[0] for p in pts),min(p[1] for p in pts),max(p[0] for p in pts),max(p[1] for p in pts)
def main():
    before=json.loads((ROOT/'snapshots/layout-before.json').read_text())['result']
    cs={d['component']['designator']:d['component'] for d in before['devices']}
    assert set(cs)==set(plan)
    positions=[]
    for ref,(x,y,layer,rot) in plan.items():
        a,b,c,d=footprint_bbox(ref);ox=(a+c)/2*.0254;oy=(b+d)/2*.0254
        # Bottom placement mirrors local Y before rotation, verified by pad readback.
        if layer==2:oy=-oy
        th=math.radians(rot);dx=ox*math.cos(th)-oy*math.sin(th);dy=ox*math.sin(th)+oy*math.cos(th)
        positions.append({'ref':ref,'id':cs[ref]['primitiveId'],'body_center_mm':[x,y],
          'body_size_mm':[(c-a)*.0254,(d-b)*.0254],
          'x':(x-dx)/.0254,'y':(y-dy)/.0254,'layer':layer,'rotation':rot,
          'staged_key':ref in ['SW1','SW2','SW3','SW4']})
    (ROOT/'snapshots/placement-plan.json').write_text(json.dumps(positions,indent=2))
    groups=[('interface',[p for p in positions if p['ref'] in ['J1','U9','F1','D1','R7','R8']]),
       ('active',[p for p in positions if p['ref'] not in ['J1','U9','F1','D1','R7','R8'] and not p['ref'].startswith(('C','R'))]),
       ('passive',[p for p in positions if p['ref'].startswith(('C','R')) and p['ref'] not in ['R7','R8']])]
    for name,group in groups:
        src="if(identity.uuid!=='%s')throw Error('Wrong working copy');\nconst positions=%s;\n"%(PCB,json.dumps(group))
        src+="const result=[];for(const p of positions){const c=await eda.pcb_PrimitiveComponent.modify(p.id,{x:p.x,y:p.y,layer:p.layer,rotation:p.rotation,primitiveLock:false});if(!c)throw Error('Failed '+p.ref);result.push({ref:p.ref,component:c});}await eda.pcb_Document.save();await eda.pcb_Document.zoomToBoardOutline();return {result,saved:true};\n"
        (ROOT/'scripts'/('place-'+name+'.js')).write_text(src)
    print('Prepared',len(positions),'component positions in 3 stages')
if __name__=='__main__':main()
