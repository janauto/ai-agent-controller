exec(open('/tmp/e20_usb_patch.py').read().split("poly(['2bc")[0].replace("E20-U10-cache-repair.json","E20-native-current-recheck.json"))
poly(['cc11b424b129e079','d22a5965ac8a5da1','57ac449be95ede6a','45f3eed109fa9976'],[(10.8,5.65),(13,5.65),(14.15,6.8),(14.2,6.8),(14.2,6.95)])
poly(['75a3bd206df475fb','91fa063112ccbfce'],[(10.8,5.65),(9.8,6.65),(9.8,6.95)])
ids=[i for i,(h,b)in r.items()if h['type']=='LINE'and b.get('netName')=='USB_D_MINUS_MCU'and b.get('layerId')==2]
poly(ids,[(.75,77.7534),(.75,78.15),(.85,78.25),(3,78.25)])
poly(['b0bef3d22ceaa451','18238d250d96a8f3'],[(3,78.25),(3.2106,78.4606),(3.2512,78.4606)])
i='8e29ae2214a60a82';h,b=r[i];n=copy.deepcopy(b);n.update(centerX=3/.0254,centerY=78.25/.0254);changes.append({'id':i,'old':b,'new':n,'newHeader':h})
(C/'E20-USB-followup2-plan.json').write_text(json.dumps(changes,indent=2));code=(C/'E20-USB-output-fix.js').read_text();a=code.index('const changes=');b=code.index(';let rows=',a);code=code[:a]+'const changes='+json.dumps(changes,separators=(',',':'))+code[b:];(C/'E20-USB-followup2-fix.js').write_text(code)
