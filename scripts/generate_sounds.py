#!/usr/bin/env python3
"""
Yohaku 環境音ジェネレーター
===========================

アプリのサウンドミキサーで使う 9 種類の環境音を、外部素材を使わずに一から合成します。
（雨 / 焚き火 / 波 / 森の音 / 風 / 鳥の声 / 雷 / 風鈴 / カフェ）

ポイント:
- すべての音は「円環（ループ）」として作るので、最後と最初が完全につながります。
  * ノイズは FFT 領域で色付けする → 周期信号になる
  * 揺らぎ (LFO) は長さ内で整数周期 → 周期的
  * 鳥の声などのイベントは長さで折り返して配置 → 周期的
  * リバーブは循環畳み込み → 周期的
- 出力: mobile/assets/sounds/<id>.m4a (AAC 128kbps, ステレオ, 44.1kHz)
- bell.m4a はタイマー終了のお知らせ用の短い音（ループしない）

使い方:
    python3 -m venv .venv && .venv/bin/pip install numpy scipy
    .venv/bin/python scripts/generate_sounds.py            # 全部作る
    .venv/bin/python scripts/generate_sounds.py rain fire  # 一部だけ作る

ffmpeg が必要です。
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import wave

import numpy as np
from scipy import signal

SR = 44100
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "mobile", "assets", "sounds")


# ---------------------------------------------------------------------------
# 基本ツール（すべて長さ N の周期信号として扱う）
# ---------------------------------------------------------------------------

def freqs(n: int) -> np.ndarray:
    return np.fft.rfftfreq(n, 1.0 / SR)


def shaped_noise(n: int, rng: np.random.Generator, shape) -> np.ndarray:
    """白色ノイズを周波数特性 shape(f) で色付けした周期ノイズ（RMS=1）。"""
    spec = np.fft.rfft(rng.standard_normal(n))
    f = freqs(n)
    f[0] = 1e-3
    spec *= shape(f)
    spec[0] = 0.0
    x = np.fft.irfft(spec, n)
    return x / (np.sqrt(np.mean(x ** 2)) + 1e-12)


def band(lo: float | None = None, hi: float | None = None, order: float = 2.0, tilt: float = 0.0):
    """バンドパス的な振幅特性。tilt は 1/f^tilt の傾き（0.5=ピンク, 1=ブラウン）。"""

    def shape(f):
        g = np.ones_like(f)
        if lo:
            g /= np.sqrt(1.0 + (lo / f) ** (2 * order))
        if hi:
            g /= np.sqrt(1.0 + (f / hi) ** (2 * order))
        if tilt:
            g /= (np.maximum(f, 20.0) / 1000.0) ** tilt
        return g

    return shape


def filt(x: np.ndarray, shape) -> np.ndarray:
    """周期信号に周波数特性を掛ける（循環フィルタ）。"""
    n = x.shape[0]
    f = freqs(n)
    f[0] = 1e-3
    return np.fft.irfft(np.fft.rfft(x, axis=0) * shape(f)[:, None] if x.ndim == 2 else np.fft.rfft(x) * shape(f), n, axis=0)


def smooth_random(n: int, rng: np.random.Generator, cycles: float) -> np.ndarray:
    """ゆっくり揺れる周期的な乱数カーブ（-1..1 付近）。cycles = 長さ内のおおよその揺れ回数。"""
    k = max(2, int(cycles * 2))
    spec = np.zeros(n // 2 + 1, complex)
    amps = 1.0 / np.arange(1, k + 1) ** 0.5
    spec[1:k + 1] = amps * np.exp(2j * np.pi * rng.random(k))
    x = np.fft.irfft(spec, n)
    return x / (np.max(np.abs(x)) + 1e-12)


def lfo(n: int, cycles: int, phase: float = 0.0) -> np.ndarray:
    t = np.arange(n) / n
    return np.sin(2 * np.pi * cycles * t + phase)


def stereo_noise(n, rng, shape, width=0.6):
    """左右で少しずつ違うノイズ（width=0 でモノラル, 1 で完全独立）。"""
    c = shaped_noise(n, rng, shape)
    l = shaped_noise(n, rng, shape)
    r = shaped_noise(n, rng, shape)
    a = np.sqrt(1 - width)
    b = np.sqrt(width)
    return np.stack([a * c + b * l, a * c + b * r], axis=1)


def pan_gains(pan: float):
    """pan: -1(左) .. 1(右)。等パワー。"""
    th = (pan + 1) * np.pi / 4
    return np.cos(th), np.sin(th)


def place(buf: np.ndarray, sig: np.ndarray, pos: int, pan: float = 0.0, gain: float = 1.0):
    """イベント音を pos に配置（はみ出た分は先頭へ折り返す）。"""
    n = buf.shape[0]
    m = min(len(sig), n)
    idx = (pos + np.arange(m)) % n
    gl, gr = pan_gains(pan)
    buf[idx, 0] += sig[:m] * gl * gain
    buf[idx, 1] += sig[:m] * gr * gain


def reverb(x: np.ndarray, rng, rt: float = 1.2, wet: float = 0.3, damp: float = 5000.0, pre: float = 0.012):
    """循環畳み込みリバーブ（周期性を保つ）。"""
    n = x.shape[0]
    m = int(rt * SR)
    t = np.arange(m) / SR
    out = np.empty_like(x)
    for ch in range(2):
        ir = rng.standard_normal(m) * np.exp(-6.9 * t / rt)
        ir[: int(pre * SR)] = 0.0
        # 後半ほど高域が減衰するように：単純に全体へローパス
        ir = np.fft.irfft(np.fft.rfft(ir) * band(hi=damp, order=1)(np.maximum(np.fft.rfftfreq(m, 1 / SR), 1e-3)), m)
        irp = np.zeros(n)
        irp[:m] = ir
        y = np.fft.irfft(np.fft.rfft(x[:, ch]) * np.fft.rfft(irp), n)
        y *= np.sqrt(np.mean(x[:, ch] ** 2) / (np.mean(y ** 2) + 1e-12))
        out[:, ch] = y
    return x * (1 - wet) + out * wet


def env_ad(n: int, attack: float, decay_tau: float) -> np.ndarray:
    """アタック（秒）→指数減衰（時定数 秒）のエンベロープ。"""
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    a = np.sin(a * np.pi / 2) ** 2
    return a * np.exp(-np.maximum(t - attack, 0) / decay_tau)


def sweep_sine(f, amp_env, harmonics=(1.0,), phase0=0.0):
    """瞬時周波数配列 f から正弦波を作る（倍音付き）。"""
    ph = 2 * np.pi * np.cumsum(f) / SR + phase0
    s = np.zeros_like(f)
    for i, h in enumerate(harmonics):
        s += h * np.sin((i + 1) * ph)
    return s * amp_env


def poisson_times(n: int, rng, rate_curve: np.ndarray) -> np.ndarray:
    """時間変化するレート (回/秒, 長さ n の配列) のポアソン過程。"""
    p = np.clip(rate_curve / SR, 0, 1)
    return np.nonzero(rng.random(n) < p)[0]


def jittered_times(n: int, rng, min_gap: float, max_gap: float, speed: np.ndarray | None = None) -> np.ndarray:
    """間隔が min_gap..max_gap 秒でばらつくイベント時刻（ループ一周分）。
    speed (長さ n) が大きい所ほど間隔が詰まる。"""
    t = rng.uniform(0, max_gap * SR)
    out = []
    while t < n:
        out.append(int(t))
        sp = 1.0 if speed is None else float(speed[int(t)])
        t += rng.uniform(min_gap, max_gap) * SR / max(sp, 0.2)
    return np.array(out, dtype=int)


def time_varying_bandpass(x: np.ndarray, fc: np.ndarray, q: float, block: int = 256) -> np.ndarray:
    """中心周波数が時間で変わる共振バンドパス。2 周分回して後半を使い、継ぎ目を消す。"""
    n = len(x)
    xx = np.concatenate([x, x])
    ff = np.concatenate([fc, fc])
    y = np.zeros_like(xx)
    zi = np.zeros(2)
    for s in range(0, 2 * n, block):
        e = min(s + block, 2 * n)
        f0 = float(np.clip(ff[(s + e) // 2], 30, SR / 2.5))
        b, a = signal.iirpeak(f0 / (SR / 2), q)
        y[s:e], zi = signal.lfilter(b, a, xx[s:e], zi=zi)
    return y[n:]


def finish(x: np.ndarray, target_db: float) -> np.ndarray:
    """DC/超低域カット → ラウドネス合わせ → ソフトリミッター。"""
    x = filt(x, band(lo=25, order=2))
    rms = np.sqrt(np.mean(x ** 2))
    x = x * (10 ** (target_db / 20) / (rms + 1e-12))
    k, ceil = 0.55, 0.95
    ax = np.abs(x)
    over = ax > k
    ax[over] = k + (ceil - k) * np.tanh((ax[over] - k) / (ceil - k))
    return np.sign(x) * ax


# ---------------------------------------------------------------------------
# 個々の音素材
# ---------------------------------------------------------------------------

def rain_layer(n, rng, intensity=1.0):
    """雨：サーという地の音 + 細かな粒 + 近くの雫。"""
    hiss = stereo_noise(n, rng, band(500, 9000, order=1.5, tilt=0.3), width=0.8)
    hiss *= (1 + 0.12 * smooth_random(n, rng, 6))[:, None]
    body = stereo_noise(n, rng, band(60, 400, order=2, tilt=0.6), width=0.5) * 0.45

    # 細かな粒（地面や葉に当たる無数の雨粒）
    patter = np.zeros((n, 2))
    for ch in range(2):
        imp = np.zeros(n)
        idx = poisson_times(n, rng, np.full(n, 1800.0 * intensity))
        imp[idx] = rng.lognormal(0, 0.8, len(idx)) * rng.choice([-1, 1], len(idx))
        patter[:, ch] = filt(imp, band(1500, 7000, order=2))
    patter /= np.sqrt(np.mean(patter ** 2)) + 1e-12

    # 近くの雫（ポツッ、ピチョン）
    drops = np.zeros((n, 2))
    for pos in poisson_times(n, rng, np.full(n, 4.0 * intensity)):
        dur = rng.uniform(0.012, 0.04)
        m = int(dur * 3 * SR)
        f0 = rng.uniform(1800, 4800)
        t = np.arange(m) / SR
        f = f0 * (1 + 0.6 * t / dur)
        s = sweep_sine(f, np.exp(-t / dur))
        s[: int(0.0015 * SR)] *= np.linspace(0, 1, int(0.0015 * SR))
        place(drops, s, int(pos), pan=rng.uniform(-0.9, 0.9), gain=rng.uniform(0.2, 0.7))
    drops /= np.sqrt(np.mean(drops ** 2)) + 1e-12

    return hiss * 1.0 + body + patter * 0.55 + drops * 0.18


def gen_rain(n, rng):
    x = rain_layer(n, rng)
    return reverb(x, rng, rt=0.9, wet=0.18, damp=6000)


def gen_fire(n, rng):
    """焚き火：ゴォーという炎のうねり + パチパチ + 時々パキッ。"""
    flicker = 0.6 + 0.4 * (0.5 + 0.5 * smooth_random(n, rng, 40))
    roar = stereo_noise(n, rng, band(40, 380, order=2, tilt=0.8), width=0.4) * flicker[:, None]
    hiss = stereo_noise(n, rng, band(2500, 9000, order=2), width=0.7) * (0.05 + 0.08 * flicker[:, None])

    # パチパチ（集まって起きやすいように、レートを揺らす）
    burst = np.clip(0.5 + 0.8 * smooth_random(n, rng, 60), 0, None) ** 3
    crackle = np.zeros((n, 2))
    for pos in poisson_times(n, rng, 18.0 + 70.0 * burst):
        m = int(rng.uniform(0.002, 0.012) * SR)
        t = np.arange(m) / SR
        s = rng.standard_normal(m) * np.exp(-t / (m / SR / 4))
        place(crackle, s, int(pos), pan=rng.uniform(-0.6, 0.6), gain=rng.lognormal(-1.2, 0.9))
    crackle = filt(crackle, band(1200, 9000, order=1.5))
    crackle /= np.sqrt(np.mean(crackle ** 2)) + 1e-12

    # パキッ（大きめの弾け）
    pops = np.zeros((n, 2))
    for pos in poisson_times(n, rng, np.full(n, 0.5)):
        m = int(0.15 * SR)
        t = np.arange(m) / SR
        f0 = rng.uniform(250, 900)
        s = (np.sin(2 * np.pi * f0 * t) * 0.6 + rng.standard_normal(m) * 0.8) * np.exp(-t / rng.uniform(0.008, 0.03))
        place(pops, s, int(pos), pan=rng.uniform(-0.5, 0.5), gain=rng.uniform(0.5, 1.0))
        # 弾けの直後に小さなパチパチの尾
        for k in range(rng.integers(2, 7)):
            mm = int(0.006 * SR)
            ss = rng.standard_normal(mm) * np.exp(-np.arange(mm) / (mm / 4))
            place(pops, ss, int(pos + rng.uniform(0.02, 0.35) * SR), pan=rng.uniform(-0.5, 0.5), gain=rng.uniform(0.1, 0.4))
    pops = filt(pops, band(150, 8000, order=1))
    pops /= np.sqrt(np.mean(pops ** 2)) + 1e-12

    x = roar * 1.0 + hiss + crackle * 0.55 + pops * 0.35
    return reverb(x, rng, rt=0.6, wet=0.12, damp=5000)


def gen_waves(n, rng):
    """波：寄せて砕けて、泡が引いていく。"""
    env_lo = np.zeros(n)
    env_mid = np.zeros(n)
    env_hi = np.zeros(n)
    # 長さ内に収まるよう周期をランダムに割り振る
    count = max(3, int(round(n / SR / 9.5)))
    periods = rng.uniform(0.8, 1.2, count)
    periods = periods / periods.sum() * n
    starts = np.concatenate([[0], np.cumsum(periods)[:-1]]) + rng.uniform(0, n)
    for st, per in zip(starts, periods):
        per_s = per / SR
        a = rng.uniform(0.7, 1.0)
        m = int(per * 1.6)
        t = np.arange(m) / SR
        rise = per_s * rng.uniform(0.28, 0.38)
        # 低域：うねりの盛り上がり → ゆっくり減衰
        lo = np.where(t < rise, np.sin(np.pi / 2 * t / rise) ** 2, np.exp(-(t - rise) / (per_s * 0.32)))
        # 中域：砕ける瞬間に鋭く
        mid = np.where(t < rise, (t / rise) ** 3, np.exp(-(t - rise) / (per_s * 0.18)))
        # 高域：泡が引いていくシュワシュワ（長い尾）
        hi_delay = rise * 1.05
        th = np.maximum(t - hi_delay, 0)
        hi = np.where(t < hi_delay, (t / hi_delay) ** 4 * 0.6, 0.6 + 0.4 * np.exp(-th / 0.4)) * np.exp(-th / (per_s * 0.45))
        idx = (int(st) + np.arange(m)) % n
        env_lo[idx] += a * lo
        env_mid[idx] += a * mid
        env_hi[idx] += a * hi
    rumble = stereo_noise(n, rng, band(30, 250, order=2, tilt=0.8), width=0.3)
    lo = stereo_noise(n, rng, band(80, 700, order=2, tilt=0.4), width=0.5)
    mid = stereo_noise(n, rng, band(400, 2800, order=1.5), width=0.6)
    hi = stereo_noise(n, rng, band(1500, 10000, order=1.5, tilt=0.2), width=0.85)
    # 泡のプチプチ感：高域を細かく揺らす
    fizz = 0.7 + 0.3 * np.abs(filt(rng.standard_normal(n), band(20, 120, order=2)))
    fizz /= fizz.max()
    x = (rumble * 0.25
         + lo * (0.15 + 0.85 * env_lo)[:, None]
         + mid * (0.6 * env_mid)[:, None]
         + hi * (0.05 + 0.5 * env_hi * fizz)[:, None])
    return reverb(x, rng, rt=1.4, wet=0.15, damp=4000)


def leaves_layer(n, rng, gust):
    """葉擦れ：細かく揺らしたバンドノイズ。"""
    base = stereo_noise(n, rng, band(900, 7000, order=1.5), width=0.9)
    grain = np.zeros((n, 2))
    for ch in range(2):
        g = np.abs(filt(rng.standard_normal(n), band(8, 60, order=2)))
        grain[:, ch] = g / (g.max() + 1e-12)
    return base * (0.15 + grain * 0.85) * (0.25 + 0.75 * gust)[:, None]


def brook_layer(n, rng, rate=70.0):
    """小川のせせらぎ：周波数が上がる小さな泡の音を大量に。"""
    x = np.zeros((n, 2))
    lump = np.clip(0.6 + 0.6 * smooth_random(n, rng, 30), 0.1, None)
    for pos in poisson_times(n, rng, rate * lump):
        f0 = np.exp(rng.uniform(np.log(450), np.log(2200)))
        dur = rng.uniform(0.008, 0.035)
        m = int(dur * 4 * SR)
        t = np.arange(m) / SR
        f = f0 * (1 + rng.uniform(0.5, 2.5) * t / dur * 0.5)
        s = sweep_sine(f, np.exp(-t / dur))
        s[: 40] *= np.linspace(0, 1, 40)
        place(x, s, int(pos), pan=rng.uniform(-0.7, 0.7), gain=rng.lognormal(-0.5, 0.6))
    x /= np.sqrt(np.mean(x ** 2)) + 1e-12
    flow = stereo_noise(n, rng, band(150, 2500, order=1.5, tilt=0.3), width=0.6)
    return x + flow * 0.35


# --- 鳥 -------------------------------------------------------------------

def bird_phrase(rng, kind: int) -> np.ndarray:
    """数種類の鳥のさえずりを周波数変調で作る。"""
    parts = []

    def silence(sec):
        parts.append(np.zeros(int(sec * SR)))

    def chirp(f1, f2, dur, amp=1.0, vib=0.0, vib_rate=0.0, harm=(1.0, 0.12, 0.04)):
        m = int(dur * SR)
        t = np.arange(m) / SR
        f = f1 * (f2 / f1) ** (t / dur)
        if vib:
            f = f + vib * np.sin(2 * np.pi * vib_rate * t)
        e = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 0.7
        parts.append(sweep_sine(f, e * amp, harm))

    if kind == 0:  # チュン、チュンと短い下降音の連続（スズメ風）
        base = rng.uniform(3200, 4200)
        for _ in range(rng.integers(3, 7)):
            chirp(base * rng.uniform(1.05, 1.15), base * rng.uniform(0.62, 0.75), rng.uniform(0.05, 0.08))
            silence(rng.uniform(0.07, 0.14))
    elif kind == 1:  # ヒーホー：二音の口笛（シジュウカラ風）
        hi, lo = rng.uniform(3300, 4000), rng.uniform(2300, 2900)
        for _ in range(rng.integers(2, 5)):
            chirp(hi, hi * 0.97, 0.16, harm=(1.0, 0.05))
            silence(0.04)
            chirp(lo * 1.02, lo, 0.2, harm=(1.0, 0.05))
            silence(rng.uniform(0.12, 0.2))
    elif kind == 2:  # ホーホケキョ風：長い伸ばしから装飾音
        f = rng.uniform(1100, 1400)
        chirp(f * 0.9, f, 0.7, harm=(1.0, 0.2, 0.05))
        silence(0.12)
        chirp(f * 1.8, f * 2.6, 0.12)
        chirp(f * 2.6, f * 1.6, 0.18)
        chirp(f * 2.2, f * 1.9, 0.35, vib=60, vib_rate=18)
    elif kind == 3:  # トリル：高速の連続音
        f = rng.uniform(4200, 5600)
        for _ in range(rng.integers(12, 26)):
            chirp(f * 0.8, f * 1.05, 0.025, amp=0.8)
            silence(0.018)
    else:  # さえずり：ビブラートの効いた不規則な旋律
        for _ in range(rng.integers(4, 9)):
            f1 = rng.uniform(2200, 5200)
            chirp(f1, f1 * rng.uniform(0.7, 1.4), rng.uniform(0.04, 0.15), vib=rng.uniform(50, 300), vib_rate=rng.uniform(20, 60))
            silence(rng.uniform(0.01, 0.08))
    return np.concatenate(parts)


def birds_layer(n, rng, density=1.0, distance=0.0):
    x = np.zeros((n, 2))
    n_birds = 5
    for b in range(n_birds):
        kind = b % 5
        pan = rng.uniform(-0.85, 0.85)
        dist = np.clip(distance + rng.uniform(0, 0.6), 0, 1)
        gain = (1.0 - 0.75 * dist) * rng.uniform(0.6, 1.0)
        # 鳥ごとに鳴く間隔を揺らす（長い沈黙が出ないよう上限付き）
        mean_gap = rng.uniform(6.0, 10.0) / density
        for pos in jittered_times(n, rng, mean_gap * 0.4, mean_gap * 1.6):
            ph = bird_phrase(rng, kind)
            if dist > 0.3:  # 遠い鳥は高域が落ちる
                ph = filt(ph, band(hi=6000 - 3500 * dist, order=1))
            place(x, ph, int(pos), pan=pan, gain=gain)
    return x


def gen_birds(n, rng):
    gust = 0.5 + 0.5 * smooth_random(n, rng, 6)
    bed = leaves_layer(n, rng, gust) * 0.08 + stereo_noise(n, rng, band(100, 1500, order=1, tilt=0.5), width=0.6) * 0.03
    x = birds_layer(n, rng, density=1.0, distance=0.0)
    x = reverb(x, rng, rt=1.6, wet=0.35, damp=7000)
    return x + bed


def gen_forest(n, rng):
    gust = np.clip(0.55 + 0.45 * smooth_random(n, rng, 7), 0, 1)
    leaves = leaves_layer(n, rng, gust)
    brook = brook_layer(n, rng, rate=55.0)
    birds = birds_layer(n, rng, density=0.6, distance=0.45)
    x = leaves * 0.45 + brook * 0.55 + birds * 0.35
    return reverb(x, rng, rt=1.8, wet=0.22, damp=5000)


def gen_wind(n, rng):
    """風：うなりの高さが変わる共振音 + 低いゴォー + 突風。"""
    gust = np.clip(0.5 + 0.5 * smooth_random(n, rng, 8), 0, 1) ** 1.4
    gust = 0.15 + 0.85 * gust
    rumble = stereo_noise(n, rng, band(30, 300, order=2, tilt=0.8), width=0.4) * (0.2 + 0.8 * gust)[:, None]
    howl = np.zeros((n, 2))
    for ch, q in ((0, 6.0), (1, 5.0)):
        src = shaped_noise(n, rng, band(100, 3000, order=1))
        fc = 260 + 520 * gust * (1 + 0.04 * ch) + 30 * smooth_random(n, rng, 20)
        y = time_varying_bandpass(src, fc, q)
        howl[:, ch] = y / (np.sqrt(np.mean(y ** 2)) + 1e-12)
    howl *= (gust ** 1.5)[:, None]
    air = stereo_noise(n, rng, band(800, 8000, order=1.5, tilt=0.3), width=0.9) * (0.1 + 0.6 * gust ** 2)[:, None]
    x = rumble * 1.0 + howl * 0.32 + air * 0.35
    return reverb(x, rng, rt=1.2, wet=0.15, damp=4000)


def thunder_event(rng, dur: float, distance: float) -> np.ndarray:
    m = int(dur * SR)
    t = np.arange(m) / SR
    fc = 420 - 280 * distance
    src = shaped_noise(m + 1, rng, band(20, fc, order=2, tilt=0.9))[:m]
    sub = shaped_noise(m + 1, rng, band(18, 70, order=2))[:m]
    # ゴロゴロと何度もうねる包絡
    env = np.zeros(m)
    for _ in range(rng.integers(4, 9)):
        c = rng.uniform(0.02, 0.6) * dur
        w = rng.uniform(0.15, 0.6)
        env += rng.uniform(0.4, 1.0) * np.exp(-0.5 * ((t - c) / w) ** 2) * (1 - c / dur) ** 1.5
    env += env_ad(m, 0.05 + 0.4 * distance, dur * 0.3)
    flutter = 0.6 + 0.4 * np.abs(shaped_noise(m + 1, rng, band(3, 18, order=2))[:m])
    env = env * flutter
    env /= env.max()
    out = (src + 0.5 * sub) * env
    out *= np.minimum(1, (dur - t) / 0.8)  # 終わりはなめらかに
    if distance < 0.35:  # 近い雷はバリッという破裂音
        cm = int(0.4 * SR)
        ct = np.arange(cm) / SR
        crack = shaped_noise(cm + 1, rng, band(200, 6000, order=1))[:cm] * np.exp(-ct / 0.07)
        out[:cm] += crack * 0.8
    return out


def gen_thunder(n, rng):
    rain = rain_layer(n, rng, intensity=0.8) * 0.05
    x = np.zeros((n, 2))
    events = [(0.08, 7.5, 0.75), (0.42, 9.0, 0.3), (0.72, 6.5, 0.6)]
    for frac, dur, dist in events:
        ev = thunder_event(rng, dur, dist)
        pos = int((frac + rng.uniform(-0.03, 0.03)) * n)
        place(x, ev, pos, pan=rng.uniform(-0.5, 0.5), gain=1.0 - 0.45 * dist)
    x = reverb(x, rng, rt=2.5, wet=0.35, damp=2500)
    return x + rain


def furin_strike(rng, f0: float, vel: float) -> np.ndarray:
    """風鈴の一打：非整数倍音 + わずかなうなり + 打撃音。"""
    m = int(3.5 * SR)
    t = np.arange(m) / SR
    ratios = [1.0, 2.32, 4.25, 6.63, 9.4]
    amps = [1.0, 0.55, 0.3, 0.16, 0.07]
    taus = [1.3, 0.75, 0.38, 0.2, 0.1]
    s = np.zeros(m)
    for r, a, tau in zip(ratios, amps, taus):
        a *= rng.uniform(0.7, 1.3)
        f = f0 * r
        det = f * rng.uniform(0.0004, 0.0012)
        ph = rng.uniform(0, 2 * np.pi)
        s += a * 0.5 * (np.sin(2 * np.pi * f * t + ph) + np.sin(2 * np.pi * (f + det) * t + ph)) * np.exp(-t / (tau * (0.7 + 0.5 * vel)))
    click = int(0.004 * SR)
    s[:click] += rng.standard_normal(click) * np.exp(-np.arange(click) / 30) * 0.3
    s[:64] *= np.linspace(0, 1, 64)
    return s * vel


def gen_chime(n, rng):
    gust = np.clip(0.5 + 0.6 * smooth_random(n, rng, 6), 0, 1)
    breeze = stereo_noise(n, rng, band(200, 3000, order=1, tilt=0.4), width=0.8) * (0.02 + 0.05 * gust)[:, None]
    x = np.zeros((n, 2))
    bells = [(rng.uniform(2450, 2650), -0.25), (rng.uniform(3150, 3400), 0.3)]
    for f0, pan in bells:
        for pos in jittered_times(n, rng, 3.0, 11.0, speed=0.5 + gust):  # 風が強いと間隔が詰まる
            k = rng.integers(1, 5)  # ひと吹きで数回鳴る
            p = int(pos)
            for _ in range(k):
                place(x, furin_strike(rng, f0, rng.uniform(0.35, 1.0)), p, pan=pan + rng.uniform(-0.05, 0.05))
                p += int(rng.uniform(0.18, 0.5) * SR)
    x = reverb(x, rng, rt=1.8, wet=0.3, damp=8000)
    return x + breeze


def gen_bell(n, rng):
    """タイマー終了のお知らせ用：風鈴が 3 回鳴る短い音（ループしない）。"""
    x = np.zeros((n, 2))
    f0 = 2580.0
    for i, (t, vel) in enumerate(((0.05, 1.0), (0.55, 0.7), (1.15, 0.85))):
        place(x, furin_strike(rng, f0 * (1.0 if i != 1 else 1.26), vel), int(t * SR), pan=(-0.2, 0.25, 0.0)[i])
    x = reverb(x, rng, rt=1.6, wet=0.28, damp=8000)
    t = np.arange(n) / SR
    return x * np.minimum(1, (n / SR - t) / 1.0)[:, None]  # 末尾は無音へ


# --- カフェ -------------------------------------------------------------

VOWELS = {
    "a": (800, 1200, 2500),
    "i": (300, 2300, 3000),
    "u": (350, 1300, 2400),
    "e": (500, 1900, 2600),
    "o": (500, 850, 2500),
}


def voice_track(n, rng, female: bool):
    """意味のない「話し声」を作る（遠くのざわめき用）。"""
    y = np.zeros(n)
    f0_base = rng.uniform(190, 250) if female else rng.uniform(95, 140)
    scale = 1.15 if female else 1.0
    pos = int(rng.uniform(0, n))
    total = 0
    while total < n:
        n_syl = rng.integers(4, 16)
        for i in range(n_syl):
            dur = rng.uniform(0.11, 0.2)
            m = int(dur * SR)
            t = np.arange(m) / SR
            decl = 1.12 - 0.25 * i / max(n_syl - 1, 1)
            f0 = f0_base * decl * rng.uniform(0.93, 1.08) * (1 + 0.04 * np.sin(2 * np.pi * t / dur))
            ph = np.cumsum(f0) / SR
            src = (ph % 1.0) - 0.5
            src = signal.lfilter([1.0], [1.0, -0.92], src)  # 声帯音らしい傾き
            src += rng.standard_normal(m) * 0.05
            vowel = VOWELS[rng.choice(list(VOWELS))]
            out = np.zeros(m)
            for fi, bw in zip(vowel, (90, 110, 160)):
                fi *= scale
                b, a = signal.iirpeak(min(fi, SR / 2.2) / (SR / 2), fi / bw)
                out += signal.lfilter(b, a, src)
            if rng.random() < 0.5:  # 子音っぽいノイズ
                c = int(0.025 * SR)
                out[:c] += filt(rng.standard_normal(c), band(2000, 7000, order=1)) * 0.15
            env = np.minimum(1, t / 0.02) * np.minimum(1, (dur - t) / 0.04)
            seg = out * env * rng.uniform(0.6, 1.0)
            idx = (pos + np.arange(m)) % n
            y[idx] += seg
            pos += m
            total += m
        gap = int(rng.uniform(0.3, 2.2) * SR)
        pos += gap
        total += gap
    return y / (np.sqrt(np.mean(y ** 2)) + 1e-12)


def clink(rng, f0: float) -> np.ndarray:
    m = int(0.6 * SR)
    t = np.arange(m) / SR
    s = np.zeros(m)
    for r, a, tau in ((1.0, 1.0, 0.22), (2.63, 0.5, 0.12), (4.1, 0.3, 0.06), (5.9, 0.15, 0.04)):
        s += a * np.sin(2 * np.pi * f0 * r * t + rng.uniform(0, 6.28)) * np.exp(-t / tau)
    s[:32] *= np.linspace(0, 1, 32)
    return s


def gen_cafe(n, rng):
    x = np.zeros((n, 2))
    for v in range(14):
        tr = voice_track(n, rng, female=bool(v % 2))
        dist = rng.uniform(0.3, 1.0)
        tr = filt(tr, band(150, 3800 - 1800 * dist, order=1.5))
        gl, gr = pan_gains(rng.uniform(-0.8, 0.8))
        g = 0.35 + 0.65 * (1 - dist)
        x[:, 0] += tr * gl * g
        x[:, 1] += tr * gr * g
    x /= np.sqrt(np.mean(x ** 2)) + 1e-12

    # 食器の音（スプーンでかき混ぜる、カップを置く）
    dishes = np.zeros((n, 2))
    for pos in poisson_times(n, rng, np.full(n, 0.35)):
        f0 = rng.uniform(1900, 3400)
        p = int(pos)
        pan = rng.uniform(-0.8, 0.8)
        dist_gain = rng.uniform(0.25, 0.8)
        if rng.random() < 0.5:  # かき混ぜ：チン、チン、チン
            for _ in range(rng.integers(2, 6)):
                place(dishes, clink(rng, f0 * rng.uniform(0.98, 1.02)), p, pan, gain=dist_gain * rng.uniform(0.4, 1.0))
                p += int(rng.uniform(0.12, 0.2) * SR)
        else:  # カップを置く：コトッ
            m = int(0.08 * SR)
            tt = np.arange(m) / SR
            thump = filt(rng.standard_normal(m), band(200, 1500, order=1)) * np.exp(-tt / 0.012)
            place(dishes, thump * 0.8, p, pan, gain=dist_gain)
            place(dishes, clink(rng, rng.uniform(1100, 1600)) * 0.35, p, pan, gain=dist_gain)
    dishes /= np.sqrt(np.mean(dishes ** 2)) + 1e-12

    # エスプレッソマシンのスチーム（ループ内で 1 回）
    steam = np.zeros((n, 2))
    m = int(5.0 * SR)
    tt = np.arange(m) / SR
    env = np.minimum(1, tt / 0.3) * np.minimum(1, (5.0 - tt) / 0.6) * (0.8 + 0.2 * np.sin(2 * np.pi * 0.7 * tt))
    st = filt(rng.standard_normal(m), band(2500, 9000, order=1.5)) * env
    place(steam, st, int(rng.uniform(0, n)), pan=rng.uniform(-0.6, 0.6))
    steam /= np.sqrt(np.mean(steam ** 2)) + 1e-12

    room = stereo_noise(n, rng, band(40, 600, order=1, tilt=0.6), width=0.5)
    mix = x * 0.6 + dishes * 0.18 + steam * 0.05 + room * 0.12
    return reverb(mix, rng, rt=1.0, wet=0.4, damp=4500)


# ---------------------------------------------------------------------------

SOUNDS = {
    # id: (生成関数, ループ長(秒), 目標ラウドネス dBFS RMS)
    "rain": (gen_rain, 48, -21.0),
    "fire": (gen_fire, 48, -21.0),
    "waves": (gen_waves, 57, -21.0),
    "forest": (gen_forest, 48, -22.0),
    "wind": (gen_wind, 48, -21.0),
    "birds": (gen_birds, 60, -25.0),
    "thunder": (gen_thunder, 84, -21.0),
    "chime": (gen_chime, 60, -27.0),
    "cafe": (gen_cafe, 60, -22.0),
    # ループではない効果音
    "bell": (gen_bell, 6, -20.0),
}


def write_wav(path: str, x: np.ndarray):
    data = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def main(names):
    os.makedirs(OUT_DIR, exist_ok=True)
    for i, name in enumerate(names):
        fn, sec, target = SOUNDS[name]
        rng = np.random.default_rng(4423 + 101 * list(SOUNDS).index(name))
        # AAC は 1024 サンプル単位で符号化されるので、ループ長をその倍数にそろえて
        # 末尾にすき間（パディング）ができないようにする
        n = int(round(sec * SR / 1024)) * 1024
        x = finish(fn(n, rng), target)
        with tempfile.TemporaryDirectory() as td:
            wav = os.path.join(td, f"{name}.wav")
            write_wav(wav, x)
            out = os.path.join(OUT_DIR, f"{name}.m4a")
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", wav, "-c:a", "aac", "-b:a", "128k",
                 "-movflags", "+faststart",
                 # 映像用の既定値 (1000) だと編集リストの長さがミリ秒に丸められ、
                 # iOS で読み込んだときにループ長が数サンプルずれるので、サンプル単位にする
                 "-movie_timescale", str(SR), out],
                check=True,
            )
        peak = np.max(np.abs(x))
        print(f"[{i + 1}/{len(names)}] {name:8s} {sec:3d}s  peak={peak:.2f}  -> {os.path.relpath(out, ROOT)}")


if __name__ == "__main__":
    args = sys.argv[1:] or list(SOUNDS)
    unknown = [a for a in args if a not in SOUNDS]
    if unknown:
        sys.exit(f"unknown sound(s): {unknown}. choose from {list(SOUNDS)}")
    main(args)
