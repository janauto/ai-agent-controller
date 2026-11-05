"""Check a saved DRC edit, allowing only the editor's 0.0001 mil quantization."""
import argparse,json,pathlib
P=pathlib.Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser()
for key in ['before','write','after','report']:ap.add_argument('--'+key,required=True)
a=ap.parse_args();before=json.loads((P/a.before).read_text())['result'];write=json.loads((P/a.write).read_text())['result'];after=json.loads((P/a.after).read_text())['result'];quantized=[]
def compare(x,y,path=''):
    if isinstance(x,dict):
        assert x.keys()==y.keys(),path
        for k in x:compare(x[k],y[k],path+'/'+k)
    elif isinstance(x,list):
        assert len(x)==len(y),path
        for i in range(len(x)):compare(x[i],y[i],path+'/'+str(i))
    elif x!=y:
        assert isinstance(x,(int,float))and not isinstance(x,bool)and isinstance(y,(int,float)),(path,x,y)
        expected=round(x/.0254,4)*.0254
        assert abs(expected-y)<1e-12 and abs(x-y)<=.000001270001,(path,x,y)
        quantized.append({'path':path,'requested_mm':x,'saved_mm':y})
compare(write['expected'],after['rules']['config'])
def primitives(source):
    out={}
    for line in source.splitlines():
        if '||'not in line:continue
        h,b=line.split('||',1);h=json.loads(h)
        if h['type']in['LINE','VIA','COMPONENT','PAD','REGION']:out[(h['type'],h['id'])]=json.loads(b.rstrip('|'))
    return out
assert primitives(before['source'])==primitives(after['source'])
report={'rule_roundtrip_matches_at_native_resolution':True,'native_resolution_mm':.00000254,'quantized_values':quantized,'all_geometry_records_preserved':True,'native_drc':{g['name']:sum(len(n.get('list',[]))for n in g.get('list',[]))for g in after['drc']},'pass':True}
(P/a.report).write_text(json.dumps(report,indent=2));print({k:v for k,v in report.items()if k!='quantized_values'})
