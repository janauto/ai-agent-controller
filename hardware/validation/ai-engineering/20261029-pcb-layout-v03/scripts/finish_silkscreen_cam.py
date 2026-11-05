"""CAM silkscreen-only trim; preserve every copper, mask, paste and drill byte.

Retain native input. Trim ink to board inset 0.30 mm and mask clearance
0.15 mm. Reparse generated Gerbers and independently measure the result.
This is a documented manufacturing transformation, not a native CAD edit.
"""
import argparse, ast, hashlib, json, math, shutil, sys
from pathlib import Path
sys.path.insert(0, '/tmp/pack-v03-gerbonara')
from gerbonara import GerberFile
from gerbonara.graphic_objects import Region
from gerbonara.utils import MM
from shapely import set_precision
from shapely.geometry import Point, LineString, Polygon, box
from shapely.ops import unary_union
import check_geometry as g

P=Path(__file__).resolve().parents[1]
F=P/'manufacturing/20261101-main-r7-candidate'
# Reuse the measured arc interpretation, without running the older report.
tree=ast.parse((P/'scripts/audit_r7_silkscreen_gerber.py').read_text())
for node in tree.body:
    if isinstance(node,ast.FunctionDef) and node.name in ('arcpoints','shape'):
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<gerber geometry>','exec'))

def geometry(file):
    current=Polygon()
    for obj in file.objects:
        for primitive in obj.to_primitives(unit=MM):
            polygon=shape(primitive)
            assert polygon.is_valid
            current=current.union(polygon) if primitive.polarity_dark else current.difference(polygon)
    return current

def polygons(geom):
    if geom.is_empty:return []
    if geom.geom_type=='Polygon':return [geom]
    return [p for child in geom.geoms for p in polygons(child)]

def main():
    global F
    ap=argparse.ArgumentParser()
    ap.add_argument('--directory',default='manufacturing/20261101-main-r7-candidate')
    ap.add_argument('--report',default='reports/main-r7-20261101-cam-silkscreen-audit.json')
    ap.add_argument('--provenance')
    args=ap.parse_args();F=P/args.directory
    source=F/'native-gerber';dest=F/'cam-gerber';dest.mkdir(exist_ok=True)
    for file in source.iterdir():shutil.copy2(file,dest/file.name)
    report={'scope':__doc__,'layers':{},'unchanged_files':{},'pass':True}
    if args.provenance:
        proof=json.loads((P/args.provenance).read_text());assert proof['pass']
        assert {f.name:hashlib.sha256(f.read_bytes()).hexdigest()for f in source.iterdir()}==proof['native_file_sha256']
        report['provenance']=proof
    for name,extension,maskext,side in [('Top','GTO','GTS',1),('Bottom','GBO','GBS',2)]:
        filename=f'Gerber_{name}SilkscreenLayer.{extension}'
        ink=geometry(GerberFile.open(source/filename))
        mask=geometry(GerberFile.open(source/f'Gerber_{name}SolderMaskLayer.{maskext}'))
        # 20 nm guard keeps the reparsed polygon above .15 mm after 10 nm quantization.
        expected=ink.intersection(g.OUTLINE.buffer(-.3)).difference(mask.buffer(.15002,resolution=128))
        expected=set_precision(expected,0.00001)
        expected=unary_union([q for q in polygons(expected) if q.area>=0.0025])
        objects=[]
        for polygon in sorted(polygons(expected),key=lambda x:-x.area):
            objects.append(Region(list(polygon.exterior.coords),[None]*(len(polygon.exterior.coords)-1),unit=MM,polarity_dark=True))
            objects.extend(Region(list(ring.coords),[None]*(len(ring.coords)-1),unit=MM,polarity_dark=False) for ring in polygon.interiors)
        GerberFile(objects=objects).save(dest/filename)
        actual=geometry(GerberFile.open(dest/filename))
        plan=json.loads((P/'snapshots/main-r7-silkscreen-plan-r2.json').read_text())
        # Check every complete reference envelope remains untouched by CAM.
        label_differences={q['ref']:ink.intersection(box(*q['bounds_mm']).buffer(.03)).symmetric_difference(actual.intersection(box(*q['bounds_mm']).buffer(.03))).area for q in plan['changes'] if q['side']==side}
        row={'input_sha256':hashlib.sha256((source/filename).read_bytes()).hexdigest(),
             'output_sha256':hashlib.sha256((dest/filename).read_bytes()).hexdigest(),
             'removed_ink_mm2':ink.difference(expected).area,
             'roundtrip_difference_mm2':actual.symmetric_difference(expected).area,
             'outside_board_mm2':actual.difference(g.OUTLINE).area,
             'mask_gap_mm':actual.distance(mask),
             'reference_envelope_max_difference_mm2':max(label_differences.values()),
             'reference_envelope_differences_mm2':label_differences}
        row['pass']=row['outside_board_mm2']<1e-7 and row['mask_gap_mm']>=.15 and row['roundtrip_difference_mm2']<.001 and row['reference_envelope_max_difference_mm2']<.001
        report['layers'][name]=row;report['pass'] &= row['pass']
    for file in source.iterdir():
        if file.suffix in ('.GTO','.GBO'):continue
        assert file.read_bytes()==(dest/file.name).read_bytes(),file.name
        report['unchanged_files'][file.name]=hashlib.sha256(file.read_bytes()).hexdigest()
    (P/args.report).write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2));assert report['pass']

if __name__=='__main__':main()
