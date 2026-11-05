#!/usr/bin/env python3
"""Reproducible analytical bounds, not a USB compliance or physical test."""
import itertools,json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RHI,RLO=2210.,243.
RTOL=.001+25e-6*100
rows=[]
for a,b,v in itertools.product([-1,1],repeat=3):
 rh,rl=RHI*(1+a*RTOL),RLO*(1+b*RTOL)
 vf=.405*(1+v*.02)*(1+rh/rl)
 # Independent conservative allowance for 25 nA maximum SENSE leakage.
 rows.append(dict(rh=rh,rl=rl,fall_lo=vf-25e-9*rh,fall_hi=vf+25e-9*rh,
                  rise_hi=(.405*(1+v*.02)+.405*.03)*(1+rh/rl)+25e-9*rh))
fall_lo=min(r['fall_lo']for r in rows);fall_hi=max(r['fall_hi']for r in rows)
rise_hi=max(r['rise_hi']for r in rows)
rmax=(RHI+RLO)*(1+RTOL);rmin=(RHI+RLO)*(1-RTOL)
c_budget=2.85e-6;ileak_budget=5e-6
vfloor=ileak_budget*rmax
rcfall=rmax*c_budget*math.log((5.5-vfloor)/(fall_lo-vfloor))
result={
 'scope':'Engineering calculation for VBUS_FUSED presence detector, not 4.75/4.35 V power-valid comparator or USB certification',
 'circuit':{'U10':'TPS3808G01DBVR','R17_ohm':RHI,'R18_ohm':RLO,'R19_pullup_ohm':100000,'C21_F':100e-9,'C22_F':1e-9,'C9_target_F':2.2e-6,'monitored_node':'VBUS_FUSED','output':'USB_VBUS_PRESENT','mcu_pin':'U1.8 GPIO15'},
 'assumptions':{'resistor_initial_tolerance':.001,'tcr_ppm_per_C':25,'temperature_excursion_C':100,'reference_tolerance':.02,'hysteresis_max_fraction_of_nominal_reference':.03,'sense_leakage_A':25e-9,'input_capacitance_upper_budget_F':c_budget,'reverse_leakage_budget_A':ileak_budget,'starting_voltage_V':5.5,'input_capacitor_requirement_min_effective_F':1e-6},
 'results':{'fall_threshold_min_V':fall_lo,'fall_threshold_max_V':fall_hi,'rise_threshold_max_V':rise_hi,'bleeder_max_current_A':5.5/rmin,'remaining_2p5mA_suspend_budget_A':.0025-5.5/rmin,'input_RC_fall_s':rcfall,'input_cap_upper_from_tolerance_and_temp_F':2.2e-6*1.1*1.15,'required_min_dc_bias_retention':1/(2.2*.9*.85),'typical_reset_propagation_s':20e-6},
 'conditional_checks':{'rise_below_4p35V':rise_hi<4.35,'rc_below_3ms':rcfall<.003,'bleeder_below_2p5mA':5.5/rmin<.0025},
 'not_verified':['C9 effective capacitance at 5.5 V including tolerance, temperature and aging','Charger and complete-system USB suspend current; firmware must stop charging and enter input HiZ/sleep','TPS3808 SENSE-to-RESET 20 us is typical, no maximum specified; unplug detection within 3 ms requires bench capture','Fused-input detection deasserts during a fuse fault; it does not measure connector-side VBUS directly','USB signal integrity and enumeration on the fabricated two-layer board'],
 'release_status':'NOT_RELEASED_FOR_MANUFACTURE_OR_HARDWARE_TEST_PASS'}
assert all(result['conditional_checks'].values()),result
(ROOT/'reports/R5-usb-presence-budget.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
print(json.dumps(result['results'],indent=2))
