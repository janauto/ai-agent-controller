"""Sample the actual saved USB coplanar ground edges; not a field/USB certification."""
import argparse,hashlib,json
from pathlib import Path
from shapely.geometry import LineString,box
from shapely.ops import unary_union
from audit_copper_connectivity import build_nodes
P=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--snapshot',required=True);ap.add_argument('--output',required=True);a=ap.parse_args()
raw=Path(a.snapshot).read_bytes();d=json.loads(raw)['result'];nodes,_=build_nodes(d)
ground=unary_union([s for _,layers,s,_ in nodes['GND'] if 2 in layers])
signals={net:unary_union([s for _,layers,s,_ in nodes[net] if 2 in layers]) for net in ['USB_D_PLUS','USB_D_MINUS']}
rows=[]
for i in range(240):
    y=26.6+i*.2;cut=LineString([(0,y),(3,y)])
    minus=signals['USB_D_MINUS'].intersection(cut);plus=signals['USB_D_PLUS'].intersection(cut)
    left=ground.intersection(cut).intersection(box(0,y-.01,1.05,y+.01))
    right=ground.intersection(cut).intersection(box(1.83,y-.01,3,y+.01))
    assert not any(s.is_empty for s in [minus,plus,left,right])
    rows.append(dict(y_mm=y,minus_width_mm=minus.bounds[2]-minus.bounds[0],plus_width_mm=plus.bounds[2]-plus.bounds[0],
                     signal_gap_mm=plus.bounds[0]-minus.bounds[2],left_ground_gap_mm=minus.bounds[0]-left.bounds[2],right_ground_gap_mm=right.bounds[0]-plus.bounds[2]))
keys=[k for k in rows[0] if k!='y_mm'];ranges={k:[min(r[k]for r in rows),max(r[k]for r in rows)]for k in keys}
passed=all(abs(v-.3)<.005 for k in ['minus_width_mm','plus_width_mm']for v in ranges[k]) and all(abs(v-.16)<.005 for k in ['signal_gap_mm','left_ground_gap_mm','right_ground_gap_mm']for v in ranges[k])
r=dict(snapshot=a.snapshot,snapshot_sha256=hashlib.sha256(raw).hexdigest(),passed=passed,samples=rows,ranges_mm=ranges,
       uniform_section_y_mm=[26.6,74.4],left_guard_min_width_mm=.6,right_guard_min_width_mm=.2,
       left_explicit_stitches_y_mm=[26.5,65,70,74.5],right_explicit_stitches_y_mm=[30,35,40,45,50,55],
       limitations=['This measures saved copper, not supplier etch tolerance or actual dielectric properties.',
                    'End transitions/fanout and opposite-layer cuts are not represented by one uniform 2D impedance.',
                    'Existing atlc model convergence is approximately 89.5–90.6 ohm for assumed stack; not a measured or manufacturer-guaranteed value.',
                    'Left explicit stitch interval reaches 38.5 mm; ground strip is continuous and DC-connected, but high-frequency return behavior needs prototype validation.',
                    'Keep USB full-speed test and board-factory stack/etch review open; no claim of USB-IF compliance.'])
(P/a.output).write_text(json.dumps(r,ensure_ascii=False,indent=2));print('Actual USB section',passed,ranges);assert passed
