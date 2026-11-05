exec(open('/tmp/e20_usb_patch.py').read().split("poly(['2bc")[0].replace("E20-U10-cache-repair.json","E20-USB-followup3-fix.json"))
poly(['45f3eed109fa9976'],[(14.15,6.55),(14.15,6.75),(14.4,7),(14.4,7.4776)])
(C/'E20-USB-followup4-plan.json').write_text(json.dumps(changes,indent=2));code=(C/'E20-USB-output-fix.js').read_text();a=code.index('const changes=');b=code.index(';let rows=',a);code=code[:a]+'const changes='+json.dumps(changes,separators=(',',':'))+code[b:];(C/'E20-USB-followup4-fix.js').write_text(code)
