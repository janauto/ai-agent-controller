import native_route_model as m,json,math
out={}
for name in ['E24-baseline-readback','E24-amp-improved-geometry']:
 m.load(name);usb=[q for q in m.obs if q[0].startswith(('USB_D_PLUS','USB_D_MINUS'))];o={}
 for net in ['I2S_BCLK','I2S_WS','MIC_DOUT','SPK_DIN']:
  nn=[q for q in m.obs if q[0]==net];pairs=[{'gap_mm':g.distance(gg),'ids':[id,jd],'audio_layers':sorted(ll),'usb_layers':sorted(ls),'same_layer':bool(ll&ls)}for n,ll,g,id in nn for _,ls,gg,jd in usb]
  rr=[(h,b)for h,b in m.rows if b.get('netName')==net];o[net]={'min_xy_projection':min(pairs,key=lambda x:x['gap_mm']),'min_same_layer':min((x for x in pairs if x['same_layer']),key=lambda x:x['gap_mm']),'min_opposite_only_projection':min((x for x in pairs if not x['same_layer']),key=lambda x:x['gap_mm']),'all_branch_line_sum_mm':sum(math.hypot(b['startX']-b['endX'],b['startY']-b['endY'])*.0254 for h,b in rr if h['type']=='LINE'),'vias':sum(h['type']=='VIA'for h,b in rr)}
 out[name]=o
(m.C/'E24-latest-layer-aware-USB-metrics.json').write_text(json.dumps({'method':'separate projected distance and copper layer intersection; not SI/EMC measurement','results':out},indent=2));print(json.dumps(out,indent=2))
