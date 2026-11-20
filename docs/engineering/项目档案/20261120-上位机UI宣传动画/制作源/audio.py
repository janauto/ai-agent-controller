#!/usr/bin/env python3
"""程序化配乐 + 音效：全部用正弦/噪声合成，无外部素材，无版权问题。

用法：python3 audio.py events.json mix.wav
events.json 由 `render.py events` 从 stage.html 导出：每个点击、按键、转场、字幕都有时间点，音效逐个对齐。
配乐：120 BPM，C–G–Am–F，片头铺底 + 起音，主体四拍底鼓，「稳」一段减鼓，片尾重音后收尾。
"""
import json
import sys

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

SR = 48000
BPM = 120
BEAT = 60 / BPM
rng = np.random.default_rng(20261120)


def t_arr(sec):
    return np.arange(int(sec * SR)) / SR


def env(n, a=0.005, d=0.3, curve=6.0):
    x = np.arange(n) / SR
    e = np.minimum(1, x / max(a, 1e-4)) * np.exp(-curve * np.maximum(0, x - a) / max(d, 1e-4))
    return e


def lp(x, f, order=2):
    return sosfilt(butter(order, f, 'low', fs=SR, output='sos'), x)


def hp(x, f, order=2):
    return sosfilt(butter(order, f, 'high', fs=SR, output='sos'), x)


def bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], 'band', fs=SR, output='sos'), x)


def note(m):
    return 440 * 2 ** ((m - 69) / 12)


def add(buf, sig, t, gain=1.0, pan=0.0):
    i = int(t * SR)
    if i >= buf.shape[1] or i + len(sig) <= 0:
        return
    j = min(buf.shape[1], i + len(sig))
    s = sig[: j - i] * gain
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    buf[0, i:j] += s * l * 1.414
    buf[1, i:j] += s * r * 1.414


# ---------------- 乐器 ----------------
def kick(gain=1.0):
    t = t_arr(0.45)
    f = 50 + 110 * np.exp(-t * 28)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) * np.exp(-t * 7.5)
    s += 0.25 * hp(rng.standard_normal(len(t)), 3000) * np.exp(-t * 120)
    return s * gain


def clap():
    t = t_arr(0.25)
    n = bp(rng.standard_normal(len(t)), 900, 5000)
    e = np.zeros(len(t))
    for k, d in enumerate([0, 0.011, 0.022]):
        i = int(d * SR)
        e[i:] += np.exp(-(t[: len(t) - i]) * (60 if k < 2 else 18))
    return n * e * 0.5


def hat(open_=False):
    t = t_arr(0.2 if open_ else 0.06)
    n = hp(rng.standard_normal(len(t)), 7000)
    return n * np.exp(-t * (18 if open_ else 70)) * 0.35


def bass(m, dur):
    t = t_arr(dur)
    f = note(m)
    s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) + 0.12 * np.sign(np.sin(2 * np.pi * f * t))
    return lp(s, 900) * env(len(t), 0.004, dur * 0.8, 3.0) * 0.5


def pluck(m, dur=0.35):
    t = t_arr(dur)
    f = note(m)
    s = sum(np.sin(2 * np.pi * f * h * t) / h ** 1.3 for h in (1, 2, 3, 4))
    return lp(s, 4200) * env(len(t), 0.002, 0.12, 4.0) * 0.32


def pad(ms, dur):
    t = t_arr(dur)
    s = np.zeros(len(t))
    for m in ms:
        for det in (-0.08, 0.0, 0.08):
            f = note(m) * 2 ** (det / 12)
            s += 2 * (t * f % 1) - 1          # 锯齿
    s = lp(s / (len(ms) * 3), 1400, 2)
    a = np.minimum(1, t / 0.6) * np.minimum(1, (dur - t) / 0.6)
    return s * a * 0.32


# ---------------- 音效 ----------------
def sfx(kind, v=0):
    if kind == 'click':
        t = t_arr(0.05)
        return (np.sin(2 * np.pi * 2400 * t) * np.exp(-t * 160) + 0.6 * hp(rng.standard_normal(len(t)), 4000) * np.exp(-t * 300)) * 0.55
    if kind in ('key', 'thock'):
        deep = kind == 'thock'
        t = t_arr(0.18)
        f = (140 if deep else 210) + 260 * np.exp(-t * 60)
        s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * (22 if deep else 34))
        s += 0.5 * bp(rng.standard_normal(len(t)), 1500, 6000) * np.exp(-t * 220)
        return s * (0.85 if deep else 0.6)
    if kind == 'keyup':
        t = t_arr(0.05)
        return bp(rng.standard_normal(len(t)), 2000, 7000) * np.exp(-t * 260) * 0.25
    if kind in ('whoosh', 'swish'):
        dur = 0.42 if kind == 'whoosh' else 0.26
        t = t_arr(dur)
        n = rng.standard_normal(len(t))
        out = np.zeros(len(t))
        steps = 24
        for k in range(steps):           # 带通中心频率扫上去
            a, b = int(k * len(t) / steps), int((k + 1) * len(t) / steps)
            fc = 300 * (14 ** (k / steps))
            seg = bp(n[max(0, a - 400):b], fc * 0.6, min(fc * 1.6, 20000))[-(b - a):]
            out[a:b] = seg
        e = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.6
        return out * e * (0.5 if kind == 'whoosh' else 0.3)
    if kind == 'pop':
        t = t_arr(0.09)
        f = 620 + 520 * (t / 0.09)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), 0.002, 0.05, 3) * 0.28
    if kind == 'blip':
        t = t_arr(0.08)
        return np.sin(2 * np.pi * (1100 + v * 160) * t) * env(len(t), 0.002, 0.05, 4) * 0.3
    if kind == 'shutter':
        t = t_arr(0.16)
        s = bp(rng.standard_normal(len(t)), 1200, 9000) * (np.exp(-t * 90) + 0.6 * np.exp(-np.maximum(0, t - 0.06) * 120) * (t > 0.06))
        return s * 0.55
    if kind == 'ding':
        t = t_arr(0.9)
        s = np.sin(2 * np.pi * 1318.5 * t) + 0.6 * np.sin(2 * np.pi * 1975.5 * t) + 0.25 * np.sin(2 * np.pi * 2637 * t)
        return s * env(len(t), 0.003, 0.5, 5) * 0.2
    if kind == 'send':
        return np.concatenate([sfx('swish') * 0.8, np.zeros(1)])
    if kind == 'tick':
        t = t_arr(0.12)
        s = np.sin(2 * np.pi * 1800 * t) * (np.exp(-t * 200) + np.exp(-np.maximum(0, t - 0.05) * 200) * (t > 0.05))
        return s * 0.3
    if kind == 'scan':
        t = t_arr(0.6)
        f = 400 + 1400 * (t / 0.6) ** 1.5
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / 0.6) * 0.12
    if kind == 'cancel':
        t = t_arr(0.22)
        f = 820 - 520 * (t / 0.22)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), 0.003, 0.16, 2.5) * 0.3
    if kind == 'rise':
        t = t_arr(2.1)
        n = hp(rng.standard_normal(len(t)), 2500) * (t / 2.1) ** 2 * 0.12
        f = 220 + 660 * (t / 2.1) ** 2
        s = np.sin(2 * np.pi * np.cumsum(f) / SR) * (t / 2.1) ** 2 * 0.12
        return n + s
    if kind == 'shine':
        out = np.zeros(int(1.2 * SR))
        for k, m in enumerate([84, 88, 91, 96]):
            p = pluck(m, 0.9) * 0.9
            i = int(k * 0.06 * SR)
            out[i:i + len(p)] += p[: len(out) - i]
        return out
    if kind == 'impact':
        t = t_arr(1.6)
        f = 38 + 60 * np.exp(-t * 10)
        s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.4)
        s += 0.4 * lp(rng.standard_normal(len(t)), 1200) * np.exp(-t * 6)
        return s * 0.9
    if kind == 'blink':
        t = t_arr(0.06)
        return np.sin(2 * np.pi * 1500 * t) * env(len(t), 0.002, 0.03, 4) * 0.18
    return np.zeros(1)


def reverb(x, seconds=1.6, mix=0.22):
    t = t_arr(seconds)
    ir = rng.standard_normal(len(t)) * np.exp(-t * 4.2)
    ir = lp(ir, 6000)
    ir /= np.sqrt(np.sum(ir ** 2))
    wet = np.stack([fftconvolve(x[0], ir)[: x.shape[1]], fftconvolve(x[1], np.roll(ir, 97))[: x.shape[1]]])
    return x * (1 - mix) + wet * mix


def music(dur):
    n = int(dur * SR) + SR
    mus = np.zeros((2, n))
    drums = np.zeros((2, n))
    chords = [(48, [60, 64, 67, 72]), (43, [59, 62, 67, 71]), (45, [60, 64, 69, 72]), (41, [60, 65, 69, 72])]   # C G Am F
    groove_a, groove_b = 4.0, 41.5
    trust_a, trust_b = 37.0, 41.5
    # 铺底
    bar = 4 * BEAT
    k = 0
    tt = 0.0
    while tt < dur:
        root, ms = chords[(k // 1) % 4]
        L = 2 * bar
        g = 0.55 if tt < groove_a else (0.75 if tt < groove_b else 0.9)
        add(mus, pad(ms, L + 0.4), tt, g)
        tt += L
        k += 1
    # 鼓、贝斯、拨弦
    beat = 0
    while beat * BEAT < dur:
        t = beat * BEAT
        ci = int(t // (2 * bar)) % 4
        root, ms = chords[ci]
        in_groove = groove_a <= t < groove_b
        in_trust = trust_a <= t < trust_b
        if in_groove:
            if not in_trust or beat % 2 == 0:
                add(drums, kick(0.9 if not in_trust else 0.6), t)
            if t >= 10.0 and beat % 2 == 1 and not in_trust:
                add(drums, clap(), t, 0.55, 0.05)
            add(drums, hat(), t + BEAT / 2, 0.5 if not in_trust else 0.3, 0.25)
            if beat % 4 == 3:
                add(drums, hat(True), t + BEAT / 2, 0.22, -0.2)
            for e in range(2):
                add(mus, bass(root - 12 + (12 if e else 0) * 0, BEAT / 2 * 0.9), t + e * BEAT / 2, 0.9)
            if t >= 10.0:
                arp = [ms[0] + 12, ms[2] + 12, ms[1] + 12, ms[3] + 12]
                for s16 in range(4):
                    add(mus, pluck(arp[(beat * 4 + s16) % 4]), t + s16 * BEAT / 4, 0.55 if not in_trust else 0.8, 0.35 if s16 % 2 else -0.35)
        beat += 1
    # 片尾：重音后的长和弦
    add(mus, pad([48, 55, 60, 64, 67, 72], 3.2), 43.7, 1.2)
    add(mus, bass(36, 2.5), 43.7, 1.0)
    # 底鼓压缩：鼓一响，配乐让一点（侧链）
    duck = np.ones(n)
    beat = 0
    while beat * BEAT < dur:
        t = beat * BEAT
        if groove_a <= t < groove_b:
            i = int(t * SR)
            L = int(0.28 * SR)
            x = np.arange(L) / L
            duck[i:i + L] = np.minimum(duck[i:i + L], 0.45 + 0.55 * x ** 0.7)
        beat += 1
    mus = reverb(mus, 2.2, 0.28) * duck
    return mus + drums


def main(events_path, out_path):
    data = json.loads(open(events_path, encoding='utf-8').read())
    dur = data['duration'] / 1000
    mix = music(dur) * 0.42
    fx = np.zeros_like(mix)
    gains = {'click': 1.0, 'key': 1.0, 'keyup': 1.0, 'whoosh': 0.9, 'swish': 0.7, 'pop': 0.8, 'blip': 0.9, 'shutter': 1.0, 'ding': 1.0,
             'send': 1.0, 'tick': 1.0, 'scan': 1.0, 'cancel': 1.0, 'rise': 1.0, 'shine': 0.8, 'thock': 1.0, 'impact': 0.5, 'blink': 1.0}
    for e in data['events']:
        k = e['type']
        sig = sfx(k, e.get('v', 0))
        pan = {'click': 0.1, 'keyup': -0.1, 'blip': 0.2 * (e.get('v', 0) - 1.5)}.get(k, 0.0)
        add(fx, sig, e['t'] / 1000, gains.get(k, 0.8), pan)
        if k == 'send':
            add(fx, sfx('ding'), e['t'] / 1000 + 0.18, 0.8)
    fx = reverb(fx, 1.0, 0.14)
    out = mix + fx * 0.9
    # 收尾淡出 + 限幅
    n = int(dur * SR)
    out = out[:, :n]
    fade = np.ones(n)
    f0 = int((dur - 0.9) * SR)
    fade[f0:] = np.linspace(1, 0, n - f0) ** 1.5
    out *= fade
    out = np.tanh(out * 1.1) / np.tanh(1.1)
    peak = np.max(np.abs(out))
    out = out / peak * 0.84
    pcm = (out.T * 32767).astype(np.int16)
    import wave
    with wave.open(out_path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(f'写出 {out_path}：{dur:.1f}s，{len(data["events"])} 个音效')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
