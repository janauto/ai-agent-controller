"""Bounded independent audit of actual Gerber apertures and paste regions.

This does not verify full board connectivity or authorize fabrication.
Unsupported coordinate modes, arc regions and flash syntax fail explicitly.
"""
import base64
import hashlib
import json
import math
import pathlib
import re
import zipfile
from shapely.geometry import Point, Polygon, box
import check_geometry as g

P = pathlib.Path(__file__).resolve().parents[1]
r = json.loads((P/'snapshots/power-footprints-radius-r2-fabrication-probe-export.json').read_text())['result']
data = base64.b64decode(r['base64'])
assert len(data) == r['size']
out = P/'reports/power-footprints-radius-r2-fabrication-probe'
out.mkdir(exist_ok=True)
archive = out/'WIP-NOT-FOR-FAB.zip'
archive.write_bytes(data)
z = zipfile.ZipFile(archive)
assert z.testzip() is None


def parse_layer(name):
    text = z.read(name).decode()
    assert '%MOMM*%' in text and '%FSLAX45Y45*%' in text
    regions = []
    for raw in re.findall(r'G36\*(.*?)G37\*', text, re.S):
        assert not re.search(r'(?:^|\*)G0[23](?:\*|X|Y)', raw)
        points = [(int(x)/1e5, int(y)/1e5) for x, y in
                  re.findall(r'X(-?\d+)Y(-?\d+)D0[12]', raw)]
        shape = Polygon(points)
        assert shape.is_valid
        regions.append(shape)
    outside = re.sub(r'G36\*.*?G37\*', '', text, flags=re.S)
    apertures = {num: (kind, [float(v) for v in args.split('X')] if args else [])
                 for num, kind, args in re.findall(r'%ADD(\d+)([A-Za-z][A-Za-z0-9_]*)(?:,([^*]+))?\*%', text)}
    flashes, aperture, polarity = [], None, 'dark'
    for line in outside.splitlines():
        line = line.strip()
        if line == '%LPD*%': polarity = 'dark'
        if line == '%LPC*%': polarity = 'clear'
        selected = re.fullmatch(r'(?:G54)?D(\d+)\*', line)
        if selected and int(selected[1]) >= 10:
            aperture = selected[1]
        hit = re.fullmatch(r'(?:G0[123])?X(-?\d+)Y(-?\d+)D03\*', line)
        if hit:
            assert aperture in apertures
            flashes.append({'xy': [int(hit[1])/1e5, int(hit[2])/1e5],
                            'aperture': aperture, 'shape': apertures[aperture], 'polarity': polarity})
    assert len(flashes) == outside.count('D03*')
    return text, regions, flashes


def dimensions(flash):
    kind, args = flash['shape']
    if kind == 'C':
        return args[0], args[0], None
    if kind == 'R':
        return args[0], args[1], 0
    if kind == 'RoundRect':
        diameter, x1, y1, x2, y2 = args
        return (2*max(abs(x1), abs(x2))+diameter,
                2*max(abs(y1), abs(y2))+diameter, diameter/2)
    raise ValueError(('Unsupported audited aperture', kind, args))


def flash_at(flashes, point):
    matches = [f for f in flashes if f['polarity']=='dark' and math.dist(f['xy'], point) < .00005]
    assert len(matches) == 1, (point, matches)
    return matches[0]


top, copper_regions, copper = parse_layer('Gerber_TopLayer.GTL')
paste_text, paste_regions, paste = parse_layer('Gerber_TopPasteMaskLayer.GTP')
pcb = json.loads((P/'snapshots/radius-r2-pcb-reopened-readback.json').read_text())['result']
components = {d['component']['designator']: d['component'] for d in pcb['devices']}
pad_rows = []
for ref in ('U4', 'U5', 'U6', 'U8'):
    c = components[ref]
    for h, pad in g.load_footprint(c)['records']:
        if h['type'] != 'PAD' or pad['defaultPad']['padType'] == 'POLYGON':
            continue
        pp = pad['defaultPad']
        center = g.transform(Point(pad['centerX']*.0254, pad['centerY']*.0254), c)
        angle = (c['rotation']+pad.get('padAngle', 0)) % 180
        assert min(abs(angle), abs(angle-90), abs(angle-180)) < .001
        width, height = pp['width']*.0254, pp['height']*.0254
        if abs(angle-90) < .001:
            width, height = height, width
        expected_radius = pp.get('radius', 0)/200*min(width, height)
        f = flash_at(copper, (center.x, center.y))
        fw, fh, fr = dimensions(f)
        assert abs(fw-width) < .00003 and abs(fh-height) < .00003, (ref, pad['num'], f)
        if pp['padType'] == 'ELLIPSE':
            assert f['shape'][0] == 'C'
        else:
            assert abs(fr-expected_radius) < .00001
        auto_paste = ref != 'U5' and not (ref == 'U4' and pad['num'] == '17')
        if auto_paste:
            pf = flash_at(paste, (center.x, center.y))
            pw, ph, pr = dimensions(pf)
            assert abs(pw-width) < .00003 and abs(ph-height) < .00003
            assert abs(pr-expected_radius) < .00001
        pad_rows.append({'ref': ref, 'pad': pad['num'], 'xy_mm': [center.x, center.y],
                         'copper_width_height_mm': [fw, fh], 'corner_radius_mm': fr,
                         'automatic_paste_checked': auto_paste})

targets = [('U4_EP', box(11.385, 66.885, 12.615, 68.115), 4, .997828046),
           ('U5', box(5.2, 61.1, 6.8, 61.9), 8, .4826513446),
           ('U8_EP', box(11.17, 58.79, 12.83, 62.20), 6, 3.5069936632)]
windows = []
for ref, target, count, area in targets:
    shapes = [s for s in paste_regions if s.intersects(target)]
    assert len(shapes) == count and all(target.covers(s) for s in shapes), ref
    assert not any(target.covers(Point(f['xy'])) for f in paste), ref
    total = sum(s.area for s in shapes)
    assert abs(total-area) < .0002, (ref, total, area)
    windows.append({'ref': ref, 'windows': count, 'area_mm2': total,
                    'bounds_mm': [list(s.bounds) for s in shapes]})

drills = []
for name in ['Drill_PTH_Through.DRL', 'Drill_NPTH_Through.DRL']:
    text = z.read(name).decode()
    assert 'METRIC,LZ,0000.00000' in text
    sizes = {n: float(d) for n, d in re.findall(r'^T(\d+)C([\d.]+)$', text, re.M)}
    tool = None
    for line in text.splitlines():
        selected = re.fullmatch(r'T(\d+)', line)
        if selected:
            tool = selected[1]
        for x, y in re.findall(r'X(-?\d+(?:\.\d+)?)Y(-?\d+(?:\.\d+)?)', line):
            assert tool in sizes
            drills.append({'file': name, 'xy_mm': [float(x), float(y)], 'diameter_mm': sizes[tool]})
for pad in pad_rows:
    assert not any(math.dist(pad['xy_mm'], d['xy_mm']) < .02 for d in drills), pad

report = {'input': str(archive.relative_to(P)), 'sha256': hashlib.sha256(data).hexdigest(),
          'scope': '45 selected copper pads, 36 automatic paste apertures, 18 custom paste windows and absence of holes at those pad centres; not full-board manufacturing acceptance',
          'pads': pad_rows, 'custom_paste': windows,
          'selected_pad_count': len(pad_rows), 'unexpected_holes_at_selected_pad_centres': [],
          'limited_checks_passed': True, 'manufacturing_release': False}
assert len(pad_rows) == 45
(P/'reports/power-footprints-Gerber-audit.json').write_text(json.dumps(report, indent=2))
print(json.dumps({k: v for k, v in report.items() if k not in ('pads', 'custom_paste')}))
