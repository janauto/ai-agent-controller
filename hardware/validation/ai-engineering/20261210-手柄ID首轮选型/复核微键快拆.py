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
        for n in ["spec", "main", "lid", "lid_full", "grip", "switch", *"LRVS"]
    ]
    for t in (1.2, 1.6):
        for d in (0, 1.35):
            configs.append(
                (f"cover_{t}_{d}", "lid_full", {"board_fit": t, "latch_press": d})
            )
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        list(pool.map(export, configs))
    board = hardware()
    f = {p.stem: solid(tri(p)) for p in work.glob("*.stl")}
    h, angle, split, wall, coords, *_ = json.loads((work / "spec.echo").read_text()[6:])
    for c in coords[:2]:
        c[2] = h - np.tan(np.deg2rad(angle)) * (c[1] - 4)
    poses = dict(zip("LRVS", map(keypose, coords)))
    hits = {}
    count = 0

    def test(name, a, b):
        nonlocal count
        count += 1
        v = inter(a, b)
        if v > 0.0002:
            hits[name] = round(v, 5)

    pieces = {k: f[k] for k in ("main", "lid", "grip", *"LRVS")}
    connected = {
        k: len([c for c in g.decompose() if vol(c) > 0.0002]) for k, g in pieces.items()
    }
    assert all(n == 1 for n in connected.values()), connected
    test("two colour shared volume", f["lid"], f["grip"])
    assert abs(vol(f["lid_full"]) - vol(f["lid"]) - vol(f["grip"])) < 0.1
    sw = {k: transform(f["switch"], p) for k, p in poses.items()}
    caps = {k: transform(f[k], p) for k, p in poses.items()}
    test("closed shell seam", f["main"], f["lid_full"])
    for k, p in poses.items():
        for n, g in {"main": f["main"], "cover": f["lid_full"]}.items():
            test(f"{k} switch seat {n}", sw[k], g)
            for d in (0, 0.10, 0.25, 0.33, 0.37):
                test(f"{k} stroke {d} {n}", transform(f[k].translate([0, 0, -d]), p), g)
        for d in (0, 0.3, 1, 3, 6, 10, 18, 28):
            for n, g in [("cap", caps[k]), ("switch", sw[k])]:
                test(f"{k} insert {n} {d}", g.translate([d, 0, 0]), f["main"])
    for thick in (1.2, 1.6):
        cover = f[f"cover_{thick}_0"]
        pressed = f[f"cover_{thick}_1.35"]
        for s in (0, 0.25, 0.5, 1, 2, 3, 4, 5, 6, 8, 11, 16, 23, 30):
            test(f"open pressed cover {s}", pressed.translate([s, 0, 0]), f["main"])
            for k, g in {**caps, **{k + "switch": v for k, v in sw.items()}}.items():
                test(f"cover goes over {k} at {s}", pressed.translate([s, 0, 0]), g)
        for i, native in enumerate(board):
            g = native
            if thick > 1.2:
                if i == 0:
                    g = g + g.translate([0.4, 0, 0])
                elif g.bounding_box()[0] >= 1.19:
                    g = g.translate([0.4, 0, 0])
            for n, obj in {
                "main": f["main"],
                "cover": cover,
                **caps,
                **{k + "switch": v for k, v in sw.items()},
            }.items():
                test(f"{thick} board:{i}/{n}", g, obj)
            for d in (0.20, 0.5, 1, 2, 3, 4, 6, 9, 13, 18, 25, 35):
                test(
                    f"{thick} board insertion {i}@{d}",
                    g.translate([d, 0, 0]),
                    f["main"],
                )
                test(f"{thick} lid near board {i}@{d}", g, pressed.translate([d, 0, 0]))
    cable = box([-4.98, -12.2, -14], [6.6, 12.4, 18.22])
    for n in ("main", "lid_full"):
        test("USB cable head " + n, cable, f[n])
    bounds = np.array(
        [g.bounding_box() for g in [f["main"], f["lid_full"], *caps.values()]]
    )
    report = {
        "assembled_size_mm": np.round(
            bounds[:, 3:].max(0) - bounds[:, :3].min(0), 2
        ).tolist(),
        "pairs_checked": count,
        "pcba_solids": len(board),
        "connected_print_volumes": connected,
        "print_objects": 6,
        "threshold_mm3": 0.0002,
        "hits_mm3": hits,
        "closure_check": "sampled X insertion; elastically retracted clasps and board-thickness-dependent lid pads; rigid pocket, approximate switches. No FEA, cable routing or contact resistance test.",
    }
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print("checks", count, "hits", len(hits), list(hits.items())[:32], flush=True)
    return bool(hits)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--report", type=Path, required=True)
    args = ap.parse_args()
    src = args.source.resolve()
    dest = args.report.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        raise SystemExit(run())
