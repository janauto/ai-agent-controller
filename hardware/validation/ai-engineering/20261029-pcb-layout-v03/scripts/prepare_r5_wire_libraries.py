"""Prepare isolated two-pad harness libraries from saved native copies (mil units)."""
import copy
import json
from pathlib import Path

P = Path(__file__).resolve().parents[1]
LIB = '97be4eb72ce146b1b2c83b2b56b91851'


def records(source):
    return [(json.loads(a), json.loads(b.rstrip('|')))
            for a, b in (line.split('||') for line in source.splitlines() if line.strip())]


def serialize(rows):
    return '\n'.join(json.dumps(a, ensure_ascii=False, separators=(',', ':')) + '||' +
                     json.dumps(b, ensure_ascii=False, separators=(',', ':')) + '|' for a, b in rows) + '\n'


def save_update(label, kind, uuid, rows):
    assert rows[0][1]['uuid'] == uuid
    source = serialize(rows)
    (P / 'sources' / f'r5-{label}.native.txt').write_text(source)
    code = f"const lib={json.dumps(LIB)},uuid={json.dumps(uuid)};\n"
    code += f"const source={json.dumps(source, ensure_ascii=False)};\n"
    code += f"const updated=await eda.lib_{kind}.updateDocumentSource(uuid,lib,source);\n"
    code += f"return {{uuid,updated,source:await eda.lib_{kind}.getDocumentSource(uuid,lib)}};\n"
    (P / 'scripts' / f'update-r5-{label}.js').write_text(code)


def main():
    original = json.loads((P / 'snapshots/r5-copied-library-sources.json').read_text())['result']
    copied = json.loads((P / 'snapshots/r5-wire-symbol-copy.json').read_text())['result']
    rows = records(copied['source'])
    pin_numbers = {b['parentId']: b['value'] for a, b in rows
                   if a['type'] == 'ATTR' and b.get('key') == 'Pin Number'}
    removed = {i for i, n in pin_numbers.items() if n not in ('1', '2')}
    revised = []
    for a, b in rows:
        if a.get('id') in removed or b.get('parentId') in removed:
            continue
        if a['type'] == 'PART':
            b['BBOX'] = [-30, -20, 20, 20]
        if a['type'] == 'RECT':
            b.update(dotX1=-20, dotY1=20, dotX2=20, dotY2=-20)
        parent = a.get('id') if a['type'] == 'PIN' else b.get('parentId')
        if parent in pin_numbers:
            n = pin_numbers[parent]
            y = 10 if n == '1' else -10
            if a['type'] == 'PIN':
                b.update(x=-30, y=y, rotation=0, length=10)
            elif b.get('key') == 'Pin Type':
                b.update(x=-30, y=y, value='Passive')
            elif b.get('key') == 'Pin Number':
                b.update(x=-25, y=y+2, rotation=0, align='LEFT_BOTTOM', valueVisible=True)
            elif b.get('key') == 'Pin Name':
                b.update(x=-15, y=y-2, rotation=0, align='LEFT_BOTTOM', valueVisible=False)
        if a['type'] == 'ATTR' and not b.get('parentId'):
            if b.get('key') == 'Symbol': b['value'] = 'PACK_V03_R5_WIRE_2'
            if b.get('key') == 'Designator': b['value'] = 'J?'
        revised.append((a, b))
    assert sum(a['type'] == 'PIN' for a, b in revised) == 2
    save_update('wire-symbol', 'Symbol', copied['uuid'], revised)

    for label, key, uuid in [('wire-h', 'horizontal', 'ab334d68894b446cba8ee312f86bfc30'),
                             ('wire-v', 'vertical', '278758037beb4375b03baa844ce1b068')]:
        rows = records(original[key])
        name = 'PACK_V03_R5_WIRE_' + ('H' if key == 'horizontal' else 'V') + '_P3_PAD1_5x2'
        revised = []
        for a, b in rows:
            if a['type'] in ('FILL', 'POLY', 'ELE_PLACEHOLDER'):
                continue
            if a['type'] == 'PAD':
                sign = -1 if b['num'] == '1' else 1
                b.update(centerX=sign*1.5/.0254 if key == 'horizontal' else 0,
                         centerY=0 if key == 'horizontal' else sign*1.5/.0254,
                         padAngle=0, relativeAngle=0, padOffsetX=0, padOffsetY=0,
                         defaultPad={'padType':'RECT','width':1.5/.0254,'height':2/.0254,'radius':0},
                         topSolderExpansion=.05/.0254, bottomSolderExpansion=.05/.0254,
                         topPasteExpansion=-100/.0254, bottomPasteExpansion=-100/.0254)
            if a['type'] == 'ATTR' and b.get('key') == 'Footprint': b['value'] = name
            if a['type'] == 'ATTR' and b.get('key') == 'Designator': b['value'] = 'J?'
            revised.append((a, b))
        # Document envelope plus a top-silkscreen L marking pad 1; no fictitious part body.
        bx, by = (2.65, 1.4) if key == 'horizontal' else (1.15, 2.9)
        paths = [(13, [-bx,-by,'L',-bx,by,bx,by,bx,-by,-bx,-by]),
                 (3, [-bx, -by+.5, 'L', -bx,-by,-bx+.5,-by])]
        for i,(layer,path) in enumerate(paths):
            h={'type':'POLY','ticket':100+i,'id':f'wire_outline_{i}','client':'r5-wire-library'}
            d={'groupId':0,'netName':'','layerId':layer,'width':.15/.0254,
               'path':[v/.0254 if isinstance(v,(int,float)) else v for v in path],
               'locked':False,'zIndex':100+i,'polyType':'NORMAL'}
            revised.append((h,d))
        pads=[b for a,b in revised if a['type']=='PAD']
        assert sorted(b['num'] for b in pads)==['1','2']
        assert all(abs(b['defaultPad']['width']*.0254-1.5)<1e-10 for b in pads)
        assert all(abs(b['defaultPad']['height']*.0254-2)<1e-10 for b in pads)
        assert not any(a['type']=='FILL' for a,b in revised)
        save_update(label,'Footprint',uuid,revised)
    print('Prepared isolated wire symbol and horizontal/vertical solder-pad footprints.')


if __name__ == '__main__': main()
