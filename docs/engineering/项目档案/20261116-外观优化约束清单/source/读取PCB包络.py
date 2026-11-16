"""读取 E24-R7 PCB STEP，按实体包络统计两面器件高度（只读，不修改源文件）。"""
import sys, json, hashlib
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.XCAFDoc import XCAFDoc_DocumentTool
from OCP.TDF import TDF_LabelSequence
from OCP.TDataStd import TDataStd_Name
from OCP.TCollection import TCollection_ExtendedString
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_SOLID
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.IFSelect import IFSelect_RetDone
from OCP.TopLoc import TopLoc_Location

path = sys.argv[1]
sha = hashlib.sha256(open(path, 'rb').read()).hexdigest()
doc = TDocStd_Document(TCollection_ExtendedString("doc"))
r = STEPCAFControl_Reader(); r.SetNameMode(True)
assert r.ReadFile(path) == IFSelect_RetDone
assert r.Transfer(doc)
st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())

def name_of(label):
    a = TDataStd_Name()
    if label.FindAttribute(TDataStd_Name.GetID_s(), a):
        return a.Get().ToExtString()
    return ''

out = []
def walk(label, loc, path_names):
    nm = name_of(label)
    ref = label
    if st.IsReference_s(label):
        from OCP.TDF import TDF_Label
        ref = TDF_Label(); st.GetReferredShape_s(label, ref)
    l = st.GetLocation_s(label) if st.IsReference_s(label) or True else TopLoc_Location()
    newloc = loc.Multiplied(st.GetLocation_s(label))
    if st.IsAssembly_s(ref):
        comps = TDF_LabelSequence(); st.GetComponents_s(ref, comps)
        for i in range(1, comps.Length() + 1):
            walk(comps.Value(i), newloc, path_names + [nm or name_of(ref)])
    else:
        shp = st.GetShape_s(ref).Moved(newloc)
        ex = TopExp_Explorer(shp, TopAbs_SOLID)
        while ex.More():
            b = Bnd_Box(); BRepBndLib.Add_s(ex.Current(), b, True); x0, y0, z0, x1, y1, z1 = b.Get()
            out.append({'name': nm or name_of(ref), 'parent': '/'.join(p for p in path_names if p), 'bbox': [round(v, 3) for v in (x0, y0, z0, x1, y1, z1)]})
            ex.Next()

roots = TDF_LabelSequence(); st.GetFreeShapes(roots)
for i in range(1, roots.Length() + 1):
    walk(roots.Value(i), TopLoc_Location(), [])

json.dump({'source_sha256': sha, 'solids': out}, open(sys.argv[2], 'w'), ensure_ascii=False, indent=1)
print(sha, len(out))
