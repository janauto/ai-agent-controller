#!/usr/bin/env python3
import pathlib,shutil
ROOT=pathlib.Path(__file__).resolve().parents[1];BASE=ROOT.parent/'20261029-pack-v03-printable';OUT=ROOT/'mechanical-r1'
src=(BASE/'export_layout.py').read_text()
src=src.replace("rect(-12,2.5,12,53,'A_HEIGHT_1P5');rect(-12,53,12,77.8,'A_HEIGHT_4P5');rect(-9,77.8,9,97,'U1_FIXED_LANDING');rect(-9,97,9,103.3,'ANTENNA_OVERHANG_NO_HOST_PCB');", "u1=next(c for c in d['components'] if c['ref']=='U1'); y0=u1['center'][1]-12.75; y1=u1['center'][1]+12.75; rect(-12,2.5,12,53,'A_HEIGHT_1P5');rect(-12,53,12,y0,'A_HEIGHT_4P5');rect(-9,y0,9,97,'U1_REVISED_LANDING');rect(-9,97,9,y1,'ANTENNA_OVERHANG_NO_HOST_PCB');")
(OUT/'export_layout.py').write_text(src)
src=(BASE/'draw_layout.py').read_text()
old="ax.add_patch(Rectangle((x-w/2,y-h/2),w,h,fc=colors[side],alpha=.6,ec='white',lw=.6))"
new="ax.add_patch(Polygon([(np.array(c['center'])+np.array(c['matrix'])@np.array([sx*w/2,sy*h/2,0]))[:2]for sx,sy in [(-1,-1),(1,-1),(1,1),(-1,1)]],closed=True,fc=colors[side],alpha=.6,ec='white',lw=.6))"
assert src.count(old)==1;src=src.replace(old,new)
src=src.replace('PACK V0.3  |  24 × 94.5 × 1.2 mm 单主板机械输入','PACK V0.3 / PCB-R1  |  双层实际摆件与机械同步')
src=src.replace('图示为名义包络；孔位/禁布见DXF和说明，完整支撑/声道见3D。尚未冻结实物、公差链及电气封装。','U1 上移 0.4mm；L/R/V 键板宽 9mm。图示仍为名义包络，局部布线未代表投板或实板验收。')
(OUT/'draw_layout.py').write_text(src);shutil.copy2(BASE/'source-rings.json',OUT/'source-rings.json')
print('Prepared revised DXF and plotting scripts')
