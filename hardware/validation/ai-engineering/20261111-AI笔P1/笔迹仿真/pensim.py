#!/usr/bin/env python3
"""握笔写字的运动学仿真 + “角度 × 力臂”笔迹还原。全部是仿真，没有任何实物数据。

坐标：纸面是 z=0，x 向右（书写方向），y 朝远离写字的人，z 向上。单位 mm、秒、度。
笔身坐标：X 沿笔身（笔尖 → 笔尾），Z 朝拇指一侧。六轴在离笔尖 48.2 mm、轴线下方 2.1 mm（取自 pcb_layout.py 的 U2）。

写字的人（生成数据用的模型，不是算法知道的东西）：
  · 手指把笔捏在离笔尖 lever 毫米处，笔绕这一点摆动，可以沿笔身方向在指间滑动；
  · 手可以整体平移（share_t：笔尖位移里由手平移完成的比例）；
  · 手可以绕手腕的竖直轴转（share_w：沿手腕切向的位移里由转腕完成的比例）；
  · 字与字之间可以抬笔挪手（笔画表里的 hand_shift）。
"""
import math
import numpy as np

G_MM = 9806.65
FS_TRUE, FS_IMU = 1000, 200                       # 真值步长 1 ms；六轴按 200 Hz 输出（假设值，固件实际输出率未核对）
R_IMU = np.array([48.2, 0.0, -2.1])


def rodrigues(v):
    th = np.linalg.norm(v)
    if th < 1e-12:
        return np.eye(3) + skew(v)
    k = v / th
    K = skew(k)
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K


def skew(v):
    return np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])


def rotlog(R):
    c = max(-1.0, min(1.0, (np.trace(R) - 1) / 2))
    th = math.acos(c)
    w = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    return w / 2 if th < 1e-9 else w * th / (2 * math.sin(th))


def rot_between(a, b):
    """把单位向量 a 转到 b 的最小转动（不带自旋）。"""
    v = np.cross(a, b); s = np.linalg.norm(v); c = float(a @ b)
    if s < 1e-12:
        return np.eye(3)
    return rodrigues(v / s * math.atan2(s, c))


def rotz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def minjerk(n):
    t = np.linspace(0, 1, n)
    return 10 * t ** 3 - 15 * t ** 4 + 6 * t ** 5


# ── 笔画：[(起点, 终点或折线点…)]，单位 mm ──
def path_from_strokes(strokes, speed=30.0, lift=2.0, t_up=0.28, t_rest=0.6, hand_shifts=None):
    """strokes: 每一笔是一串 (x, y) 点。返回 时间、笔尖位置(N,3)、落笔标志、手的额外平移(N,2)。
    hand_shifts[k] = 写第 k 笔之前（抬笔期间）手整体平移到的累计位移。"""
    P, down, hand = [], [], []
    hs = np.zeros(2)
    cur = np.array([*strokes[0][0], 0.0])
    def hold(n, d):
        for _ in range(n):
            P.append(cur.copy()); down.append(d); hand.append(hs.copy())
    hold(int(t_rest * FS_TRUE), True)                          # 开头静止：算法在这段取零偏和重力方向
    for k, st in enumerate(strokes):
        tgt = np.array([*st[0], 0.0])
        new_hs = np.array(hand_shifts[k], float) if hand_shifts else hs
        if np.linalg.norm(tgt - cur) > 1e-9 or np.linalg.norm(new_hs - hs) > 1e-9:    # 抬笔移动
            n = int(t_up * FS_TRUE); s = minjerk(n); a = cur.copy(); h0 = hs.copy()
            for i in range(n):
                q = a + (tgt - a) * s[i]; q[2] = lift * math.sin(math.pi * i / (n - 1)) ** 2
                P.append(q); down.append(False); hand.append(h0 + (new_hs - h0) * s[i])
            cur = tgt; hs = new_hs
            hold(int(0.05 * FS_TRUE), True)
        for a, b in zip(st, st[1:]):
            a3, b3 = np.array([*a, 0.0]), np.array([*b, 0.0])
            n = max(20, int(np.linalg.norm(b3 - a3) / speed * FS_TRUE * 1.875))      # 最小加加速度曲线的峰值速度是平均的 1.875 倍
            s = minjerk(n)
            for i in range(n):
                P.append(a3 + (b3 - a3) * s[i]); down.append(True); hand.append(hs.copy())
            cur = b3
        hold(int(0.05 * FS_TRUE), True)
    hold(int(0.3 * FS_TRUE), True)
    t = np.arange(len(P)) / FS_TRUE
    return t, np.array(P), np.array(down), np.array(hand)


def circle(d, n=48, start=(0, 0)):
    r = d / 2
    return [(start[0] + r - r * math.cos(2 * math.pi * i / n), start[1] + r * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]


class Writer:
    def __init__(self, lever=30.0, elev=55.0, azim=-60.0, share_t=0.0, share_w=0.0, wrist=(40.0, -75.0)):
        self.lever, self.share_t, self.share_w = lever, share_t, share_w
        e, a = math.radians(elev), math.radians(azim)
        self.u0 = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])   # 笔尖 → 笔尾
        self.wrist = np.array([*wrist, 0.0])

    def simulate(self, t, P, down, hand, share_t_fn=None):
        """返回真值字典：R(N,3,3)、tip、imu 位置、角速度（笔身系, rad/s）、比力（笔身系, g）。"""
        n = len(t)
        p0 = P[0]
        G0 = p0 + self.lever * self.u0
        zb = np.array([0, 0, 1.0]) - self.u0[2] * self.u0; zb /= np.linalg.norm(zb)
        R0 = np.column_stack([self.u0, np.cross(zb, self.u0), zb])
        rw = p0 - self.wrist
        e_w = np.array([-rw[1], rw[0], 0.0]) / np.linalg.norm(rw[:2])       # 绕手腕转时笔尖的切向
        R = np.empty((n, 3, 3)); imu = np.empty((n, 3))
        for k in range(n):
            d = P[k] - p0; d[2] = 0
            st = share_t_fn(k) if share_t_fn else self.share_t
            psi = self.share_w * float(d @ e_w) / np.linalg.norm(rw[:2])
            Rz = rotz(psi)
            G = self.wrist + Rz @ (G0 - self.wrist) + np.array([*(st * d[:2] + hand[k]), 0.0])
            u = G - P[k]; u /= np.linalg.norm(u)
            uh = Rz.T @ u                                                     # 手坐标系里的笔方向
            R[k] = Rz @ rot_between(self.u0, uh) @ R0
            imu[k] = P[k] + R[k] @ R_IMU
        dt = 1 / FS_TRUE
        w = np.zeros((n, 3))
        for k in range(n - 1):
            w[k] = rotlog(R[k].T @ R[k + 1]) / dt
        w[-1] = w[-2]
        acc = np.zeros((n, 3)); acc[1:-1] = (imu[2:] - 2 * imu[1:-1] + imu[:-2]) / dt ** 2
        f = np.einsum("nji,nj->ni", R, acc + np.array([0, 0, G_MM])) / G_MM   # 比力，笔身系，单位 g
        return {"t": t, "R": R, "tip": P, "down": down, "w": w, "f": f, "imu": imu}


def sense(truth, rng, gyro_noise=0.08, gyro_bias=(0.0, 0.0, 0.0), acc_noise=0.0016, acc_bias=(0.0, 0.0, 0.0)):
    """降到 200 Hz 并加噪声。gyro_noise：每个采样点的均方根（度/秒）；gyro_bias：静止校准之后剩下的零偏（度/秒）。"""
    q = FS_TRUE // FS_IMU
    m = len(truth["t"]) // q * q
    w = np.degrees(truth["w"][:m].reshape(-1, q, 3).mean(1))
    f = truth["f"][:m].reshape(-1, q, 3).mean(1)
    n = len(w)
    return {"t": truth["t"][:m:q] + (q - 1) / 2 / FS_TRUE, "dt": q / FS_TRUE,
            "gyro": w + rng.normal(0, gyro_noise, (n, 3)), "bias_after_cal": np.array(gyro_bias, float),
            "acc": f + rng.normal(0, acc_noise, (n, 3)) + np.array(acc_bias),
            "down": truth["down"][:m:q], "tip": truth["tip"][:m].reshape(-1, q, 3).mean(1),
            "imu": truth["imu"][:m].reshape(-1, q, 3).mean(1), "R0": truth["R"][0]}


# ── 算法：只用陀螺仪、加速度计（取重力方向）和落笔标志 ──
def attitude(s, t_cal=0.5):
    """开头静止段取零偏和重力方向，之后纯陀螺积分。返回每个采样点的 R（笔身 → 算法世界系）和世界系角增量。
    朝向（绕竖直轴转了多少）陀螺仪不知道：这里借用真值的初始朝向，等价于产品里“写一横”做一次方向标定。"""
    n0 = int(t_cal / s["dt"])
    bias = s["gyro"][:n0].mean(0)                      # 静止校准估出的零偏（含噪声）
    gyro = s["gyro"] - bias + s["bias_after_cal"]      # 校准之后又漂出来的那部分，算法不知道
    up_b = s["acc"][:n0].mean(0); up_b /= np.linalg.norm(up_b)
    x_b = s["R0"].T @ np.array([1.0, 0, 0]); x_b -= (x_b @ up_b) * up_b; x_b /= np.linalg.norm(x_b)
    R = np.column_stack([x_b, np.cross(up_b, x_b), up_b]).T
    Rs, dth = [], []
    for k in range(len(gyro)):
        Rs.append(R.copy())
        w = np.radians(gyro[k]) * s["dt"]
        dth.append(R @ w)
        R = R @ rodrigues(w)
    return np.array(Rs), np.array(dth)


def recon_lever(s, L, Rs=None):
    """模型 A：单一力臂。笔尖位移 = -L × 笔身方向的变化（只取纸面分量）。"""
    Rs = attitude(s)[0] if Rs is None else Rs
    u = Rs[:, :, 0]
    return -L * (u[:, :2] - u[0, :2])


def recon_height(s, h, Rs=None):
    """模型 A2：支点高度 + 笔尖贴纸。假设支点不动、离纸面 h，笔尖始终在纸上，则笔尖 = 支点 − h × 笔身方向 / 其竖直分量。"""
    Rs = attitude(s)[0] if Rs is None else Rs
    u = Rs[:, :, 0]
    q = u[:, :2] / u[:, 2:3]
    return -h * (q - q[0])


def calib_height(s, true_len):
    u = attitude(s)[0][:, :, 0]
    q = u[:, :2] / u[:, 2:3]
    return true_len / np.linalg.norm(q[-1] - q[0])


def recon_matrix(s, M, dth=None):
    """模型 B：标定出的 2×3 矩阵，把世界系角增量直接映射成纸面位移增量。"""
    dth = attitude(s)[1] if dth is None else dth
    return np.vstack([np.zeros(2), np.cumsum(dth @ M.T, axis=0)[:-1]])


def calib_lever(s, true_len):
    Rs, _ = attitude(s)
    u = Rs[:, :, 0]
    return true_len / np.linalg.norm(u[-1, :2] - u[0, :2])


def calib_matrix(runs):
    """runs: [(传感器数据, 已知的笔尖总位移 (dx, dy))]。每条标定线只用到“起点到终点”的已知位移。"""
    TH, D = [], []
    for s, d in runs:
        TH.append(attitude(s)[1].sum(0)); D.append(d)
    U, sv, Vt = np.linalg.svd(np.array(TH), full_matrices=False)
    k = 2                                             # 写字时的转动基本只在两个方向上；第三个方向标定线里几乎没有，硬去拟合只会放大噪声
    pinv = Vt[:k].T @ np.diag(1 / sv[:k]) @ U[:, :k].T
    return (pinv @ np.array(D)).T


def metrics(est, s):
    tr = s["tip"][:, :2] - s["tip"][0, :2]
    seg = np.linalg.norm(np.diff(tr, axis=0), axis=1); seg_e = np.linalg.norm(np.diff(est, axis=0), axis=1)
    dn = s["down"][1:] & s["down"][:-1]
    return {"len_true": float(seg[dn].sum()), "len_est": float(seg_e[dn].sum()),
            "rms": float(np.sqrt(((est - tr) ** 2).sum(1).mean())), "end": float(np.linalg.norm(est[-1] - tr[-1]))}


def recon_accel(s, t_cal=0.5):
    """对照组：加速度计二次积分求六轴所在点的位移（去掉静止时测到的重力）。返回纸面位移 (N,2)。"""
    Rs, _ = attitude(s, t_cal)
    n0 = int(t_cal / s["dt"])
    g0 = np.einsum("nij,nj->ni", Rs[:n0], s["acc"][:n0]).mean(0)          # 静止时世界系里的比力（含零偏）
    a = (np.einsum("nij,nj->ni", Rs, s["acc"]) - g0) * G_MM
    a[:n0] = 0
    v = np.cumsum(a, axis=0) * s["dt"]
    return (np.cumsum(v, axis=0) * s["dt"])[:, :2]
