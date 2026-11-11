const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== '05ff7007846e7ce6') throw new Error('wrong doc');
const parts = {U1:'C7545129',U2:'C2836813',U3:'C12044',U4:'C427602',U5:'C7519',U6:'C5656610',U7:'C910588',Q1:'C15127',Q2:'C20917',D1:'C8598',LED1:'C2286',LED2:'C434430',ANT1:'C127629',J1:'C165948',SW1:'C115351',SW3:'C202424',SW5:'C431540',SW6:'C720477',R1:'C23186',C1:'C1591',C22:'C77074'};
const out = {};
let i = 0;
for (const [ref, id] of Object.entries(parts)) {
  const dev = await eda.lib_Device.getByLcscIds(id);
  const c = await eda.sch_PrimitiveComponent.create({libraryUuid: dev.libraryUuid, uuid: dev.uuid}, 200 + (i % 6) * 300, 200 + Math.floor(i / 6) * 300, '', 0, false, true, true);
  i++;
  if (!c) { out[ref] = 'create failed'; continue; }
  const pid = c.getState_PrimitiveId();
  const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(pid);
  out[ref] = {pid, x: c.getState_X(), y: c.getState_Y(), des: c.getState_Designator(), pins: (pins||[]).map(p => [p.pinNumber, p.pinName, p.x, p.y, p.rotation, p.pinLength])};
}
const wp = await eda.sch_PrimitiveComponent.create({libraryUuid: '97be4eb72ce146b1b2c83b2b56b91851', uuid: '85dfad3e1cad8b93'}, 200, 1500, '', 0, false, false, true);
if (wp) { const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(wp.getState_PrimitiveId()); out.WP = {pid: wp.getState_PrimitiveId(), x: wp.getState_X(), y: wp.getState_Y(), pins: (pins||[]).map(p => [p.pinNumber, p.pinName, p.x, p.y, p.rotation, p.pinLength])}; } else out.WP = 'create failed';
return out;
