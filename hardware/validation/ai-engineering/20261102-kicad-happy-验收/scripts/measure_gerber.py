#!/usr/bin/env python3
"""独立复测：直接解析 Gerber RS-274X，量板框、孔径、坐标包络。
只读；不依赖 kicad-happy，用于交叉验证其输出。"""
import re, sys, json, pathlib

def parse(path):
    txt = path.read_text(errors="replace")
    m = re.search(r"%FSLAX(\d)(\d)Y(\d)(\d)\*%", txt)
    if not m:
        return {"file": path.name, "error": "no FS spec"}
    xi, xd = int(m.group(1)), int(m.group(2))
    scale = 10 ** xd
    unit = "mm" if "%MOMM*%" in txt else ("in" if "%MOIN*%" in txt else "?")
    gen = ""
    g = re.search(r"G04 ([^*]*)\*", txt)
    if g: gen = g.group(1).strip()
    gens = re.findall(r"G04 ([^*]*)\*", txt)[:8]

    apertures = {}
    for am in re.finditer(r"%ADD(\d+)([A-Za-z_][\w.]*),?([^*]*)\*%", txt):
        num, typ, params = am.group(1), am.group(2), am.group(3)
        vals = []
        for p in params.split("X"):
            try: vals.append(float(p))
            except ValueError: pass
        apertures[num] = {"type": typ, "params": vals, "raw": params}

    # 最小孔径尺寸（标准孔型）
    mins = []
    for num, a in apertures.items():
        t, v = a["type"], a["params"]
        if t == "C" and v: mins.append((v[0], f"D{num} C {v[0]}"))
        elif t == "R" and len(v) >= 2: mins.append((min(v[0], v[1]), f"D{num} R {v[0]}x{v[1]}"))
        elif t == "O" and len(v) >= 2: mins.append((min(v[0], v[1]), f"D{num} O {v[0]}x{v[1]}"))

    # 坐标包络：D01/D02/D03 全部计入
    xs, ys = [], []
    cx = cy = 0
    flashes = regions = draws = 0
    in_region = False
    for line in txt.splitlines():
        line = line.strip()
        if line.startswith("G36"): in_region = True; regions += 1
        if line.startswith("G37"): in_region = False
        cm = re.match(r"^(?:G0?[123])?(?:X(-?\d+))?(?:Y(-?\d+))?(?:I(-?\d+))?(?:J(-?\d+))?D0?([123])\*?$", line)
        if not cm:
            cm2 = re.search(r"X(-?\d+)Y(-?\d+)D0?([123])", line)
            if not cm2: continue
            nx, ny, d = cm2.group(1), cm2.group(2), cm2.group(3)
        else:
            nx, ny, d = cm.group(1), cm.group(2), cm.group(5)
        if nx is not None: cx = int(nx) / scale
        if ny is not None: cy = int(ny) / scale
        xs.append(cx); ys.append(cy)
        if d == "3": flashes += 1
        elif d == "1": draws += 1
    return {
        "file": path.name, "fs": f"{xi}.{xd}", "unit": unit,
        "header": gens,
        "aperture_count": len(apertures),
        "min_aperture_mm": (round(min(mins)[0], 5), min(mins)[1]) if mins else None,
        "apertures": {k: f'{v["type"]},{v["raw"]}' for k, v in sorted(apertures.items(), key=lambda kv: int(kv[0]))},
        "flashes": flashes, "draws": draws, "regions": regions,
        "x_mm": [round(min(xs), 4), round(max(xs), 4)] if xs else None,
        "y_mm": [round(min(ys), 4), round(max(ys), 4)] if ys else None,
        "extent_mm": [round(max(xs) - min(xs), 4), round(max(ys) - min(ys), 4)] if xs else None,
    }

d = pathlib.Path(sys.argv[1])
out = [parse(p) for p in sorted(d.iterdir()) if p.suffix.upper() in (".GTL", ".GBL", ".GTS", ".GBS", ".GTP", ".GBP", ".GTO", ".GBO", ".GKO")]
print(json.dumps(out, ensure_ascii=False, indent=1))
