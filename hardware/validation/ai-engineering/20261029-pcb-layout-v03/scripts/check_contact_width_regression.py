"""Positive and negative fixtures for the copper-contact screening gate."""
import argparse,json,pathlib
from shapely.geometry import box,Point,LineString
from audit_copper_connectivity import robust_contact
P=pathlib.Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser();ap.add_argument('--output',required=True);a=ap.parse_args()
cases=[
 ('full_edge',box(0,0,1,1),box(1,0,2,1),True),
 ('corner_touch',box(0,0,1,1),box(1,1,2,2),False),
 ('one_um_gap',box(0,0,1,1),box(1.001,0,2,1),False),
 ('sub_rule_sliver',box(0,0,1,1),box(.98,.98,2,2),False),
 ('normal_track_pad',LineString([(0,0),(1,0)]).buffer(.1),box(.9,-.3,1.5,.3),True),
 ('track_annulus',LineString([(0,0),(1,0)]).buffer(.1),Point(1,0).buffer(.3,64).difference(Point(1,0).buffer(.15,64)),True)]
r=[{'name':name,'actual':robust_contact(x,y),'expected':expected}for name,x,y,expected in cases]
report={'cases':r,'pass':all(x['actual']==x['expected']for x in r)}
(P/a.output).write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if not report['pass']:raise SystemExit(1)
