"""Rebuild the R7 snap grip and check assemblies. Requires OpenSCAD, numpy, manifold3d."""

import argparse, concurrent.futures, subprocess, tempfile, json, hashlib
from pathlib import Path
import numpy as np
import manifold3d as m

M = m.Manifold
DT = np.dtype([("normal", "<f4", 3), ("tri", "<f4", (3, 3)), ("extra", "<u2")])


def tri(p):
    return np.frombuffer(p.read_bytes()[84:], dtype=DT)["tri"].astype(float)


def solid(t):
    vs, ix = np.unique(t.reshape(-1, 3).astype(np.float32), axis=0, return_inverse=True)
    me = m.Mesh(vert_properties=vs, tri_verts=ix.reshape(-1, 3).astype(np.uint32))
    g = M(me)
    if g.status() != m.Error.NoError:
        me.merge()
        g = M(me)
    assert g.status() == m.Error.NoError, g.status()
    return g


def transform(q, T):
    return q.transform(T[:3, :])


def keypose(a):
    x, y, z, theta = a
    t = np.deg2rad(theta)
    return np.array(
        [
            [1, 0, 0, x],
            [0, np.cos(t), -np.sin(t), y],
            [0, np.sin(t), np.cos(t), z],
            [0, 0, 0, 1.0],
        ]
    )


def box(br, sz):
    return M.cube(sz).translate(br)


def vol(g):
    return max(0, float(g.volume()))


def inter(a, b):
    ab = a.bounding_box()
    bb = b.bounding_box()
    if any(ab[j] >= bb[3 + j] - 1e-6 or bb[j] >= ab[3 + j] - 1e-6 for j in range(3)):
        return 0
    return vol(a ^ b)


def hardware():
    ref = src / "PCBA_reference.stl"
    idx = json.loads((src / "实体索引.json").read_text())
    assert hashlib.sha256(ref.read_bytes()).hexdigest() == idx["reference_sha256"]
    raw = tri(ref)
    edges = np.cumsum([0, *idx["triangles_per_step_solid"]])
    assert edges[-1] == len(raw)
    return [solid(raw[a:b]) for a, b in zip(edges, edges[1:])]


def export(config):
    name, part, options = config
    dest = work / (name + (".echo" if name == "spec" else ".stl"))
    cmd = ["openscad", "--backend", "Manifold", "-o", str(dest), "-D", f'part="{part}"']
    if name != "spec":
        cmd += ["--export-format", "binstl"]
    for key, val in options.items():
        cmd += ["-D", f"{key}={val}"]
    proc = subprocess.run(
        cmd + [str(src / "grip.scad")], capture_output=True, text=True
    )
    if proc.returncode or any(t in proc.stderr for t in ["WARNING:", "ERROR:"]):
        raise RuntimeError(proc.stderr)


def run():
    configs = [
        (n, n, {})
        for n in (
            "spec",
            "main",
            "lid",
            "grip",
            "lid_full",
            "module",
            "stem",
            "connector",
        )
    ]
    sizes = [(16, 9, 1.6), (16, 9, 1.2), (17, 10, 1.8)]
    for l, w, t in sizes:
        opts = {
            "module_fit": t,
            "module_length": l,
            "module_width": w,
            "module_thickness": t,
        }
        for n in ("main", "module", "stem"):
            configs.append((f"{n}_{t}", n, opts))
        for b in (1.2, 1.6):
            for press in (0, 1.35):
                configs.append(
                    (
                        f"lid_{t}_{b}_{press}",
                        "lid_full",
                        {**opts, "board_fit": b, "latch_press": press},
                    )
                )
    strokes = (0, 0.17, 0.26, 0.34, 0.49, 0.56, 0.64, 0.74, 0.83, 0.91, 1.08)
    configs.append(
        (
            "fixed_lid",
            "lid_full",
            {"pads_on": "false", "module_fit": 1.6, "board_fit": 1.6},
        )
    )
    configs.extend(
        (
            f"motion_{k}_{p}",
            "paddle_local",
            {"cap_stroke": p, "local_key": json.dumps(k)},
        )
        for k in "LRVS"
        for p in strokes
    )
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        list(pool.map(export, configs))
    f = {
        name: solid(tri(work / (name + ".stl")))
        for name, part, opts in configs
        if part != "spec"
    }
    board = hardware()
    h, angle, split, wall, coords, *_ = json.loads((work / "spec.echo").read_text()[6:])
    for c in coords[:2]:
        c[2] = h - np.tan(np.deg2rad(angle)) * (c[1] - 4)
    encoded = json.loads((work / "spec.echo").read_text()[6:])[-2]
    coords = np.floor(np.array(coords)) + np.array(encoded)
    poses = dict(zip("LRVS", map(keypose, coords)))
    count = 0
    hits = {}

    def test(name, a, b):
        nonlocal count
        count += 1
        v = inter(a, b)
        if v > 0.0002:
            hits[name] = round(v, 5)

    pieces = {
        k: len([v for v in f[k].decompose() if vol(v) > 0.0002])
        for k in ("main", "lid_full", "lid", "grip")
    }
    test("fused colour overlap", f["lid"], f["grip"])
    colour_delta = abs(vol(f["lid_full"]) - vol(f["lid"]) - vol(f["grip"]))
    test("empty halves", f["main"], f["lid_full"])
    seats = json.loads((work / "spec.echo").read_text()[6:])[-1]
    spec = json.loads((work / "spec.echo").read_text()[6:])
    plugs = {
        str(i): f["connector"].rotate([angle, 0, 0]).translate([x + 2.95 / 2, y, z])
        for i, ((x, y, z), angle) in enumerate(zip(seats, spec[-3]), 1)
    }
    for l, w, t in sizes:
        main = f[f"main_{t}"]
        modules = {k: transform(f[f"module_{t}"], p) for k, p in poses.items()}
        stems = {k: transform(f[f"stem_{t}"], p) for k, p in poses.items()}
        for k, p in poses.items():
            for d in (0, 0.25, 0.5, 1, 2, 4, 9, 15, 25):
                for n, g in (("module", modules[k]), ("stem", stems[k])):
                    test(f"insert {k} {n} {t}@{d}", g.translate([d, 0, 0]), main)
        for b in (1.2, 1.6):
            lid = f[f"lid_{t}_{b}_0"]
            release = f[f"lid_{t}_{b}_1.35"]
            for k, p in poses.items():
                for d in (0, 0.2, 0.4):
                    g = transform(f[f"stem_{t}"].translate([0, 0, -d]), p)
                    for n, v in (("main", main), ("lid", lid)):
                        test(f"press {k} {t} {b} {d} {n}", g, v)
                test(f"seat {k} {t} {b}", modules[k], lid)
            items = {**modules, **{k + "stem": g for k, g in stems.items()}, **plugs}
            for d in (0, 0.25, 0.5, 1, 2, 4, 6, 9, 13, 18, 25, 35):
                for n, g in {**items, "main": main}.items():
                    test(f"close {n} {t} {b}@{d}", g, release.translate([d, 0, 0]))
            for n, g in plugs.items():
                test(f"park plug {n} in main", g, main)
                test(f"park plug {n} in lid", g, lid)
            for i, native in enumerate(board):
                g = native
                if b > 1.2:
                    if i == 0:
                        g = g + g.translate([0.4, 0, 0])
                    elif g.bounding_box()[0] >= 1.19:
                        g = g.translate([0.4, 0, 0])
                for n, obj in {**items, "main": main, "lid": lid}.items():
                    test(f"board {i} vs {n} {t}/{b}", g, obj)
                for d in (0.25, 1, 3, 7, 15, 25):
                    test(f"insert board {i} {t}/{b}@{d}", g.translate([d, 0, 0]), main)
                    test(
                        f"close on board {i} {t}/{b}@{d}",
                        g,
                        release.translate([d, 0, 0]),
                    )
    cable = box([-4.98, -12.2, -14], [6.6, 12.4, 18.22])
    for n in ("main", "lid_full"):
        test("USB envelope " + n, cable, f[n])
    hardware_without_paddles = f["main_1.6"] + f["fixed_lid"]
    stops = {}
    for k, pose in poses.items():
        inv = np.linalg.inv(pose)
        local_fixed = transform(hardware_without_paddles, inv)
        near = box([-12, -13, -6.8], [24, 26, 13])
        top = k in "LR"
        if top:
            anchor = box([-8.40, 6.60, -2.68], [0.60, 1.60, 1.9]) + box(
                [7.80, 6.60, -2.68], [0.60, 1.60, 1.9]
            )
        else:
            anchor = box([3.53, 9.87, -7], [3.98, 3.04, 9])
        obstacles = (local_fixed ^ near) - anchor
        for displacement in strokes:
            key = f[f"motion_{k}_{displacement}"]
            # The switch plunger follows the finger pad after nominal take-up.
            # Stop proof uses empty geometry; excess switch travel isn't assumed.
            if displacement <= 0.74:
                test(f"{k} moving cap to metal case {displacement}", key, f["module"])
                if top:
                    # Spherical contact tip follows a circle about the pivot:
                    # subtract the shoe's vertical drop, keeping contact on the stem.
                    theta = np.arcsin(displacement / 7.4)
                    drop = displacement + (3 + 0.05 + 0.26 + 1.80) * (1 - np.cos(theta))
                    press = max(0, drop - 0.26)
                else:
                    press = max(0, displacement - 0.34)
                stem = f["stem"].translate([0, 0, -press])
                test(f"{k} cap to switch tip {displacement}", key, stem)
            clear_until = 0.83
            if displacement <= clear_until:
                test(f"{k} flexure/stop clearance {displacement}", key, obstacles)
            elif (top and displacement == 1.08) or (not top and displacement == 0.91):
                contacts = [c for c in (key ^ obstacles).decompose() if vol(c) > 0.0002]
                stops[k] = [round(vol(c), 4) for c in contacts]
                if len(contacts) != 2:
                    hits[f"{k} missing two physical stops"] = len(contacts)
    bounds = np.array(
        [f[n].bounding_box() for n in ("main", "lid_full")]
        + [s.bounding_box() for s in stems.values()]
    )
    report = {
        "print_objects": 2,
        "measured_geometry": "Nominal 6.60 mm PCB-bottom-to-unpressed-tip stack. Cases 1.2/1.6/1.8 mm are seating-only apart from nominal motion test.",
        "nominal_gap_mm": {"LR": 0.26, "VS": 0.34},
        "nominal_drive_displacement_mm": {"LR": 0.56, "VS": 0.64},
        "tested_empty_motion_without_contact_mm": 0.83,
        "overtravel_two_contact_volumes_mm3": stops,
        "stop_probe_mm": {"LR": 1.08, "VS": 0.91},
        "physical_parts": ["main", "lid_full"],
        "connected_print_volumes": pieces,
        "assembled_size_mm": np.round(
            bounds[:, 3:].max(0) - bounds[:, :3].min(0), 2
        ).tolist(),
        "daughterboard_tested_LWT_mm": sizes,
        "solder_protrusion_model_mm": 1.65,
        "connector_model_mm": [2.95, 5.15, 27.5],
        "actuator_simulated_travel_mm": 0.4,
        "threshold_mm3": 0.0002,
        "pairs_checked": count,
        "pcba_solids": len(board),
        "hits_mm3": hits,
        "colour_volume_residual_mm3": round(colour_delta, 6),
        "scope": "Sampled insertion and closure with idealized compliant positions. Generic daughterboards and connector envelopes; actual wire routing, force, printed tolerances and user comfort require a bench test.",
    }
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(
        "checks",
        count,
        "components",
        pieces,
        "hits",
        len(hits),
        list(hits.items())[:12],
        flush=True,
    )
    return bool(
        hits
        or pieces != {"main": 1, "lid_full": 1, "lid": 1, "grip": 5}
        or colour_delta > 0.10
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--report", type=Path, required=True)
    ap.add_argument("--cache", type=Path, help="Optional mesh output directory")
    args = ap.parse_args()
    src = args.source.resolve()
    dest = args.report.resolve()
    if args.cache:
        work = args.cache.resolve()
        work.mkdir(exist_ok=True)
        raise SystemExit(run())
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        raise SystemExit(run())
