"""Verify XY registration of the eight pressure wires against the R7 flying-probe pads."""

import argparse, json, math, zipfile, re, itertools
from pathlib import Path
import numpy as np


def closest_point(a, b, p):
    v = b - a
    return a + v * np.clip(np.dot(p - a, v) / np.dot(v, v), 0, 1)


def min_distance(a, b, size):
    lo, hi = -size / 2, size / 2
    if np.any([np.all((lo <= p) & (p <= hi)) for p in [a, b]]):
        return 0
    result = min(np.linalg.norm(p - np.clip(p, lo, hi)) for p in [a, b])
    for i in range(2):
        for edge in [lo[i], hi[i]]:
            if abs(b[i] - a[i]) > 1e-10:
                t = (edge - a[i]) / (b[i] - a[i])
                if 0 <= t <= 1 and lo[1 - i] <= (a + (b - a) * t)[1 - i] <= hi[1 - i]:
                    return 0
    for x, y in itertools.product([lo[0], hi[0]], [lo[1], hi[1]]):
        p = np.array([x, y])
        result = min(result, np.linalg.norm(closest_point(a, b, p) - p))
    return result


def verify(gerber, scad):
    with zipfile.ZipFile(gerber) as z:
        rows = json.loads(z.read("FlyingProbeTesting.json"))["pins"]["rows"]
    expected = ["J" + str(i) + "_" + str(j) for i in range(5, 9) for j in [1, 2]]
    coords = json.loads(
        re.search(r"contact_pads\s*=\s*(\[.*?\]);", scad.read_text(), re.S)[1]
    )
    results = []
    test_offset = 0.30
    for (y, z, arm), name in zip(coords, expected, strict=True):
        target = next(v for v in rows if v[1] == name)
        point = np.array([y, z])
        native = np.array(target[2:4]) * 0.0254 + [-18, 4.4]
        assert max(abs(point - native)) < 0.001 and target[4] == "B"
        phi = math.radians(arm)
        u = np.array([math.cos(phi), math.sin(phi)])
        smallest = 999
        nearest = ""
        for p in rows:
            if (
                p[1] == name
                or p[4] not in ("B", "M", "A", "TB", "MultiLayer", "MULTI")
                and p[5] not in ("TH", "PTH", "DIP")
            ):
                continue
            center = np.array(p[2:4]) * 0.0254 + [-18, 4.4]
            size = np.array(p[9:11]) * 0.0254
            if min(size) <= 0 or max(abs(point - center)) > 9:
                continue
            phi2 = math.radians(p[-1])
            c, s = math.cos(phi2), math.sin(phi2)
            to_local = np.array([[c, s], [-s, c]])
            dist = (
                min_distance(
                    to_local @ (point - 1.16 * u - center),
                    to_local @ (point + 1.16 * u - center),
                    size,
                )
                - 0.20
                - math.sqrt(2) * test_offset
            )
            if dist < smallest:
                smallest, nearest = dist, p[1]
        results.append(
            dict(
                pin=name,
                net=target[6],
                shell_yz_mm=[y, z],
                pad_mm=[1.5, 2],
                position_residual_mm=round(float(np.linalg.norm(point - native)), 6),
                nearest_other_pin=nearest,
                conservative_gap_mm=round(float(smallest), 3),
            )
        )
    assert min(r["conservative_gap_mm"] for r in results) > 0
    return {
        "source": "R7 Gerber FlyingProbeTesting.json; solder-mask coverings, vias, loose strands and real stackup are not simulated.",
        "wire_conductor_diameter_mm": [0.30, 0.40],
        "lateral_offset_per_axis_mm": test_offset,
        "hole_pitch_mm": 2.32,
        "pads": results,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("gerber", type=Path)
    ap.add_argument("scad", type=Path)
    ap.add_argument("report", type=Path)
    a = ap.parse_args()
    a.report.write_text(
        json.dumps(verify(a.gerber, a.scad), ensure_ascii=False, indent=2)
    )
