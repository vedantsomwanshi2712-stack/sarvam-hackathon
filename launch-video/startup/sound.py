"""The sound of the second film: voices from Bulbul, a beat at 120, and effects, all made here.

Everything lands on timeline.json. Run ../voices.py and narration.py first, then:
    python sound.py      writes build/sound.wav
"""
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, sosfilt

HERE = Path(__file__).parent
T = json.loads((HERE / "timeline.json").read_text())
C, R, BEAT = T["cues"], 48000, 0.5
N = int(T["length"] * R)
rng = np.random.default_rng(8)
music, hits, voice, wet = (np.zeros((N + 6 * R, 2)) for _ in range(4))


def put(bus, x, at, gain=1.0, pan=0.0, send=0.0):
    i = int(at * R)
    y = np.outer(x, [np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)]) * 1.414 * gain
    y = y[: len(bus) - i]
    bus[i:i + len(y)] += y
    if send:
        wet[i:i + len(y)] += y * send


def time(s):
    return np.arange(int(s * R)) / R


def band(x, low=None, high=None, order=2):
    if low and high:
        return sosfilt(butter(order, [low, high], "band", fs=R, output="sos"), x)
    return sosfilt(butter(order, low or high, "high" if low else "low", fs=R, output="sos"), x)


def hz(n):  # 0 is D4
    return 293.66 * 2 ** (n / 12)


def noise(t):
    return rng.normal(size=len(t))


def ends(x, a=0.002, b=0.04):
    n = np.arange(len(x)) / R
    return x * np.minimum(1, n / a) * np.minimum(1, (n[-1] - n) / b)


def kick():
    t = time(0.42)
    return ends(np.tanh(1.6 * np.sin(2 * np.pi * np.cumsum(46 + 120 * np.exp(-t * 34)) / R) * np.exp(-t * 7.5)) + band(noise(t), 2000) * np.exp(-t * 400) * 0.25)


def clap():
    t = time(0.3)
    shape = sum(np.exp(-np.maximum(t - d, 0) * 130) * (t >= d) for d in (0, 0.011, 0.023)) * 0.6 + np.exp(-t * 19) * 0.5
    return ends(band(noise(t), 900, 5200) * shape)


def hat(long=0.05):
    t = time(0.02 + long * 3)
    return ends(band(noise(t), 7500) * np.exp(-t / long * 2.2))


def pluck(n, long=0.9, bright=1.0):
    t, f = time(long), hz(n)
    x = np.sin(2 * np.pi * f * t + 2.2 * bright * np.exp(-t * 16) * np.sin(2 * np.pi * f * 3 * t)) * np.exp(-t * 5.5) + 0.25 * np.sin(4 * np.pi * f * t) * np.exp(-t * 11)
    return ends(x, 0.0015)


def bass(n, long):
    t, f = time(long), hz(n)
    return ends(np.tanh(1.5 * (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t))) * np.exp(-t * 1.6), 0.006)


def pad(notes, long, rise=0.3, fall=0.6, dark=1.9):
    t, x = time(long), 0
    for n in notes:
        for d in (-0.003, 0.0004, 0.0032):
            x = x + sum(np.sin(2 * np.pi * hz(n) * (1 + d) * k * t + rng.uniform(0, 6)) / k ** dark for k in range(1, 9))
    return x / len(notes) / 4 * np.clip(t / rise, 0, 1) * np.clip((long - t) / fall, 0, 1)


def air(long, low, high, peak):
    t = time(long) / long
    return band(noise(t), low, high) * np.where(t < peak, (t / peak) ** 2.4, ((1 - t) / (1 - peak)) ** 2.2)


def boom():
    t = time(2.2)
    return ends(np.sin(2 * np.pi * np.cumsum(34 + 40 * np.exp(-t * 9)) / R) * np.exp(-t * 2.2) + band(noise(t), high=300) * np.exp(-t * 9) * 0.6)


def clip(path):
    rate, x = wavfile.read(path)
    x = x.astype(float) / np.iinfo(x.dtype).max
    x = x.mean(1) if x.ndim > 1 else x
    x = np.interp(np.arange(0, len(x) / rate, 1 / R), np.arange(len(x)) / rate, x) if rate != R else x
    return x / np.abs(x).max()


# ---------------------------------------------------------------- voices
talking = np.zeros(N + 6 * R)
for name, at in T["voices"]:
    x = clip(HERE.parent / "build" / "vo" / f"{name}.wav")
    x = band(x * 0.14 / np.sqrt(np.mean(x[np.abs(x) > 0.02] ** 2)), low=75)
    if name == "bot2":  # a cheap loudspeaker
        x = np.tanh(band(x, 420, 3300, 3) * 5) * 0.2
    put(voice, x, at, 1.0, 0, 0.07 if name in ("n1", "n2", "n3") else 0.03)
    talking[int(at * R):int(at * R) + len(x)] = 1

# ---------------------------------------------------------------- act one: a low room, a clock, dead stop
put(music, pad([-36, -29, -24], C["slam"], 2.4, 0.02, 1.5), 0, 0.34, 0, 0.3)
put(hits, boom(), 0.1, 0.45, 0, 0.3)
for i, at in enumerate(np.arange(C["clock"], C["slam"] - 0.05, 0.5)):
    tick = band(noise(time(0.05)), 1800, 6500) * np.exp(-time(0.05) * 130)
    put(hits, tick, at, 0.55 + i * 0.12, 0.15 * (-1) ** i, 0.5)
put(hits, air(1.1, 300, 4000, 0.97), C["slam"] - 1.08, 0.16)
put(hits, kick(), C["slam"], 0.8)
put(hits, clap(), C["slam"], 0.35)
put(hits, boom(), C["chair"], 0.5, 0, 0.4)
put(music, pad([-36, -27, -24, -17], C["dots"] - C["chair"] + 0.6, 0.8, 0.8, 1.5), C["chair"], 0.30, 0, 0.35)
rise = C["drop"] - C["dots"]
put(music, pad([-24, -17, -12, -8, -5, 2], rise, rise * 0.9, 0.03, 1.4), C["dots"], 0.40, 0, 0.3)
for i, at in enumerate(np.linspace(0, 1, 26) ** 0.62 * rise):
    put(music, pluck([-12, -5, 0, 4, 7, 9][i % 6] + 12 * (i // 13), 0.6, 0.5), C["dots"] + at * 0.985, 0.03 + i * 0.0035, np.sin(i * 2.1) * 0.7, 0.6)
put(hits, air(1.8, 400, 9000, 0.985), C["drop"] - 1.77, 0.13)

# ---------------------------------------------------------------- act two: the beat
CHORDS = [(-24, [0, 4, 7, 14]), (-27, [-3, 0, 4, 12]), (-31, [-5, 2, 7, 11]), (-29, [-3, 4, 7, 9])]
RIFF = [0, 2, 1, 3, 2, 1, 3, 2, 0, 3, 1, 2, 3, 1, 2, 3]


def beat(a, b, level=1.0, drums=1.0, riff=1.0, start=0):
    """Plays from a to b in half-second beats, two seconds to a chord."""
    for i in range(int(round((b - a) / (BEAT / 4)))):
        at, bar = a + i * BEAT / 4, start + i // 16
        root, tones = CHORDS[bar % 4]
        if i % 16 == 0:
            long = min(4 * BEAT, b - at)
            put(music, pad([n - 12 if n > 6 else n for n in tones], long + 0.25, 0.03, 0.25), at, 0.15 * level, 0, 0.25)
        if i % 16 in (0, 3, 6, 10, 14):
            put(music, bass(root, 0.34 if i % 16 else 0.5), at, 0.30 * level)
        if riff and i % 16 in (0, 2, 3, 5, 6, 8, 10, 11, 13, 14):
            put(music, pluck(tones[RIFF[(i + bar * 3) % 16]] + (12 if i % 5 == 0 else 0), 0.8), at, riff * level * rng.uniform(0.09, 0.14), 0.55 * np.sin(i * 1.3), 0.3)
        if drums:
            if i % 4 == 0:
                put(music, kick(), at, 0.52 * drums)
            if i % 8 == 4:
                put(music, clap(), at, 0.24 * drums, 0.05, 0.12)
            if i % 2 == 0:
                put(music, hat(0.09 if i % 4 == 2 else 0.03), at, (0.10 if i % 4 == 2 else 0.05) * drums, 0.3)


put(hits, boom(), C["drop"], 0.55, 0, 0.2)
beat(C["drop"], 16.0)
beat(16.0, 19.5, 0.55, 0.45, 0.6, 2)
# the quiet: the music stops, one soft note for each second
for i in range(5):
    put(hits, pluck(-12 + [0, 2, 4, 7, 9][i], 1.4, 0.3), C["quiet"] + i, 0.10, 0.2, 0.6)
put(hits, kick(), C["cut"], 0.45)
put(hits, air(0.9, 400, 7000, 0.97), C["forty"] - 0.88, 0.09)
beat(24.5, 27.0, 0.85, 0.7, 1, 0)
beat(27.0, 34.0, 1.0, 1.0, 1, 1)
put(hits, boom(), C["hard"], 0.5, 0, 0.4)
put(music, pad([-36, -27, -24, -20], 3.2, 0.1, 0.5, 1.5), C["hard"], 0.3, 0, 0.3)
beat(C["ask"], C["proof"], 0.5, 0, 0.55, 1)
beat(C["proof"], C["grid"], 0.75, 0.55, 0.9, 0)
put(hits, air(1.0, 400, 8000, 0.97), C["grid"] - 0.97, 0.10)
beat(C["grid"], C["end"], 1.1, 1.1, 1.1, 2)
put(hits, boom(), C["end"], 0.45, 0, 0.3)
for i, n in enumerate((-24, -12, -5, 0, 4, 7, 14)):
    put(music, pluck(n, 3.2, 0.7), C["end"] + i * 0.03, 0.14, -0.4 + i * 0.13, 0.7)
put(music, pad([-24, -12, -5, 0, 4], 4.3, 0.05, 3.4), C["end"], 0.22, 0, 0.4)

# ---------------------------------------------------------------- effects
for i in range(8):  # pieces flying out
    put(hits, air(0.22, 700, 6000, 0.35), C["drop"] + 0.22 + i * 0.025, 0.05, -0.7 + i * 0.2, 0.1)
put(hits, air(0.45, 300, 5000, 0.8), C["drop"] + 0.85, 0.10)
for at in [C["race"], C["push"], *C["ways"], C["ask"], C["letter"], C["proof"] + 0.1]:
    put(hits, air(0.42, 350, 5200, 0.55), at - 0.1, 0.10, 0.25, 0.1)
put(hits, air(0.7, 1500, 7000, 0.5), C["mark"], 0.05)
key = clip(HERE.parent / "build" / "mouse-click.wav")[: int(0.08 * R)]
for a, b, n in ((C["drop"] + 1.25, C["drop"] + 3.0, 26), (*C["type"], 24), (*C["typed"], 18), *((w + 0.05, w + 0.85, 12) for w in C["ways"])):
    for at in np.linspace(a, b, n):
        put(hits, np.interp(np.arange(0, len(key), rng.uniform(1.0, 1.3)), np.arange(len(key)), key), at + rng.uniform(-0.012, 0.012), rng.uniform(0.035, 0.07), 0.1)

# ---------------------------------------------------------------- mix
stop, back = int(C["slam"] * R), int(C["chair"] * R)
t = time(2.4)
tail = np.stack([band(noise(t), 240, 6000) * np.exp(-t * 3.1) * np.minimum(1, t / 0.01) for _ in range(2)], 1)
tail /= np.sqrt((tail ** 2).sum(0))
echo = np.stack([fftconvolve(wet[:, c], tail[:, c])[: len(wet)] for c in range(2)], 1) * 0.5
echo[stop:back] *= np.linspace(1, 0, back - stop)[:, None] ** 8
smooth = np.ones(int(0.1 * R)) / int(0.1 * R)
duck = 1 - 0.52 * np.clip(fftconvolve(talking, smooth)[int(0.05 * R):][: len(talking)], 0, 1)
mixed = ((music + echo) * duck[:, None] + hits * 0.9 + voice)[:N]
mixed[-int(1.2 * R):] *= np.linspace(1, 0, int(1.2 * R))[:, None] ** 1.5
mixed = np.tanh(mixed * 1.1)
wavfile.write(HERE / "build" / "sound.wav", R, (mixed / np.abs(mixed).max() * 0.95 * 32767).astype(np.int16))
