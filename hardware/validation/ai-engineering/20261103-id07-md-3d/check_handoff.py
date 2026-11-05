"""Independent reopen and STEP readback for this MD concept handoff."""
from pathlib import Path
import sys,json,math
sys.path.append('/Applications/FreeCAD.app/Contents/Resources/lib')
import FreeCAD as A,Part
P=Path(__file__).resolve().parent
D=json.loads((P/'parameters.json').read_text())
doc=A.openDocument(str(P/'ID07_MD源文件.FCStd'))
parts=[o for o in doc.Objects if hasattr(o,'Shape') and o.Name in json.loads((P/'object-metadata.json').read_text())]
assert all(o.Shape.isValid() for o in parts)
assert len(doc.getObject('Outer_Loft').Sections)==29
pcb=doc.getObject('PCB_FIXED').Shape;b=pcb.BoundBox
assert max(abs(x-y) for x,y in zip([b.XLength,b.YLength,b.ZLength],[24,94.5,1.2]))<1e-7
assert pcb.common(doc.getObject('ID_SHELL').Shape).Volume<1e-5
plane=doc.getObject('LR_COMMON_PLANE').Shape.Faces[0]
pn=plane.normalAt(0,0)
if pn.y<0:pn=-pn
measured_lateral=math.degrees(math.atan2(pn.x,pn.y))
expected_lateral=-math.degrees(math.atan(D['thumb_ramp_x_slope']))
assert abs(measured_lateral-expected_lateral)<1e-7
tops={}
for name in ['TOP_LEFT','TOP_RIGHT']:
    cap=doc.getObject(name).Shape
    fs=[f for f in cap.Faces if isinstance(f.Surface,Part.Plane)]
    assert len(fs)==2,(name,len(fs))
    f=max(fs,key=lambda x:x.Area);n=f.normalAt(0,0)
    if n.y<0:n=-n
    angle=math.degrees(math.atan2(n.x,n.y))
    parallel_error=abs(abs(n.dot(pn))-1)
    assert parallel_error<1e-8
    assert abs(angle-expected_lateral)<1e-6
    overlap=cap.common(doc.getObject('ID_SHELL').Shape).Volume
    assert overlap<1e-5,(name,overlap)
    tops[name]={'measured_lateral_tilt_deg':angle,'normal':[n.x,n.y,n.z],
                'parallel_error':parallel_error,'shell_overlap_mm3':overlap}
side_overlaps={}
for name in ['SIDE_V','SIDE_S','SIDE_S_TRIM']:
    overlap=doc.getObject(name).Shape.common(doc.getObject('ID_SHELL').Shape).Volume
    side_overlaps[name]=overlap
    assert overlap<1e-5,(name,'side cap/shell overlap',overlap)
idnames=[n for n,v in json.loads((P/'object-metadata.json').read_text()).items() if v['group']=='A_ID_PARTS']
native=Part.makeCompound([doc.getObject(n).Shape for n in idnames])
exchange=Part.read(str(P/'ID07_外观分件.step'))
assert exchange.isValid() and len(exchange.Solids)==len(native.Solids)
bbox_delta=max(abs(getattr(exchange.BoundBox,k)-getattr(native.BoundBox,k))
               for k in ['XMin','XMax','YMin','YMax','ZMin','ZMax'])
relative_volume=abs(exchange.Volume-native.Volume)/native.Volume
assert bbox_delta<.02,(bbox_delta,'bbox delta')
# Preserve the strict mass-delta diagnostic. Independently compare individual
# solids by bidirectional boolean difference, instead of loosening the limit.
differences={}
for name in idnames:
    original=doc.getObject(name).Shape
    step=Part.read(str(P/(name+'.step')))
    assert step.isValid() and len(step.Solids)==len(original.Solids),name
    a=original.cut(step);b2=step.cut(original)
    differences[name]={'native_minus_step_mm3':a.Volume,'step_minus_native_mm3':b2.Volume,
       'relative_mass_delta':abs(step.Volume-original.Volume)/max(original.Volume,1e-9)}
    assert max(a.Volume,b2.Volume)<.05,(name,differences[name])
pcb_step=Part.read(str(P/'PCB_FIXED_24x94p5x1p2.step'))
assert pcb_step.isValid() and len(pcb_step.Solids)==1
pcb_delta=pcb_step.cut(pcb).Volume+pcb.cut(pcb_step).Volume
assert pcb_delta<1e-5
report={'status':'geometry checks passed; mass integration diagnostic separately reported','units':'mm','native_reopened':True,
        'native_objects':len(doc.Objects),'editable_loft_sections':29,'parts_valid':len(parts),
        'top_common_plane_measured_lateral_deg':measured_lateral,'top_caps':tops,
        'side_cap_shell_overlaps_mm3':side_overlaps,
        'pcb_measured_mm':[b.XLength,b.YLength,b.ZLength],
        'pcb_shell_overlap_mm3':pcb.common(doc.getObject('ID_SHELL').Shape).Volume,
        'PCB_STEP_symmetric_difference_mm3':pcb_delta,
        'appearance_STEP_solids':len(exchange.Solids),'appearance_bbox_delta_mm':bbox_delta,
        'appearance_STEP_relative_volume_delta':relative_volume,
        'strict_mass_check_1e-4_passed':relative_volume<1e-4,
        'mass_check_note':'Do not interpret boolean equivalence as exact numerical mass equality. R2 strict mass check failed and is retained in history.',
        'individual_STEP_boolean_differences':differences,
        'appearance_total_bbox_mm':[native.BoundBox.XLength,native.BoundBox.YLength,native.BoundBox.ZLength],
        'NOT_VALIDATED':['populated final ECAD 3D','key travel/forces/guide/linkage',
                         'full minimum wall thickness','part splitting/fasteners/draft',
                         'RF/acoustic/USB plug envelope','physical thumb placement and ergonomics']}
(P/'handoff-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False,indent=2))
A.closeDocument(doc.Name)
