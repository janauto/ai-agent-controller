import native_route_model as m,json
p=json.loads((m.C/'E24-WS-manual-candidate-plan.json').read_text());m.load('E24-resume-geometry',p['remove'])
for q in p['routes']:
 if q['net']=='CHG_INT':q['points']=[(2.55,57.25),(2.6,57.3),(2.6,64.75),(4.75,66.9),(4.75,67.575),(4.1,68.225),(4.1,72.1),(3.95,72.25),(3.95,72.75)]
 m.validate(q)
m.write_plan('E24-WS-manual-clean','E24-resume-geometry',p['remove'])
print('Candidate clearance passed, unchanged components and native rules; no native write yet')
