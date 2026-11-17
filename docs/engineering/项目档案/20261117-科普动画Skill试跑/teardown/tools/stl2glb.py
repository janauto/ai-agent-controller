"""把第一版（2026-10-29 PACK V0.3 · C 背键版 FDM 试装手板）的打印 STL 合成一个 GLB，每个零件一个网格节点。

用法：python3 -I stl2glb.py <20261029-pack-v03-printable/print 目录> <out.glb>
- 这批 STL 是整机装配坐标，单位 mm：X 横向、Y 长轴向上、+Z 手指侧（A 面）、−Z 掌心侧（B 面），底面 Y=0。
- 外观件：前壳、后壳、L/R 键帽连传力件、语音键帽、绘图键帽；内部件一并放入，让开孔里看到的是实际内部而不是透空。
- 不放：FIT_COUPON（孔径试片，单独摆在旁边）、DUMMY_MAIN_POPULATED（与 MAIN_PCB 二选一的替代试装块）。
- 顶点按 1e-4 mm 去重成索引网格；坐标直接换成米（three.js Y 向上，轴向一致）。逐件记录 SHA-256。
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

PARTS = {
    "front": "FRONT_SHELL", "rear": "REAR_SHELL",
    "capL": "KEY_LEFT_LINK", "capR": "KEY_RIGHT_LINK", "capV": "KEY_V_CAP", "capS": "KEY_S_CAP",
    "pcb": "MAIN_PCB", "keyL": "KEY_L", "keyR": "KEY_R", "keyV": "KEY_V", "keyS": "KEY_S",
    "batTray": "BAT_TRAY", "bat": "DUMMY_BAT", "spk": "DUMMY_SPK", "motor": "DUMMY_MOTOR",
    "micLow": "MIC_DUCT_LOWER", "micUp": "MIC_DUCT_UPPER", "pivot": "VOICE_PIVOT_PIN",
}


def read_stl(path: Path):
    data = path.read_bytes()
    (n,) = struct.unpack_from("<I", data, 80)
    assert len(data) == 84 + 50 * n, f"{path.name} 不是二进制 STL"
    verts, index, tris = {}, [], []
    for i in range(n):
        vals = struct.unpack_from("<12f", data, 84 + 50 * i)
        tri = []
        for k in range(3):
            x, y, z = vals[3 + 3 * k: 6 + 3 * k]
            key = (round(x, 4), round(y, 4), round(z, 4))
            if key not in verts:
                verts[key] = len(index)
                index.append((x / 1000.0, y / 1000.0, z / 1000.0))
            tri.append(verts[key])
        if len(set(tri)) == 3:
            tris.append(tri)
    return index, tris, hashlib.sha256(data).hexdigest()


def main() -> None:
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    views, accessors, meshes, nodes, chunks, stats = [], [], [], [], [], {}
    offset = 0

    def add(data: bytes, target: int) -> int:
        nonlocal offset
        pad = (-len(data)) % 4
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(data), "target": target})
        chunks.append(data + b"\0" * pad)
        offset += len(data) + pad
        return len(views) - 1

    for name, stem in PARTS.items():
        path = src / f"{stem}.stl"
        pos, tris, digest = read_stl(path)
        flat = [c for p in pos for c in p]
        pv = add(struct.pack(f"<{len(flat)}f", *flat), 34962)
        iv = add(struct.pack(f"<{len(tris) * 3}I", *[v for t in tris for v in t]), 34963)
        accessors.append({"bufferView": pv, "componentType": 5126, "count": len(pos), "type": "VEC3",
                          "min": [min(p[k] for p in pos) for k in range(3)], "max": [max(p[k] for p in pos) for k in range(3)]})
        accessors.append({"bufferView": iv, "componentType": 5125, "count": len(tris) * 3, "type": "SCALAR"})
        meshes.append({"name": name, "primitives": [{"attributes": {"POSITION": len(accessors) - 2}, "indices": len(accessors) - 1}]})
        nodes.append({"name": name, "mesh": len(meshes) - 1})
        stats[name] = {"file": path.name, "sha256": digest, "verts": len(pos), "tris": len(tris)}

    gltf = {"asset": {"version": "2.0", "generator": "stl2glb.py (PACK V0.3 打印 STL)"}, "scene": 0,
            "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes,
            "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": offset}]}
    js = json.dumps(gltf, ensure_ascii=False).encode("utf-8")
    js += b" " * ((-len(js)) % 4)
    binary = b"".join(chunks)
    total = 28 + len(js) + len(binary)
    with out.open("wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(binary), 0x004E4942) + binary)
    Path(str(out) + ".stats.json").write_text(json.dumps({"source": str(src), "bytes": total, "parts": stats}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("glb bytes", total, {k: v["tris"] for k, v in stats.items()})


if __name__ == "__main__":
    main()
