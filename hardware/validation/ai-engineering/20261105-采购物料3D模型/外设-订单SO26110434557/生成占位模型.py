from pathlib import Path
import json, hashlib
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.STEPControl import STEPControl_Writer, STEPControl_Reader, STEPControl_AsIs
from OCP.IFSelect import IFSelect_RetDone
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

root = Path(__file__).resolve().parent
parts = [
    ('C262419-SKHLAJA010-外形占位.step', BRepPrimAPI_MakeBox(6.0,3.5,4.3).Shape(), [6,3.5,4.3]),
    ('C2682305-LD0832AA-外形占位.step', BRepPrimAPI_MakeCylinder(4.0,3.2).Shape(), [8,8,3.2]),
    ('C49246984-1510-外形占位.step', BRepPrimAPI_MakeBox(15.0,10.0,3.5).Shape(), [15,10,3.5]),
]
report=[]
for name, shape, expected in parts:
    path=root/name
    w=STEPControl_Writer()
    if w.Transfer(shape,STEPControl_AsIs)!=IFSelect_RetDone or w.Write(str(path))!=IFSelect_RetDone: raise RuntimeError(name)
    r=STEPControl_Reader()
    if r.ReadFile(str(path))!=IFSelect_RetDone or r.TransferRoots()<1: raise RuntimeError(name)
    out=r.OneShape(); box=Bnd_Box(); BRepBndLib.Add_s(out,box); b=box.Get()
    dims=[round(b[i+3]-b[i],4) for i in range(3)]
    if any(abs(a-e)>0.001 for a,e in zip(dims,expected)): raise RuntimeError((name,dims,expected))
    report.append({'file':name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'bounds_mm':dims,'readback':'PASS','kind':'nominal simplified envelope; no leads, connector, mounting details or tolerances'})
(root/'几何回读.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False,indent=2))
