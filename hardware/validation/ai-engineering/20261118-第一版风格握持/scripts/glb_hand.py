"""读带骨骼的手模 .glb（只当数据解析，不执行其中任何内容）：网格顶点 / 法向 / 三角面 / 蒙皮权重 + 关节层级与绑定姿势。
自写的最小 glTF 2.0 二进制解析，只依赖 numpy。手模来源见 握持误差场景.md（W3C immersive-web webxr-input-profiles，generic-hand/right.glb）。
"""
import json, struct
import numpy as np

CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def quat_mat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def node_local(n):
    if 'matrix' in n:
        return np.array(n['matrix'], float).reshape(4, 4).T
    M = np.eye(4)
    R = quat_mat(n.get('rotation', [0, 0, 0, 1])) * np.array(n.get('scale', [1, 1, 1]))
    M[:3, :3] = R; M[:3, 3] = n.get('translation', [0, 0, 0])
    return M


def load(path):
    raw = open(path, 'rb').read()
    magic, ver, total = struct.unpack('<4sII', raw[:12])
    assert magic == b'glTF' and ver == 2
    off = 12; js = None; binc = None
    while off < total:
        ln, typ = struct.unpack('<I4s', raw[off:off + 8]); chunk = raw[off + 8: off + 8 + ln]; off += 8 + ln
        if typ == b'JSON':
            js = json.loads(chunk.decode('utf-8'))
        elif typ == b'BIN\x00':
            binc = chunk

    def acc(i):
        a = js['accessors'][i]; bv = js['bufferViews'][a['bufferView']]
        dt = np.dtype(CT[a['componentType']]); n = NC[a['type']]
        start = bv.get('byteOffset', 0) + a.get('byteOffset', 0); stride = bv.get('byteStride', 0) or dt.itemsize * n
        out = np.zeros((a['count'], n), dt)
        for k in range(n):
            out[:, k] = np.ndarray((a['count'],), dt, binc, start + k * dt.itemsize, (stride,))
        if a.get('normalized'):
            out = out.astype(float) / np.iinfo(dt).max
        return out

    nodes = js['nodes']; parent = {}
    for i, n in enumerate(nodes):
        for c in n.get('children', []):
            parent[c] = i
    G = {}

    def glob(i):
        if i not in G:
            L = node_local(nodes[i]); G[i] = glob(parent[i]) @ L if i in parent else L
        return G[i]

    mesh_node = next(i for i, n in enumerate(nodes) if 'mesh' in n and 'skin' in n)
    skin = js['skins'][nodes[mesh_node]['skin']]
    prim = js['meshes'][nodes[mesh_node]['mesh']]['primitives'][0]
    at = prim['attributes']
    joints = skin['joints']
    ibm = acc(skin['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1) if 'inverseBindMatrices' in skin else np.array([np.linalg.inv(glob(j)) for j in joints])
    return dict(
        P=acc(at['POSITION']).astype(float), N=acc(at['NORMAL']).astype(float) if 'NORMAL' in at else None,
        F=acc(prim['indices']).reshape(-1, 3).astype(int), J=acc(at['JOINTS_0']).astype(int), W=acc(at['WEIGHTS_0']).astype(float),
        joint_names=[nodes[j].get('name', str(j)) for j in joints], joint_nodes=joints,
        joint_parent=[joints.index(parent[j]) if parent.get(j) in joints else -1 for j in joints],
        bind=np.array([glob(j) for j in joints]), ibm=ibm, mesh_global=glob(mesh_node), json=js)


if __name__ == '__main__':
    import sys
    h = load(sys.argv[1])
    print('verts', h['P'].shape, 'tris', h['F'].shape, 'bbox', h['P'].min(0).round(4), h['P'].max(0).round(4))
    print('mesh_global\n', h['mesh_global'].round(4))
    for k, (nm, pa) in enumerate(zip(h['joint_names'], h['joint_parent'])):
        print(k, nm, 'parent', pa, 'pos', h['bind'][k][:3, 3].round(4))
    chk = np.array([h['bind'][k] @ h['ibm'][k] for k in range(len(h['ibm']))])
    print('bind@ibm≈I max err', float(np.abs(chk - np.eye(4)).max()))
