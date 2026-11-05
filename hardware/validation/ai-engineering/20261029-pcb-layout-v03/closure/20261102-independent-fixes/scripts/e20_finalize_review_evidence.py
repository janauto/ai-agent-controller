from pathlib import Path
import json,hashlib
C=Path('/tmp/pack-v03-e20-cache');D=Path('/Users/linxiansheng/Library/Mobile Documents/com~apple~CloudDocs/键盘/hardware/validation/ai-engineering/20261029-pcb-layout-v03/closure/20261102-independent-fixes')
def read(n):return json.loads((C/(n+'.json')).read_text())['result']
def rec(s):
 m={}
 for l in s.splitlines():
  h,b=l.split('||',1);h=json.loads(h);b=json.loads(b.rstrip('|'))if b.rstrip('|')else None;m[(h['type'],h.get('id',h['type']))]=b
 return [(k[0],k[1],b)for k,b in m.items()if b]
out={}
for name,file in[('before','E20-baseline-document'),('after','E20C-marker-reopened-final')]:
 rows=rec(read(file)['source']);lines=[(id,b)for t,id,b in rows if t=='LINE'];over=[]
 for vi,v in lines:
  if v.get('netName')!='VBUS_FUSED' or v['layerId']!=1 or abs(v['startX']-v['endX'])>1e-3:continue
  for ui,u in lines:
   if u.get('netName')not in['USB_D_PLUS','USB_D_MINUS']or u['layerId']!=2 or abs(u['startX']-u['endX'])>1e-3:continue
   y0=max(min(v['startY'],v['endY']),min(u['startY'],u['endY']));y1=min(max(v['startY'],v['endY']),max(u['startY'],u['endY']));gap=abs(v['startX']-u['startX'])-(v['width']+u['width'])/2
   if y1>y0 and gap<0:over.append({'power_id':vi,'usb_id':ui,'usb_net':u['netName'],'x_power_mm':v['startX']*.0254,'x_usb_mm':u['startX']*.0254,'y0_mm':y0*.0254,'y1_mm':y1*.0254,'parallel_overlap_length_mm':(y1-y0)*.0254,'projected_overlap_width_mm':-gap*.0254})
 out[name]=over
r=read('E20C-marker-reopened-final');lib=json.loads((C/'E20C-clean-embedded-library.json').read_text());mask={}
for ref in ['U6','U10']:
 c=next(x for x in r['components']if x['designator']==ref);mask[ref]=[{'pad':b['num'],'top_mask_expansion_mm':b.get('topSolderExpansion',0)*.0254 if b.get('topSolderExpansion')is not None else None}for h,b in lib[c['footprint']['uuid']]if h['type']=='PAD']
out['mask_nominal']=mask;out['scope']='Exact current raw native source geometry; parallel vertical projection only, not an SI simulation';out['board_vendor_source']={'url':'https://jlcpcb.com/capabilities/pcb-capabilities/','checked':'2026-11-03','section':'FR4 Routed','minimum_copper_edge_mm':.2,'regular_outline_tolerance_mm':.2,'note':'Do not use FPC or V-cut section. Board remains routed; no V-score.'}
for p in[C,D]:(p/'E20C-review-followup-evidence.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
print(out)
