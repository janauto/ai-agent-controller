"""Reproducible engineering calculations from saved manufacturer data.

MLCC curves are typical reference data, not guaranteed production minima.
The additional aging reserve is a design allowance, not a supplier guarantee.
"""
import hashlib, itertools, json
from pathlib import Path

P = Path(__file__).resolve().parents[1]

def biased_cap(part, nominal, voltage):
    source = P / 'sources' / ('Samsung-' + part + '-curves.json')
    graphs = json.loads(source.read_text())
    graph = next(g for g in graphs if g['graphType'] == 'DCBias')
    curve = graph['selectPartsList'][0]['chartList'][0]
    assert curve['asixYOption'] == 'DeltaC'
    points = sorted((float(p['x']), float(p['y'])) for p in curve['data'])
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x0 <= voltage <= x1:
            change = y0 + (y1-y0)*(voltage-x0)/(x1-x0)
            break
    else:
        raise ValueError('Voltage outside saved curve')
    typical = nominal * (1+change/100)
    return {'part': part, 'voltage_V': voltage, 'nominal_uF': nominal,
            'typical_bias_change_percent': change, 'typical_biased_uF': typical,
            'tolerance_factor': .9, 'temperature_allowance_factor': .85,
            'additional_aging_reserve_factor': .9,
            'engineering_screen_uF': typical*.9*.85*.9,
            'required_effective_uF': 1, 'guaranteed_minimum': False,
            'source': str(source.relative_to(P)),
            'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest()}

upper, lower = 221000, 24300
# TI TPS3808 Rev N: adjustable threshold +/-2%, hysteresis up to 3%,
# SENSE leakage +/-25 nA. Enumerate resistor and threshold corners.
falling = []
for ru, rl, vt, leak in itertools.product(
        [upper*.999, upper*1.001], [lower*.999, lower*1.001],
        [.405*.98, .405*1.02], [-25e-9, 25e-9]):
    falling.append(vt*(1+ru/rl) + leak*ru)
rth = upper*lower/(upper+lower)
caps = [biased_cap('CL10A475KA8NQN', 4.7, 4.2),
        biased_cap('CL21B225KAFNFN', 2.2, 5.25)]
assert all(c['engineering_screen_uF'] > 1 for c in caps)
assert max(falling)*1.03 < 4.4
report = {
    'scope': __doc__.strip(), 'capacitors': caps,
    'divider': {'R17_ohm': upper, 'R18_ohm': lower,
                'current_at_5V_uA': 5/(upper+lower)*1e6,
                'old_current_at_5V_uA': 5/2453*1e6,
                'falling_threshold_range_V': [min(falling), max(falling)],
                'conservative_rising_threshold_max_V': max(falling)*1.03,
                'sense_leakage_referred_to_input_max_V': 25e-9*upper,
                'C22_1nF_time_constant_us': rth*1e-9*1e6,
                'source': 'https://www.ti.com/lit/ds/symlink/tps3808.pdf'},
    'remaining_tests': ['Effective capacitance at working bias and temperature',
                        'Cold-plug and suspend USB input current',
                        'VBUS overshoot and ESD', 'Battery/NTC and load tests'],
    'engineering_calculations_pass': True,
    'hardware_validation_pass': False,
}
(P/'reports/main-r7-round5-electrical-calculations.json').write_text(
    json.dumps(report, indent=2))
print(json.dumps({'divider': report['divider'], 'capacitors': caps}, indent=2))
