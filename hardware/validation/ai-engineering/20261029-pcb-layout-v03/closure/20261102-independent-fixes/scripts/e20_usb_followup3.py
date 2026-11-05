exec(open('/tmp/e20_usb_patch.py').read().split("poly(['2bc")[0].replace("E20-U10-cache-repair.json","E20-USB-followup2-recheck.json"))
poly(['cc11b424b129e079','d22a5965ac8a5da1','57ac449be95ede6a','45f3eed109fa9976'],[(10.8,5.4),(13.45,5.4),(13.45,5.85),(14.15,6.55),(14.15,6.75)])
poly(['75a3bd206df475fb','91fa063112ccbfce'],[(10.8,5.4),(10.8,5.8),(9.8,6.8),(9.8,6.95)])
(C/'E20-USB-followup3-plan.json').write_text(json.dumps(changes,indent=2));code=(C/'E20-USB-output-fix.js').read_text();a=code.index('const changes=');b=code.index(';let rows=',a);code=code[:a]+'const changes='+json.dumps(changes,separators=(',',':'))+code[b:];(C/'E20-USB-followup3-fix.js').write_text(code)
