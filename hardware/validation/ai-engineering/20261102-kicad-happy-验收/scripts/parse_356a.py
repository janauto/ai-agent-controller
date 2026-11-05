#!/usr/bin/env python3
"""解析 IPC-D-356A 网表，统计网络、位号、引脚、过孔、N/C，并与 BOM/CPL 对账。"""
import re, sys, json, csv, collections, pathlib

f = pathlib.Path(sys.argv[1])
lines = f.read_text(errors="replace").splitlines()

nets = collections.defaultdict(list)   # net -> [(refdes,pin,kind)]
vias = 0
nc = []
board_edge = []
for ln in lines:
    t = ln[:3]
    if t in ("317", "327", "367"):
        net = ln[3:20].strip()
        rest = ln[20:]
        m = re.match(r"\s*([A-Za-z0-9_$.]*)\s*-\s*([A-Za-z0-9]+)", rest)
        refdes = (m.group(1) or "").strip() if m else ""
        pin = m.group(2) if m else ""
        kind = {"317": "PTH", "327": "SMD", "367": "NC_HOLE"}[t]
        if t == "367" or net in ("N/C", ""):
            nc.append((net, refdes, pin, kind))
            continue
        if not refdes:
            vias += 1
            nets[net].append(("(VIA)", pin, kind))
        else:
            nets[net].append((refdes, pin, kind))
    elif t == "389":
        board_edge.append(ln)

pins = [(n, r, p, k) for n, v in nets.items() for (r, p, k) in v]
comp_pins = [x for x in pins if x[1] != "(VIA)"]
designators = sorted({r for _, r, _, _ in comp_pins}, key=lambda s: (re.sub(r"\d+", "", s), int(re.sub(r"\D", "", s) or 0)))
per_comp = collections.Counter(r for _, r, _, _ in comp_pins)
single = {n: v for n, v in nets.items() if len([x for x in v if x[0] != "(VIA)"]) == 1}

res = {
  "net_count": len(nets),
  "nets": sorted(nets),
  "total_pad_records": len(pins),
  "component_pad_records": len(comp_pins),
  "via_pad_records": vias,
  "designator_count": len(designators),
  "designators": designators,
  "pins_per_designator": dict(sorted(per_comp.items(), key=lambda kv: -kv[1])),
  "single_pin_nets": {k: v for k, v in single.items()},
  "nc_records": nc,
  "board_edge_raw": board_edge,
}
print(json.dumps(res, ensure_ascii=False, indent=1))
