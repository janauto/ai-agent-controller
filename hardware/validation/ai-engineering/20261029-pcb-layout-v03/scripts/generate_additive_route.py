"""Generate a guarded route transaction; explicit removals require an opt-in."""
import argparse,collections,hashlib,json,math,pathlib,subprocess
P=pathlib.Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--plan',required=True);ap.add_argument('--precheck',required=True);ap.add_argument('--restore',required=True);ap.add_argument('--output',required=True);ap.add_argument('--allow-explicit-removals',action='store_true');ap.add_argument('--allow-component-moves',action='store_true');ap.add_argument('--compact-guard',action='store_true',help='SHA-256 guard over every original line/via and component pose/pad net');args=ap.parse_args()
plan=json.loads((P/args.plan).read_text());assert not plan.get('audit_only')
removals=plan.get('remove_primitive_ids',[])
assert len(removals)==len(set(removals)), 'Duplicate removal IDs'
assert not removals or args.allow_explicit_removals, 'Explicit removals require opt-in'
assert not plan.get('component_moves') or args.allow_component_moves,'Component moves require opt-in'
precheck=json.loads((P/args.precheck).read_text())
assert precheck['pass']
assert precheck['provenance']['plan_sha256']==hashlib.sha256((P/args.plan).read_bytes()).hexdigest(), 'Plan changed after precheck'
assert precheck['provenance']['snapshot_sha256']==hashlib.sha256((P/'snapshots'/plan['source_snapshot']).read_bytes()).hexdigest(), 'Snapshot changed after precheck'
manifest=json.loads((P/'checkpoints/manifest.json').read_text());restore=P/'checkpoints'/args.restore
assert hashlib.sha256(restore.read_bytes()).hexdigest()==manifest[args.restore]['sha256']
d=json.loads((P/'snapshots'/plan['source_snapshot']).read_text())['result'];records=[];counts=collections.Counter()
for line in d['source'].splitlines():
    if '||'not in line:continue
    h,b=line.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'));typ=h['type']
    if typ not in ['LINE','VIA']:continue
    counts[typ]+=1
    keys=['netName','layerId','startX','startY','endX','endY','width','locked']if typ=='LINE'else['netName','centerX','centerY','holeDiameter','viaDiameter','topSolderExpansion','bottomSolderExpansion','locked']
    records.append([h['id'],typ]+[b.get(k)for k in keys])
    if typ=='LINE' and h['id'] not in removals:
        a=[b['startX']*.0254,b['startY']*.0254];z=[b['endX']*.0254,b['endY']*.0254];length=math.dist(a,z)
        if length<1e-8:continue
        u=[(z[i]-a[i])/length for i in range(2)]
        for candidate in plan['lines']:
            if candidate['net']!=b['netName']or candidate['layer']!=b['layerId']:continue
            q=[[v[i]-a[i]for i in range(2)]for v in [candidate['a'],candidate['b']]]
            if any(abs(v[0]*u[1]-v[1]*u[0])>1e-4 for v in q):continue
            lo,hi=sorted(v[0]*u[0]+v[1]*u[1]for v in q)
            overlap=max(0,min(hi,length)-max(lo,0))
            if overlap>.001 and not(lo<1e-4 and hi>length-1e-4):
                raise ValueError('Unsafe partial collinear overlap with old line '+h['id']+'; branch directly from the existing intersection, or plan an explicit full replacement. No native write executed.')
assert set(removals).issubset({r[0] for r in records}), 'Only existing LINE/VIA IDs may be removed'
components=[]
for dv in d['devices']:
    c=dv['component'];pads=sorted([[str(p['padNumber']),p['net']]for p in c['pads']],key=lambda p:p[0])
    components.append([c['primitiveId'],c['designator'],c['x'],c['y'],c['layer'],c['rotation']%360,c['footprint']['uuid'],pads])
baseline={'snapshot':plan['source_snapshot'],'lines':counts['LINE'],'vias':counts['VIA'],'restore':args.restore,'restore_sha256':manifest[args.restore]['sha256']}
s=(P/'scripts/route-additive.template.js').read_text()
if args.compact_guard:
    # Canonicalize with the same ECMAScript number formatting as the native host.
    def digest_rows(rows):
        rows=sorted(rows,key=lambda row:row[0])
        canonical=subprocess.run(['node','-e',"let s='';process.stdin.on('data',c=>s+=c);process.stdin.on('end',()=>process.stdout.write(JSON.stringify(JSON.parse(s))));"],input=json.dumps(rows),text=True,capture_output=True,check=True).stdout
        return hashlib.sha256(canonical.encode()).hexdigest()
    baseline.update(records_sha256=digest_rows(records),components_sha256=digest_rows(components),components=len(components),guard='sha256-full-tuples-v1')
    guard=(P/'scripts/route-sha256-guard.js').read_text()
    begin=s.index('for(const expected of expectedRecords)')
    end=s.index('const lines=[],vias=[];')
    s=s[:begin]+guard+'\n'+s[end:]
    s=s.replace('const plan=__PLAN__,expectedRecords=__RECORDS__,expectedComponents=__COMPONENTS__;','const plan=__PLAN__;')
if removals:
    s=s.replace('const lines=[],vias=[];', '''const removed=records.filter(r=>plan.remove_primitive_ids.includes(r.h.id));
for(const type of ['LINE','VIA']){
 const ids=removed.filter(r=>r.h.type===type).map(r=>r.h.id);
 if(ids.length&&!await (type==='LINE'?eda.pcb_PrimitiveLine:eda.pcb_PrimitiveVia).delete(ids))throw Error('Explicit removal failed '+type);
}
const afterRemoval=await eda.sys_FileManager.getDocumentSource();
const remainingIds=afterRemoval.split('\\n').filter(s=>s.includes('||')).map(s=>JSON.parse(s.split('||')[0]).id);
if(plan.remove_primitive_ids.some(id=>remainingIds.includes(id)))throw Error('Deleted primitive still exists');
const lines=[],vias=[];''')
    s=s.replace('return {identity,before,lines,vias,rebuilt,baseline,scope:plan.scope};','return {identity,before,removed,afterRemoval,lines,vias,rebuilt,baseline,scope:plan.scope};')
if plan.get('component_moves'):
    from pcb_validation_rules import apply_planned_moves
    import copy
    apply_planned_moves(copy.deepcopy(d),plan['component_moves'])
    s=s.replace('const lines=[],vias=[];',"""for(const m of plan.component_moves){
 const pose={x:m.to.x/.0254,y:m.to.y/.0254,rotation:m.to.rotation};
 if(m.to.layer!==undefined)pose.layer=m.to.layer;
 if(!await eda.pcb_PrimitiveComponent.modify(m.id,pose))throw Error('Planned component move failed '+m.ref);
}
const lines=[],vias=[];""")
for token,value in [('__PLAN__',plan),('__RECORDS__',records),('__COMPONENTS__',components),('__BASELINE__',baseline),('__PCB_UUID__',d['identity']['uuid'])]:s=s.replace(token,json.dumps(value,separators=(',',':')))
# Use code-point sorting in both languages for alphanumeric pad identifiers.
s=s.replace("a[0].localeCompare(b[0],'en',{numeric:false})","a[0]<b[0]?-1:a[0]>b[0]?1:0")
assert len(json.dumps({'action':'execute','code':s+' '*500}).encode())<60*1024
out=P/args.output;assert not out.exists();out.write_text(s)
subprocess.run(['node','-e',"new Function('eda','identity','return (async()=>{'+require('fs').readFileSync(process.argv[1],'utf8')+'})()');",str(out)],check=True)
print(json.dumps({'script':str(out),'bytes':len(s.encode()),'baseline':baseline,'executed':False}))
