import native_route_model as m,json
c=m.C
p=json.loads((c/'E24-amp-fewer-vias-plan.json').read_text())
def linevia(name):
 r=json.loads((c/(name+'.json')).read_text())['result'];return {h['id']:(h,b)for h,b in (map(json.loads,x.split('||',1))for x in r['source'].split('|\n')if x.strip())if h['type']in ['LINE','VIA']}
before=linevia('E24-MIC-local-geometry');after=linevia('E24-WS-ground-geometry');now=linevia('E24-ground-widen-geometry');added={k for k in after if k not in before};removed={k for k in before if k not in after};assert removed==set(p['remove']),(removed,set(p['remove']));assert added<=now.keys();assert all(now[k][1]==after[k][1]for k in added)
rm={k:{'type':now[k][0]['type'],'net':now[k][1]['netName'],'reason':'replace previous amplifier reroute with fewer vias; preserve later BCLK/ground fixes'}for k in added}
m.load('E24-ground-widen-geometry',rm);a=m.a
for n,ll,g,id in m.obs:
 if n.startswith(('USB_D_PLUS','USB_D_MINUS')):a.special.append(({1,2},g.buffer(.508)))
for q in p['routes']:m.validate(q)
m.write_plan('E24-amp-replacement','E24-ground-widen-geometry',rm)
print('Validated',len(added),'actual prior additions removed; candidate routes',len(p['routes']))
