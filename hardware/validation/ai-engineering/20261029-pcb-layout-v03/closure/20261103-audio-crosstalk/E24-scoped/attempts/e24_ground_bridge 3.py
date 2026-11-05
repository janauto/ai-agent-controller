import native_route_model as m
m.load('E24-MIC-BCLK-geometry');a=m.a
# Explicit connection between native DRC representatives, preserving native rules.
a.route('GND',a.pad('R18',2),(9.25,68.9),2,1)
new=a.new[:];a.new=[]
for q in new:m.validate(q)
m.write_plan('E24-local-ground-bridge','E24-MIC-BCLK-geometry',{})
