from pathlib import Path
import json
R=Path(__file__).resolve().parent
# Coordinates are schematic units, not mechanical product dimensions.
pos={
'U1':(400,1600,0),'C7':(130,1740,270),'C8':(210,1740,270),'R6':(130,1510,270),'C16':(130,1430,270),'SW7':(240,1410,0),'R14':(560,1510,270),'SW6':(560,1410,0),
'J1':(880,1670,180),'U9':(1220,1710,0),'F1':(970,1840,0),'D1':(1060,1790,270),'U5':(1100,1450,0),'J2':(1320,1420,0),'R4':(1320,1550,270),'R7':(800,1510,270),'R8':(880,1510,270),'C9':(1250,1480,270),'C10':(930,1410,270),'C11':(1250,1390,270),'SW5':(1320,1300,0),
'U8':(1790,1630,0),'L1':(1790,1780,0),'R9':(1600,1570,0),'C20':(1660,1530,270),'C17':(1500,1660,270),'C4':(1560,1660,270),'C6':(1620,1660,270),'C18':(1940,1610,270),'C19':(2010,1610,270),'C5':(2080,1610,270),
'U2':(360,1000,0),'C1':(150,1020,270),'C2':(540,950,270),'R1':(500,1110,270),'R2':(600,1110,270),
'U3':(970,1000,0),'C3':(850,1050,270),'R3':(1210,950,270),
'U4':(1770,1000,0),'J3':(2010,960,90),'C14':(1530,1120,270),'C15':(1610,1120,270),'R5':(1570,960,270),
'U6':(350,470,0),'J4':(570,470,90),'C12':(140,490,270),'C13':(220,570,270),
'SW1':(900,450,0),'SW2':(1200,450,0),'SW3':(1500,450,0),'SW4':(1800,450,0),'R10':(900,570,270),'R11':(1200,570,270),'R12':(1500,570,270),'R13':(1800,570,270)}
b=json.loads((R/'before.json').read_text())['result'];assert set(pos)=={c['ref']for c in b['devices']}
(R/'positions.json').write_text(json.dumps(pos,indent=2))
expected={c['props']['Designator']:{k:v['net']for k,v in c['pinInfoMap'].items()}for c in b['netlist']['components'].values()}
(R/'expected-nets.json').write_text(json.dumps(expected,indent=2))
code="""const doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();if(doc.parentProjectUuid!=='da0f3deddf6b4ffa81a00b0b085918dd')throw Error('wrong project');await eda.dmt_EditorControl.openDocument('8c7883d2e7a5118d');
const expected=EXPECTED;const net=JSON.parse(await(await eda.sch_ManufactureData.getNetlistFile('before','JLCEDA')).text());for(const c of Object.values(net.components)){const ref=c.props.Designator;if(!expected[ref])throw Error('unexpected device');for(const[n,v]of Object.entries(c.pinInfoMap))if(expected[ref][n]!==v.net)throw Error('Netlist changed before edit');}
const wires=await eda.sch_PrimitiveWire.getAll();if(wires.length)await eda.sch_PrimitiveWire.delete(wires.map(w=>w.getState_PrimitiveId()));
const all=JSON.parse(JSON.stringify(await eda.sch_PrimitiveComponent.getAll()));const flags=all.filter(c=>['netport','netflag'].includes(c.componentType));if(flags.length)await eda.sch_PrimitiveComponent.delete(flags.map(c=>c.primitiveId));
const rects=await eda.sch_PrimitiveRectangle.getAll();if(rects.length)await eda.sch_PrimitiveRectangle.delete(rects.map(r=>r.getState_PrimitiveId()));
const texts=await eda.sch_PrimitiveText.getAll();if(texts.length)await eda.sch_PrimitiveText.delete(texts.map(t=>t.getState_PrimitiveId()));
const positions=POSITIONS;const done=[];for(const c of await eda.sch_PrimitiveComponent.getAll()){const ref=c.getState_Designator();if(!positions[ref])continue;const[x,y,r]=positions[ref];await c.toSync().setState_X(x).setState_Y(y).setState_Rotation(r).done();done.push(ref);}
return{done,saved:await eda.sch_Document.save()};""".replace('EXPECTED',json.dumps(expected)).replace('POSITIONS',json.dumps(pos))
(R/'prepare-layout.js').write_text(code)
