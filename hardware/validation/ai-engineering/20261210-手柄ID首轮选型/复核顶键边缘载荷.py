"""Compare edge pressing by linear-elastic FE superposition. Run with an isotropic test modulus in N/mm².

Source STL coordinates are local to the unpressed key (R orientation).
The prescribed switch reaction is a test load, not a measured switch curve.
"""

import argparse, os, re, subprocess, json
from pathlib import Path
import numpy as np
from validate import tri, solid


def inside(polys, x, y):
    mask = np.zeros(x.shape, bool)
    for poly in polys:
        for (xa, ya), (xb, yb) in zip(poly, np.roll(poly, -1, axis=0)):
            if abs(ya - yb) > 1e-10:
                mask ^= ((ya > y) != (yb > y)) & (
                    x < (xb - xa) * (y - ya) / (yb - ya) + xa
                )
    return mask


def verify(mesh, work, h, version, solver):
    work.mkdir(exist_ok=True, parents=True)
    g = solid(tri(mesh))
    bounds = np.array(g.bounding_box())
    starts = np.floor(bounds[:3] / h) * h
    shape = np.ceil((bounds[3:] - starts) / h).astype(int) + 1
    i, j = np.indices(shape[:2])
    x, y = starts[0] + (i + 0.5) * h, starts[1] + (j + 0.5) * h
    vox = np.zeros(shape, bool)
    for k in range(shape[2]):
        vox[:, :, k] = inside(g.slice(starts[2] + (k + 0.5) * h).to_polygons(), x, y)
    cells = np.argwhere(vox)
    offsets = np.array(
        [
            [0, 0, 0],
            [1, 0, 0],
            [1, 1, 0],
            [0, 1, 0],
            [0, 0, 1],
            [1, 0, 1],
            [1, 1, 1],
            [0, 1, 1],
        ]
    )
    nodes, num = np.unique(
        (cells[:, None, :] + offsets).reshape(-1, 3), axis=0, return_inverse=True
    )
    conn = num.reshape(-1, 8) + 1
    xyz = starts + nodes * h
    ix, iy, iz = nodes.T
    x, y, z = xyz.T
    top = np.full(shape[:2] + 1, -1)
    bot = np.full(shape[:2] + 1, shape[2] + 1)
    np.maximum.at(top, (ix, iy), iz)
    np.minimum.at(bot, (ix, iy), iz)
    top_face = (iz == top[ix, iy]) & (z > 0.8)

    def ids(mask):
        return np.flatnonzero(mask) + 1

    # Load actual upper faces through localized equal nodal forces. No
    # displacement constraint at the finger that could suppress key roll.
    groups = {
        n: ids(top_face & ((x - xp) ** 2 + y**2 <= 1.05**2))
        for n, xp in [("LEFT", -5.5), ("MID", 0), ("RIGHT", 5.5)]
    }
    groups["SHOE"] = ids((iz == bot[ix, iy]) & (x * x + y * y <= 0.85**2))
    # Foot of V4.1's yoke is integral with skin on +X side; V4 beam was
    # integral with its original stop. No remote left support is fixed here.
    fixed = ids((x >= 9.15) & (y >= 12.40) if version == "new" else (y >= 10.05))
    xp = abs(x)
    if version == "new":
        toe = (xp >= 3.91) & (xp <= 4.83) & (y >= 0.94) & (y <= 2.39)
        low = (xp >= 3.91) & (xp <= 8.92) & (y >= 0.90) & (y <= 2.57)
    else:
        toe = (xp >= 4.28) & (xp <= 8.84) & (y >= -2.90) & (y <= -1.45)
        low = toe
    stops = ids((iz == bot[ix, iy]) & low & (z > -0.2))
    # Query the exact CAD underside at each FE stop sample. Sampling either
    # side of a vertical CAD edge would select an unrelated level.
    rest = {}
    for node in stops:
        xn, yn, _ = xyz[node - 1]
        crossings = g.ray_cast([xn, yn, -2.05], [xn, yn, 3.15])
        if crossings:
            underside = crossings[0].position[2]
            stopz = (-0.13 if toe[node - 1] else -1.02) if version == "new" else -0.35
            rest[node] = underside - stopz
    stops = np.array(sorted(rest), dtype=int)
    assert all(len(v) > 3 for v in [*groups.values(), fixed, stops]), [
        len(v) for v in [*groups.values(), fixed, stops]
    ]

    def write_ids(f, seq):
        for i in range(0, len(seq), 12):
            f.write(",".join(map(str, seq[i : i + 12])) + "\n")

    with (work / "press.inp").open("w") as f:
        f.write("*NODE\n")
        np.savetxt(
            f,
            np.column_stack([np.arange(1, len(nodes) + 1), xyz]),
            fmt="%d,%.5f,%.5f,%.5f",
        )
        f.write("*ELEMENT,TYPE=C3D8,ELSET=ALL\n")
        np.savetxt(
            f,
            np.column_stack([np.arange(1, len(cells) + 1), conn]),
            fmt="%d",
            delimiter=",",
        )
        f.write(
            "*MATERIAL,NAME=IDEAL\n*ELASTIC\n2500,.35\n*SOLID SECTION,ELSET=ALL,MATERIAL=IDEAL\n*NSET,NSET=ROOT\n"
        )
        write_ids(f, fixed)
        f.write("*NSET,NSET=PROBE\n")
        write_ids(f, np.unique(np.concatenate([*groups.values(), stops])))
        f.write("*BOUNDARY\nROOT,1,3\n")
        for name, nd in groups.items():
            f.write("*STEP\n*STATIC\n*CLOAD,OP=NEW\n")
            for node in nd:
                f.write(f"{node},3,{-1 / len(nd):.10g}\n")
            f.write("*NODE PRINT,NSET=PROBE\nU\n*END STEP\n")
    with (work / "ccx.log").open("w") as f:
        subprocess.run(
            [solver, "press"],
            check=True,
            cwd=work,
            stdout=f,
            stderr=subprocess.STDOUT,
            env=dict(os.environ, OMP_NUM_THREADS="2", CCX_NPROC_EQUATION_SOLVER="2"),
        )
    dat = (work / "press.dat").read_text()
    solutions = []
    for part in dat.split("displacements (vx,vy,vz)")[1:]:
        data = {}
        for line in part.splitlines():
            vals = line.split()
            if len(vals) == 4 and vals[0].isdigit():
                data[int(vals[0])] = -float(vals[3])
        solutions.append(data)
    assert len(solutions) == 4
    A = np.array(
        [[np.mean([d[k] for k in nd]) for d in solutions] for nd in groups.values()]
    )
    assert np.max(np.abs(A - A.T)) < 1e-4, A - A.T
    res = []
    # Conservative travel to 0.30 mm switch depression at the nominal stack.
    goal = 0.56 if version == "new" else 0.64
    for j, n in enumerate(["LEFT", "MID", "RIGHT"]):
        for reaction in [0.0, 1.0, 2.0]:
            force = (goal + reaction * A[3, 3]) / A[3, j]
            move = A[:, j] * force - A[:, 3] * reaction
            stop_gap = min(
                rest[k] - (solutions[j][k] * force - solutions[3][k] * reaction)
                for k in stops
            )
            res.append(
                dict(
                    point=n,
                    switch_reaction_N=reaction,
                    finger_N=round(force, 3),
                    finger_travel_mm=round(move[j], 3),
                    shoe_travel_mm=round(move[3], 3),
                    stop_gap_min_mm=round(stop_gap, 3),
                )
            )
    report = dict(
        version=version,
        mesh_mm=h,
        nodes=len(nodes),
        elements=len(cells),
        samples=res,
        compliance_mm_per_N=np.round(A, 6).tolist(),
        modulus_MPa=2500,
        poisson=0.35,
        load_centres_mm=[-5.5, 0, 5.5],
        limitations="Voxel geometry, isotropic small-displacement elasticity, nominal stock-switch stack and prescribed reactions. No physical force, actuation or fatigue tested.",
    )
    (work / "report.json").write_text(json.dumps(report, indent=2))
    print(version, h, res, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mesh", type=Path)
    ap.add_argument("work", type=Path)
    ap.add_argument("version", choices=["old", "new"])
    ap.add_argument("--h", type=float, default=0.25)
    ap.add_argument("--solver", default="ccx")
    a = ap.parse_args()
    verify(a.mesh, a.work, a.h, a.version, a.solver)
