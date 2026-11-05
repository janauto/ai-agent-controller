"""Build an isolated, nonfunctional three-footprint comparison for vendor support."""
from pathlib import Path
import copy, hashlib, json, uuid, zipfile

D = Path(__file__).resolve().parent
OUT = D / 'support-minimal'
OUT.mkdir(exist_ok=True)
docs = json.loads(Path('/tmp/pack-v03-zero-cache/checkpoint58-docs.json').read_text())
by_id = {d['head']['uuid']: d['rows'] for d in docs}
def fresh(): return uuid.uuid4().hex[:16]
sch, sym, dev = fresh(), fresh(), fresh()
fp_ids = [fresh() for _ in range(3)]
names = ['BQ25180_YBG_TI_0P23_REPRO', 'DSBGA-8_L1.6-W0.9-R2-C4-P0.40-BL', 'DSBGA-8_L1.783-W0.983-H0.5-P0.4']
def parse(text):
    out=[]
    for line in text.splitlines():
        if '||' not in line: continue
        h,b=line.split('||',1)
        out.append([json.loads(h), json.loads(b.rstrip('|')) if b.rstrip('|') else None])
    return out
fps = [by_id['dcaef99926b915ab'], by_id['a3c1169f77241583'], parse((D/'U5-live-catalog.native.jsonl').read_text())]
output=[]
def sanitize(rows, new_id, title):
    rows=copy.deepcopy(rows)
    cleaned=[]
    for h,b in rows:
        h.pop('firstTicket',None)
        if h['type']=='DOCHEAD': b={'docType':b['docType'],'uuid':new_id,'editVersion':'4.1.78'}
        elif h['type'] in ['META_MODIFY','DOCEND']: continue
        elif h['type'] in ['META','TITLE'] and isinstance(b,dict):
            b['title']=title
            b['source']=''
            for key in ['user','images','owner','creator']: b.pop(key,None)
        cleaned.append([h,b])
    return cleaned
for i,rows in enumerate(fps):
    clean=sanitize(rows,fp_ids[i],names[i])
    for h,b in clean:
        if h['type']=='ATTR' and b.get('key')=='Footprint': b['value']=names[i]
    original=[b for h,b in rows if h['type'] in ['PAD','FILL','POLY','REGION']]
    assert original==[b for h,b in clean if h['type'] in ['PAD','FILL','POLY','REGION']]
    output.extend(clean)
output.extend(sanitize(by_id['a686657d818b1f1b'],sym,'BQ25180YBGR_PIN_TYPES'))
device=sanitize(by_id['8e21077f872d2db6'],dev,'BQ25180YBGR')
for h,b in device:
    if h['type']=='META':
        a=b['attributes']
        a['Symbol']=sym; a['Footprint']=fp_ids[1]
        a['SymbolName']=json.dumps({'uuid':sym,'name':'BQ25180YBGR_PIN_TYPES','source':''})
        a['FootprintName']=json.dumps({'uuid':fp_ids[1],'name':names[1],'source':''})
        for key in list(a):
            if key.startswith('3D Model'): del a[key]
output.extend(device)
output.extend([[{'type':'DOCHEAD'}, {'docType':'SCH','uuid':sch,'editVersion':'4.1.78'}],
               [{'type':'META','id':'META'}, {'title':'BQ25180-ATTRMATCHCODE-Repro','source':'','board':'','zIndex':1}]])
original_component='1510ae06cd178a4a'
component_rows=[copy.deepcopy([h,b]) for h,b in by_id['84f6d612d3f054de'] if h.get('id')==original_component or isinstance(b,dict) and b.get('parentId')==original_component]
pages=[]
for i in range(3):
    page,cid=fresh(),fresh(); pages.append(page)
    output.extend([[{'type':'DOCHEAD'},{'docType':'SCH_PAGE','uuid':page,'editVersion':'4.1.78'}],
                   [{'type':'CANVAS','id':'CANVAS'},{'originX':0,'originY':0}],
                   [{'type':'META','id':'META'},{'title':['A-TI-0p23','B-OldCatalog-0p184','C-Public-0p23'][i],'schematic':sch,'source':'','zIndex':i+1}]])
    for h,b in copy.deepcopy(component_rows):
        h.pop('firstTicket',None); h['id']=cid if h['type']=='COMPONENT' else fresh()
        if h['type']=='COMPONENT':
            b['x']=400;b['y']=300
            b['attrs']={'DeviceName':json.dumps({'uuid':dev,'name':'BQ25180YBGR','source':''}), 'FootprintName':json.dumps({'uuid':fp_ids[i],'name':names[i],'source':''})}
        else:
            if b['key'].startswith('3D Model') or b['key'] in ['Channel ID','Group ID','Reuse Block']: continue
            b['parentId']=cid
            if b.get('x') is not None: b['x']+=400-1100
            if b.get('y') is not None: b['y']+=300+1450
            if b['key']=='Symbol': b['value']=sym
            if b['key']=='Device': b['value']=dev
            if b['key']=='Footprint': b['value']=fp_ids[i]
            if b['key']=='Unique ID': b['value']='REPRO_CASE_'+str(i+1)
            if b['key']=='Designator': b['value']='U'+str(i+1)
        output.append([h,b])
# Remove author metadata and mint local record clocks; never include other docs.
for n,(h,b) in enumerate(output,1): h['ticket']=n
native='\n'.join(json.dumps(h,ensure_ascii=False,separators=(',',':'))+'||'+(json.dumps(b,ensure_ascii=False,separators=(',',':')) if b is not None else '')+'|' for h,b in output)+'\n'
for private in ['PACK_V03','AI控制器','lao_jian','97be4eb72ce146b1b2c83b2b56b91851','fcdb968b44ed42aea16e526ed94a0932','ESP32','BMI270','DRV2605','/Users/']:
    assert private not in native,private
archive=OUT/'BQ25180-ATTRMATCHCODE-minimal.epro2'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED)as z:
    z.writestr('project2.json',json.dumps({'title':'BQ25180-ATTRMATCHCODE-minimal','cbb_project':False,'editorVersion':'4.1.78','introduction':'Isolated library-match test. No application circuit. Not for manufacture.','description':'Three single-component pages; no PCB, no application nets.','custom_tags':''}))
    z.writestr('BQ25180-ATTRMATCHCODE-minimal.epru',native)
report={'archive':archive.name,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'bytes':archive.stat().st_size,'schematic':sch,'pages':pages,'footprints':fp_ids,'footprint_names':names,'components':3,'device_models':['BQ25180YBGR'],'pcb_count':0,'application_wires':0,'geometry_unchanged':True,'private_token_scan_pass':True,'native_import_verified':False,'disclosure_approved':False}
(OUT/'build-manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False))
