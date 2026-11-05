import native_route_model as m,json,math
C=m.C
base=json.loads((C/'E24-baseline-readback.json').read_text());new=json.loads((C/'E24-BCLK-repour.json').read_text());merged={**base,'result':{**base['result'],**new['result']}};(C/'E24-BCLK-geometry.json').write_text(json.dumps(merged))
out={}
for name in ['E24-baseline-readback','E24-BCLK-geometry']:
 m.load(name);usb=[q for q in m.obs if q[0].startswith(('USB_D_PLUS','USB_D_MINUS'))];res={}
 for n in ['I2S_BCLK','I2S_WS','MIC_DOUT','SPK_DIN']:
  nn=[q for q in m.obs if q[0]==n];pairs=[(g.distance(gg),id,jd)for _,ll,g,id in nn for _,ls,gg,jd in usb];v=min(pairs);rows=[(h,b)for h,b in m.rows if b.get('netName')==n];res[n]={'min_copper_gap_xy_mm':v[0],'nearest_ids':v[1:],'line_sum_mm':sum(math.hypot(b['startX']-b['endX'],b['startY']-b['endY'])*.0254 for h,b in rows if h['type']=='LINE'),'vias':sum(h['type']=='VIA'for h,b in rows)}
 out[name]=res
print(json.dumps(out,indent=2));(C/'E24-BCLK-full-USB-before-after-metrics.json').write_text(json.dumps(out,indent=2))
