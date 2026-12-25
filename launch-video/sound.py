"""The sound of the launch film, made from scratch: voices from Bulbul, a small score, and effects.

Everything lands on timeline.json, the same clock the picture uses. Run after voices.py.
    python sound.py      writes build/sound.wav
"""
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, sosfilt

HERE = Path(__file__).parent
T = json.loads((HERE / "timeline.json").read_text())
C, R = T["cues"], 48000
LEAD = T["lead"]  # the opening words come before zero
N = int(T["length"] * R)
BEAT = 0.6


def spot(at):  # a time on the clock, as a place in the sound
    return int((at + LEAD) * R)


rng = np.random.default_rng(4)
music, hits, voice = (np.zeros((N + R * 6, 2)) for _ in range(3))
wet = np.zeros((N + R * 6, 2))  # what goes to the reverb


def put(bus, sound, at, gain=1.0, pan=0.0, send=0.0):
    i = spot(at)
    if i < 0:
        sound, i = sound[-i:], 0
    stereo = np.outer(sound, [np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)]) * 1.414 * gain
    bus[i:i + len(stereo)] += stereo[: len(bus) - i]
    if send:
        wet[i:i + len(stereo)] += stereo[: len(bus) - i] * send


def time(seconds):
    return np.arange(int(seconds * R)) / R


def band(x, low=None, high=None, order=2):
    if low and high:
        sos = butter(order, [low, high], "band", fs=R, output="sos")
    else:
        sos = butter(order, low or high, "high" if low else "low", fs=R, output="sos")
    return sosfilt(sos, x)


def hz(note):  # 0 is D4; the scale is D major without the fourth and seventh
    return 293.66 * 2 ** (note / 12)


def santoor(note, long=2.2, bright=1.0):
    """A struck string: each partial a little sharp and fading faster the higher it is, two strings slightly apart."""
    t, f, out = time(long), hz(note), 0
    for k in range(1, 15):
        fk = f * k * np.sqrt(1 + 0.00022 * k * k)
        if fk > 14000:
            break
        size = np.sin(np.pi * k * 0.13) / k ** 0.85 * bright ** (k - 1)
        fade = np.exp(-t * (1.5 + 0.55 * k) * (f / 293) ** 0.4)
        out = out + size * fade * (np.sin(2 * np.pi * fk * t) + 0.8 * np.sin(2 * np.pi * fk * 1.0011 * t + k))
    tap = band(rng.normal(size=len(t)), 1800, 6000) * np.exp(-t * 260) * 0.35
    x = (out + tap) * np.minimum(1, t / 0.0012)
    return x / np.abs(x).max() * np.minimum(1, (long - t) / 0.1)


def drone(note, long):
    """One tanpura string: the buzz moves through the overtones after the pluck."""
    t, f, out = time(long), hz(note), 0
    for k in range(1, 26):
        bloom = np.exp(-((np.log2(k) - 3.4 + 2.2 * np.minimum(t / long, 1)) ** 2) / 0.9)
        out = out + (0.5 / k + 0.16 * bloom) * np.exp(-t * (0.5 + 0.035 * k)) * np.sin(2 * np.pi * f * k * t * (1 + 0.00004 * k) + k * k)
    x = out * np.minimum(1, t / 0.03) * np.minimum(1, (long - t) / 0.4)
    return x / np.abs(x).max()


def bass(note, long):
    t, f = time(long), hz(note)
    x = np.sin(2 * np.pi * f * t) + 0.32 * np.sin(4 * np.pi * f * t) + 0.1 * np.sin(6 * np.pi * f * t)
    return x * np.minimum(1, t / 0.012) * np.exp(-t * 1.1) * np.minimum(1, (long - t) / 0.12) / 1.3


def pad(notes, long, rise=0.8, fall=1.2):
    t, out = time(long), np.zeros(int(long * R))
    for n in notes:
        for detune in (-0.0021, 0.0004, 0.0024):
            f = hz(n) * (1 + detune)
            out += sum(np.sin(2 * np.pi * f * k * t + rng.uniform(0, 6)) / k ** 1.9 for k in range(1, 7))
    shape = np.clip(t / rise, 0, 1) ** 1.5 * np.clip((long - t) / fall, 0, 1) ** 1.5
    return out / (len(notes) * 4) * shape


def drum(kind):
    """Tabla by its resonances: a ringing right hand, a sliding left hand."""
    if kind == "ge":
        t = time(0.5)
        f = 74 + 34 * np.exp(-t * 16)
        x = np.sin(2 * np.pi * np.cumsum(f) / R) * np.exp(-t * 8) + band(rng.normal(size=len(t)), high=500) * np.exp(-t * 90) * 0.5
    else:
        t, f = time(0.4), 293.66
        parts = ((1, 0.25, 16), (2, 1, 15), (3, 0.75, 19), (4, 0.4, 26), (5, 0.25, 34)) if kind == "na" else ((1, 0.5, 60), (2, 0.4, 70), (3.1, 0.4, 80))
        x = sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t * d) for k, a, d in parts) + band(rng.normal(size=len(t)), 2500, 9000) * np.exp(-t * 220) * 0.9
    return x * np.minimum(1, t / 0.0008) / np.abs(x).max()


def air(long, low, high, peak=0.5):
    """A soft movement of air that rises to its peak and falls."""
    t = time(long) / long
    shape = np.where(t < peak, (t / peak) ** 2.2, ((1 - t) / (1 - peak)) ** 2.4)
    return band(rng.normal(size=len(t)), low, high) * shape / 0.4


def clip(name):
    rate, x = wavfile.read(HERE / "build" / f"{name}.wav")
    x = x.astype(float) / (np.iinfo(x.dtype).max if x.dtype.kind == "i" else 1)
    x = x.mean(1) if x.ndim > 1 else x
    if rate != R:
        x = np.interp(np.arange(0, len(x) / rate, 1 / R), np.arange(len(x)) / rate, x)
    return x / np.abs(x).max()


# ---------------------------------------------------------------- voices
talking = np.zeros(N + R * 6)
for name, at in T["voices"]:
    x = clip(f"vo/{name}")
    loud = np.sqrt(np.mean(x[np.abs(x) > 0.02] ** 2))
    x = band(x * 0.13 / loud, low=70)
    size, send = 1.0, 0.05
    if name.startswith("bot"):  # a cheap loudspeaker
        x, send = np.tanh(band(x, 420, 3300, 3) * 5) * 0.2, 0.0
    elif name.startswith("l_"):
        size, send = 0.92, 0.14
    put(voice, x, at, size, 0.0, send)
    talking[spot(at):spot(at) + len(x)] = 1

# ---------------------------------------------------------------- score
# Before Kiran: a drone and an impatient clock, cut dead by the bot.
for i in range(-2, 5):
    put(music, drone(-24 + (0 if i % 2 == 0 else 7), 3.2), i * 2.1, 0.10, 0, 0.25)
for i, at in enumerate(np.arange(0.6, C["slam"] - 0.3, 0.6)):
    put(music, drum("tick"), at, 0.10 + 0.05 * i / 16, 0.25 if i % 2 else -0.25, 0.1)
stop = spot(C["slam"])
music[stop:] = 0
wet[stop + int(0.05 * R):] *= 0
put(hits, drum("ge") * 1.0, C["slam"], 0.9)
t = time(0.35)
put(hits, band(rng.normal(size=len(t)), 60, 1400) * np.exp(-t * 26), C["slam"] - 0.004, 1.3)
put(hits, air(0.3, 300, 2600, 0.92), C["slam"] - 0.28, 0.12)
put(hits, air(0.7, 200, 1500, 0.35), C["slab_out"], 0.08, 0.4)

put(music, santoor(-12, 3), C["one_more"], 0.20, 0, 0.7)
put(music, santoor(-5, 3), C["one_more"] + 0.6, 0.13, 0.1, 0.7)
for i, n in enumerate((2, 4)):
    put(music, santoor(n - 12, 2.6), C["what_if"] + i * 0.35, 0.17, -0.2 + i * 0.3, 0.7)
put(music, pad([-12, -5, 2, 9], 3.4, 2.8, 0.6), C["stretch"][0] - 0.4, 0.32, 0, 0.5)  # the word stretches, so does the chord

CHORDS = {"D": (-24, [0, 4, 7, 12, 16]), "Bm": (-27, [-3, 0, 4, 9, 12]), "G": (-31, [-5, 2, 7, 9, 14]), "A": (-29, [-5, 2, 4, 9, 14])}
ROUND = ["D", "Bm", "G", "A"]


def play(start, bars, level, drums=0, notes=8, chords=ROUND, low=True, soft=0.75):
    """Bars of four beats. notes: how many of the eight half-beats are struck."""
    order = [0, 2, 3, 4, 2, 3, 1, 2]
    used = {8: range(8), 5: (0, 2, 3, 5, 6), 3: (0, 3, 6), 2: (0, 4)}[notes]
    for b in range(bars):
        at = start + b * 4 * BEAT
        root, tones = CHORDS[chords[b % len(chords)]]
        put(music, pad([n - 12 if n > 4 else n for n in tones[:4]], 4 * BEAT + 0.9, 0.5, 0.9), at, 0.13 * level, 0, 0.35)
        if low:
            put(music, bass(root, 1.7), at, 0.30 * level)
            put(music, bass(root + (12 if b % 2 else 7), 0.8), at + 2.5 * BEAT, 0.17 * level)
        for i in used:
            push = rng.uniform(-0.006, 0.006)
            put(music, santoor(tones[order[(i + b * 3) % 8]], 2.0, soft), at + i * BEAT / 2 + push, level * (0.17 if i % 4 == 0 else rng.uniform(0.09, 0.13)), 0.45 * np.sin(i * 1.7 + b), 0.32)
        if drums:
            for beat, kind, g in ((0, "ge", .5), (1, "na", .28), (1.5, "tick", .12), (2, "ge", .3), (2.5, "tick", .12), (3, "na", .3), (3.5, "tick", .16)):
                put(music, drum(kind), at + beat * BEAT + rng.uniform(-0.004, 0.004), g * drums * level, {"ge": -0.12, "na": 0.16, "tick": 0.3}[kind], 0.12)


put(music, santoor(12, 3), C["paint"], 0.2, 0.2, 0.6)
play(18.0, 2, 1.0, 0, 8)
play(22.8, 3, 0.6, 0, 3, ["G", "D", "G"], soft=0.65)
# the pause: the music really stops. Only the room, and one soft touch for each second.
a = spot(C["pause"][0])
fade = np.concatenate([np.linspace(1, 0, int(0.9 * R)) ** 2, np.zeros(N + 6 * R - a - int(0.9 * R))])
music[a:] *= fade[:, None]
for i, at in enumerate(C["count"]):
    put(hits, santoor(-12, 1.6, 0.5), at, 0.075, 0.25, 0.5)
put(music, santoor(7, 2.5), C["forty"] - 0.6, 0.14, 0, 0.5)
put(music, santoor(9, 2.5), C["forty"] - 0.3, 0.15, 0, 0.5)
play(C["forty"], 3, 1.05, 0.75, 8)
play(C["note"], 2, 0.8, 0.0, 5, ["G", "D"])
put(music, bass(-24, 1.7), C["note"] + 4.8, 0.2)
play(C["hard"], 1, 0.62, 0, 2, ["Bm"])
put(music, drone(-27, 6.0), C["ask"] - 1.0, 0.10, 0, 0.3)
play(57.6, 1, 0.6, 0, 3, ["Bm"], soft=0.6)
play(60.0, 1, 0.8, 0, 5, ["G"])
put(music, santoor(9, 2), 62.4, 0.12, 0, 0.4)
play(62.4, 1, 0.85, 0.35, 5, ["A"])
play(64.8, 6, 1.0, 1.0, 8, ["D", "Bm", "G", "A", "D", "Bm"])
put(music, drum("na"), 64.2, 0.2, 0, 0.2)
play(79.2, 1, 0.9, 0.5, 8, ["A"])
LADDER = [0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24]  # one step up for each language
for i, (name, at) in enumerate(v for v in T["voices"] if v[0].startswith("l_")):
    put(music, santoor(LADDER[i], 1.8, 0.9), at, 0.15, -0.5 + i / 10, 0.45)
play(81.6, 1, 0.75, 0, 5, ["D"])
for i, n in enumerate((-12, -5, 0, 4, 7, 14)):
    put(music, santoor(n, 4.2, 0.8), 84.0 + i * 0.045, 0.14, -0.3 + i * 0.12, 0.7)
put(music, bass(-24, 2.4), 84.0, 0.32)

# ---------------------------------------------------------------- effects
for i, late in enumerate([0.1, 0.32, 0, 0.42, 0.16, 0.5, 0.06, 0.38, 0.24]):  # the same strokes as the paint rollers
    put(hits, air(0.75, 700, 4200, 0.3), C["paint"] + late, 0.05, -0.8 + i * 0.2, 0.1)
for at, pan, g in ((C["sheet_in"], .6, .07), (C["pause"][0] + .45, .6, .05), (43.9, 0, .07), (47.0, 0, .05), (57.0, -.6, .07), (60.5, -.5, .05)):
    put(hits, air(0.55, 350, 2400, 0.4), at - 0.05, g, pan, 0.1)
put(hits, clip("page-turn"), C["request"] + 0.05, 0.16, -0.4, 0.1)
for i, at in enumerate(C["setups"]):
    put(hits, air(0.5, 400, 3000, 0.6), at - 0.36, 0.07, 0.2)
    put(hits, clip("switch"), at + 0.12, 0.13, 0.35, 0.05)
put(hits, air(1.4, 250, 1600, 0.5), C["wall"], 0.06)
put(hits, band(air(0.9, 1500, 6000, 0.4), high=7000), C["highlight"] + 0.5, 0.05, 0.1)
key = clip("mouse-click")[: int(0.09 * R)]
for at in np.linspace(*C["type"], 25):
    put(hits, np.interp(np.arange(0, len(key), rng.uniform(1.0, 1.25)), np.arange(len(key)), key), at + rng.uniform(-0.02, 0.02), rng.uniform(0.05, 0.09), -0.35, 0.04)

# ---------------------------------------------------------------- mix
t = time(2.3)
tail = np.stack([band(rng.normal(size=len(t)), 260, 5200) * np.exp(-t * 3.0) * np.minimum(1, t / 0.012) for _ in range(2)], 1)
tail /= np.sqrt((tail ** 2).sum(0))
echo = np.stack([fftconvolve(wet[:, c], tail[:, c])[: len(wet)] for c in range(2)], 1) * 0.55
smooth = np.ones(int(0.12 * R)) / int(0.12 * R)
duck = 1 - 0.56 * np.clip(fftconvolve(np.pad(talking, (0, 0)), smooth)[int(0.06 * R):][: len(talking)], 0, 1)
echo[stop:spot(C["one_more"])] *= np.linspace(1, 0, spot(C["one_more"]) - stop)[:, None] ** 6
room = band(rng.normal(size=N + R * 6), 90, 700)[:, None] * 0.0009
mixed = (music * 0.95 + echo) * duck[:, None] + hits + voice + room
mixed = mixed[:N]
mixed[-int(1.3 * R):] *= np.linspace(1, 0, int(1.3 * R))[:, None] ** 1.5
top = np.abs(mixed).max()
mixed = np.tanh(mixed * 1.15) / np.tanh(1.15) if top > 0.9 else mixed
wavfile.write(HERE / "build" / "sound.wav", R, (mixed / max(1, np.abs(mixed).max() / 0.97) * 32767).astype(np.int16))
