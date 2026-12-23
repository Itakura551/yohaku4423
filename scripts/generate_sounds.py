#!/usr/bin/env python3
"""
Yohaku 環境音ジェネレーター
===========================

アプリのサウンドミキサーで使う 60 種類の環境音を、外部素材を使わずに一から合成します。
（自然 / ノイズ / 癒し / くらし。一覧は下の SOUNDS を参照）

ポイント:
- すべての音は「円環（ループ）」として作るので、最後と最初が完全につながります。
  * ノイズは FFT 領域で色付けする → 周期信号になる
  * 揺らぎ (LFO) は長さ内で整数周期 → 周期的
  * 鳥の声などのイベントは長さで折り返して配置 → 周期的
  * リバーブは循環畳み込み → 周期的
- 出力: mobile/assets/sounds/<id>.m4a (AAC 128kbps, ステレオ, 44.1kHz)
  同じものを ios/Yohaku/Resources/Sounds/ にもコピーする
- bell.m4a はタイマー終了のお知らせ用の短い音（ループしない）

使い方:
    python3 -m venv .venv && .venv/bin/pip install numpy scipy
    .venv/bin/python scripts/generate_sounds.py            # 全部作る
    .venv/bin/python scripts/generate_sounds.py rain fire  # 一部だけ作る

ffmpeg が必要です。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import wave
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy import signal

SR = 44100
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "mobile", "assets", "sounds")
IOS_DIR = os.path.join(ROOT, "ios", "Yohaku", "Resources", "Sounds")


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


def k_weight(f):
    """人の耳の感じ方に合わせた重み付け（ITU-R BS.1770 の K 特性の近似）。"""
    return band(lo=38, order=2)(f) * (1 + 0.585 * f ** 2 / (f ** 2 + 1500.0 ** 2))


def loudness(x: np.ndarray) -> float:
    """耳で感じる大きさ（LUFS）。鳴っていない部分は計算に入れない（BS.1770 のゲート付き）。"""
    p = np.sum(filt(x, k_weight) ** 2, axis=1)
    cell = SR // 10
    p = p[: len(p) // cell * cell].reshape(-1, cell).mean(axis=1)
    p = (p + np.roll(p, 1) + np.roll(p, 2) + np.roll(p, 3)) / 4  # 0.4 秒ごとの平均
    p = p[p > 0.1 * np.mean(p)]
    return 10 * np.log10(np.mean(p) + 1e-12) - 0.691


def quiet_start(x: np.ndarray) -> np.ndarray:
    """ループの先頭を、いちばん静かで波形が 0 に近い位置に合わせる。
    AAC に圧縮するとつなぎ目にわずかな段差が出るので、それを聞こえなくするため。"""
    n, w = x.shape[0], int(0.05 * SR)
    p = np.cumsum(np.sum(np.concatenate([x, x[: 2 * w]]) ** 2, axis=1))
    c = int(np.argmin(p[2 * w:] - p[:-2 * w])) + w
    idx = (c + np.arange(-w // 2, w // 2)) % n
    return np.roll(x, -int(idx[np.argmin(np.sum(np.abs(x[idx]), axis=1))]), axis=0)


def finish(x: np.ndarray, target_db: float, weighted: bool = False) -> np.ndarray:
    """DC/超低域カット → ラウドネス合わせ → ソフトリミッター。"""
    if not np.isfinite(x).all():
        raise ValueError("音の計算結果に不正な値 (NaN) が含まれています")
    x = filt(x, band(lo=25, order=2))
    if weighted:
        x = quiet_start(x)
        x = x * 10 ** ((target_db - loudness(x)) / 20)
    else:
        x = x * (10 ** (target_db / 20) / (np.sqrt(np.mean(x ** 2)) + 1e-12))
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


# ===========================================================================
# 追加の音（ノイズ・癒し・自然・くらし）
# ===========================================================================

def norm(x: np.ndarray) -> np.ndarray:
    """RMS を 1 にそろえる。"""
    return x / (np.sqrt(np.mean(x ** 2)) + 1e-12)


def hz(midi: float) -> float:
    """MIDI ノート番号 → 周波数（69 = 440Hz）。"""
    return 440.0 * 2 ** ((midi - 69) / 12)


def loop_tone(n: int, f: float, phase: float = 0.0) -> np.ndarray:
    """長さ n でちょうど整数回振動する正弦波（つなぎ目が出ない）。"""
    k = max(1, int(round(f * n / SR)))
    return np.sin(2 * np.pi * k * np.arange(n) / n + phase)


def swell(n: int, rng, cycles: float, lo: float = 0.0, hi: float = 1.0) -> np.ndarray:
    """lo..hi の間をゆっくり行き来するカーブ。"""
    return lo + (hi - lo) * np.clip(0.5 + 0.5 * smooth_random(n, rng, cycles), 0, 1)


def modal(rng, f0: float, dur: float, ratios, amps, taus, beat: float = 0.0, attack: float = 0.002) -> np.ndarray:
    """鐘・木・ガラスなど、減衰する部分音の重ね合わせ。beat はうなりの速さ（Hz）。"""
    m = int(dur * SR)
    t = np.arange(m) / SR
    s = np.zeros(m)
    for r, a, tau in zip(ratios, amps, taus):
        f = f0 * r
        if f > SR * 0.45:
            continue
        ph = rng.uniform(0, 2 * np.pi)
        w = np.sin(2 * np.pi * f * t + ph)
        if beat:
            w = 0.5 * (w + np.sin(2 * np.pi * (f + beat * rng.uniform(0.7, 1.3)) * t + ph))
        s += a * w * np.exp(-t / tau)
    k = max(8, int(attack * SR))
    s[:k] *= np.sin(np.linspace(0, np.pi / 2, k)) ** 2
    e = min(m, int(0.05 * SR))
    s[-e:] *= np.linspace(1, 0, e)
    return s


def grain(rng, dur: float, lo: float, hi: float, tau: float, order: float = 1.5) -> np.ndarray:
    """短いノイズの粒（コツッ・カサッなど）。"""
    m = max(16, int(dur * SR))
    s = filt(rng.standard_normal(m), band(lo, hi, order=order)) * np.exp(-np.arange(m) / SR / tau)
    k = min(24, m // 4)
    s[:k] *= np.linspace(0, 1, k)
    s[-k:] *= np.linspace(1, 0, k)
    return s


def bubble(rng, f0: float, dur: float, rise: float = 1.0) -> np.ndarray:
    """水の泡・しずく：だんだん高くなる短い正弦波。"""
    m = int(dur * 5 * SR)
    t = np.arange(m) / SR
    s = sweep_sine(f0 * (1 + rise * t / (dur * 5)), np.exp(-t / dur))
    s[:40] *= np.linspace(0, 1, 40)
    s[-40:] *= np.linspace(1, 0, 40)
    return s


def pluck(rng, f: float, dur: float, bright: float = 0.5, sustain: float = 0.996) -> np.ndarray:
    """弦をはじく音（カープラス・ストロング法）。"""
    m = int(dur * SR)
    d = SR / f
    k = int(d) - 1
    fr = d - int(d)
    s = 0.25 * (1 - bright)
    taps = np.convolve([s, 1 - 2 * s, s], [1 - fr, fr]) * sustain
    a = np.zeros(k + 4)
    a[0] = 1.0
    a[k:k + 4] -= taps
    burst = np.zeros(m)
    b = int(d)
    burst[:b] = filt(rng.standard_normal(b), band(hi=1500 + 6000 * bright, order=1))
    y = signal.lfilter([1.0], a, burst)
    y -= np.mean(y)
    y /= np.max(np.abs(y)) + 1e-12
    e = int(0.1 * SR)
    y[-e:] *= np.linspace(1, 0, e)
    y[:24] *= np.linspace(0, 1, 24)
    return y


def felt_piano(rng, midi: float, vel: float, dur: float = 7.0) -> np.ndarray:
    """フェルトをかませたような、やわらかいピアノ。"""
    f0 = hz(midi)
    m = int(dur * SR)
    t = np.arange(m) / SR
    s = np.zeros(m)
    inh = 0.00035 * 2 ** ((midi - 60) / 14)
    base = 2.6 * (261.6 / f0) ** 0.45
    for k in range(1, 14):
        fk = k * f0 * np.sqrt(1 + inh * k * k)
        if fk > 6500:
            break
        a = np.exp(-(k - 1) * (0.95 - 0.35 * vel)) * (0.6 if k % 7 == 0 else 1.0)
        ph = rng.uniform(0, 6.28)
        w = np.sin(2 * np.pi * fk * t + ph) + 0.8 * np.sin(2 * np.pi * fk * 1.0005 * t + ph + 0.4)
        s += a * w * np.exp(-t / (base / (1 + 0.4 * (k - 1))))
    k = int(0.006 * SR)
    s[:k] *= np.sin(np.linspace(0, np.pi / 2, k)) ** 2
    th = grain(rng, 0.06, 80, 500, 0.015) * 0.25
    s[: len(th)] += th
    e = int(0.6 * SR)
    s[-e:] *= np.linspace(1, 0, e)
    return s * vel


def beats(n: int, count: int) -> np.ndarray:
    """ループを count 等分した拍の位置。打音がつなぎ目に重ならないよう、少し後ろにずらす。"""
    return (np.arange(count) * n / count + 0.25 * SR).astype(int)


def night_bed(n, rng, level: float = 1.0) -> np.ndarray:
    """夜の空気：低い風と、遠くのかすかな虫。"""
    air = stereo_noise(n, rng, band(60, 700, order=1, tilt=0.6), width=0.6) * swell(n, rng, 5, 0.5, 1.0)[:, None]
    x = air * 0.5
    for f, r, pan in ((5200, 31, -0.7), (6100, 38, 0.65), (4700, 27, 0.1)):
        am = np.clip(loop_tone(n, r), 0, None) ** 1.5 * swell(n, rng, 6, 0.1, 1.0)
        gl, gr = pan_gains(pan)
        s = loop_tone(n, f) * am * 0.12
        x += np.stack([s * gl, s * gr], axis=1)
    return x * level


# --- ノイズ ----------------------------------------------------------------

def gen_white(n, rng):
    return stereo_noise(n, rng, band(20, 17000, order=2), width=1.0)


def gen_pink(n, rng):
    return stereo_noise(n, rng, band(20, 16000, order=2, tilt=0.5), width=0.9)


def gen_brown(n, rng):
    return stereo_noise(n, rng, band(35, 12000, order=1.5, tilt=1.0), width=0.7)


def gen_green(n, rng):
    """自然の音に多い 500Hz 付近をふくらませたノイズ。"""
    return stereo_noise(n, rng, band(320, 780, order=1.2), width=0.8)


def gen_deep(n, rng):
    """体に響く低いノイズ。ゆっくり息をするように揺れる。"""
    low = stereo_noise(n, rng, band(30, 170, order=1.3, tilt=0.4), width=0.4)
    air = stereo_noise(n, rng, band(150, 700, order=1.5, tilt=0.8), width=0.8)
    return (low + air * 0.35) * swell(n, rng, 4, 0.75, 1.0)[:, None]


def gen_yuragi(n, rng):
    """ゆらぎノイズ：暗い音と明るい音の間を、波のように行き来する。"""
    g = swell(n, rng, 6)
    dark = stereo_noise(n, rng, band(40, 600, order=1, tilt=0.6), width=0.6)
    bright = stereo_noise(n, rng, band(400, 9000, order=1, tilt=0.5), width=1.0)
    return dark * (0.6 + 0.4 * g)[:, None] + bright * (0.08 + 0.75 * g ** 1.6)[:, None]


# --- 癒し ------------------------------------------------------------------

def gen_bowl(n, rng):
    """シンギングボウル：長くうなる倍音。"""
    x = np.zeros((n, 2))
    base = (196.0, 261.6, 293.7, 392.0)
    order = (0, 2, 1, 0, 3, 1)
    for pos, k in zip(beats(n, len(order)), order):
        s = modal(rng, base[k], 20.0, (1, 2.71, 5.02, 7.9), (1, 0.45, 0.16, 0.05), (7.5, 4.5, 2.2, 1.0), beat=0.7, attack=0.03)
        place(x, s, int(pos + rng.uniform(0, 0.8) * SR), pan=(-0.35, 0.3, 0.1, -0.1)[k], gain=(1, 0.8, 0.75, 0.5)[k])
    hum = (loop_tone(n, 98) + 0.5 * loop_tone(n, 98.4) + 0.3 * loop_tone(n, 196.2)) * swell(n, rng, 4, 0.3, 1.0) * 0.12
    return reverb(x + hum[:, None], rng, rt=4.0, wet=0.35, damp=5000)


def gen_meditation(n, rng):
    """瞑想：弦のように倍音がきらめく持続音。"""
    x = np.zeros((n, 2))
    for root, g in ((68.0, 0.7), (136.1, 1.0), (204.2, 0.5), (272.2, 0.4)):
        for k in range(1, 15):
            f = root * k
            if f > 4500:
                break
            a = g / k ** 1.25 * swell(n, rng, rng.integers(3, 9), 0.15, 1.0)
            gl, gr = pan_gains(rng.uniform(-0.7, 0.7))
            s = loop_tone(n, f * rng.uniform(0.9995, 1.0005), rng.uniform(0, 6.28)) * a
            x[:, 0] += s * gl
            x[:, 1] += s * gr
    return reverb(x, rng, rt=3.0, wet=0.35, damp=3500)


def warm_voice(rng, f: float, dur: float, attack: float, release: float, dark: float = 1.7) -> np.ndarray:
    """やわらかいシンセの 1 音（わずかにずれた 3 つの音を重ねる）。戻り値はステレオ。"""
    m = int(dur * SR)
    t = np.arange(m) / SR
    env = np.sin(np.clip(t / attack, 0, 1) * np.pi / 2) ** 2 * np.sin(np.clip((dur - t) / release, 0, 1) * np.pi / 2) ** 2
    out = np.zeros((m, 2))
    for det, pan in ((-0.0013, -0.6), (0.0, 0.0), (0.0014, 0.6)):
        s = np.zeros(m)
        for k in range(1, 8):
            fk = f * (1 + det) * k
            if fk > 5000:
                break
            s += np.sin(2 * np.pi * fk * t + rng.uniform(0, 6.28)) / k ** dark
        gl, gr = pan_gains(pan)
        out[:, 0] += s * gl
        out[:, 1] += s * gr
    return out * env[:, None]


def add_stereo(buf, sig, pos, gain=1.0):
    n = buf.shape[0]
    buf[(pos + np.arange(len(sig))) % n] += sig * gain


def gen_dream(n, rng):
    """夢ごこち：ゆっくり移り変わるやわらかい和音。"""
    x = np.zeros((n, 2))
    chords = ((41, 48, 57, 60, 64, 67), (43, 50, 57, 59, 62, 64), (45, 52, 59, 60, 64, 67), (48, 55, 59, 62, 64, 67))
    step = n / len(chords)
    for i, ch in enumerate(chords):
        for j, m in enumerate(ch):
            v = warm_voice(rng, hz(m), step / SR + 6.0, 5.0, 6.0)
            add_stereo(x, v, int(i * step + rng.uniform(0, 0.8) * SR), gain=(0.9, 0.7, 0.55, 0.5, 0.45, 0.35)[j])
    air = stereo_noise(n, rng, band(1500, 7000, order=1), width=1.0) * swell(n, rng, 5, 0.0, 1.0)[:, None] * 0.05
    return reverb(norm(x) + air, rng, rt=4.0, wet=0.45, damp=4000)


def gen_space(n, rng):
    """宇宙：深いうなりと、遠くで光るような音。"""
    rumble = stereo_noise(n, rng, band(28, 160, order=1.5, tilt=0.6), width=0.5) * swell(n, rng, 4, 0.5, 1.0)[:, None]
    sweep = np.zeros((n, 2))
    for ch in range(2):
        fc = 280 * 2 ** (1.7 * swell(n, rng, 4))
        sweep[:, ch] = norm(time_varying_bandpass(shaped_noise(n, rng, band(100, 4000, order=1)), fc, 22.0))
    tones = np.zeros((n, 2))
    for f in (55, 82.4, 110, 164.8, 246.9, 329.6):
        gl, gr = pan_gains(rng.uniform(-0.7, 0.7))
        s = loop_tone(n, f, rng.uniform(0, 6.28)) * swell(n, rng, 3, 0.0, 1.0) * (110 / f) ** 0.5
        tones += np.stack([s * gl, s * gr], axis=1)
    stars = np.zeros((n, 2))
    for pos in jittered_times(n, rng, 1.2, 4.5):
        f = hz(rng.choice((81, 83, 88, 90, 93, 95, 100)))
        place(stars, modal(rng, f, 3.0, (1, 2.01), (1, 0.2), (0.9, 0.4), beat=0.8, attack=0.05), int(pos), pan=rng.uniform(-0.9, 0.9), gain=rng.uniform(0.2, 0.8))
    x = norm(rumble) * 0.8 + sweep * 0.25 + norm(tones) * 0.55 + norm(stars) * 0.16
    return reverb(x, rng, rt=5.0, wet=0.5, damp=4500)


def heart_beat(rng, deep: float = 1.0) -> np.ndarray:
    """ドッ、クン。"""
    m = int(0.7 * SR)
    t = np.arange(m) / SR
    s = np.zeros(m)
    for at, f1, f2, tau, a in ((0.0, 95, 46, 0.075, 1.0), (0.29, 120, 62, 0.05, 0.7)):
        k = int(at * SR)
        tt = t[: m - k]
        f = (f2 + (f1 - f2) * np.exp(-tt / 0.03)) * deep
        w = sweep_sine(f, np.exp(-tt / tau), (1.0, 0.45, 0.2))
        w[:90] *= np.sin(np.linspace(0, np.pi / 2, 90)) ** 2
        s[k:] += a * w
        g = grain(rng, 0.09, 70, 320, 0.03) * 0.35 * a
        s[k:k + len(g)] += g
    return np.tanh(s * 1.3)


def gen_heart(n, rng):
    x = np.zeros((n, 2))
    for pos in beats(n, 30):
        place(x, heart_beat(rng), int(pos + rng.uniform(-0.008, 0.008) * SR), gain=rng.uniform(0.92, 1.0))
    bed = stereo_noise(n, rng, band(40, 260, order=1.5, tilt=0.5), width=0.4)
    return reverb(norm(x) + bed * 0.06, rng, rt=0.5, wet=0.12, damp=700)


def gen_womb(n, rng):
    """胎内音：血流のザーッという音と、くぐもった鼓動。"""
    count = 48
    x = np.zeros((n, 2))
    pulse = np.zeros(n)
    per = n / count
    t = np.arange(int(per * 1.5)) / SR
    env = np.sin(np.clip(t / 0.16, 0, 1) * np.pi / 2) ** 2 * np.exp(-np.maximum(t - 0.16, 0) / 0.2)
    for pos in beats(n, count):
        pulse[(pos + np.arange(len(env))) % n] += env * rng.uniform(0.85, 1.0)
        place(x, heart_beat(rng, 0.85), int(pos), gain=0.8)
    flow = stereo_noise(n, rng, band(60, 480, order=1.5, tilt=0.4), width=0.5)
    body = stereo_noise(n, rng, band(30, 220, order=1.5, tilt=0.6), width=0.4)
    x = filt(norm(x), band(hi=420, order=1.5)) * 0.55
    return x + flow * (0.12 + 0.75 * pulse)[:, None] + body * 0.4


def gen_breath(n, rng):
    """呼吸のガイド：約 4 秒吸って、約 6 秒はく。"""
    cyc = 6
    ph = (np.arange(n) * cyc / n) % 1.0
    inh = np.where(ph < 0.4, np.sin(np.pi * np.clip(ph / 0.4, 0, 1)) ** 1.5, 0.0)
    exh = np.where(ph >= 0.4, np.sin(np.pi * np.clip((ph - 0.4) / 0.58, 0, 1) ** 0.75) ** 1.4, 0.0)
    up = stereo_noise(n, rng, band(900, 5200, order=1.2, tilt=0.3), width=0.8)
    down = stereo_noise(n, rng, band(260, 1900, order=1.2, tilt=0.4), width=0.7)
    pad = sum(loop_tone(n, f, i) for i, f in enumerate((174.6, 220.0, 261.6))) / 3
    level = np.where(ph < 0.4, ph / 0.4, 1 - (ph - 0.4) / 0.6)
    level = np.sin(level * np.pi / 2) ** 2
    x = up * (inh * 0.75)[:, None] + down * exh[:, None] + (pad * (0.05 + 0.3 * level))[:, None]
    return reverb(x, rng, rt=1.8, wet=0.25, damp=3500)


def gen_musicbox(n, rng):
    """オルゴール：オリジナルの子守唄。"""
    bars = 16
    chords = ((60, 64, 67), (59, 62, 67), (57, 60, 64), (57, 60, 65), (60, 64, 67), (57, 62, 65), (59, 62, 67), (60, 64, 67)) * 2
    tune = (
        (79, 0, 76, 0, 72, 0), (74, 0, 0, 79, 0, 0), (76, 0, 72, 0, 69, 0), (72, 0, 0, 0, 77, 0),
        (76, 0, 79, 0, 84, 0), (81, 0, 77, 0, 74, 0), (71, 0, 74, 0, 79, 0), (76, 0, 0, 0, 0, 0),
        (84, 0, 83, 0, 79, 0), (81, 0, 0, 79, 0, 0), (76, 0, 79, 0, 81, 0), (77, 0, 0, 0, 72, 0),
        (79, 0, 76, 0, 72, 0), (74, 0, 77, 0, 81, 0), (79, 0, 74, 0, 71, 0), (72, 0, 0, 0, 0, 0),
    )
    x = np.zeros((n, 2))
    unit = n / (bars * 6)

    def tine(m, vel, i, pan):
        s = modal(rng, hz(m), 3.0, (1, 2.0, 3.01, 6.27, 9.1), (1, 0.16, 0.1, 0.18, 0.05), (1.1, 0.6, 0.4, 0.12, 0.05), beat=0.4, attack=0.001)
        place(x, s, int(i * unit + rng.uniform(0, 0.018) * SR), pan=pan, gain=vel)

    for b in range(bars):
        for i, m in enumerate((0, 1, 2, 1, 2, 1)):
            tine(chords[b][m] + 12, 0.32 * rng.uniform(0.8, 1.1), b * 6 + i, -0.25)
        for i, m in enumerate(tune[b]):
            if m:
                tine(m + 12, 0.85 * rng.uniform(0.85, 1.05), b * 6 + i, 0.2)
    return reverb(x, rng, rt=2.2, wet=0.3, damp=7000)


def gen_piano(n, rng):
    """ゆめピアノ：間の多い、静かなピアノ。"""
    prog = ((41, 57, 60, 64, 67, 72), (43, 59, 62, 64, 67, 74), (45, 55, 60, 64, 71, 76), (40, 55, 59, 62, 67, 71),
            (41, 57, 60, 65, 69, 72), (48, 55, 60, 64, 67, 74), (38, 57, 60, 65, 69, 76), (43, 55, 60, 62, 67, 71))
    x = np.zeros((n, 2))
    bar = n / len(prog)
    for b, ch in enumerate(prog):
        t0 = b * bar
        place(x, felt_piano(rng, ch[0], 0.62, 9.0), int(t0), pan=-0.3)
        for i, m in enumerate(ch[1:4]):
            place(x, felt_piano(rng, m, rng.uniform(0.3, 0.42)), int(t0 + (0.12 + 0.125 * (i + 1)) * bar), pan=-0.1 + 0.1 * i)
        slots = rng.permutation(np.array([0.5, 0.625, 0.75, 0.875]))[: rng.integers(2, 4)]
        for s in np.sort(slots):
            place(x, felt_piano(rng, rng.choice(ch[3:]) + 12, rng.uniform(0.38, 0.6)), int(t0 + (s + rng.uniform(-0.006, 0.01)) * bar), pan=rng.uniform(0.1, 0.4))
    return reverb(filt(x, band(hi=3800, order=1)), rng, rt=3.2, wet=0.35, damp=4000)


def gen_kalimba(n, rng):
    x = np.zeros((n, 2))
    steps = 192
    scale = (60, 62, 64, 67, 69, 72, 74, 76, 79, 81)
    bass = (48, 53, 45, 55)
    cur = 5
    for i in range(steps):
        pos = int(i * n / steps + rng.uniform(0, 0.012) * SR)
        if i % 8 == 0:
            m, v, pan = bass[(i // 16) % 4], 0.8, -0.3
        elif rng.random() < (0.72 if i % 2 == 0 else 0.42):
            cur = int(np.clip(cur + rng.choice((-2, -1, -1, 1, 1, 2, 3, -3)), 0, len(scale) - 1))
            m, v, pan = scale[cur], rng.uniform(0.35, 0.75), 0.3 if i % 2 else -0.1
        else:
            continue
        s = modal(rng, hz(m), 2.2, (1, 2.0, 5.4, 8.9), (1, 0.08, 0.16, 0.05), (0.75, 0.3, 0.05, 0.025), attack=0.002)
        th = grain(rng, 0.03, 200, 1600, 0.006) * 0.15
        s[: len(th)] += th
        place(x, s, pos, pan=pan, gain=v)
    return reverb(x, rng, rt=1.6, wet=0.25, damp=5000)


def gen_crystal(n, rng):
    """クリスタル：グラスの縁をなでるような澄んだ音。"""
    x = np.zeros((n, 2))
    for pos in jittered_times(n, rng, 1.8, 3.8):
        m = rng.choice((62, 66, 69, 74, 76, 78, 81, 86))
        s = modal(rng, hz(m), 11.0, (1, 2.0, 2.76, 4.1), (1, 0.12, 0.06, 0.03), (3.2, 2.0, 1.4, 0.8), beat=0.45, attack=rng.uniform(0.6, 1.4))
        place(x, s, int(pos), pan=rng.uniform(-0.7, 0.7), gain=rng.uniform(0.4, 1.0) * (69 / m) ** 2)
    return reverb(x, rng, rt=4.5, wet=0.45, damp=7000)


def gen_aurora(n, rng):
    """オーロラ：高い音が代わる代わる光るように現れる。"""
    x = np.zeros((n, 2))
    for m in (69, 71, 76, 78, 81, 83, 85, 88, 90, 93, 95, 97, 100):
        for det in (-0.0009, 0.0011):
            a = np.clip(smooth_random(n, rng, 7), 0, None) ** 1.5 * (69 / m) ** 4
            gl, gr = pan_gains(rng.uniform(-0.95, 0.95))
            s = loop_tone(n, hz(m) * (1 + det), rng.uniform(0, 6.28)) * a
            x += np.stack([s * gl, s * gr], axis=1)
    pad = np.zeros((n, 2))
    for m, pan in ((45, 0.0), (52, -0.4), (57, 0.4), (61, -0.2), (64, 0.2)):
        gl, gr = pan_gains(pan)
        s = (loop_tone(n, hz(m)) + 0.3 * loop_tone(n, hz(m) * 2.001)) * swell(n, rng, 4, 0.3, 1.0)
        pad += np.stack([s * gl, s * gr], axis=1)
    return reverb(norm(x) * 0.6 + norm(pad) * 0.6, rng, rt=5.0, wet=0.5, damp=7000)


def gen_temple(n, rng):
    """お寺の鐘：ゴーンと鳴って、うなりながら消えていく。"""
    x = np.zeros((n, 2))
    for pos in beats(n, 3):
        s = modal(rng, 116.0, 23.0, (1, 1.98, 2.62, 3.1, 4.23, 5.5, 7.1), (1, 0.6, 0.55, 0.3, 0.22, 0.12, 0.06), (9.0, 5.0, 3.5, 2.2, 1.4, 0.8, 0.4), beat=0.9, attack=0.006)
        th = grain(rng, 0.25, 60, 500, 0.06) * 1.2
        s[: len(th)] += th
        place(x, s, int(pos + SR), pan=0.1)
    x = norm(reverb(x, rng, rt=4.5, wet=0.3, damp=2500))
    return x + night_bed(n, rng, 0.1)


def gen_koto(n, rng):
    """お琴：都節音階のゆったりした即興。"""
    x = np.zeros((n, 2))
    scale = (62, 63, 67, 69, 70, 74, 75, 79, 81, 82, 86)
    cur, t = 5, 0.4 * SR
    while t < n - 2.0 * SR:
        if rng.random() < 0.6:
            place(x, pluck(rng, hz(rng.choice((50, 55, 57))), 5.0, 0.45, 0.9965), int(t), pan=-0.35, gain=0.7)
            t += rng.uniform(0.35, 0.7) * SR
        run = rng.random() < 0.18
        for _ in range(rng.integers(5, 9) if run else rng.integers(3, 7)):
            cur = int(np.clip(cur + (-1 if run else rng.choice((-2, -1, -1, 1, 1, 2))), 0, len(scale) - 1))
            place(x, pluck(rng, hz(scale[cur]), 4.0, 0.7, 0.996), int(t), pan=0.05 * (cur - 5), gain=rng.uniform(0.45, 0.9))
            t += (rng.uniform(0.09, 0.13) if run else rng.choice((0.38, 0.38, 0.76))) * SR
        t += rng.uniform(1.0, 2.4) * SR
    breeze = stereo_noise(n, rng, band(150, 1800, order=1, tilt=0.5), width=0.8) * swell(n, rng, 6, 0.3, 1.0)[:, None]
    return norm(reverb(x, rng, rt=2.2, wet=0.28, damp=5000)) + breeze * 0.035


def gen_binaural(n, rng):
    """左右の耳に 10Hz だけ違う高さの音を流す（イヤホン用）。"""
    s = np.stack([loop_tone(n, 200) + 0.35 * loop_tone(n, 300), loop_tone(n, 210) + 0.35 * loop_tone(n, 310)], axis=1)
    bed = stereo_noise(n, rng, band(40, 2500, order=1, tilt=0.7), width=0.6)
    return norm(s) * swell(n, rng, 4, 0.8, 1.0)[:, None] + bed * 0.4


def gen_suikin(n, rng):
    """水琴窟：地中のかめに落ちるしずくが、琴のように響く。"""
    x = np.zeros((n, 2))
    fs = (1046, 1245, 1397, 1568, 1865, 2093, 2489)
    for pos in poisson_times(n, rng, 0.4 + 2.6 * swell(n, rng, 14) ** 2):
        f = rng.choice(fs) * rng.uniform(0.99, 1.01)
        s = modal(rng, f, 2.2, (1, 1.51, 2.34), (1, 0.35, 0.14), (0.55, 0.3, 0.12), beat=1.2, attack=0.002)
        b = bubble(rng, f * 0.5, 0.012, 1.5) * 0.4
        s[: len(b)] += b
        place(x, s, int(pos), pan=rng.uniform(-0.5, 0.5), gain=rng.lognormal(-0.9, 0.6))
    trickle = brook_layer(n, rng, rate=14.0) * 0.05
    return reverb(norm(x), rng, rt=3.2, wet=0.4, damp=6000) + trickle


# --- 自然 ------------------------------------------------------------------

def gen_brook(n, rng):
    x = brook_layer(n, rng, rate=120.0)
    deep = stereo_noise(n, rng, band(90, 500, order=1.5, tilt=0.3), width=0.5) * swell(n, rng, 8, 0.6, 1.0)[:, None]
    return reverb(x + deep * 0.3, rng, rt=0.8, wet=0.12, damp=5000)


def gen_waterfall(n, rng):
    roar = stereo_noise(n, rng, band(50, 900, order=1, tilt=0.5), width=0.6)
    spray = stereo_noise(n, rng, band(900, 9000, order=1, tilt=0.3), width=1.0)
    churn = 0.75 + 0.25 * np.abs(filt(rng.standard_normal(n), band(2, 14, order=2)))
    churn /= churn.max()
    return roar * swell(n, rng, 9, 0.8, 1.0)[:, None] + spray * (0.75 * churn)[:, None]


def gen_eaves(n, rng):
    """雨だれ：軒先からぽたぽた落ちるしずく。"""
    x = np.zeros((n, 2))
    for f0, gap, pan, metal in ((620, 0.9, -0.6, 0), (880, 1.35, 0.5, 0), (740, 1.9, 0.1, 0), (1250, 1.1, 0.75, 0), (1500, 2.6, -0.3, 1)):
        for pos in jittered_times(n, rng, gap * 0.85, gap * 1.15):
            g = rng.uniform(0.5, 1.0)
            place(x, bubble(rng, f0 * rng.uniform(0.92, 1.1), rng.uniform(0.018, 0.035), 1.6), int(pos), pan, g)
            place(x, grain(rng, 0.03, 1500, 8000, 0.005) * 0.5, int(pos), pan, g)
            if metal:
                place(x, modal(rng, f0, 0.5, (1, 2.3, 3.9), (0.5, 0.35, 0.2), (0.09, 0.05, 0.03)), int(pos), pan, g)
    rain = norm(rain_layer(n, rng, intensity=0.5))
    return reverb(norm(x), rng, rt=0.8, wet=0.2, damp=5000) * 0.8 + rain * 0.32


def gen_tent(n, rng):
    """テントの雨：布にあたるパラパラ、ポツポツ。"""
    x = np.zeros((n, 2))
    kinds = [grain(rng, 0.05, rng.uniform(180, 420), rng.uniform(1300, 3200), rng.uniform(0.004, 0.011)) for _ in range(60)]
    kinds += [grain(rng, 0.08, 110, 600, 0.016) * 1.4 for _ in range(12)]
    for pos in poisson_times(n, rng, 75.0 * swell(n, rng, 10, 0.55, 1.0)):
        place(x, kinds[rng.integers(len(kinds))], int(pos), pan=rng.uniform(-0.95, 0.95), gain=rng.lognormal(-0.8, 0.75))
    hiss = stereo_noise(n, rng, band(300, 3500, order=1, tilt=0.4), width=0.9)
    return reverb(norm(x) + hiss * 0.3, rng, rt=0.35, wet=0.15, damp=2500)


def insect(n, rng, x, kind: str, pan: float, gain: float):
    """秋の虫を 1 匹分重ねる。"""
    if kind == "suzumushi":  # リーン、リーン
        f = rng.uniform(4100, 4500)
        for start in jittered_times(n, rng, 9, 14):
            p = int(start)
            for _ in range(rng.integers(5, 9)):
                m = int(rng.uniform(0.95, 1.15) * SR)
                t = np.arange(m) / m
                am = (0.5 + 0.5 * np.cos(2 * np.pi * 27 * np.arange(m) / SR)) ** 1.6
                e = np.sin(np.pi * t ** 0.6) ** 1.2
                place(x, np.sin(2 * np.pi * f * np.arange(m) / SR) * am * e, p, pan, gain)
                p += int(m * 1.12)
    elif kind == "korogi":  # コロコロコロ、リー
        f = rng.uniform(3700, 4200)
        for start in jittered_times(n, rng, 2.4, 5.0):
            p = int(start)
            for i in range(rng.integers(4, 8)):
                m = int((0.05 if i else 0.07) * SR)
                t = np.arange(m) / m
                place(x, np.sin(2 * np.pi * (f + 180 * t) * np.arange(m) / SR) * np.sin(np.pi * t), p, pan, gain * (0.6 + 0.07 * i))
                p += int(0.078 * SR)
            m = int(0.38 * SR)
            t = np.arange(m) / m
            place(x, np.sin(2 * np.pi * f * 1.04 * np.arange(m) / SR) * np.sin(np.pi * t) * (0.7 + 0.3 * np.cos(2 * np.pi * 60 * np.arange(m) / SR)), p, pan, gain)
    elif kind == "kanetataki":  # チン、チン、チン
        f = rng.uniform(5000, 5400)
        for start in jittered_times(n, rng, 9, 15):
            for i in range(rng.integers(7, 13)):
                place(x, modal(rng, f, 0.25, (1,), (1,), (0.035,)), int(start + i * 0.56 * SR), pan, gain * 0.8)
    else:  # リリリリ…と鳴き続ける
        f = rng.uniform(6300, 7200)
        am = np.clip(loop_tone(n, rng.uniform(34, 44)), 0, None) ** 1.3 * swell(n, rng, 7, 0.2, 1.0)
        gl, gr = pan_gains(pan)
        s = loop_tone(n, f) * am * gain * 0.5
        x += np.stack([s * gl, s * gr], axis=1)


def gen_insects(n, rng):
    x = np.zeros((n, 2))
    for kind, pan, g in (("suzumushi", -0.5, 1.0), ("suzumushi", 0.7, 0.55), ("korogi", 0.35, 0.7), ("korogi", -0.8, 0.35),
                         ("kanetataki", 0.1, 0.4), ("bed", -0.3, 0.22), ("bed", 0.85, 0.16)):
        insect(n, rng, x, kind, pan, g)
    air = stereo_noise(n, rng, band(80, 900, order=1, tilt=0.6), width=0.7)
    return reverb(norm(x), rng, rt=1.2, wet=0.22, damp=6500) + air * 0.14


def gen_higurashi(n, rng):
    """ひぐらし：カナカナカナ…と、あちこちで鳴き交わす。"""
    x = np.zeros((n, 2))
    for pan, dist, lo, hi in ((-0.55, 0.0, 9, 13), (0.6, 0.35, 8, 13), (0.05, 0.7, 7, 11), (-0.9, 0.85, 7, 12)):
        f0 = rng.uniform(3900, 4400)
        for start in jittered_times(n, rng, lo, hi):
            count = rng.integers(16, 26)
            parts, gap = [], 0.115
            for i in range(count):
                k = i / count
                m = int(0.085 * SR)
                t = np.arange(m) / SR
                f = f0 * (1.06 - 0.16 * k) * (1 + 0.05 * np.sin(np.pi * t / 0.085))
                e = np.sin(np.pi * np.clip(t / 0.085, 0, 1) ** 0.6) ** 1.3
                a = np.sin(np.pi * min(1.0, k * 1.6 + 0.18) / 2) * (1 - 0.8 * max(0.0, k - 0.45) / 0.55)
                parts += [sweep_sine(f, e * a, (1.0, 0.18, 0.05)), np.zeros(int(max(gap - 0.085, 0.004) * SR))]
                gap *= 1.018
            call = np.concatenate(parts)
            if dist > 0.2:
                call = filt(call, band(hi=6500 - 3000 * dist, order=1))
            place(x, call, int(start), pan, 1.0 - 0.8 * dist)
    gust = swell(n, rng, 6)
    bed = leaves_layer(n, rng, gust) * 0.1 + stereo_noise(n, rng, band(80, 900, order=1, tilt=0.5), width=0.6) * 0.08
    return reverb(norm(x), rng, rt=2.4, wet=0.38, damp=6000) + bed


def gen_frogs(n, rng):
    """田んぼのカエル：ケロケロの大合唱。"""
    x = np.zeros((n, 2))
    chorus = swell(n, rng, 6, 0.0, 1.0)
    for b in range(11):
        f1, pr = rng.uniform(900, 1500), rng.uniform(75, 115)
        pan, dist = rng.uniform(-0.95, 0.95), rng.uniform(0, 1)
        calls = []
        for _ in range(4):
            m = int(rng.uniform(0.1, 0.16) * SR)
            t = np.arange(m) / SR
            ph = np.cumsum(pr * (1 + 0.25 * t / t[-1])) / SR
            pulse = np.exp(-(ph % 1.0) * 5.0)
            tone = np.sin(2 * np.pi * f1 * t) + 0.7 * np.sin(2 * np.pi * f1 * 2.05 * t + 1) + 0.2 * rng.standard_normal(m)
            c = tone * pulse * np.sin(np.pi * np.arange(m) / m) ** 0.6
            calls.append(filt(c, band(400, 4500 - 2200 * dist, order=1)))
        t0 = rng.uniform(0, 3 * SR)
        while t0 < n:
            if chorus[int(t0)] > rng.uniform(0.05, 0.6):
                rate = rng.uniform(0.19, 0.26)
                for _ in range(rng.integers(6, 26)):
                    place(x, calls[rng.integers(4)], int(t0), pan, (1 - 0.75 * dist) * rng.uniform(0.75, 1.0))
                    t0 += rate * rng.uniform(0.96, 1.04) * SR
            t0 += rng.uniform(0.6, 3.5) * SR
    return reverb(norm(x), rng, rt=1.0, wet=0.2, damp=4500) + night_bed(n, rng, 0.16)


def gen_underwater(n, rng):
    """水の中：くぐもった水音と、のぼっていく泡。"""
    body = stereo_noise(n, rng, band(35, 380, order=1.5, tilt=0.5), width=0.6) * swell(n, rng, 8, 0.6, 1.0)[:, None]
    x = np.zeros((n, 2))
    for start in jittered_times(n, rng, 1.6, 5.0):
        p, f, pan = float(start), rng.uniform(260, 520), rng.uniform(-0.7, 0.7)
        for _ in range(rng.integers(6, 28)):
            place(x, bubble(rng, f * rng.uniform(0.8, 1.35), rng.uniform(0.018, 0.045), 1.2), int(p), pan + rng.uniform(-0.15, 0.15), rng.lognormal(-0.6, 0.5))
            p += rng.exponential(0.055) * SR
            f *= 1.012
    x = filt(norm(x), band(hi=1500, order=1.5))
    return reverb(body + x * 0.5, rng, rt=1.6, wet=0.3, damp=1200)


def gen_cave(n, rng):
    """洞窟のしずく：ピチョン……と長く響く。"""
    x = np.zeros((n, 2))
    for f0, gap, pan in ((1150, 3.1, -0.5), (1620, 4.7, 0.55), (820, 6.3, 0.1), (2100, 5.4, -0.85)):
        for pos in jittered_times(n, rng, gap * 0.7, gap * 1.3):
            f = f0 * rng.uniform(0.94, 1.06)
            place(x, bubble(rng, f, rng.uniform(0.02, 0.045), 1.3), int(pos), pan, rng.uniform(0.5, 1.0))
            if rng.random() < 0.4:
                place(x, bubble(rng, f * 1.35, 0.02, 1.0), int(pos + 0.09 * SR), pan, 0.35)
    hollow = stereo_noise(n, rng, band(45, 260, order=2, tilt=0.4), width=0.5) * swell(n, rng, 5, 0.5, 1.0)[:, None]
    return reverb(norm(x), rng, rt=4.8, wet=0.55, damp=4500) + hollow * 0.18


def gen_leaves(n, rng):
    gust = swell(n, rng, 9) ** 1.3
    low = stereo_noise(n, rng, band(60, 500, order=1, tilt=0.6), width=0.5) * (0.2 + 0.8 * gust)[:, None]
    return reverb(leaves_layer(n, rng, gust) + low * 0.16, rng, rt=0.9, wet=0.12, damp=5000)


def gen_blizzard(n, rng):
    """吹雪：窓の外でうなる風と、雪のつぶ。"""
    gust = 0.2 + 0.8 * swell(n, rng, 10) ** 1.3
    howl = np.zeros((n, 2))
    for ch in range(2):
        for f, q in ((430, 14.0), (760, 18.0)):
            fc = f * (0.7 + 0.75 * gust) * (1 + 0.03 * ch) + 22 * smooth_random(n, rng, 30)
            howl[:, ch] += norm(time_varying_bandpass(shaped_noise(n, rng, band(150, 4000, order=1)), fc, q))
    low = stereo_noise(n, rng, band(35, 320, order=1.5, tilt=0.6), width=0.5)
    snow = stereo_noise(n, rng, band(2500, 9500, order=1.2), width=1.0)
    return reverb(howl * (0.3 * gust ** 1.4)[:, None] + low * (0.75 * gust)[:, None] + snow * (0.05 + 0.28 * gust ** 2)[:, None], rng, rt=1.4, wet=0.18, damp=3500)


def gen_snowwalk(n, rng):
    """雪の足音：ギュッ、ギュッ。"""
    x = np.zeros((n, 2))
    for i, pos in enumerate(beats(n, 52)):
        m = int(0.42 * SR)
        t = np.arange(m) / SR
        press = np.sin(np.pi * np.clip(t / 0.4, 0, 1) ** 0.55) ** 1.3
        imp = np.zeros(m)
        k = poisson_times(m, rng, 60 + 520 * press)
        imp[k] = rng.lognormal(0, 0.7, len(k)) * rng.choice((-1, 1), len(k))
        c = filt(imp, band(350, 3800, order=1.2)) * press
        sq = sweep_sine(rng.uniform(480, 640) * (1 + 0.5 * t), press ** 2 * np.abs(filt(rng.standard_normal(m), band(30, 160)))) * 0.25
        thud = grain(rng, 0.12, 50, 220, 0.03) * 0.9
        s = c / (np.max(np.abs(c)) + 1e-9) + sq
        s[: len(thud)] += thud
        place(x, s, int(pos + rng.uniform(-0.02, 0.02) * SR), pan=-0.22 if i % 2 else 0.22, gain=rng.uniform(0.75, 1.0))
    wind = stereo_noise(n, rng, band(80, 900, order=1, tilt=0.5), width=0.7) * swell(n, rng, 6, 0.3, 1.0)[:, None]
    return norm(x) + wind * 0.14


def gen_owl(n, rng):
    """夜の森：フクロウが遠くで鳴く。"""
    x = np.zeros((n, 2))

    def call(f0, long):
        notes = ((0.28, 0.2, 1.0), (0.55, 0.75, 1.0)) + (((0.12, 0.08, 1.04), (0.12, 0.08, 1.06), (0.14, 0.1, 1.03), (0.3, 0.12, 1.0), (0.62, 0.0, 0.97)) if long else ())
        out = []
        for dur, gap, r in notes:
            m = int(dur * SR)
            t = np.arange(m) / m
            e = np.sin(np.pi * t ** 0.8) ** 1.2
            s = sweep_sine(f0 * r * (1 + 0.035 * np.sin(np.pi * t)), e, (1.0, 0.14, 0.05))
            out += [s + filt(rng.standard_normal(m), band(250, 700)) * e * 0.04, np.zeros(int(gap * SR))]
        return np.concatenate(out)

    for i, pos in enumerate(beats(n, 5)):
        near = i % 2 == 0
        place(x, call(365 if near else 430, near), int(pos + rng.uniform(0.5, 3.0) * SR), pan=-0.4 if near else 0.7, gain=1.0 if near else 0.4)
    insect(n, rng, x, "bed", 0.5, 0.05)
    insect(n, rng, x, "korogi", -0.75, 0.05)
    gust = swell(n, rng, 6)
    return reverb(norm(x), rng, rt=2.6, wet=0.35, damp=3000) + leaves_layer(n, rng, gust) * 0.09 + night_bed(n, rng, 0.15)


def gen_whale(n, rng):
    """クジラの歌：深い海に響く、長い声。"""
    x = np.zeros((n, 2))
    for pos in jittered_times(n, rng, 3.5, 7.5):
        dur = rng.uniform(1.8, 4.8)
        m = int(dur * SR)
        t = np.arange(m) / m
        k = rng.integers(3, 6)
        pts = np.exp(rng.uniform(np.log(130), np.log(620), k))
        f = np.exp(np.interp(t, np.linspace(0, 1, k), np.log(pts)))
        w = max(64, int(0.25 * SR))
        f = signal.fftconvolve(np.pad(f, w, mode="edge"), np.hanning(w) / np.hanning(w).sum(), mode="same")[w:-w]
        f *= 1 + 0.012 * np.sin(2 * np.pi * rng.uniform(4, 7) * np.arange(m) / SR)
        place(x, sweep_sine(f, np.sin(np.pi * t ** 0.8) ** 0.9, (1.0, 0.5, 0.28, 0.12, 0.06)), int(pos), pan=rng.uniform(-0.7, 0.7), gain=rng.uniform(0.4, 1.0))
    sea = stereo_noise(n, rng, band(35, 320, order=1.5, tilt=0.5), width=0.6) * swell(n, rng, 6, 0.6, 1.0)[:, None]
    return reverb(filt(norm(x), band(hi=1600, order=1)), rng, rt=5.0, wet=0.6, damp=1800) + sea * 0.35


def gen_shishi(n, rng):
    """ししおどし：流れる水と、カコーンという竹の音。"""
    water = norm(brook_layer(n, rng, rate=45.0))
    x = np.zeros((n, 2))
    for pos in beats(n, 5):
        p = int(pos + rng.uniform(1.0, 3.0) * SR)
        s = modal(rng, rng.uniform(400, 425), 0.7, (1, 2.42, 4.1, 6.3), (1, 0.6, 0.3, 0.15), (0.085, 0.05, 0.03, 0.015), attack=0.0008)
        g = grain(rng, 0.05, 300, 5000, 0.006)
        s[: len(g)] += g * 0.7
        place(x, s, p, pan=0.15)
        place(x, s * 0.22, p + int(0.16 * SR), pan=0.15)
        for _ in range(26):  # 傾いた竹から水がこぼれる
            place(x, bubble(rng, rng.uniform(400, 1300), rng.uniform(0.012, 0.03), 1.5) * 0.12, p - int(rng.uniform(0.1, 1.1) * SR), pan=0.2)
    return water * 0.15 + reverb(x * 4.0, rng, rt=1.8, wet=0.22, damp=4500)


def gen_harbor(n, rng):
    """港：ちゃぷちゃぷ揺れる水、カモメ、遠い汽笛。"""
    lap = np.zeros((n, 2))
    for pos in jittered_times(n, rng, 0.7, 1.8):
        m = int(rng.uniform(0.5, 1.0) * SR)
        t = np.arange(m) / m
        s = filt(rng.standard_normal(m), band(220, 1700, order=1)) * np.sin(np.pi * t ** 0.5) ** 2
        pan = rng.uniform(-0.8, 0.8)
        place(lap, s, int(pos), pan, rng.uniform(0.3, 1.0))
        for _ in range(rng.integers(2, 7)):
            place(lap, bubble(rng, rng.uniform(350, 1000), rng.uniform(0.015, 0.035), 1.4) * 1.2, int(pos + rng.uniform(0, 0.7) * SR), pan, rng.uniform(0.2, 0.8))
    gulls = np.zeros((n, 2))
    for pos in jittered_times(n, rng, 5, 11):
        p, f0, pan, g = float(pos), rng.uniform(850, 1150), rng.uniform(-0.9, 0.9), rng.uniform(0.3, 1.0)
        for i in range(rng.integers(2, 7)):
            m = int(rng.uniform(0.2, 0.42) * SR)
            t = np.arange(m) / m
            f = f0 * (0.85 + 0.5 * np.sin(np.pi * t ** 0.6)) * (1 - 0.02 * i)
            place(gulls, sweep_sine(f, np.sin(np.pi * t) ** 0.6, (1.0, 0.8, 0.55, 0.35, 0.2)), int(p), pan, g * (1 - 0.08 * i))
            p += m + rng.uniform(0.05, 0.16) * SR
    m = int(4.0 * SR)
    t = np.arange(m) / SR
    horn = sum(np.sin(2 * np.pi * f * k * t + k) / k ** 1.4 for f in (110, 138.6) for k in range(1, 7))
    horn = horn * np.clip(t / 0.35, 0, 1) * np.clip((4.0 - t) / 0.8, 0, 1)
    hb = np.zeros((n, 2))
    place(hb, filt(horn, band(hi=700, order=1)), int(0.62 * n), pan=0.5)
    sea = stereo_noise(n, rng, band(60, 900, order=1, tilt=0.6), width=0.7) * swell(n, rng, 9, 0.5, 1.0)[:, None]
    far = reverb(norm(gulls) * 0.22 + hb / (np.max(np.abs(hb)) + 1e-9) * 0.4, rng, rt=2.6, wet=0.45, damp=3000)
    return norm(lap) * 0.6 + sea * 0.35 + far


# --- くらし ----------------------------------------------------------------

def gen_train(n, rng):
    """電車：ガタンゴトン。"""
    rumble = stereo_noise(n, rng, band(35, 420, order=1.3, tilt=0.5), width=0.5) * swell(n, rng, 6, 0.8, 1.0)[:, None]
    hiss = stereo_noise(n, rng, band(700, 5000, order=1, tilt=0.5), width=0.9)
    x = np.zeros((n, 2))
    for pos in beats(n, 40):
        for at, g in ((0.0, 1.0), (0.115, 0.8), (0.43, 0.75), (0.545, 0.62)):
            s = modal(rng, rng.uniform(82, 92), 0.3, (1, 2.2, 3.7), (1, 0.5, 0.25), (0.06, 0.035, 0.02))
            c = grain(rng, 0.12, 250, 2600, 0.018) * 0.8
            s[: len(c)] += c
            place(x, s, int(pos + (at + rng.uniform(-0.004, 0.004)) * SR), pan=-0.15 if at < 0.3 else 0.15, gain=g * rng.uniform(0.88, 1.0))
    hum = (loop_tone(n, 118) + 0.5 * loop_tone(n, 236)) * 0.09
    return reverb(rumble + hiss * 0.16 + norm(x) * 0.62 + hum[:, None], rng, rt=0.45, wet=0.15, damp=2500)


def gen_airplane(n, rng):
    """飛行機の中：ゴーッというエンジンと空調。"""
    x = stereo_noise(n, rng, band(50, 520, order=1, tilt=0.5), width=0.5)
    air = stereo_noise(n, rng, band(500, 6500, order=1, tilt=0.5), width=0.9)
    tone = sum(loop_tone(n, f, i) * a for i, (f, a) in enumerate(((92, 1), (93.1, 0.8), (184.5, 0.5), (277, 0.25))))
    return x + air * 0.36 + (tone * 0.14 * swell(n, rng, 4, 0.7, 1.0))[:, None]


def gen_drive(n, rng):
    """夜のドライブ：車内で聞く道路の音。"""
    road = stereo_noise(n, rng, band(40, 330, order=1.2, tilt=0.5), width=0.4) * swell(n, rng, 7, 0.78, 1.0)[:, None]
    air = stereo_noise(n, rng, band(400, 3500, order=1, tilt=0.5), width=0.8)
    x = road + air * 0.16
    for pos in beats(n, 26):  # 道路の継ぎ目
        for at, g in ((0.0, 1.0), (0.1, 0.7)):
            place(x, grain(rng, 0.12, 45, 260, 0.03), int(pos + at * SR), gain=1.6 * g)
    for pos in jittered_times(n, rng, 7, 14):  # すれ違う車
        m = int(3.2 * SR)
        t = np.linspace(-1.6, 1.6, m)
        s = filt(rng.standard_normal(m), band(180, 2200, order=1, tilt=0.4)) * np.exp(-(t / np.where(t < 0, 0.45, 0.7)) ** 2)
        s /= np.max(np.abs(s)) + 1e-9
        pan = np.clip(0.2 + 0.5 * t, -0.2, 0.95)
        idx = (int(pos) + np.arange(m)) % n
        gl, gr = pan_gains(pan)
        x[idx, 0] += s * gl * 1.3
        x[idx, 1] += s * gr * 1.3
    engine = sum(loop_tone(n, 58 * k, k) / k for k in (1, 2, 3, 4)) * 0.13
    return x + engine[:, None]


def gen_fan(n, rng):
    """扇風機：羽根の風と、ゆっくりした首振り。"""
    swing = lfo(n, 4)
    chop = 1 + 0.22 * loop_tone(n, 47) + 0.08 * loop_tone(n, 94)
    low = stereo_noise(n, rng, band(70, 650, order=1, tilt=0.4), width=0.4)
    hi = stereo_noise(n, rng, band(600, 5500, order=1, tilt=0.4), width=0.7)
    x = low * chop[:, None] + hi * (0.35 + 0.2 * swing)[:, None] * chop[:, None]
    x = x * np.stack([1 - 0.22 * swing, 1 + 0.22 * swing], axis=1)
    motor = (loop_tone(n, 100) + 0.6 * loop_tone(n, 200) + 0.2 * loop_tone(n, 300)) * 0.09
    return x + motor[:, None]


def gen_clock(n, rng):
    """時計：静かな部屋のチク、タク。"""
    x = np.zeros((n, 2))
    for i, pos in enumerate(beats(n, 32)):
        r = 1.0 if i % 2 == 0 else 0.84
        s = modal(rng, 2150 * r, 0.25, (1, 1.62, 2.5), (1, 0.7, 0.4), (0.007, 0.005, 0.003), attack=0.0004)
        w = modal(rng, 310 * r, 0.25, (1, 2.1), (0.5, 0.25), (0.03, 0.018), attack=0.001)
        s = s + w
        place(x, s, int(pos), pan=0.05, gain=rng.uniform(0.92, 1.0))
        place(x, s * 0.25, int(pos + 0.045 * SR), pan=0.05)
    room = stereo_noise(n, rng, band(50, 500, order=1, tilt=0.6), width=0.6)
    return reverb(norm(x), rng, rt=0.6, wet=0.2, damp=4500) + room * 0.05


def gen_typing(n, rng):
    x = np.zeros((n, 2))
    keys = [(grain(rng, 0.05, 1500, 7500, 0.004) * 0.7, grain(rng, 0.07, 180, 750, 0.012)) for _ in range(24)]

    def key(p, v, space=False):
        c, th = keys[rng.integers(len(keys))]
        pan = rng.uniform(-0.35, 0.35)
        place(x, c, int(p), pan, v)
        place(x, th, int(p), pan, v * (1.5 if space else 0.85))
        place(x, c, int(p + rng.uniform(0.055, 0.1) * SR), pan, v * 0.3)

    t = 0.2 * SR
    while t < n - 1.2 * SR:
        for _ in range(rng.integers(2, 8)):
            for _ in range(rng.integers(2, 9)):
                key(t, rng.uniform(0.55, 1.0))
                t += rng.uniform(0.075, 0.19) * SR
            key(t, 0.85, True)
            t += rng.uniform(0.12, 0.3) * SR
            if t > n - 1.2 * SR:
                break
        if rng.random() < 0.5:
            key(t, 1.25, True)
        t += rng.uniform(0.6, 2.4) * SR
    room = stereo_noise(n, rng, band(60, 700, order=1, tilt=0.6), width=0.6)
    return reverb(norm(x), rng, rt=0.4, wet=0.14, damp=4500) + room * 0.05


def gen_purr(n, rng):
    """猫のゴロゴロ：吸う息とはく息で、少し高さが変わる。"""
    x = np.zeros((n, 2))
    grains = [grain(rng, 0.045, 55, 420, 0.011) + grain(rng, 0.045, 300, 1500, 0.006) * 0.22 for _ in range(40)]
    for pos in beats(n, 18):
        p = float(pos)
        for dur, rate, g in ((1.05, 27.0, 1.0), (1.25, 23.5, 0.72)):
            start = p
            while p < start + dur * SR:
                k = (p - start) / (dur * SR)
                place(x, grains[rng.integers(40)], int(p), rng.uniform(-0.08, 0.08), g * np.sin(np.pi * (0.08 + 0.84 * k)) ** 0.5 * rng.uniform(0.85, 1.0))
                p += SR / rate * rng.uniform(0.97, 1.03)
            p += 0.06 * SR
    breath = stereo_noise(n, rng, band(300, 2500, order=1, tilt=0.4), width=0.4) * (0.5 + 0.5 * lfo(n, 18))[:, None]
    return norm(x) + breath * 0.05


def gen_vinyl(n, rng):
    """レコード：プチプチという針の音だけ。"""
    x = np.zeros((n, 2))
    for ch in range(2):
        for rate, sig, a in ((26.0, 0.6, 0.3), (2.6, 0.7, 1.0)):
            imp = np.zeros(n)
            k = poisson_times(n, rng, np.full(n, rate))
            imp[k] = rng.lognormal(0, sig, len(k)) * rng.choice((-1, 1), len(k)) * a
            x[:, ch] += filt(imp, band(700, 6500, order=1))
    for pos in beats(n, max(1, int(round(n / SR / 1.8)))):  # 1 回転ごとのキズ
        for at, g in ((0.0, 1.0), (0.07, 0.5), (0.95, 0.4)):
            place(x, grain(rng, 0.01, 600, 5000, 0.0012) * 0.35, int(pos + at * SR), gain=g * rng.uniform(0.6, 1.0))
    hiss = stereo_noise(n, rng, band(300, 8000, order=1, tilt=0.5), width=0.9)
    low = stereo_noise(n, rng, band(28, 120, order=2), width=0.2) * (0.7 + 0.3 * lfo(n, max(1, int(round(n / SR / 1.8)))))[:, None]
    return norm(x) * 0.5 + hiss * 0.45 + low * 0.35


def gen_pencil(n, rng):
    """えんぴつ：カリカリ、サラサラと文字を書く。"""
    x = np.zeros((n, 2))
    t = 0.1 * SR
    while t < n - 1.0 * SR:
        for _ in range(rng.integers(4, 12)):  # 1 文字ずつ
            for _ in range(rng.integers(2, 7)):
                dur = rng.uniform(0.05, 0.24)
                m = int(dur * SR)
                u = np.arange(m) / m
                tex = 0.45 + 0.55 * np.abs(filt(rng.standard_normal(m), band(40, 260)))
                s = filt(rng.standard_normal(m), band(rng.uniform(1300, 2200), rng.uniform(5000, 8500), order=1)) * tex * np.sin(np.pi * u ** 0.8) ** 0.8
                pan = 0.25 * np.sin(t / n * 40)
                place(x, s, int(t), pan, rng.uniform(0.4, 1.0))
                place(x, grain(rng, 0.03, 180, 1200, 0.006) * 0.8, int(t), pan, rng.uniform(0.3, 0.8))
                t += m + rng.uniform(0.02, 0.07) * SR
            t += rng.uniform(0.05, 0.16) * SR
        t += rng.uniform(0.4, 1.6) * SR
    room = stereo_noise(n, rng, band(60, 700, order=1, tilt=0.6), width=0.6)
    return reverb(norm(x), rng, rt=0.35, wet=0.1, damp=5000) + room * 0.05


def gen_pages(n, rng):
    """本をめくる：静かな図書室で、ときどきページの音。"""
    x = np.zeros((n, 2))
    for pos in jittered_times(n, rng, 3.5, 7.5):
        dur = rng.uniform(0.5, 0.9)
        m = int(dur * SR)
        u = np.arange(m) / m
        src = filt(rng.standard_normal(m), band(500, 7500, order=1, tilt=0.2))
        crisp = 0.35 + 0.65 * np.clip(filt(rng.standard_normal(m), band(12, 90)), 0, None)
        e = 0.45 * np.exp(-((u - 0.2) / 0.12) ** 2) + np.exp(-((u - 0.68) / 0.14) ** 2)
        s = src * crisp * e
        s /= np.max(np.abs(s)) + 1e-9
        place(x, s, int(pos), pan=rng.uniform(-0.2, 0.5), gain=rng.uniform(0.6, 1.0))
        place(x, grain(rng, 0.1, 100, 900, 0.02) * 0.25, int(pos + dur * 0.8 * SR), pan=0.2)
    room = stereo_noise(n, rng, band(50, 900, order=1, tilt=0.6), width=0.7)
    return reverb(norm(x), rng, rt=0.9, wet=0.2, damp=5000) + room * 0.14


def gen_fireworks(n, rng):
    """遠くの花火：ドーン……パラパラ。"""
    x = np.zeros((n, 2))
    for pos in jittered_times(n, rng, 2.4, 6.0):
        p, pan, g = int(pos), rng.uniform(-0.6, 0.6), rng.uniform(0.5, 1.0)
        m = int(1.8 * SR)
        t = np.arange(m) / SR
        boom = filt(rng.standard_normal(m), band(35, 260, order=1.5)) * np.exp(-t / 0.28)
        boom = boom / (np.max(np.abs(boom)) + 1e-9) + sweep_sine(48 + 45 * np.exp(-t / 0.05), np.exp(-t / 0.22)) * 0.8
        boom[:60] *= np.linspace(0, 1, 60)
        place(x, boom, p, pan, g)
        place(x, filt(boom, band(hi=160, order=1)), p + int(0.75 * SR), -pan, g * 0.35)
        if rng.random() < 0.65:
            for _ in range(rng.integers(25, 90)):
                place(x, grain(rng, 0.02, 900, 5000, 0.0035) * 0.13, p + int((0.35 + rng.gamma(2.0, 0.28)) * SR), pan + rng.uniform(-0.3, 0.3), g * rng.uniform(0.2, 1.0))
    return reverb(norm(x), rng, rt=2.8, wet=0.35, damp=2500) + night_bed(n, rng, 0.09)


def gen_stew(n, rng):
    """お鍋コトコト：煮える泡と、ふたの揺れる音。"""
    x = np.zeros((n, 2))
    boil = swell(n, rng, 16, 0.35, 1.0)
    for pos in poisson_times(n, rng, 26.0 * boil):
        place(x, bubble(rng, np.exp(rng.uniform(np.log(170), np.log(620))), rng.uniform(0.014, 0.04), rng.uniform(0.6, 1.8)), int(pos), rng.uniform(-0.3, 0.3), rng.lognormal(-0.6, 0.6))
    lid = np.zeros((n, 2))
    t = 0.0
    while t < n:
        if boil[int(t)] > 0.55:
            place(lid, modal(rng, rng.uniform(1050, 1150), 0.2, (1, 2.3, 3.8), (1, 0.5, 0.25), (0.022, 0.014, 0.008)), int(t), 0.1, rng.uniform(0.3, 1.0))
        t += rng.uniform(0.13, 0.32) * SR
    simmer = stereo_noise(n, rng, band(250, 3500, order=1, tilt=0.4), width=0.5) * boil[:, None]
    return reverb(norm(x) + norm(lid) * 0.22 + simmer * 0.3, rng, rt=0.4, wet=0.14, damp=3500)


def gen_washer(n, rng):
    """洗濯機：ぐるん、ざぶん。"""
    x = np.zeros((n, 2))
    per = n / 22
    for i, pos in enumerate(beats(n, 22)):
        m = int(per * 0.95)
        u = np.arange(m) / m
        s = filt(rng.standard_normal(m), band(130, 1300, order=1, tilt=0.3)) * np.sin(np.pi * u ** 0.7) ** 2
        pan = -0.3 if i % 2 else 0.3
        place(x, s, int(pos), pan)
        for _ in range(10):
            place(x, bubble(rng, rng.uniform(220, 700), rng.uniform(0.015, 0.04), 1.3), int(pos + rng.uniform(0.25, 0.85) * per), pan, rng.uniform(0.3, 1.0))
        place(x, grain(rng, 0.25, 45, 220, 0.06) * 1.6, int(pos + 0.55 * per), pan)
    motor = sum(loop_tone(n, f, f) * a for f, a in ((50, 0.6), (100, 1.0), (149, 0.5), (200, 0.3))) * (0.7 + 0.3 * np.abs(lfo(n, 11)))
    hum = stereo_noise(n, rng, band(60, 500, order=1, tilt=0.4), width=0.4)
    return reverb(norm(x) + (motor * 0.2)[:, None] + hum * 0.3, rng, rt=0.4, wet=0.12, damp=2500)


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
    # 追加の音。目標の単位は LUFS（最後の True が目印）。つなぎ目も静かな位置に合わせる
    "white": (gen_white, 32, -20.0, True),
    "pink": (gen_pink, 32, -20.0, True),
    "brown": (gen_brown, 32, -21.0, True),
    "green": (gen_green, 32, -20.0, True),
    "deep": (gen_deep, 32, -23.0, True),
    "yuragi": (gen_yuragi, 48, -20.0, True),
    "bowl": (gen_bowl, 60, -21.0, True),
    "meditation": (gen_meditation, 48, -21.0, True),
    "dream": (gen_dream, 64, -20.0, True),
    "space": (gen_space, 60, -21.0, True),
    "womb": (gen_womb, 40, -22.0, True),
    "heart": (gen_heart, 32, -23.0, True),
    "breath": (gen_breath, 60, -21.0, True),
    "musicbox": (gen_musicbox, 64, -22.0, True),
    "piano": (gen_piano, 64, -21.0, True),
    "kalimba": (gen_kalimba, 60, -21.0, True),
    "crystal": (gen_crystal, 60, -22.0, True),
    "aurora": (gen_aurora, 60, -22.0, True),
    "temple": (gen_temple, 72, -22.0, True),
    "koto": (gen_koto, 60, -22.0, True),
    "binaural": (gen_binaural, 32, -22.0, True),
    "suikin": (gen_suikin, 60, -23.0, True),
    "brook": (gen_brook, 40, -20.0, True),
    "waterfall": (gen_waterfall, 32, -19.0, True),
    "eaves": (gen_eaves, 48, -22.0, True),
    "tent": (gen_tent, 40, -20.0, True),
    "insects": (gen_insects, 60, -23.0, True),
    "higurashi": (gen_higurashi, 60, -23.0, True),
    "frogs": (gen_frogs, 48, -22.0, True),
    "underwater": (gen_underwater, 48, -21.0, True),
    "cave": (gen_cave, 60, -23.0, True),
    "leaves": (gen_leaves, 48, -21.0, True),
    "blizzard": (gen_blizzard, 48, -20.0, True),
    "snowwalk": (gen_snowwalk, 32, -22.0, True),
    "owl": (gen_owl, 60, -23.0, True),
    "whale": (gen_whale, 60, -21.0, True),
    "shishi": (gen_shishi, 60, -22.0, True),
    "harbor": (gen_harbor, 60, -21.0, True),
    "train": (gen_train, 48, -20.0, True),
    "airplane": (gen_airplane, 32, -20.0, True),
    "drive": (gen_drive, 48, -20.0, True),
    "fan": (gen_fan, 32, -20.0, True),
    "clock": (gen_clock, 32, -26.0, True),
    "typing": (gen_typing, 48, -23.0, True),
    "purr": (gen_purr, 45, -21.0, True),
    "vinyl": (gen_vinyl, 36, -23.0, True),
    "pencil": (gen_pencil, 48, -24.0, True),
    "pages": (gen_pages, 48, -25.0, True),
    "fireworks": (gen_fireworks, 60, -21.0, True),
    "stew": (gen_stew, 40, -21.0, True),
    "washer": (gen_washer, 44, -21.0, True),
}


def write_wav(path: str, x: np.ndarray):
    data = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def render(name: str) -> str:
    fn, sec, target, *weighted = SOUNDS[name]
    rng = np.random.default_rng(4423 + 101 * list(SOUNDS).index(name))
    # AAC は 1024 サンプル単位で符号化されるので、ループ長をその倍数にそろえて
    # 末尾にすき間（パディング）ができないようにする
    n = int(round(sec * SR / 1024)) * 1024
    x = finish(fn(n, rng), target, *weighted)
    out = os.path.join(OUT_DIR, f"{name}.m4a")
    with tempfile.TemporaryDirectory() as td:
        wav = os.path.join(td, f"{name}.wav")
        write_wav(wav, x)
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", wav, "-c:a", "aac", "-b:a", "128k",
             "-movflags", "+faststart",
             # 映像用の既定値 (1000) だと編集リストの長さがミリ秒に丸められ、
             # iOS で読み込んだときにループ長が数サンプルずれるので、サンプル単位にする
             "-movie_timescale", str(SR), out],
            check=True,
        )
    if os.path.isdir(IOS_DIR):  # Swift 版にも同じものを入れる
        shutil.copyfile(out, os.path.join(IOS_DIR, f"{name}.m4a"))
    return f"{name:10s} {sec:3d}s  peak={np.max(np.abs(x)):.2f}  -> {os.path.relpath(out, ROOT)}"


def main(names):
    os.makedirs(OUT_DIR, exist_ok=True)
    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
        for i, line in enumerate(pool.map(render, names)):
            print(f"[{i + 1}/{len(names)}] {line}", flush=True)


if __name__ == "__main__":
    args = sys.argv[1:] or list(SOUNDS)
    unknown = [a for a in args if a not in SOUNDS]
    if unknown:
        sys.exit(f"unknown sound(s): {unknown}. choose from {list(SOUNDS)}")
    main(args)
