"""Extract an actual cached footprint from a saved native project export."""
import argparse, hashlib, json, pathlib, zipfile

ap = argparse.ArgumentParser()
ap.add_argument('archive', type=pathlib.Path)
ap.add_argument('uuid')
ap.add_argument('output', type=pathlib.Path)
a = ap.parse_args()
matches = []
with zipfile.ZipFile(a.archive) as z:
    for name in z.namelist():
        if not name.endswith('.epru'): continue
        current = None
        for line in z.read(name).decode().splitlines():
            if '||' not in line: continue
            h, body = line.split('||', 1)
            h = json.loads(h)
            body = body.rstrip('|')
            if h['type'] == 'DOCTAIL':
                current = None
                continue
            if not body: continue
            b = json.loads(body)
            if h['type'] == 'DOCHEAD':
                current = None
                if b.get('docType') == 'FOOTPRINT' and b.get('uuid') == a.uuid:
                    current = {'header': b, 'records': []}
                    matches.append(current)
            elif current is not None:
                current['records'].append([h, b])
assert len(matches) == 1, ('Expected exactly one native cached footprint', a.uuid, len(matches))
result = matches[0]
result['provenance'] = {'archive': str(a.archive), 'sha256': hashlib.sha256(a.archive.read_bytes()).hexdigest()}
a.output.write_text(json.dumps(result, ensure_ascii=False, indent=2))
print(json.dumps({'uuid': a.uuid, 'records': len(result['records']), 'output': str(a.output)}))
