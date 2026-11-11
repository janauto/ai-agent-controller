const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.uuid !== '01508f7752c7066b') throw new Error('wrong doc');
const mm = v => v / 0.0254;
const out = {};
const cfg = await eda.pcb_Drc.getCurrentRuleConfiguration();
cfg.config.Physics.Track.copperThickness1oz.form.data['1'].defaultValue = 0.2;
out.rule = await eda.pcb_Drc.overwriteCurrentRuleConfiguration(cfg);
const existing = await eda.pcb_PrimitiveLine.getAll();
if (existing.length) throw new Error('已有走线，先回读再决定：' + existing.length);
const L = async (net, layer, pts, w) => { for (let i = 0; i + 1 < pts.length; i++) { const r = await eda.pcb_PrimitiveLine.create(net, layer, mm(pts[i][0]), mm(pts[i][1]), mm(pts[i + 1][0]), mm(pts[i + 1][1]), mm(w), false); if (!r) throw new Error('line failed ' + net); } };
await L('ANT_FEED', 1, [[12.449, -2.2], [14.997, -2.2]], 0.5);
await L('RF_IN', 1, [[16.503, -2.2], [18.2, -2.2]], 0.5);
await L('RF_IN', 1, [[18.2, -2.2], [20.05, -4.05]], 0.3);
await L('RF_IN', 1, [[20.05, -4.05], [20.4, -4.05]], 0.25);
await L('RF_IN', 1, [[20.4, -4.05], [20.4, -3.45]], 0.2);
const vias = [];
for (const [x, y] of [[22.0, 1.0], [24.0, 1.0], [22.0, -1.0], [24.0, -1.0]]) { const v = await eda.pcb_PrimitiveVia.create('GND', mm(x), mm(y), mm(0.3), mm(0.6)); vias.push(!!v); }
out.vias = vias;
const rect = (x0, y0, x1, y1) => eda.pcb_MathPolygon.createPolygon([mm(x0), mm(y0), 'L', mm(x1), mm(y0), mm(x1), mm(y1), mm(x0), mm(y1), mm(x0), mm(y0)]);
const regs = [];
for (const layer of [1, 2]) { const r = await eda.pcb_PrimitiveRegion.create(layer, rect(7.5, -5.5, 12.0, 5.5), [5, 7], 'ANT_KEEPOUT_L' + layer, mm(0.1), false); regs.push(!!r); }
out.regs = regs;
out.saved = await eda.pcb_Document.save();
out.lines = (await eda.pcb_PrimitiveLine.getAll()).length;
return out;
