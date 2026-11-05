"""Small ngspice bench from the exported netlist; excludes all IC behavior."""
import json, math, re, shutil, subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[1]
d=json.loads((R/'evidence/current-schematic.enet').read_text())
cs={v['props']['Designator']:v for v in d['components'].values()}
def value(ref):
    s=cs[ref]['props']['Value'].replace('\u03a9','').replace('F','').strip()
    m=re.fullmatch(r'([0-9.]+)([kMmun]?)',s)
    assert m,(ref,s)
    return float(m[1])*{'':1,'k':1e3,'M':1e6,'m':1e-3,'u':1e-6,'n':1e-9}[m[2]]
def pins(ref): return {k:p['net']for k,p in cs[ref]['pinInfoMap'].items()}
assert pins('R17')=={'1':'VBUS_FUSED','2':'USB_VBUS_SENSE'}
assert pins('R18')=={'1':'USB_VBUS_SENSE','2':'GND'}
assert pins('C22')=={'1':'USB_VBUS_SENSE','2':'GND'}
vals={n:value(n)for n in ['R17','R18','C22','R6','C16','R9','C20']}
ratio=vals['R18']/(vals['R17']+vals['R18'])
tau=vals['R17']*vals['R18']/(vals['R17']+vals['R18'])*vals['C22']
bench=f'''Exported R5 passive-only verification
Vusb bus 0 PULSE(0 5 1u 1n 1n 200m 400m)
R17 bus sense {vals['R17']}
R18 sense 0 {vals['R18']}
C22 sense 0 {vals['C22']}
V33 v33 0 PULSE(0 3.3 1u 1n 1n 200m 400m)
R6 v33 en {vals['R6']}
C16 en 0 {vals['C16']}
Vsys sys 0 PULSE(0 4.5 1u 1n 1n 200m 400m)
R9 sys vina {vals['R9']}
C20 vina 0 {vals['C20']}
.control
set noaskquit
tran 1u 100m uic
meas tran sense_final FIND v(sense) AT=100m
meas tran sense_t90 WHEN v(sense)={5*ratio*.9} RISE=1
meas tran en_10ms FIND v(en) AT=10.001m
meas tran vina_final FIND v(vina) AT=100m
quit
.endc
.end
'''
(R/'analysis/passives.cir').write_text(bench)
sim=shutil.which('ngspice');assert sim
run=subprocess.run([sim,'-b',str(R/'analysis/passives.cir')],capture_output=True,text=True,timeout=30)
(R/'analysis/passives-ngspice.log').write_text(run.stdout+'\n'+run.stderr)
measured={k:float(v)for k,v in re.findall(r'^(sense_final|sense_t90|en_10ms|vina_final)\s*=\s*([-+0-9.eE]+)',run.stdout,re.M)}
expected={'sense_final':5*ratio,'sense_t90':1e-6+math.log(10)*tau,'en_10ms':3.3*(1-math.exp(-1)),'vina_final':4.5}
checks={k:{'expected':v,'simulated':measured.get(k),'pass':k in measured and abs(measured[k]-v)/v<.01}for k,v in expected.items()}
out={'scope':'Ideal unloaded passive subcircuits only; no TPS3808/BQ25180/TPS63001/MCU behavioral model, no PCB parasitics, no hardware test',
     'simulator':sim,'values':vals,'usb_divider_ratio':ratio,'usb_sense_tau_s':tau,
     'nominal_vbus_trip_with_0.405V_reference':.405/ratio,'checks':checks,'pass':run.returncode==0 and all(c['pass']for c in checks.values())}
(R/'analysis/passives-simulation.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out,indent=2));assert out['pass']
