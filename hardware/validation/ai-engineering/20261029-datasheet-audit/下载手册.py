import json,re,requests,concurrent.futures,pathlib,csv,hashlib
R=pathlib.Path(__file__).parent; D=R/'手册'; c=json.load(open(R.parent/'20261029-readable-schematic/final-verified.json'))['result']['netlist']['components']; parts={}
for x in c.values():
 p=x['props']; key=p['Manufacturer Part']; parts.setdefault(key,{'refs':[],'url':p.get('Datasheet','')})['refs'].append(p['Designator'])
def get(kv):
 name,v=kv; u=v['url']; out={'型号':name,'位号':','.join(v['refs']),'原链接':u,'下载链接':'','状态':'','SHA256':''}
 try:
  r=requests.get(u,timeout=35,headers={'User-Agent':'Mozilla/5.0'});r.raise_for_status()
  if not r.content.startswith(b'%PDF'):
   m=re.search(r'<iframe[^>]+src="([^"#]+)',r.text)
   if not m: raise ValueError('页面无PDF iframe')
   u=m.group(1).replace('&amp;','&');r=requests.get(u,timeout=35,headers={'User-Agent':'Mozilla/5.0'});r.raise_for_status()
  if not r.content.startswith(b'%PDF'):raise ValueError('响应不是PDF')
  filename=re.sub(r'[^A-Za-z0-9._-]','_',name)+'.pdf';(D/filename).write_bytes(r.content);out.update({'下载链接':u,'状态':filename,'SHA256':hashlib.sha256(r.content).hexdigest()})
 except Exception as e:out['状态']='未取得: '+str(e)
 return out
with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex: rows=list(ex.map(get,parts.items()))
with open(R/'手册清单.csv','w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
for r in rows:print(r['型号'],r['状态'])
