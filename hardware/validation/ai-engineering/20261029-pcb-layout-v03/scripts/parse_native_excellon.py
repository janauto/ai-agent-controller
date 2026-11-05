"""Read the explicit-decimal, metric, absolute EasyEDA drill subset, including G85.

Never rewrites drill files. Unknown coordinate or motion syntax fails closed.
"""
import re
from pathlib import Path
NUMBER=r'-?\d+(?:\.\d+)?'
XY=rf'X({NUMBER})Y({NUMBER})'
def read_drills(path):
    lines=Path(path).read_text().splitlines();assert 'METRIC,LZ,0000.00000'in lines and 'G90'in lines
    tools={};selected=None;features=[]
    for line in lines:
        if not line or line.startswith(';')or line in ['M48','%','G05','G90','M30','METRIC,LZ,0000.00000']:continue
        if m:=re.fullmatch(rf'T(\d+)C({NUMBER})',line):tools[m[1]]=float(m[2]);continue
        if m:=re.fullmatch(r'T(\d+)',line):selected=m[1];assert selected in tools;continue
        if m:=re.fullmatch(XY+'G85'+XY,line):
            start=list(map(float,m.groups()[:2]));end=list(map(float,m.groups()[2:]));kind='slot'
        elif m:=re.fullmatch(XY,line):start=end=list(map(float,m.groups()));kind='round'
        else:raise ValueError('Unsupported Excellon statement: '+line)
        assert selected is not None
        features.append(dict(kind=kind,diameter=tools[selected],start=start,end=end))
    return features
