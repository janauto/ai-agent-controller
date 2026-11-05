exec(open('/tmp/pack-v03-e21-cache/e23_route_bottom.py').read().split('# Route high-edge')[0])
probe=LineString([(9,64.549),(10.1,64.549)]).buffer(.08)
for n,ls,g,id in obs:
 if 2 in ls and n!='I2S_WS'and probe.distance(g)<.16:print(n,id,g.bounds,probe.distance(g))
for ls,g in a.special:
 if 2 in ls and probe.distance(g)<.1:print('special',g.bounds)
