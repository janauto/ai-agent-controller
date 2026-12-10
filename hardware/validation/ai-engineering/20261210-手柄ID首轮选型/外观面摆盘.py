"""Reorient the two registered V4.1 objects and their attached support blockers."""

from pathlib import Path
import json, re, sys, zipfile
import numpy as np


def rotation(layout, half):
    sign = 1 if half == 1 else -1
    face_down = np.array([[0, sign, 0], [0, 0, 1], [sign, 0, 0]])
    if layout == "original":
        return face_down
    if layout == "heel":
        return np.eye(3)
    if layout == "inside":
        return np.diag([-1, 1, -1]) @ face_down
    raise ValueError(layout)


def center(points):
    low, high = points.min(axis=0), points.max(axis=0)
    return np.array([*(0.5 * (low + high))[:2], low[2]])


def build(source, target, layout):
    tags = re.compile(rb'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"\s*/>')
    with (
        zipfile.ZipFile(source) as old,
        zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as new,
    ):
        for name in old.namelist():
            data = old.read(name)
            if re.fullmatch(r"3D/Objects/object_[12].model", name):
                half = int(name.split("_")[-1][0])
                blocks = data.split(b"<object ")
                meshes = [
                    np.array(tags.findall(block), dtype=float) for block in blocks[1:]
                ]
                assert len(meshes) == (2 if half == 1 else 3)
                matrix = rotation(layout, half) @ rotation("original", half).T
                rotated = [points @ matrix.T for points in meshes]
                origin = center(np.concatenate(rotated[:-1]))
                for i, points in enumerate(rotated, 1):
                    it = iter(points - origin)

                    def coord(_):
                        return (
                            '<vertex x="%.7f" y="%.7f" z="%.7f" />' % tuple(next(it))
                        ).encode()

                    blocks[i] = tags.sub(coord, blocks[i])
                data = b"<object ".join(blocks)
            elif name == "Metadata/project_settings.config":
                settings = json.loads(data)
                settings["layer_height"] = "0.16"
                settings["outer_wall_speed"] = ["90"] * len(
                    settings["outer_wall_speed"]
                )
                settings["brim_type"] = "outer_only"
                settings["brim_width"] = "8"
                data = json.dumps(settings).encode()
            elif name == "Metadata/model_settings.config":
                data = data.replace(b"Fold grip - R7", b"V4.1 - exterior finish")
            new.writestr(name, data)


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
