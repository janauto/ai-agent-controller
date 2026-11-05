"""Compare selected native land-pattern dimensions with reviewed primary drawings.

The drawing dimensions below are manually transcribed, not an OCR claim.
This checks geometry, not assembly yield, acoustic performance, or a 3D model.
"""
import argparse, hashlib, json, math
from pathlib import Path
import check_geometry as g

P = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser()
ap.add_argument('--snapshot', required=True)
ap.add_argument('--output', required=True)
a = ap.parse_args()
raw = Path(a.snapshot).read_bytes()
d = json.loads(raw)['result']
components = {v['component']['designator']: v['component'] for v in d['devices']}
checks = []

def check(name, actual, expected, tolerance=.005):
    checks.append(dict(name=name, actual_mm=actual, expected_mm=expected,
                       tolerance_mm=tolerance, passed=abs(actual-expected)<=tolerance))

def pads(ref):
    return {v['num']: v for h,v in g.load_footprint(components[ref])['records'] if h['type']=='PAD'}

j = pads('J1')
# GCT USB4105 drawing B4, page 1: 12 solder lands (four are paired contacts).
for number, p in j.items():
    q = p['defaultPad']
    if number in ['1','2','3','4']:
        rear = number in ['1','4']
        check('J1 shell '+number+' land width', q['width']*.0254, 1)
        check('J1 shell '+number+' land length', q['height']*.0254, 2.1 if rear else 1.8)
        check('J1 shell '+number+' slot width', p['hole']['height']*.0254, .6)
        check('J1 shell '+number+' slot length', p['hole']['width']*.0254, 1.7 if rear else 1.4)
        assert p['relativeAngle']==90 and p['plated']
    else:
        check('J1 '+number+' width', q['width']*.0254, .6 if '-' in number else .3)
        check('J1 '+number+' length', q['height']*.0254, 1.15)
check('J1 shell x pitch', (j['4']['centerX']-j['1']['centerX'])*.0254, 8.64)
check('J1 shell y pitch', (j['4']['centerY']-j['3']['centerY'])*.0254, 4.18)
holes = [v['path'] for h,v in g.load_footprint(components['J1'])['records']
         if h['type']=='FILL' and v.get('layerId')==12 and v['path'][0]=='CIRCLE']
assert len(holes)==2
check('J1 locator pitch', abs(holes[0][1]-holes[1][1])*.0254, 5.78)
for i,h in enumerate(holes): check('J1 locator diameter '+str(i),2*h[3]*.0254,.65)
nets = {p['padNumber']:p['net'] for p in components['J1']['pads']}
assert nets['A6']==nets['B6']=='USB_D_PLUS' and nets['A7']==nets['B7']=='USB_D_MINUS'
assert nets['A5']=='USB_CC1' and nets['B5']=='USB_CC2'

l=pads('L1')
pitch=math.hypot(l['1']['centerX']-l['2']['centerX'],l['1']['centerY']-l['2']['centerY'])*.0254
check('L1 pad centre pitch',pitch,2.37)
for number,p in l.items():
    sizes=sorted(p['defaultPad'][k]*.0254 for k in ['width','height'])
    check('L1 '+number+' land short dimension',sizes[0],.98,.025)
    check('L1 '+number+' land long dimension',sizes[1],3.4,.105)
# Reviewed Coilcraft XFL4020 recommended lands: .98 x 3.4; native 1.0 x 3.5.

u=pads('U5'); mask=[]
for number,p in u.items():
    opening=(p['defaultPad']['width']+2*p['topSolderExpansion'])*.0254
    mask.append(opening); check('U5 '+number+' mask diameter',opening,.29)
bridge=.4-max(mask)
assert bridge>=.1

mic=[v['path'] for h,v in g.load_footprint(components['U3'])['records']
     if h['type']=='FILL' and v.get('layerId')==12 and v['path'][0]=='CIRCLE']
assert len(mic)==1
check('U3 sound port NPTH diameter',mic[0][3]*.0254*2,.4)
stable=P/'snapshots'/Path(a.snapshot).name
assert stable.read_bytes()==raw
result=dict(snapshot=str(stable.relative_to(P)),snapshot_sha256=hashlib.sha256(raw).hexdigest(),
            checks=checks,passed=all(c['passed'] for c in checks),
            u5_minimum_mask_bridge_mm=bridge,
            notes=['L1 library/3D name XAL4030 is not the fitted part; BOM XFL4020-222MEC is authoritative. Use its maximum 2.10 mm height for mechanical checks.',
                   'J1 recommended pads, plated slots and NPTH match GCT drawing; no footprint replacement solely because its library name is MC-311D.',
                   'U3 sound port is also present in exported NPTH drill; acoustic performance still requires assembly testing.',
                   'U5 .03 mm radial mask expansion is within TI drawing 0.05 MAX; green 1 oz mask bridge .10 mm capability is the selected manufacturing constraint.',
                   'Geometry/primary drawing review only. No claim of hardware or assembly qualification.'],
            primary_sources=['https://gct.co/files/drawings/usb4105.pdf',
                             'https://www.coilcraft.com/getmedia/50632d43-da1b-4cdb-8ab4-3029cab51df3/xfl4020.pdf',
                             'https://www.ti.com/lit/ds/symlink/bq25180.pdf',
                             'https://jlcpcb.com/capabilities/pcb-'])
(P/a.output).write_text(json.dumps(result,ensure_ascii=False,indent=2))
print('Land-pattern checks',len(checks),'passed',result['passed'],'U5 mask bridge',bridge)
assert result['passed']
