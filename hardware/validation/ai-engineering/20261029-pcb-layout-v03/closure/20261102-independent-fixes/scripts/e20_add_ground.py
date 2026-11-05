exec(open('/tmp/e20_usb_patch.py').read().split("poly(['2bc")[0].replace("E20-U10-cache-repair.json","E20-USB-integrated-fix.json"))
for i in['f43fff912f5ac9ab','439ce1ae054edeab']:
 h,b=r[i];n=copy.deepcopy(b);n['width']=.8/.0254;changes.append({'id':i,'old':b,'new':n,'newHeader':h})
h,b=r['7a69d22a8a75327f']
for xy in[(14.3,14.2),(15,12.9),(12.25,5.2),(15.4,7.1),(4.7,78.6),(5.4,78.7)]:
 n=copy.deepcopy(b);n.update(netName='GND',centerX=xy[0]/.0254,centerY=xy[1]/.0254);nh={'type':'VIA','id':uuid.uuid4().hex[:16],'ticket':0};changes.append({'id':None,'old':None,'new':n,'newHeader':nh})
(C/'E20-return-vias-power-plan.json').write_text(json.dumps(changes,indent=2));code=(C/'E20-USB-output-fix.js').read_text();a=code.index('const changes=');b=code.index(';let rows=',a);code=code[:a]+'const changes='+json.dumps(changes,separators=(',',':'))+code[b:];(C/'E20-return-vias-power-fix.js').write_text(code)
