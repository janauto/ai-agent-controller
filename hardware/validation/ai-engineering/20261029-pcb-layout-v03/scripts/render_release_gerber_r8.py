"""Render the delivered Gerbers, explicitly not an EDA screenshot or physical board."""
import sys,json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.path import Path as MPath
from matplotlib.patches import PathPatch
from shapely.affinity import scale,translate
from shapely.geometry.polygon import orient
from shapely.geometry import Point,LineString
from shapely.ops import unary_union
from shapely import make_valid
from shapely.validation import explain_validity
from finish_silkscreen_cam import geometry,polygons,shape,g
from gerbonara import GerberFile
from parse_native_excellon import read_drills
from gerbonara.utils import MM
P=Path(__file__).resolve().parents[1];F=P/'manufacturing/20261101-main-r7-r8-candidate';G=F/'cam-gerber'
render_repairs=[]
def render_geometry(file):
    # Display-only repair of sampled Gerber arcs/contours; native files untouched.
    from shapely.geometry import Polygon
    current=Polygon()
    for obj in file.objects:
        for primitive in obj.to_primitives(unit=MM):
            polygon=shape(primitive)
            if not polygon.is_valid:
                fixed=make_valid(polygon)
                render_repairs.append({'reason':explain_validity(polygon),'bounds':polygon.bounds,'before_area':polygon.area,'after_area':fixed.area})
                polygon=fixed
            current=current.union(polygon)if primitive.polarity_dark else current.difference(polygon)
    return current
holes=unary_union([(Point(*f['start'])if f['kind']=='round'else LineString([f['start'],f['end']])).buffer(f['diameter']/2,64)for p in G.glob('*.DRL')for f in read_drills(p)])
fig,axes=plt.subplots(1,2,figsize=(8,14),facecolor='#edf2ef')
def draw(ax,geom,color,mirror=False):
    if mirror:geom=translate(scale(geom,xfact=-1,yfact=1,origin=(0,0)),xoff=24)
    for p in polygons(geom):
        p=orient(p,sign=1);paths=[]
        for ring in [p.exterior,*p.interiors]:
            coords=list(ring.coords);paths.append(MPath(coords,[MPath.MOVETO]+[MPath.LINETO]*(len(coords)-2)+[MPath.CLOSEPOLY]))
        ax.add_patch(PathPatch(MPath.make_compound_path(*paths),facecolor=color,edgecolor='none'))
for ax,name,cu,mask,ink,mirror in zip(axes,['A / TOP','B / BOTTOM'],['GTL','GBL'],['GTS','GBS'],['GTO','GBO'],[False,True]):
    copper=render_geometry(GerberFile.open(next(G.glob('*.'+cu))))
    exposed=geometry(GerberFile.open(next(G.glob('*.'+mask))))
    silk=geometry(GerberFile.open(next(G.glob('*.'+ink))))
    draw(ax,g.OUTLINE,'#144b36',mirror);draw(ax,copper.intersection(g.OUTLINE),'#1d6146',mirror)
    draw(ax,copper.intersection(exposed).intersection(g.OUTLINE),'#dfb55b',mirror)
    draw(ax,silk,'#fffbe9',mirror);draw(ax,holes,'#edf2ef',mirror)
    ax.set_aspect('equal');ax.set_xlim(-2,26);ax.set_ylim(-2,97);ax.set_title(name,fontsize=15,pad=14)
    ax.set_xlabel('mm; bottom view mirrored'if mirror else'mm; board 24 x 94.5');ax.set_ylabel('mm');ax.grid(False)
    for spine in ax.spines.values():spine.set_visible(False)
    ax.set_facecolor('#edf2ef')
fig.suptitle('PACK V0.3 R7 / R8 | 2-layer candidate fabrication data',fontsize=16,y=.98)
fig.text(.5,.02,'Derived from delivered Gerber copper / mask / silkscreen / drill. Not a screenshot or hardware test.',ha='center',fontsize=9)
fig.subplots_adjust(left=.08,right=.97,bottom=.06,top=.94,wspace=.24)
fig.savefig(F/'Gerber-双面制造预览.png',dpi=220)
(P/'reports/main-r7-r8-render-notes.json').write_text(json.dumps({'scope':'Derived illustration only; no native Gerber modifications; not a DFM check','sampled_contour_repairs':render_repairs},indent=2))
print(F/'Gerber-双面制造预览.png')
