#!/usr/bin/env python3
"""Compare native archive 38 to its API snapshot without hiding export differences."""
import hashlib
import json
import zipfile
from pathlib import Path
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
UUID = '8d568d130b8828f8'

def records(source):
    for line in source.splitlines():
        if '||' not in line:
            continue
        header, body = line.split('||', 1)
        body = body.rstrip('|')
        if body.strip():
            yield json.loads(header), json.loads(body)

def main():
    archive = ROOT / 'checkpoints/38-main-USB-matched-before-electrical-fixes-WIP.epro2'
    snapshot = ROOT / 'snapshots/main-usb-matched-reopened-readback.json'
    data = json.loads(snapshot.read_text())['result']
    current = list(records(data['source']))
    assert next(b for h, b in current if h['type'] == 'DOCHEAD')['uuid'] == UUID
    payload = archive.read_bytes()
    assert hashlib.sha256(payload).hexdigest() == '47848435b5caa130c4d26f102111b9a6644f60029f310a16fe1b284004fde333'
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        raw = z.read('AI控制器v0.1.epru').decode()
    selected, saved = False, []
    for head, body in records(raw):
        if head['type'] == 'DOCHEAD':
            selected = body.get('uuid') == UUID
        elif selected:
            saved.append((head, body))
    types = ('LINE', 'VIA', 'COMPONENT', 'PAD_NET', 'LAYER_PHYS')
    comparisons = {}
    rotation_representations = []
    for kind in types:
        left = {h['id']: b for h, b in current if h['type'] == kind}
        right = {h['id']: b for h, b in saved if h['type'] == kind}
        if kind == 'COMPONENT':
            for key in left.keys() & right.keys():
                if left[key].get('angle') != right[key].get('angle'):
                    rotation_representations.append({'id': key, 'api': left[key].get('angle'), 'archive': right[key].get('angle')})
                left[key] = {**left[key], 'angle': left[key]['angle'] % 360}
                right[key] = {**right[key], 'angle': right[key]['angle'] % 360}
        comparisons[kind] = {'api_count': len(left), 'archive_count': len(right),
                             'missing': sorted(left.keys()-right.keys()),
                             'changed': sorted(k for k in left.keys() & right.keys() if left[k] != right[k]),
                             'extra': sorted(right.keys()-left.keys())}
    old_routes = {h['id']: (h, b) for h, b in current if h['type'] in ('LINE', 'VIA')}
    extras = [(h, b) for h, b in saved if h['type'] in ('LINE', 'VIA') and h['id'] not in old_routes]
    assert len(extras) == 1 and extras[0][0]['id'] == 'afccaee20e0d3072'
    head, stub = extras[0]
    assert stub['netName'] == 'GND' and stub['layerId'] == 1
    copper = []
    for h, b in old_routes.values():
        if b.get('netName') != stub['netName']:
            continue
        if h['type'] == 'LINE' and b['layerId'] == stub['layerId']:
            copper.append(LineString([(b['startX'], b['startY']), (b['endX'], b['endY'])]).buffer(b['width']/2, resolution=64))
        elif h['type'] == 'VIA':
            copper.append(Point(b['centerX'], b['centerY']).buffer(b['viaDiameter']/2, resolution=64))
    centerline = LineString([(stub['startX'], stub['startY']), (stub['endX'], stub['endY'])])
    delta_area = centerline.buffer(stub['width']/2, resolution=64).difference(unary_union(copper)).area * .0254**2
    layers = {h['id']: b for h, b in saved if h['type'] == 'LAYER' and b.get('use') and b.get('layerType') in ('TOP', 'BOTTOM', 'SIGNAL', 'INTERNAL')}
    report = {'status': 'WIP_RECOVERY_WITH_DOCUMENTED_EXPORT_DIFFERENCE',
              'exact_route_parity': False, 'archive': str(archive.relative_to(ROOT)),
              'sha256': hashlib.sha256(payload).hexdigest(), 'main_uuid': UUID,
              'comparisons': comparisons, 'equivalent_rotation_representations': rotation_representations, 'enabled_conductors': layers,
              'extra_native_stub': {'header': head, 'body': stub, 'length_mm': centerline.length*.0254,
                                   'area_outside_existing_same_net_tracks_and_vias_mm2': delta_area},
              'notes': ['All API LINE/VIA bodies must be identical in the archive; no missing routes are accepted.',
                        'The archive retains a microscopic GND line omitted by getDocumentSource. This is not byte-identical or geometrically identical source.',
                        'Extra archive layer and pad-net records are retained and reported. This comparison is not a fresh import/reopen acceptance or manufacturing release.',
                        'Archive 38 predates the amplifier shutdown schematic correction.']}
    (ROOT/'reports/checkpoint38-native-api-comparison.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    for kind in ('LINE', 'VIA', 'COMPONENT'):
        assert not comparisons[kind]['missing'] and not comparisons[kind]['changed'], (kind, comparisons[kind])
    print(json.dumps({'status': report['status'], 'comparison_summary': {k:{a:len(v) if isinstance(v,list) else v for a,v in x.items()} for k,x in comparisons.items()}, 'stub_length_mm':centerline.length*.0254, 'stub_extra_area_mm2':delta_area}, ensure_ascii=False))

if __name__ == '__main__':
    main()
