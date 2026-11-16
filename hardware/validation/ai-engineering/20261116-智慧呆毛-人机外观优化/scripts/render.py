"""隐式形体的光线步进渲染（numpy）。图像来自实际隐式几何，不是生成式图片。

软阴影、环境光遮蔽、无缝影棚背景；可选 X 光模式（半透明外壳 + 内部零件）。
"""
import numpy as np
from PIL import Image

f32 = np.float32


def normalize(v):
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)


def camera_rays(W, H, eye, target, fov_deg, up=(0, 0, 1)):
    eye = np.asarray(eye, float); target = np.asarray(target, float)
    fwd = normalize(target - eye)
    right = normalize(np.cross(fwd, up))
    upv = np.cross(right, fwd)
    t = np.tan(np.radians(fov_deg) / 2)
    xs = (np.arange(W) + 0.5) / W * 2 - 1
    ys = 1 - (np.arange(H) + 0.5) / H * 2
    X, Y = np.meshgrid(xs * t * W / H, ys * t)
    d = fwd[None, None] + X[..., None] * right + Y[..., None] * upv
    d = normalize(d).reshape(-1, 3).astype(f32)
    o = np.broadcast_to(eye.astype(f32), d.shape).copy()
    return o, d


def march(sdf, o, d, tmax=600.0, steps=220, eps=0.012, k=0.85):
    N = len(o)
    t = np.zeros(N, f32)
    hit = np.zeros(N, bool)
    alive = np.arange(N)
    # 先用包围盒裁剪起点，减少步数
    for _ in range(steps):
        if len(alive) == 0:
            break
        p = o[alive] + d[alive] * t[alive, None]
        dist = sdf(p[:, 0], p[:, 1], p[:, 2])
        h = dist < eps * (1 + t[alive] * 0.002)
        hit[alive[h]] = True
        t[alive] += np.maximum(dist, 0.004) * k
        far = t[alive] > tmax
        keep = ~(h | far)
        alive = alive[keep]
    return t, hit


def grad(sdf, p, e=0.06):
    ex = np.array([e, 0, 0], f32); ey = np.array([0, e, 0], f32); ez = np.array([0, 0, e], f32)
    def f(q):
        return sdf(q[:, 0], q[:, 1], q[:, 2])
    g = np.stack([f(p + ex) - f(p - ex), f(p + ey) - f(p - ey), f(p + ez) - f(p - ez)], -1)
    return normalize(g)


def ao(sdf, p, n, h=1.6, k=5):
    occ = np.zeros(len(p), f32); w = 1.0
    for i in range(1, k + 1):
        q = p + n * (h * i)
        dd = sdf(q[:, 0], q[:, 1], q[:, 2])
        occ += (h * i - dd) * w
        w *= 0.6
    return np.clip(1 - 0.10 * occ, 0, 1)


def soft_shadow(sdf, p, L, kk=5.0, tmax=260.0, steps=70):
    res = np.ones(len(p), f32)
    t = np.full(len(p), 0.6, f32)
    alive = np.arange(len(p))
    for _ in range(steps):
        if len(alive) == 0:
            break
        q = p[alive] + L[None] * t[alive, None]
        h = sdf(q[:, 0], q[:, 1], q[:, 2])
        res[alive] = np.minimum(res[alive], np.clip(kk * h / t[alive], 0, 1))
        t[alive] += np.clip(h, 0.25, 12.0)
        keep = (h > 0.004) & (t[alive] < tmax)
        res[alive[~keep & (h <= 0.004)]] = 0
        alive = alive[keep]
    return np.clip(res, 0, 1)


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def lin(c):
    c = np.asarray(c, f32) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


WHITE = lin((236, 232, 224))
GRAY = lin((168, 164, 158))
BG_TOP = lin((233, 230, 226))
BG_FLOOR = lin((226, 223, 219))


def render(form, eye, target, fov=24.0, W=700, H=950, ss=2, key_dir=(-0.55, -0.65, 0.75),
           xray=None, xray_alpha=0.22):
    """xray: 可选函数 parts(o,d)->(rgb, t, hit)，给出内部零件的颜色和深度。"""
    sdf = form.field
    w, h = W * ss, H * ss
    o, d = camera_rays(w, h, eye, target, fov)
    t, hit = march(sdf, o, d)
    L = normalize(np.array(key_dir, f32))
    L2 = normalize(np.array([0.8, -0.2, 0.35], f32))     # 补光
    L3 = normalize(np.array([0.3, 0.9, 0.5], f32))       # 轮廓光（后上）
    rgb = np.zeros((len(o), 3), f32)

    # 地面（Z=0 无缝影棚）
    tg = np.where(d[:, 2] < -1e-4, -o[:, 2] / np.minimum(d[:, 2], -1e-4), np.inf)
    ground = (~hit) & np.isfinite(tg)
    yv = (np.arange(len(o)) // w) / h
    bg = BG_TOP[None] * (1 - 0.05 * yv[:, None])
    rgb[:] = bg
    if ground.any():
        gi = np.where(ground)[0]
        gp = o[gi] + d[gi] * tg[gi, None]
        sh = soft_shadow(sdf, gp + np.array([0, 0, 0.05], f32), L, kk=6.0)
        dd = sdf(gp[:, 0], gp[:, 1], gp[:, 2] + 1.0)
        contact = np.clip(0.55 + 0.45 * np.clip(dd / 9.0, 0, 1), 0, 1)
        shade = (0.70 + 0.30 * sh) * contact
        dist = np.linalg.norm(gp[:, :2] - np.asarray(target, f32)[None, :2], axis=1)
        fade = np.clip(dist / 260.0, 0, 1)[:, None]
        col = BG_FLOOR[None] * shade[:, None]
        rgb[gi] = col * (1 - fade) + bg[gi] * fade

    if hit.any():
        hi = np.where(hit)[0]
        p = o[hi] + d[hi] * t[hi, None]
        n = grad(sdf, p)
        reg = form.regions(p, n)
        if len(reg) == 3:
            gray, seam, holes = reg
            alb = np.where(gray[:, None], GRAY[None], WHITE[None])
            ks = np.full(len(p), 0.10, f32); gl = np.full(len(p), 38.0, f32); env_k = 0.0
        else:  # 多材质：逐点反照率、高光强度与光泽
            alb, seam, holes, ks, gl = reg
            env_k = 1.0
        a = ao(sdf, p, n)
        sh = soft_shadow(sdf, p + n * 0.15, L)
        V = -d[hi]
        ndl = np.clip((n * L).sum(1), 0, 1)
        ndl2 = np.clip((n * L2).sum(1), 0, 1)
        rim = np.clip((n * L3).sum(1), 0, 1)
        sky = 0.5 + 0.5 * n[:, 2]
        Hh = normalize(L[None] + V)
        spec = np.clip((n * Hh).sum(1), 0, 1) ** gl
        fres = (1 - np.clip((n * V).sum(1), 0, 1)) ** 4
        diff = (0.30 * a * (0.65 + 0.35 * sky) + 0.95 * ndl * sh + 0.22 * ndl2 * a + 0.12 * rim)[:, None]
        col = alb * diff * seam[:, None] * holes[:, None]
        col += ((ks * 1.0) * spec * sh)[:, None] + (0.05 * fres * a)[:, None]
        if env_k:
            # 影棚反射：顶部大柔光箱 + 侧面条灯，让深色金属的棱面读得出来
            Rv = -V + 2 * (n * V).sum(1, keepdims=True) * n
            top = np.clip((Rv[:, 2] - 0.35) / 0.5, 0, 1) ** 2
            strip = np.exp(-((Rv[:, 0] + 0.75) / 0.18) ** 2) * np.clip(Rv[:, 2] + 0.6, 0, 1)
            strip2 = np.exp(-((Rv[:, 0] - 0.8) / 0.12) ** 2) * np.clip(Rv[:, 2] + 0.4, 0, 1)
            envv = (0.55 * top + 0.35 * strip + 0.25 * strip2) * (0.25 + 0.75 * fres + 0.25)
            col += (ks * envv * a * seam * holes)[:, None]
        rgb[hi] = col

    if xray is not None:
        prgb, pt, phit = xray(o, d)
        shell_t = np.where(hit, t, np.inf)
        # 零件在壳前或壳内都可见；壳面半透明叠加
        base = np.where(phit[:, None], prgb, rgb if True else rgb)
        alpha = np.where(hit, xray_alpha, 0.0)[:, None]
        if hit.any():
            hi = np.where(hit)[0]
            p = o[hi] + d[hi] * t[hi, None]
            n = grad(sdf, p)
            V = -d[hi]
            fres = (1 - np.abs((n * V).sum(1))) ** 2.5
            alpha[hi, 0] = np.clip(xray_alpha + 0.7 * fres, 0, 0.92)
        shell_col = rgb.copy()
        under = np.where(phit[:, None], prgb, np.where(hit[:, None], BG_TOP[None] * 0.92, rgb))
        rgb = np.where(hit[:, None], under * (1 - alpha) + shell_col * alpha, np.where(phit[:, None], prgb, rgb))

    img = srgb(rgb).reshape(h, w, 3)
    im = Image.fromarray((img * 255 + 0.5).astype(np.uint8))
    if ss > 1:
        im = im.resize((W, H), Image.LANCZOS)
    return im


def orbit_eye(target, yaw_deg, pitch_deg, dist):
    """yaw 0 = 从正面（−Y）看；正值向右（+X）转。"""
    y, p = np.radians(yaw_deg), np.radians(pitch_deg)
    dirv = np.array([np.sin(y) * np.cos(p), -np.cos(y) * np.cos(p), np.sin(p)])
    return np.asarray(target, float) + dirv * dist
