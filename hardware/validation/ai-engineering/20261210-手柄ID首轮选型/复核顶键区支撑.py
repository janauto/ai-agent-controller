"""Count H3C support extrusion segments entering the two rockers' working space."""

import json, re, zipfile, sys, math
from pathlib import Path
import numpy as np
from validate import tri, keypose


def read_lines(p):
    if p.suffix == ".3mf":
        with zipfile.ZipFile(p) as z:
            return z.read("Metadata/plate_1.gcode").decode().splitlines()
    return p.read_text().splitlines()


def support_lines(p):
    xyz = np.zeros(3)
    on = False
    rel = False
    coordinates = True
    width = 0.5
    out = []
    arcs = 0
    for l in read_lines(p):
        if l.startswith("; FEATURE:"):
            on = l.startswith("; FEATURE: Support")
        if l.startswith("; LINE_WIDTH:"):
            width = float(l.split(":")[1])
        if l.startswith("G90"):
            coordinates = True
        elif l.startswith("G91"):
            coordinates = False
        if l.startswith("M83"):
            rel = True
        elif l.startswith("M82"):
            rel = False
        if not l.startswith(("G0 ", "G1 ", "G2 ", "G3 ")):
            continue
        vs = {
            k: float(a) for k, a in re.findall(r"([XYZIJE])(-?[.\d]+)", l.split(";")[0])
        }
        dest = xyz.copy()
        for j, k in enumerate("XYZ"):
            if k in vs:
                dest[j] = vs[k] if coordinates else xyz[j] + vs[k]
        if on and vs.get("E", 0) > 0 and any(k in vs for k in "XY"):
            assert rel
            if l.startswith(("G2 ", "G3 ")):
                assert "I" in vs or "J" in vs
                c = xyz[:2] + [vs.get("I", 0), vs.get("J", 0)]
                v = xyz[:2] - c
                w = dest[:2] - c
                start = math.atan2(v[1], v[0])
                end = math.atan2(w[1], w[0])
                sgn = -1 if l.startswith("G2 ") else 1
                angle = sgn * ((sgn * (end - start)) % (2 * math.pi))
                radius = np.linalg.norm(v)
                if np.linalg.norm(xyz[:2] - dest[:2]) < 1e-6:
                    angle = sgn * 2 * math.pi
                count = max(
                    1,
                    math.ceil(
                        abs(angle) / min(0.35, math.sqrt(0.08 / max(radius, 0.01)))
                    ),
                )
                last = xyz
                for k in range(1, count + 1):
                    t = k / count
                    theta = start + angle * t
                    at = (
                        np.array(
                            [
                                c[0] + radius * math.cos(theta),
                                c[1] + radius * math.sin(theta),
                                xyz[2] + (dest[2] - xyz[2]) * t,
                            ]
                        )
                        if k < count
                        else dest
                    )
                    out.append([*last, *at, width])
                    last = at
                arcs += 1
            else:
                out.append([*xyz, *dest, width])
        xyz = dest
    return np.array(out)


def check(path, meshes, version):
    lines = support_lines(path)
    r = {}
    a = json.loads((meshes / "spec.echo").read_text()[6:])
    poses = np.floor(a[4]) + np.array(a[-2])
    z = np.array([0, 0, 0.2])
    for half, parts, xy, sign in [
        ("main", ["main"], [100, 153], 1),
        ("lid", ["lid", "grip"], [195, 153], -1),
    ]:
        pts = np.concatenate(
            [tri(meshes / (n + ".stl")).reshape(-1, 3) for n in parts]
        )[:, [1, 2, 0]] * [sign, 1, sign]
        center = (pts.min(0) + pts.max(0)) / 2
        center[2] = pts.min(0)[2]
        offset = np.array([*xy, 0]) - center

        def object_coords(points):
            return (points - offset)[:, [2, 0, 1]] * [sign, sign, 1]

        for i, (name, pose) in enumerate(zip("LR", poses[:2])):
            T = keypose(pose)
            u = (object_coords(lines[:, :3]) - T[:3, 3]) @ T[:3, :3]
            v = (object_coords(lines[:, 3:6]) - T[:3, 3]) @ T[:3, :3]
            if version == "old" and name == "L":
                u[:, 1] *= -1
                v[:, 1] *= -1
            # Axis-aligned regions intersect the open moving space in the key
            # frame. Expand for bead half-width and layer height conservatively.
            boxes = [([-6.8, -3.8, -1.0], [6.8, 3.8, 0.74])]
            if version == "new":
                boxes.append(([-8.0, 5.85, -2.33], [8, 9.10, -0.58]))
            else:
                boxes.append(([3.60, 1.0, -2.70], [6.95, 9.65, -0.54]))
            tot = np.zeros(len(u), bool)
            for lo, hi in boxes:
                pad = np.maximum(lines[:, 6:7] * 0.5, 0.2) + 0.02
                dv = v - u
                static = abs(dv) < 1e-9
                t0 = (np.array(lo) - pad - u) / np.where(static, 1, dv)
                t1 = (np.array(hi) + pad - u) / np.where(static, 1, dv)
                low = np.where(static, -1e8, np.minimum(t0, t1))
                high = np.where(static, 1e8, np.maximum(t0, t1))
                ok = ~np.any(
                    static & ((u < np.array(lo) - pad) | (u > np.array(hi) + pad)),
                    axis=1,
                )
                tot |= ok & (np.maximum(low.max(1), 0) <= np.minimum(high.min(1), 1))
            r[half + "_" + name] = int(np.sum(tot))
    return dict(
        version=version,
        support_subsegments_checked=len(lines),
        protected_space_segment_counts=r,
        scope="Classified support and support-interface extrusions; expanded rectangular working-space checks from actual model-to-plate transform.",
    )


if __name__ == "__main__":
    res = check(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
    Path(sys.argv[4]).write_text(json.dumps(res, indent=2))
    print(res)
