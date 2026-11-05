exec(open('/tmp/e20_usb_patch.py').read().split("poly(['2bc")[0].replace("E20-U10-cache-repair.json","E20-USB-output-fix.json"))
# collateral power via shortened toward ESD device
poly(['2f354622623a2d79','6beb6b9462aa463c'],[(12.2,11.2),(12.8,11.8),(14,11.8)])
poly(['2c55120f0cbbdb76'],[(14,11.8),(551.2*.0254,438.9*.0254)])
poly(['1740367d1b1398f5','5866af0e1548b478'],[(12.75,8.6),(13.9,8.6),(14.7,7.8)])
poly(['0a6947b8198be9da','fae697d810c2581d'],[(14.7,7.8),(14.9504,8.0504),(14.9504,8.8519)])
poly(['fa996b830c4ad137','2985e769fce63fc4','2715842871038814'],[(1.21,25.39),(1.21,75.0566),(1.9,75.7466)])
poly(['1704574564d5b202'],[(1.9,77.2534),(2.8534,77.2534),(3.9,78.3)])
poly(['b0bef3d22ceaa451','18238d250d96a8f3'],[(3.9,78.3),(3.4118,78.3),(3.2512,78.4606)])
for i,xy in [('7f5f3be5997f64fc',(14,11.8)),('2f23314b1e1b5ce9',(14.7,7.8)),('8e29ae2214a60a82',(3.9,78.3))]:
 h,b=r[i];new=copy.deepcopy(b);new.update(centerX=xy[0]/.0254,centerY=xy[1]/.0254);changes.append({'id':i,'old':b,'new':new,'newHeader':h})
i='a84fe3fa691f8733';h,b=r[i];new=copy.deepcopy(b);print('R15before',b);new.update(x=1.9/.0254,y=76.5/.0254,angle=90);changes.append({'id':i,'old':b,'new':new,'newHeader':h})
for i,(h,b)in r.items():
 if h['type']=='ATTR'and b.get('parentId')=='a84fe3fa691f8733'and b.get('x')is not None:
  print('R15attr',b['key'],b['x']*.0254,b['y']*.0254)
  n=copy.deepcopy(b);n['x']-=1.9/.0254;n['y']-=2/.0254;changes.append({'id':i,'old':b,'new':n,'newHeader':h})
(C/'E20-USB-integrated-plan.json').write_text(json.dumps(changes,indent=2))
code=(C/'E20-USB-output-fix.js').read_text();start=code.index('const changes=');end=code.index(';let rows=',start);code=code[:start]+'const changes='+json.dumps(changes,separators=(',',':'))+code[end:];(C/'E20-USB-integrated-fix.js').write_text(code)
