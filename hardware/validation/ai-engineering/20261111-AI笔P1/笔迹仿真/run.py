#!/usr/bin/env python3
"""笔迹还原的离线实验：python3 run.py   → results.json 和 fig/*.png。全部是仿真。"""
import json, math
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import pensim as S

HERE = Path(__file__).parent
for f in ("NotoSansCJKsc-Regular.otf", "NotoSansCJKsc-Medium.otf"):
    p = Path.home() / "Library/Fonts" / f
    if p.exists():
        font_manager.fontManager.addfont(str(p))
plt.rcParams.update({"font.family": "Noto Sans CJK SC", "axes.unicode_minus": False, "figure.facecolor": "#fcfcfb", "axes.facecolor": "#fcfcfb",
                     "axes.edgecolor": "#c9c8c2", "axes.labelcolor": "#52514e", "xtick.color": "#52514e", "ytick.color": "#52514e",
                     "text.color": "#0b0b0b", "axes.spines.top": False, "axes.spines.right": False, "grid.color": "#e6e5df", "grid.linewidth": 0.8,
                     "axes.titlesize": 12, "axes.titleweight": "medium", "axes.titlelocation": "left", "font.size": 10.5, "savefig.dpi": 170})
INK, BLUE, ORANGE, AQUA = "#52514e", "#2a78d6", "#eb6834", "#1baf7a"
ALG = (("A", BLUE, "单一力臂"), ("H", ORANGE, "支点高度 + 贴纸"), ("B", AQUA, "标定矩阵"))
SEQ = ["#86b6ef", "#5598e7", "#2a78d6", "#184f95"]
N = 40
NOISE = dict(gyro_noise=0.08, acc_noise=0.0016)          # 每个采样点的均方根：0.08 度/秒、1.6 mg（按器件量级取的假设值）
BIAS = 0.05                                              # 静止校准后残留的陀螺零偏，度/秒（假设值）


def record(writer, strokes, seed, bias=BIAS, noise=NOISE, share_t_fn=None, **kw):
    rng = np.random.default_rng(seed)
    t, P, down, hand = S.path_from_strokes(strokes, **kw)
    tr = writer.simulate(t, P, down, hand, share_t_fn)
    gb = rng.choice([-1, 1], 3) * bias
    ab = rng.normal(0, 0.006, 3)                         # 加速度计零偏约 10 mg 量级
    return S.sense(tr, rng, gyro_bias=gb, acc_bias=ab, **noise)


CAL_A = [[(0, 0), (20, 0)]]
CAL_B = [([(0, 0), (20, 0)], (20, 0)), ([(0, 0), (0, 12)], (0, 12)), ([(0, 0), (12, 12)], (12, 12)), ([(0, 0), (12, -12)], (12, -12))]


def calibrate(writer, seed):
    sc = record(writer, CAL_A, seed)
    L, H = S.calib_lever(sc, 20.0), S.calib_height(sc, 20.0)
    M = S.calib_matrix([(record(writer, [st], seed + 10 * i + 1), d) for i, (st, d) in enumerate(CAL_B)])
    return L, H, M


def run_all(s, cal):
    L, H, M = cal
    Rs, dth = S.attitude(s)
    return {"A": S.recon_lever(s, L, Rs), "H": S.recon_height(s, H, Rs), "B": S.recon_matrix(s, M, dth)}


LET = {"A": [[(0, 0), (3, 8), (6, 0)], [(1.5, 3), (4.5, 3)]], "I": [[(0, 0), (0, 8)]],
       "P": [[(0, 0), (0, 8)], [(0, 8), (3, 8), (4, 6.5), (3, 5), (0, 5)]], "E": [[(4, 8), (0, 8), (0, 0), (4, 0)], [(0, 4), (3, 4)]],
       "N": [[(0, 0), (0, 8), (5, 0), (5, 8)]]}


def word(text, adv=7.5, origin=(0, 0)):
    strokes, idx, x = [], [], origin[0]
    for li, ch in enumerate(text):
        if ch == " ":
            x += adv * 0.6; continue
        for st in LET[ch]:
            strokes.append([(x + a, origin[1] + b) for a, b in st]); idx.append(x - origin[0])
        x += adv if ch != "I" else adv * 0.45
    return strokes, idx


SHAPES = {"20 mm 横线": [[(0, 0), (20, 0)]], "Φ10 mm 圆": [S.circle(10)], "10 mm 方框": [[(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)]],
          "字母 AI": word("AI", origin=(-4, -4))[0]}
out = {"假设": {"采样率Hz": S.FS_IMU, "陀螺噪声_度每秒_每点均方根": NOISE["gyro_noise"], "加速度噪声_g": NOISE["acc_noise"], "残留零偏_度每秒": BIAS,
               "握笔处到笔尖_mm": 30, "笔与纸面夹角_度": 55, "书写峰值速度_mm每秒": 30, "每组重复次数": N}}

TITLE1 = "手不动、只靠手指写时三种算法的还原结果（仿真）"
TITLE3 = "转腕参与越多，各算法在不同方向上的长度误差（仿真）"
# ── 实验一：手不动、只靠手指写（最理想的情况）──
fing = S.Writer()
e1, demo = {}, {}
for name, strokes in SHAPES.items():
    rows = {"A": [], "H": [], "B": []}
    for k in range(N):
        s = record(fing, strokes, 5000 + k)
        est = run_all(s, calibrate(fing, 1000 + 97 * k))
        for m in rows:
            rows[m].append(S.metrics(est[m], s))
        if k == 0:
            demo[name] = (s, est)
    e1[name] = {{"A": "单一力臂", "H": "支点高度+贴纸", "B": "标定矩阵"}[m]: {"长度比_中位数": round(float(np.median([r["len_est"] / r["len_true"] for r in rows[m]])), 3),
                    "轨迹偏差_mm_中位数": round(float(np.median([r["rms"] for r in rows[m]])), 2),
                    "轨迹偏差_mm_九成以内": round(float(np.percentile([r["rms"] for r in rows[m]], 90)), 2)} for m in rows}
out["实验一_只靠手指写"] = e1
fig, axs = plt.subplots(1, 4, figsize=(12.4, 3.5))
for ax, (name, (s, est)) in zip(axs, demo.items()):
    tr = s["tip"][:, :2] - s["tip"][0, :2]
    dn = s["down"]
    for arr, c, lab, lw, z in [(tr, INK, "真实笔迹", 3.6, 1)] + [(est[m], c, lab, 1.5, 3) for m, c, lab in ALG]:
        a = arr.copy().astype(float); a[~dn] = np.nan
        ax.plot(a[:, 0], a[:, 1], color=c, lw=lw, label=lab, zorder=z, solid_capstyle="round", alpha=0.55 if c == INK else 1)
    ax.set_aspect("equal"); ax.grid(True); ax.set_title(name); ax.set_xlabel("mm")
    ax.margins(0.12)
axs[0].set_ylabel("mm"); axs[0].set_ylim(-6, 6)
fig.legend(*axs[0].get_legend_handles_labels(), loc="upper right", ncol=4, frameon=False, fontsize=10, bbox_to_anchor=(0.995, 1.0))
fig.suptitle(TITLE1, x=0.012, ha="left", fontsize=13, fontweight="medium")
fig.tight_layout(rect=(0, 0, 1, 0.93)); fig.savefig(HERE / "fig/1-只靠手指写.png"); plt.close(fig)

# ── 实验二：陀螺零偏造成的漂移（笔按在纸上不动 20 秒）──
e2 = {}
fig, ax = plt.subplots(figsize=(7.2, 3.9))
T = 20.0
t = np.arange(int(T * S.FS_TRUE)) / S.FS_TRUE
P = np.zeros((len(t), 3)); dn = np.ones(len(t), bool); hd = np.zeros((len(t), 2))
tr = fing.simulate(t, P, dn, hd)
for b, c in zip((0.0, 0.05, 0.2, 0.5), SEQ):
    errs = []
    for k in range(N):
        rng = np.random.default_rng(300 + k)
        s = S.sense(tr, rng, gyro_bias=rng.choice([-1, 1], 3) * b, **NOISE)
        errs.append(np.linalg.norm(S.recon_lever(s, 30.0), axis=1))
    med = np.median(errs, axis=0); tt = s["t"]
    ax.plot(tt, med, color=c, lw=2)
    ax.text(tt[-1] + 0.25, med[-1], f"{b:g} 度/秒", color="#0b0b0b", va="center", fontsize=10)
    e2[f"{b:g}"] = {"5秒_mm": round(float(med[np.searchsorted(tt, 5)]), 2), "10秒_mm": round(float(med[np.searchsorted(tt, 10)]), 2), "20秒_mm": round(float(med[-1]), 2)}
ax.set_xlim(0, T + 3.2); ax.set_ylim(0, None); ax.grid(True, axis="y")
ax.set_xlabel("时间（秒）"); ax.set_ylabel("凭空多出来的笔尖位移（mm，中位数）")
ax.set_title("校准后残留的零偏越大，笔不动时漂得越快\n各条线是残留零偏的大小（仿真，力臂 30 mm）")
fig.tight_layout(); fig.savefig(HERE / "fig/2-零偏漂移.png"); plt.close(fig)
out["实验二_笔不动时的漂移"] = e2

# ── 实验三：一部分横向移动靠转手腕完成 ──
e3 = {}
TEST = {"横 15 mm": [[(0, 0), (15, 0)]], "竖 10 mm": [[(0, 0), (0, 10)]], "斜 45°": [[(0, 0), (9, 9)]]}
shares = [0.0, 0.2, 0.4, 0.6, 0.8]
for sw in shares:
    wr = S.Writer(share_w=sw)
    res = {n: {"A": [], "H": [], "B": []} for n in TEST}
    for k in range(N):
        cal = calibrate(wr, 2000 + 31 * k)
        for n, st in TEST.items():
            s = record(wr, st, 7000 + k)
            est = run_all(s, cal)
            for m in est:
                res[n][m].append(S.metrics(est[m], s))
    e3[f"{sw:g}"] = {n: {m: round(float(np.median([r["len_est"] / r["len_true"] for r in res[n][m]])), 3) for m in ("A", "H", "B")} for n in TEST}
out["实验三_转腕占比"] = e3
fig, axs = plt.subplots(1, 3, figsize=(11, 3.6), sharey=True)
for ax, n in zip(axs, TEST):
    for m, c, lab in ALG:
        y = [(e3[f"{sw:g}"][n][m] - 1) * 100 for sw in shares]
        ax.plot([s_ * 100 for s_ in shares], y, color=c, lw=2, marker="o", ms=6.5, mec="#fcfcfb", mew=1.5, label=lab)
    ax.axhline(0, color="#c9c8c2", lw=1); ax.grid(True, axis="y"); ax.set_title(n); ax.set_xlabel("横向移动里由转腕完成的比例（%）"); ax.set_xlim(-4, 84)
axs[0].set_ylabel("还原长度的误差（%）"); fig.legend(*axs[0].get_legend_handles_labels(), loc="upper right", ncol=3, frameon=False, fontsize=10, bbox_to_anchor=(0.995, 1.0))
fig.suptitle(TITLE3, x=0.012, ha="left", fontsize=13, fontweight="medium")
fig.tight_layout(rect=(0, 0, 1, 0.92)); fig.savefig(HERE / "fig/3-转腕占比.png"); plt.close(fig)

# ── 实验四：一部分移动靠整只手平移完成（标定时没有平移）──
e4 = {}
st_shares = [0.0, 0.1, 0.2, 0.3, 0.5]
for stv in st_shares:
    rat = []
    for k in range(N):
        cal = calibrate(fing, 3000 + 17 * k)
        s = record(S.Writer(share_t=stv), [[(0, 0), (20, 0)]], 8000 + k)
        rat.append(S.metrics(S.recon_height(s, cal[1]), s))
    e4[f"{stv:g}"] = round(float(np.median([r["len_est"] / r["len_true"] for r in rat])), 3)
out["实验四_手平移占比_还原长度比"] = e4
fig, ax = plt.subplots(figsize=(6.4, 3.8))
x = [v * 100 for v in st_shares]
ax.plot(x, [100 - v for v in x], color="#c9c8c2", lw=1.2, ls=(0, (4, 3)))
ax.text(34, 69, "理论值：100% − 平移比例", color="#52514e", fontsize=9.5, rotation=-33)
ax.plot(x, [e4[f"{v:g}"] * 100 for v in st_shares], color=BLUE, lw=2, marker="o", ms=6.5, mec="#fcfcfb", mew=1.5)
for xv, v in zip(x, st_shares):
    ax.text(xv + 1.4, e4[f"{v:g}"] * 100 + 2.2, f"{e4[f'{v:g}'] * 100:.0f}%", fontsize=9.5)
ax.set_ylim(40, 110); ax.set_xlim(-3, 56); ax.grid(True, axis="y")
ax.set_xlabel("笔尖位移里由整只手平移完成的比例（%）"); ax.set_ylabel("还原出来的长度 / 真实长度（%）")
ax.set_title("手平移的那部分，陀螺仪完全看不到\n画 20 mm 横线，“支点高度 + 贴纸”算法（仿真）")
fig.tight_layout(); fig.savefig(HERE / "fig/4-手平移.png"); plt.close(fig)

# ── 实验五：写一行字，字与字之间抬笔挪手 ──
strokes, idx = word("AI PEN", origin=(-3, -4))
shifts = [(x, 0) for x in idx]
cal = calibrate(fing, 4242)
s = record(fing, strokes, 99, hand_shifts=shifts)
est = S.recon_height(s, cal[1])
tr = s["tip"][:, :2] - s["tip"][0, :2]
out["实验五_写一行字"] = {"真实字宽_mm": round(float(np.ptp(tr[s["down"], 0])), 1), "还原字宽_mm": round(float(np.ptp(est[s["down"], 0])), 1)}
fig, axs = plt.subplots(2, 1, figsize=(8.4, 4.6), sharex=True)
for ax, arr, c, ttl in ((axs[0], tr, INK, "真实笔迹：一行 AI PEN，每写完一个字母抬笔、手向右挪一格"), (axs[1], est, ORANGE, "陀螺仪还原：每个字母的形状还在，但全叠在了一起")):
    a = arr.copy().astype(float); a[~s["down"]] = np.nan
    ax.plot(a[:, 0], a[:, 1], color=c, lw=2.2, solid_capstyle="round")
    ax.set_aspect("equal"); ax.grid(True); ax.set_title(ttl); ax.set_ylabel("mm")
axs[1].set_xlabel("mm")
fig.tight_layout(); fig.savefig(HERE / "fig/5-写一行字.png"); plt.close(fig)

# ── 对照：加速度计二次积分（画 20 mm 横线，看六轴所在点的位移误差）──
errs = []
for k in range(N):
    s = record(fing, [[(0, 0), (20, 0)]], 9000 + k)
    est = S.recon_accel(s)
    tr = s["imu"][:, :2] - s["imu"][0, :2]
    errs.append(float(np.linalg.norm(est[-1] - tr[-1])))
out["对照_加速度计二次积分"] = {"一笔时长_秒": round(float(s["t"][-1] - 0.6), 2), "终点误差_mm_中位数": round(float(np.median(errs)), 1), "终点误差_mm_九成以内": round(float(np.percentile(errs, 90)), 1),
                         "六轴点真实位移_mm": round(float(np.linalg.norm(tr[-1])), 1)}
json.dump(out, open(HERE / "results.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False, indent=1))
