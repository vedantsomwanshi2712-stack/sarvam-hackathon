"""Puts the film together: the takes, a caption bar in English under the app, the sound and a last card.

    python edit.py            writes build/demo-video.mp4
Needs ffmpeg, numpy, node and Playwright.
"""
import json
import subprocess
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
BUILD, RATE, FPS = HERE / "build", 48000, 30
ENGLISH = json.loads((HERE / "english.json").read_text())
SCRIPT = json.loads((HERE / "script.json").read_text())
OVERALL = "What went well: your B.Com, two years of accounts, and checking every entry. To work on: whom you would tell about wrong data, and how you would stop it happening again."
NOTE = "Practise this next: if a patient's data is wrong in the record, what will you do? One thing to add: whom you would tell about it."
AGAIN = "New this time: you say that you would tell your senior, and that you would check records again every week to stop such mistakes."
TAKES = ("start", "hindi", "advert", "ways", "deaf", "signed")
N = len(TAKES)
END = 6.5  # seconds


def sound(file):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(BUILD / file), "-ar", str(RATE), "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).copy()
    loud = np.sqrt(np.mean(x[np.abs(x) > 0.01] ** 2))
    return x * (0.12 / loud)  # every voice equally loud


def beep(hz):
    t = np.arange(int(0.2 * RATE)) / RATE
    return np.sin(2 * np.pi * hz * t) * np.interp(t, [0, 0.02, 0.18, 0.2], [0, 0.09, 0, 0])


captions, voices, start = [], [], 0.0  # captions: [from, who, text, pause seconds so far, pause length]
for name in TAKES:
    take = json.loads((BUILD / f"{name}.json").read_text())
    talking = None
    for e in take["events"]:
        at = start + e["at"]
        if e["kind"] in ("cut", "hush") and talking and talking["at"] + len(talking["x"]) / RATE > at:
            talking["x"] = talking["x"][: max(0, int((at - talking["at"]) * RATE))]
            if len(talking["x"]) < RATE / 2:  # only the first sound of a line: leave it out, with its caption
                talking["x"] = talking["x"][:0]
                captions = [c for c in captions if c[0] != talking["at"]]
            n = min(len(talking["x"]), RATE // 50)
            if n:
                talking["x"][-n:] *= np.linspace(1, 0, n)
        if e["kind"] == "sound":
            v = {"at": at, "x": sound(e["file"]), "of": e["of"]}
            before = [w["at"] + len(w["x"]) / RATE for w in voices if w["of"] == "narrator"]
            if e["of"] == "narrator" and before and 0 < before[-1] + 0.1 - at < 0.6:
                v["at"] = before[-1] + 0.1  # two lines of narration never touch
            voices.append(v)
            if e["of"] == "kiran":
                talking = v
        elif e["kind"] == "beep":
            voices.append({"at": at, "x": beep(e["hz"]), "of": "beep"})
        elif e["kind"] == "kiran":
            captions.append([at, e.get("who") or "Kiran", ENGLISH[e["text"]], 0, 0])
        elif e["kind"] == "caption":
            captions.append([at, e["who"], e["text"], 0, 0])
        elif e["kind"] == "overall":
            captions.append([at, "The feedback, in English", OVERALL, 0, 0])
        elif e["kind"] == "note":
            captions.append([at, "The note, in English", NOTE, 0, 0])
        elif e["kind"] == "again":
            captions.append([at, "The green box, in English", AGAIN, 0, 0])
        elif e["kind"] == "pause":
            captions += [[at + i / 10, "Candidate pauses", "", i / 10, e["seconds"]] for i in range(e["seconds"] * 10)]
        elif e["kind"] == "cut":
            captions.append([at, "", "", 0, 0])
    start += take["seconds"]
captions.append([start, "", "", 0, 0])
voices.append({"at": start + 0.8, "x": sound("voices/n_end.wav"), "of": "narrator"})
total = start + END
for c in captions:
    if c[1] == "Candidate":
        c[1] = "Candidate (computer voice)"

# captions as pictures, each shown until the next one
frames = [round(c[0] * FPS) for c in captions]
shown = [([0, "", "", 0, 0], 0, frames[0])] + [(c, a, b) for c, a, b in zip(captions, frames, frames[1:] + [round(total * FPS)]) if b > a]
(BUILD / "captions.json").write_text(json.dumps([c[1:] for c, _, _ in shown], ensure_ascii=False))
subprocess.run(["node", "captions.js"], cwd=HERE, check=True)
with open(BUILD / "captions.txt", "w") as f:
    for i, (_, a, b) in enumerate(shown):
        f.write(f"file 'bar/{i:03d}.png'\nduration {(b - a) / FPS:.6f}\n")
    f.write(f"file 'bar/{len(shown) - 1:03d}.png'\n")

mix = np.zeros(int(total * RATE) + RATE)
for v in voices:
    i = int(v["at"] * RATE)
    n = min(len(v["x"]), len(mix) - i)
    mix[i:i + n] += v["x"][:n]
overlaps = sorted((v["at"], v["at"] + len(v["x"]) / RATE, v["of"]) for v in voices if v["of"] != "beep" and len(v["x"]))
for a, b in zip(overlaps, overlaps[1:]):
    if b[0] < a[1] - 0.05:
        print("two voices at once:", a, b)
(BUILD / "sound.f32").write_bytes(mix[: int(total * RATE)].astype(np.float32).tobytes())

subprocess.run([
    "ffmpeg", "-y", "-v", "error", *sum((["-i", f"{t}.mp4"] for t in TAKES), []), "-loop", "1", "-r", str(FPS), "-t", str(END), "-i", "end.png",
    "-f", "concat", "-safe", "0", "-i", "captions.txt", "-f", "f32le", "-ar", str(RATE), "-ac", "1", "-i", "sound.f32",
    "-filter_complex",
    "".join(f"[{i}:v]" for i in range(N)) + f"concat=n={N}:v=1,setsar=1,pad=1920:1080:0:0[app];"
    f"[{N + 1}:v]fps={FPS},format=yuv420p,setsar=1[bar];[app][bar]overlay=0:960:eof_action=repeat:shortest=1,trim=end={start:.4f},setpts=PTS-STARTPTS,format=yuv420p,setsar=1[film];"
    f"[{N}:v]format=yuv420p,setsar=1,fade=in:0:10[end];[film][end]concat=n=2:v=1[v];[{N + 2}:a]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[s]",
    "-map", "[v]", "-map", "[s]", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "demo-video.mp4",
], cwd=BUILD, check=True)
print(f"{total:.1f} s")
