"""Read saved active default clearance and native keepout regions; no rule edits."""
import json
from shapely.geometry import box
from shapely.ops import unary_union
import check_geometry as g

def apply_planned_moves(data,moves):
    """Modify only the in-memory candidate after checking each source pose."""
    for move in moves:
        c=next(d['component']for d in data['devices']if d['component']['designator']==move['ref'])
        assert c['primitiveId']==move['id']
        assert max(abs(c[k]*.0254-move['from'][k])for k in ['x','y'])<1e-5
        assert c['rotation']%360==move['from']['rotation']%360
        if 'layer' in move['from']:assert c['layer']==move['from']['layer'], 'Source side changed'
        c.update(x=move['to']['x']/.0254,y=move['to']['y']/.0254,rotation=move['to']['rotation'])
        if 'layer' in move['to']:
            assert move['to']['layer'] in (1,2), 'Component must be on a physical outer side'
            c['layer']=move['to']['layer']

class DefaultClearance:
    def __init__(self,data):
        configs=data['rules']['config']['Spacing']['Safe Spacing']
        active=[r for r in configs.values()if r['isSetDefault']]
        assert len(active)==1,'Ambiguous active spacing configuration'
        self.rule=active[0];assert self.rule['unit']=='mm'
        other=[r for r in data['rules']['config']['Spacing']['Other Spacing'].values()if r['isSetDefault']]
        assert len(other)==1 and other[0]['unit']=='mm'
        self.hole_to_hole=other[0]['form']['hole2Hole']
        assert self.rule['tables']['1']['status']==1,'Unsupported layer-specific base rule'
        assert self.rule['row'][:len(self.rule['column'])]==self.rule['column']
        self.kind={'line':'Track','via':'Via','pad':'SMD Pad','th_pad':'TH Pad','pour':'Copper/Plane Zone','edge':'Board Outline','slot':'Slot Region','hole':'Hole'}
    def get(self,a,b):
        if a==b=='hole':return self.hole_to_hole
        i=self.rule['row'].index(self.kind[a]);j=self.rule['row'].index(self.kind[b])
        return self.rule['tables']['1']['content'][max(i,j)][min(i,j)]

def native_slots(data):
    """Layer-12 FILL is a physical cutout, including fills inside footprints.

    It is neither an electrical PAD nor a user keepout. Omitting these
    records allowed the first USB VBUS candidate to cross J1 locating holes.
    """
    result=[]
    for dev in data['devices']:
        c=dev['component'];f=g.load_footprint(c)
        assert f['header']['uuid']==c['footprint']['uuid']
        for h,b in f['records']:
            if h['type']=='FILL' and b['layerId']==12:
                result.append({'id':c['designator']+'.'+h['id'],'layers':{1,2},'shape':g.transform(g.pathshape(b['path']),c)})
    for line in data['source'].splitlines():
        if '||'not in line:continue
        h,b=line.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'))
        if h['type']=='FILL' and b['layerId']==12:
            result.append({'id':h['id'],'layers':{1,2},'shape':g.pathshape(b['path'])})
    return result

def native_keepouts(data):
    result=[]
    for line in data['source'].splitlines():
        if '||'not in line:continue
        h,b=line.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'))
        if h['type']=='REGION' and b['regionType']=='PROHIBIT':
            shape=unary_union([g.pathshape(path)for path in b['path']])
            result.append({'id':h['id'],'layers':{1,2}if b['layerId']==12 else{b['layerId']},'prohibit':b['prohibitType'],'shape':shape})
    return result

def fresh_skqg_keepouts(data):
    result=[]
    for dev in data['devices']:
        c=dev['component']
        if c['designator']not in ['SW5','SW6','SW7']:continue
        for side,(x1,x2)in [(-1,(-4,-1)),(1,(1,4))]:
            sh=g.transform(box(x1,-1.3,x2,1.3),c)
            result.append({'ref':c['designator'],'side':side,'layer':c['layer'],'polygon_mm':list(map(list,sh.exterior.coords))})
    assert len(result)==6
    return result
