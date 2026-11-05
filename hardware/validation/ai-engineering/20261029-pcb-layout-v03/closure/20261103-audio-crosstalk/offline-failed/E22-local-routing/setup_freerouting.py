from pathlib import Path
import urllib.request,json,concurrent.futures,hashlib,tarfile,subprocess
C=Path('/tmp/pack-v03-e21-cache');T=C/'freerouting';T.mkdir(exist_ok=True)
r=json.loads((C/'freerouting-release.json').read_text());jar=next(a for a in r['assets']if a['name'].endswith('.jar'))
jre=json.loads((C/'temurin-release.json').read_text());asset=next(x for x in jre['assets']if 'jre_aarch64_mac_hotspot'in x['name']and x['name'].endswith('.tar.gz'));pkg={'name':asset['name'],'link':asset['browser_download_url'],'checksum':asset.get('digest','').removeprefix('sha256:')};(T/'jre-source.json').write_text(json.dumps(asset,indent=2))

def dl(url,dest):
 subprocess.run(['curl','--fail','--location','--retry','2','--connect-timeout','20','--max-time','300','--silent','--show-error','--output',str(dest),url],check=True);return hashlib.sha256(dest.read_bytes()).hexdigest()
with concurrent.futures.ThreadPoolExecutor(2)as ex:
 f1=ex.submit(dl,jar['browser_download_url'],T/jar['name']);f2=ex.submit(dl,pkg['link'],T/pkg['name']);jhash=f1.result();rhash=f2.result()
assert pkg['checksum'] and rhash==pkg['checksum']
if jar.get('digest'):assert jar['digest']=='sha256:'+jhash
with tarfile.open(T/pkg['name'])as tf:
 for m in tf.getmembers():assert not m.name.startswith('/')and '..'not in Path(m.name).parts
 tf.extractall(T)
meta={'jar_version':r['tag_name'],'jar_url':jar['browser_download_url'],'jar_sha256':jhash,'jre_url':pkg['link'],'jre_sha256':rhash,'java_paths':[str(p)for p in T.glob('**/bin/java')]};(T/'installation-evidence.json').write_text(json.dumps(meta,indent=2));print(json.dumps(meta),flush=True)
