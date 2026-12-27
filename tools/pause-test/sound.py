"""Mixes the film's sound and writes how loud each voice is, for the moving line.
    python sound.py
build/gemini.wav is Gemini's side of the recorded call. Its clock starts GEMINI_START seconds before the answer.
"""
import json, subprocess, wave
from pathlib import Path
import numpy as np

HERE = Path(__file__).parent; B = HERE / "build"; R = 48000
T = json.loads((HERE / "timeline.json").read_text()); A = T["answer"]


def load(f, a=0, b=None):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(B / f), "-ar", str(R), "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32)[int(a * R): None if b is None else int(b * R)].copy()
    x[:480] *= np.linspace(0, 1, 480); x[-960:] *= np.linspace(1, 0, 960)
    return x * 0.13 / np.sqrt(np.mean(x[np.abs(x) > 0.01] ** 2))  # every voice equally loud


g0 = T["gemini_start"]
voices = [("candidate", A, load("voices/answer.wav")), ("candidate", A + T["done"], load("voices/done.wav")),
          ("gemini", A + 16.85 - g0, load("gemini.wav", 16.85, 20.7)), ("kiran", A + T["kiran"], load("kiran_kiran5.mp3"))]
mix = np.zeros(int(T["length"] * R)); loud = {k: np.zeros(int(T["length"] * 100)) for k in ("candidate", "gemini", "kiran")}
for who, at, x in voices:
    i = int(at * R); mix[i:i + len(x)] += x[: len(mix) - i]
    e = np.sqrt(np.convolve(x**2, np.ones(1200) / 1200, "same"))[::480]; j = int(at * 100); loud[who][j:j + len(e)] = np.maximum(loud[who][j:j + len(e)], e[: len(loud[who]) - j])
rng = np.random.default_rng(3)


def put(at, x, v):
    i = int(at * R); x = x[: max(0, len(mix) - i)]; mix[i:i + len(x)] += x * v


def tone(hz, s, decay): t = np.arange(int(s * R)) / R; return np.sin(2 * np.pi * hz * t) * np.exp(-t / decay) * np.minimum(1, t / 0.004)


def whoosh(s):
    n = int(s * R); x = np.convolve(rng.standard_normal(n), np.ones(60) / 60, "same"); return x * np.sin(np.linspace(0, np.pi, n)) ** 2


for k in range(1, 7): put(A + T["quiet"] + k, tone(1100, 0.12, 0.012) + 0.6 * tone(220, 0.12, 0.03), 0.05)  # one soft tick a second
for at in T["whoosh"]: put(at, whoosh(0.55), 0.28)
for i, hz in enumerate((261.6, 329.6, 392, 523.3)): put(T["end"] + 0.09 * i, tone(hz, 2.6, 0.9), 0.05)
mix *= 0.89 / max(0.89, np.abs(mix).max())
with wave.open(str(B / "sound.wav"), "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(R); w.writeframes((mix * 32767).astype("<i2").tobytes())
top = max(v.max() for v in loud.values())
(B / "loud.json").write_text(json.dumps({k: [round(float(x / top), 3) for x in v] for k, v in loud.items()}))
print("peak", np.abs(mix).max())
