from pathlib import Path
C=Path('/tmp/pack-v03-e21-cache');s=(C/'e23_route_bottom-v7.py').read_text().replace('E23-bottom-G-readback.json','E23-H-readback.json')
s=s.replace("local={","local={'98fc1a37f3bea96e','6f6a57d100678dbb','01e428f9ed2e9c99',")
# Both fixed and newly planned copper are checked for manually prescribed escapes.
s=s.replace("if bad:raise RuntimeError(('invalid preset line',net,bad))", """for q in a.new:
  gg=LineString(q['points']).buffer(q.get('width',.16)/2)if q['type']=='line'else Point(q['points'][0]).buffer(q.get('diameter',.5)/2)
  if q['net']!=net and layer in q['layers']and g.distance(gg)<.152:bad.append(('planned',q['net'],round(g.distance(gg),4)))
 if bad:raise RuntimeError(('invalid preset line',net,bad))""")
s=s.replace("if bad:raise RuntimeError(('invalid preset via',net,pt,bad))", """for q in a.new:
  gg=LineString(q['points']).buffer(q.get('width',.16)/2)if q['type']=='line'else Point(q['points'][0]).buffer(q.get('diameter',.5)/2)
  if q['net']!=net and g.distance(gg)<.152:bad.append(('planned',q['net'],round(g.distance(gg),4)))
 if bad:raise RuntimeError(('invalid preset via',net,pt,bad))""")
start=s.index("for net,pin in [('I2S_BCLK'");end=s.index('# Freeze short',start)
s=s[:start]+'''lanes=[('I2S_BCLK',4,7.8,78.4,[(7.8,78.4),(7.8,71.2),(8.0,71.0),(8.0,69.5),(7.6,69.1)]),('I2S_WS',5,7.1,78.1,[(7.1,78.1),(7.1,71.55),(6.35,70.8)]),('MIC_DOUT',6,6.4,78.4,[(6.4,78.4),(6.4,71.6)]),('SPK_DIN',7,5.7,78.1,[(5.7,78.1),(5.7,72.4)])]
for net,pin,x,y,pts in lanes:
 p=a.pad('U1',pin);preset_line(net,1,[p,(x-.3,p[1]),(x,p[1]-.3),(x,y)]);preset_via(net,(x,y));preset_line(net,2,pts);preset_via(net,pts[-1])
for net,pin,pt in [('AMP_EN',9,(4.75,83.54)),('USB_VBUS_PRESENT',8,(5,84.81)),('CHG_INT',19,(10.1,77.1))]:
 preset_line(net,1,[a.pad('U1',pin),pt]);preset_via(net,pt)
preset_line('I2C_SCL',1,[a.pad('U1',17),(7.55,76.75),(7.9,77.1)]);preset_via('I2C_SCL',(7.9,77.1))
'''+s[end:]
s=s.replace("for pin in [3,11,15]", "attempt('3V3','R4',1,'C3',1,.25)\nfor pin in [3,11,15]")
s=s.replace('E23-route-bottom-v7-plan.json','E23-H-route-v1-plan.json');(C/'e23_route_h.py').write_text(s)
