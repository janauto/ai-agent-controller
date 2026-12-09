"""Build the alternate back upper key from the frozen MD-R1 package, in mm.

Use FreeCAD's Python interpreter with FreeCAD's Resources/lib on PYTHONPATH.
Arguments: path to the unpacked R1 package, empty output directory.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np

import FreeCAD as App
import Mesh
import MeshPart
import Part

SOURCE_SHA = "5fa47a9ff03cf5c8ef5bb03b25400d18270f8a2d0444f6b8bd278f4d1f538c4e"
RADIUS = 3.2
DEPTH = 0.40


def section_heights(shape, point, normal):
    line = Part.makeLine(point + normal * 12, point - normal * 12)
    vertices = line.section(shape).Vertexes
    return sorted(((v.Point - point).dot(normal) for v in vertices), reverse=True)


def patch_sampler(mesh, anchor, u, v, normal):
    """Intersect rays perpendicular to the key with its actual triangle mesh."""
    vertices, indices = mesh.Topology
    points = np.array([tuple(vertex - anchor) for vertex in vertices])
    axes = np.array([tuple(u), tuple(v), tuple(normal)])
    first, second, third = np.transpose((points @ axes.T)[indices], (1, 0, 2))
    ab, ac = second - first, third - first
    determinant = ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]
    usable = np.abs(determinant) > 1e-12
    first, ab, ac, determinant = (a[usable] for a in (first, ab, ac, determinant))

    def heights(x, y):
        dx, dy = x - first[:, 0], y - first[:, 1]
        b = (dx * ac[:, 1] - dy * ac[:, 0]) / determinant
        c = (ab[:, 0] * dy - ab[:, 1] * dx) / determinant
        inside = (b >= -1e-9) & (c >= -1e-9) & (b + c <= 1 + 1e-9)
        z = first[:, 2] + b * ab[:, 2] + c * ac[:, 2]
        return sorted(set(z[inside].round(6)), reverse=True)
    return heights


def build(package, output):
    native = package / "01_NATIVE/ZHDM_MD_R1.FCStd"
    if hashlib.sha256(native.read_bytes()).hexdigest() != SOURCE_SHA:
        raise ValueError("This build requires the final MD-R1 master.")
    if output.exists() and any(output.iterdir()):
        raise ValueError("Choose an empty build directory to preserve earlier runs.")
    output.mkdir(parents=True, exist_ok=True)
    pose_data = package / "06_REPORTS/原始检查/PRINT_POSE_STL/print-pose-verification.json"
    pose = json.loads(pose_data.read_text())["parts"]["KEY_BU"]["from_assembly_to_print_matrix"]
    axes = json.loads((package / "06_CHECKS/place_keys.json").read_text())["KEY_BU"]
    anchor, normal, u, v = (App.Vector(*axes[k]) for k in ("anchor", "axis", "e1", "e2"))
    source_path = package / "03_STL/ASSEMBLY/ZHDM_MD_R1_05_KEY_BU.stl"
    source_hash = hashlib.sha256(source_path.read_bytes()).hexdigest()
    if source_hash != "26f960b1c724d725a0df56eb340865fc1dd396e627cc3716d660bd96194a3b91":
        raise ValueError("Unexpected R1 key mesh.")
    reference_mesh = Mesh.Mesh(str(source_path))
    shell = Part.Shape()
    shell.makeShapeFromMesh(reference_mesh.Topology, 0.00001)
    base = Part.makeSolid(shell.Shells[0])
    if not base.isValid() or base.Volume <= 0:
        raise ValueError("Invalid source print solid.")
    # Offset from the adjust screw. The new feature only removes outer skin.
    probe = anchor - u * 3.4 + v * 0.7
    surface = probe + normal * section_heights(base, probe, normal)[0]
    d = App.newDocument("RearUpperTrial")
    original = d.addObject("Part::Feature", "R1Key")
    original.Label = "MD-R1 rear upper key (05) - verified print facets"
    original.Shape = base
    tool = d.addObject("Part::Sphere", "DimpleTool")
    tool.Radius = RADIUS
    tool.Placement.Base = surface + normal * (RADIUS - DEPTH)
    trial = d.addObject("Part::Cut", "TrialKey")
    trial.Label = "05 rear upper key - tactile trial"
    trial.Base, trial.Tool = original, tool
    d.recompute()
    if trial.Shape.isNull() or not trial.Shape.isValid():
        raise ValueError("Failed to cut the tactile recess.")
    original.Visibility = tool.Visibility = False
    trial.Visibility = True
    docpath = output / "05_KEY_BU_Dimple.FCStd"
    d.saveAs(str(docpath))
    App.closeDocument(d.Name)
    d = App.openDocument(str(docpath))
    candidate = d.TrialKey.Shape
    candidate.check(True)
    if not candidate.isValid() or len(candidate.Solids) != 1:
        raise ValueError("Reopened cut is not one valid solid.")
    delta = base.Volume - candidate.Volume
    removed = base.common(d.DimpleTool.Shape)
    if len(removed.Solids) != 1 or not 0.25 < delta < 5 or abs(removed.Volume - delta) > 0.005:
        raise ValueError("Expected a single shallow subtraction.")
    # Discrete checks cover only the modified patch. Two ray hits bound the skin.
    mesh = MeshPart.meshFromShape(Shape=candidate, LinearDeflection=0.018,
                                  AngularDeflection=0.15, Relative=False)
    before_at = patch_sampler(reference_mesh, probe, u, v, normal)
    after_at = patch_sampler(mesh, probe, u, v, normal)
    thickness = []
    changed = []
    for i in range(-8, 9):
        for j in range(-8, 9):
            a, b = i / 4, j / 4
            before = before_at(a, b)
            after = after_at(a, b)
            if before and after and before[0] - after[0] > 0.005:
                if len(after) < 2:
                    raise ValueError("Unbounded skin at a changed sample.")
                thickness.append(after[0] - after[1])
                changed.append((a, b, before[0] - after[0]))
    if not changed or min(thickness) < 1.40:
        raise ValueError("Insufficient material in the sampled patch.")
    mesh.transform(App.Matrix(*pose))
    mesh.translate(0, 0, -mesh.BoundBox.ZMin)
    stl = output / "05_KEY_BU_Dimple_PRINT.stl"
    mesh.write(str(stl))
    reread = Mesh.Mesh(str(stl))
    if not reread.isSolid() or reread.hasNonManifolds() or reread.hasSelfIntersections():
        raise ValueError("Saved STL failed mesh checks.")
    if abs(reread.BoundBox.ZMin) > 1e-4:
        raise ValueError("Unexpected print orientation.")
    center_depth = section_heights(base, probe, normal)[0] - section_heights(candidate, probe, normal)[0]
    if not math.isclose(center_depth, DEPTH, abs_tol=0.005):
        raise ValueError("Unexpected center depth.")
    result = {
        "source_native_sha256": SOURCE_SHA, "source_print_stl_sha256": source_hash,
        "base": "05 KEY_BU assembly STL converted to a faceted FreeCAD solid",
        "FreeCAD": App.Version()[:3], "units": "mm", "reopened_native_single_solid_BOP": True,
        "tool_radius_mm": RADIUS, "center_depth_mm": center_depth, "sample_grid_pitch_mm": 0.25,
        "changed_samples": len(changed), "min_sampled_skin_mm": min(thickness),
        "sampled_changed_span_xy_mm": [max(a[k] for a in changed) - min(a[k] for a in changed) for k in (0, 1)],
        "removed_volume_mm3": delta, "tool_intersection_mm3": removed.Volume,
        "stl_facets": reread.CountFacets, "stl_closed": reread.isSolid(),
        "stl_nonmanifold": reread.hasNonManifolds(), "stl_self_intersections": reread.hasSelfIntersections(),
        "stl_min_z_mm": reread.BoundBox.ZMin, "print_trial": "not performed",
        "files": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (docpath, stl)}
    }
    (output / "key-check.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    App.closeDocument(d.Name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.package, args.output)
