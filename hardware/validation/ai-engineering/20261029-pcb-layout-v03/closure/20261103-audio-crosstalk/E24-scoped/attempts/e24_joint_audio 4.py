import native_route_model as m,json
C=m.C;plan=json.loads((C/'E24-MIC-fullUSB-bclk-probe-plan.json').read_text());m.load('E24-restored-geometry',plan['remove']);a=m.a
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
for q in plan['routes']:m.validate(q)
for label,s,t,sl,tl in [('clock MCU-mic',a.pad('U1',4),a.pad('U3',4),1,1),('clock mic-amp',a.pad('U3',4),a.pad('U4',16),1,1)]:
 print(label,flush=True);a.route('I2S_BCLK',s,t,sl,tl)
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-MIC-BCLK-joint','E24-restored-geometry',plan['remove'])
