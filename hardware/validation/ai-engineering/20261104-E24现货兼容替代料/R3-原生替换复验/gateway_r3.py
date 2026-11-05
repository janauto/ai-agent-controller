import sys,json,importlib.util,pathlib,base64,hashlib,zipfile,io
P=pathlib.Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03');D=P/'closure/20261103-audio-crosstalk';C=pathlib.Path('/tmp/pack-v03-e21-cache')
s=importlib.util.spec_from_file_location('g',P/'scripts/eda_request.py');g=importlib.util.module_from_spec(s);s.loader.exec_module(g)
name=sys.argv[1]; project=sys.argv[2] if len(sys.argv)>2 else 'fcdb968b44ed42aea16e526ed94a0932'
w=g.request({'action':'inspect_windows'});m=[a for a in w if ((a.get('document')or{}).get('parentProjectUuid')==project or (a.get('document')or{}).get('tabId','').endswith('@'+project))]
if not m and len(w)==1 and w[0].get('document') is None:m=w
assert len(m)==1,w
g.request({'action':'select_window','connection_id':m[0]['connection_id']});code=(C/(name+'.js')).read_text();(D/(name+'.js')).write_text(code)
r=g.request({'action':'execute','code':code});(C/(name+'-raw.json')).write_text(json.dumps(r,ensure_ascii=False))
if isinstance(r.get('result'),dict) and isinstance(r['result'].get('file'),dict) and r['result']['file'].get('base64'):
 f=r['result']['file'];b=base64.b64decode(f.pop('base64'));z=zipfile.ZipFile(io.BytesIO(b));assert z.testzip() is None
 dest=C/(name+'.epro2');dest.write_bytes(b);(D/dest.name).write_bytes(b);f.update({'sha256':hashlib.sha256(b).hexdigest(),'path':str(D/dest.name)})
t=json.dumps(r,ensure_ascii=False,indent=2);(C/(name+'.json')).write_text(t);(D/(name+'.json')).write_text(t)
print(json.dumps({'type':r.get('type'),'error':r.get('error'),'result_keys':list(r.get('result',{})) if isinstance(r.get('result'),dict) else None},ensure_ascii=False))
assert r.get('type')=='result',r.get('error')
