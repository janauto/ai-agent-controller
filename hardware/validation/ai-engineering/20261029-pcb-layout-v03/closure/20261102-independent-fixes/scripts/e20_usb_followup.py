exec(open('/tmp/e20_usb_patch.py').read().split("poly(['2bc")[0].replace("E20-U10-cache-repair.json","E20-native-current-recheck.json"))
# restore J1 D- breakout to verified noncolliding positions
poly(['1740367d1b1398f5','5866af0e1548b478'],[(12.75,8.6),(15.7,8.6),(15.8,8.7)])
poly(['0a6947b8198be9da','fae697d810c2581d'],[(15.8,8.7),(15.1023,8.7),(14.9504,8.8519)])
poly(['8f8d3be0bb5e2449'],[(12.25,6.055),(12.25,8.05)])
poly(['ad56d5c112225908'],[(11.25,7.4776),(11.25,6.055)])
poly(['775ecd6706270c7a'],[(12.25,7.4776),(12.25,6.055)])
poly(['70cc9ae538cd453a'],[(11.25,6.055),(12.25,6.055)])
poly(['cc11b424b129e079','d22a5965ac8a5da1','57ac449be95ede6a','45f3eed109fa9976'],[(10.8,5.4),(13.45,5.4),(14.15,6.1),(14.15,6.75),(14.2,6.8)])
poly(['75a3bd206df475fb','91fa063112ccbfce'],[(10.8,5.4),(9.8,6.4),(9.8,6.95)])
poly(['fa996b830c4ad137','2985e769fce63fc4'],[(1.21,25.39),(1.21,75.7866),(.75,76.2466)])
ids=[i for i,(h,b)in r.items()if h['type']=='LINE'and b.get('netName')=='USB_D_MINUS_MCU'and b.get('layerId')==2]
poly(ids,[(.75,77.7534),(1.9966,79),(2,79)])
poly(['b0bef3d22ceaa451','18238d250d96a8f3'],[(2,79),(2.7118,79),(3.2512,78.4606)])
poly(['6beb6b9462aa463c'],[(12.8,11.8),(14.05,11.8)])
poly(['2c55120f0cbbdb76'],[(14.05,11.8),(551.2*.0254,438.9*.0254)])
for i,xy in [('2f23314b1e1b5ce9',(15.8,8.7)),('fdf7cb750977dac5',(12.25,6.055)),('8e29ae2214a60a82',(2,79)),('7f5f3be5997f64fc',(14.05,11.8))]:
 h,b=r[i];n=copy.deepcopy(b);n.update(centerX=xy[0]/.0254,centerY=xy[1]/.0254);changes.append({'id':i,'old':b,'new':n,'newHeader':h})
i='a84fe3fa691f8733';h,b=r[i];n=copy.deepcopy(b);n.update(x=.75/.0254,y=77/.0254);changes.append({'id':i,'old':b,'new':n,'newHeader':h})
for i in ['c99b165655194e00','440c17a8ad86410e','5b888fcfa0e94a41','47f084438f3c4acc']:
 h,b=r[i];changes.append({'id':i,'old':b,'new':None,'newHeader':None})
(C/'E20-USB-followup-plan.json').write_text(json.dumps(changes,indent=2));code=(C/'E20-USB-output-fix.js').read_text();a=code.index('const changes=');b=code.index(';let rows=',a);code=code[:a]+'const changes='+json.dumps(changes,separators=(',',':'))+code[b:];(C/'E20-USB-followup-fix.js').write_text(code)
