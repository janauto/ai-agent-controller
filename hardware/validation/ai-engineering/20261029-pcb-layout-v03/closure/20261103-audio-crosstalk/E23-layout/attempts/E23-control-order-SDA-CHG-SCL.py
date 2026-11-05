import native_route_model as m,json
m.load('E23-H21-offline-pullups');rm={h['id']:{'type':h['type'],'net':b['netName'],'reason':'replace trapped control routing'}for h,b in m.rows if h['type']in('LINE','VIA')and(b['netName']=='CHG_INT'or h['id']in['37558462000007ac','37558462000007ad','2c95fd3bde944305'])}
# Remove the old upper SDA diagonal and rebuild a direct fanout.
for id in ['b15cc6ea6ab625f5','03c113cfc7f085c7','4b6015919f9c8732','8f6f933077e93304']:
 rm[id]={'type':'LINE','net':'I2C_SDA','reason':'replace long diagonal after pullup relocation'}
m.load('E23-H21-offline-pullups',rm);a=m.a
# Print pad collisions from relocation; refuse to route a shorted placement.
conflicts=[]
for n,ll,g,id in m.pads:
 if id.split('.')[0]not in ['R1','R2']:continue
 for nn,ls,gg,jd in m.obs:
  if id!=jd and n!=nn and ll&ls and g.distance(gg)<.152:conflicts.append((id,jd,nn,g.distance(gg)))
print('placement_pad_conflicts',conflicts,flush=True);assert not conflicts
# Reserve CHG pin escapes before shared-bus routing, to avoid trapping dense IC pads.
for pts,xy in [([a.pad('U5','A1'),(5.4,59.2)],(5.4,59.2)),([a.pad('U1',19),(10.1,77.1)],(10.1,77.1)),([a.pad('R4',2),(5.1,70.954),(5.1,70.5)],(5.1,70.5))]:
 m.validate({'type':'line','net':'CHG_INT','layers':[1],'points':pts,'width':.16})
 m.validate({'type':'via','net':'CHG_INT','layers':[1,2],'points':[xy],'diameter':.5})
log=[]
requests=[('SCL-U6-U2','I2C_SCL',a.pad('U6',2),a.pad('U2',13),1,2),('SCL-U5-U2','I2C_SCL',(6,60.6),a.pad('U2',13),2,2),('SCL-R2-U2','I2C_SCL',a.pad('R2',2),a.pad('U2',13),2,2),('SCL-U1-U5','I2C_SCL',(8.5,74.5),(6,60.6),2,2),('SDA-R1-U2','I2C_SDA',a.pad('R1',2),a.pad('U2',14),2,2),('SDA-U1-U5','I2C_SDA',a.pad('U1',12),a.pad('U5','C1'),1,1),('3V3-R1-C1','3V3',a.pad('R1',1),a.pad('C1',1),2,2),('3V3-R2-C1','3V3',a.pad('R2',1),a.pad('C1',1),2,2),('CHG-U5-R4','CHG_INT',a.pad('U5','A1'),a.pad('R4',2),1,1),('CHG-R4-U1','CHG_INT',a.pad('R4',2),a.pad('U1',19),1,1),('USB-sense-join','USB_VBUS_SENSE',(9.9,69.2),(9.9,69.2),2,1)]
requests.sort(key=lambda q: {'3V3':0,'I2C_SDA':1,'CHG_INT':2,'I2C_SCL':3,'USB_VBUS_SENSE':4}[q[1]])
for label,n,s,e,sl,el in requests:
 try:a.route(n,s,e,sl,el);log.append({'label':label,'ok':True})
 except RuntimeError as ex:print(label,str(ex),flush=True);log.append({'label':label,'ok':False,'error':str(ex)})
 m.write_plan('E23-control-order-SDA-CHG-SCL','E23-H21-offline-pullups',rm)
(m.C/'E23-control-order-SDA-CHG-SCL-outcomes.json').write_text(json.dumps(log,indent=2))
