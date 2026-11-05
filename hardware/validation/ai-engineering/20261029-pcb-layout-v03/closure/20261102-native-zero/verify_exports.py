"""Compare actual Gerber primitives, drill commands, BOM/CPL and IPC edges."""
from pathlib import Path
from collections import Counter
import dataclasses, hashlib, json, re, sys, warnings, zipfile
sys.path.insert(0, '/tmp/pack-v03-gerbonara')
from gerbonara import GerberFile
from gerbonara.utils import MM

D = Path(__file__).resolve().parent
P = D.parents[1]
OLD = P / 'manufacturing/20261101-main-r7-r8-candidate'
NEW = D / 'exports'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def primitives(data):
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        file = GerberFile.from_string(data.decode())
    return [dataclasses.asdict(p) for obj in file.objects for p in obj.to_primitives(unit=MM)]

def drill_commands(data):
    return [line for line in data.decode().splitlines() if not line.startswith(';EasyEDA Pro ')]

def ipc(data):
    edges, other = Counter(), []
    active, point = None, None
    for line in data.decode().splitlines():
        if line.startswith(('C  PCB Name:', 'C  Date:', 'C  Time:')):
            continue
        if line.startswith('378'):
            match = re.fullmatch(r'378(.+?)\s+L(\d+)\s+X(\d+)\s+(.+)', line)
            assert match, line
            net, layer, width, coords = match.groups()
            active, point = (net.strip(), int(layer), int(width)), None
        elif line.startswith('078') and active:
            coords = line[3:]
        else:
            active, point = None, None
            other.append(line)
            continue
        for group in re.findall(r'(?:X-?\d+(?:Y-?\d+)?|Y-?\d+)', coords):
            values = {axis: int(value) for axis, value in re.findall(r'([XY])(-?\d+)', group)}
            if point is None:
                assert values.keys() == {'X', 'Y'}, (line, group)
                point = values['X'], values['Y']
                continue
            new = values.get('X', point[0]), values.get('Y', point[1])
            if new != point:
                edges[active + tuple(sorted((point, new)))] += 1
            point = new
    return edges, other

old = zipfile.ZipFile(OLD / 'native-gerber.zip')
new = zipfile.ZipFile(NEW / 'PACK-V03-R7-R9-HOLD-NOT-FOR-FAB')
assert old.testzip() is None and new.testzip() is None
assert set(old.namelist()) == set(new.namelist())
layers = {}
for name in old.namelist():
    a, b = old.read(name), new.read(name)
    row = dict(old_sha256=sha(a), new_sha256=sha(b), bytes_identical=a == b)
    if name.startswith('Gerber_'):
        x, y = primitives(a), primitives(b)
        assert x == y, name
        row.update(actual_primitives_identical=True, primitive_count=len(x),
                   unused_aperture_definitions_not_used_as_geometry=True)
    elif name.endswith('.DRL'):
        assert drill_commands(a) == drill_commands(b), name
        row['all_drill_commands_identical_except_timestamp'] = True
    else:
        assert a == b, name
    layers[name] = row
assembly = {}
for suffix in ['BOM.csv', 'CPL', 'NETTEST.356a']:
    a = (OLD / 'assembly' / ('PACK-V03-R7-' + suffix)).read_bytes()
    b = (NEW / ('PACK-V03-R7-R9-' + suffix)).read_bytes()
    if suffix == 'NETTEST.356a':
        x, y = ipc(a), ipc(b)
        assert x == y, 'IPC test points or electrical segment multiset changed'
        assembly[suffix] = dict(electrical_segments_and_test_records_identical=True,
                                segment_instances=sum(x[0].values()),
                                change='PCB/date/time comments and equivalent branching traversal')
    else:
        assert a == b, suffix
        assembly[suffix] = dict(bytes_identical=True, sha256=sha(b))
report = dict(pass_all=True, layers=layers, assembly=assembly,
              fabrication_geometry_identical_to_r8_native_export=True,
              release_authorized=False, schematic_warnings_still_open=13)
(D / 'export-equivalence.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
print('PASS: 11 Gerber layers, 3 drill files, BOM, CPL, IPC electrical edges and test records.')
