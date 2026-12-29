"""Puts the film together: the takes, a caption bar in English under the app, the sound and a last card.

    python edit.py            writes build/demo-video.mp4
    python edit.py short      writes build/demo-video-short.mp4, about 2 minutes, from the parts listed in short.json
Needs ffmpeg, numpy, node and Playwright.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
BUILD, RATE, FPS = HERE / "build", 48000, 30
ENGLISH = json.loads((HERE / "english.json").read_text())
SCRIPT = json.loads((HERE / "script.json").read_text())
OVERALL = "What went well: your B.Com, two years at a medical store, and checking every entry. To work on: what you would do next when details don't match, and whom you would tell."
NOTE = "Practise this next: if the patient's name and ID don't match, what will you do? One thing to add: whom you would ask about it."
AGAIN = "New this time: you would tell your senior, and check ten records again every week. Your first answer did not say that."
SHORT = sys.argv[1:] == ["short"]
OUT = "demo-video-short.mp4" if SHORT else "demo-video.mp4"
TAKES = {t: json.loads((BUILD / f"{t}.json").read_text()) for t in ("start", "hindi", "advert", "ways", "deaf", "signed")}
# each clip: which take, from and to in seconds, and new narration in place of what was there
CLIPS = json.loads((HERE / "short.json").read_text()) if SHORT else [{"take": t, "from": 0, "to": d["seconds"]} for t, d in TAKES.items()]
N = len(CLIPS)
END = 6.5  # seconds


def sound(file):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(BUILD / file), "-ar", str(RATE), "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).copy()
    loud = np.sqrt(np.mean(x[np.abs(x) > 0.01] ** 2))
    return x * (0.12 / loud)  # every voice equally loud


def beep(hz):
    t = np.arange(int(0.2 * RATE)) / RATE
    return np.sin(2 * np.pi * hz * t) * np.interp(t, [0, 0.02, 0.18, 0.2], [0, 0.09, 0, 0])


def events(clip):
    """What happens in a clip, with its new narration, counted from the start of the clip."""
    found = [e for e in TAKES[clip["take"]]["events"] if clip["from"] <= e["at"] < clip["to"]]
    for at, name in clip.get("say", []):
        until = at + len(sound(f"voices/{name}.wav")) / RATE
        found = [e for e in found if not (at - 0.3 <= e["at"] < until and (e["kind"] == "caption" or e.get("of") == "narrator"))]
        found += [{"at": at, "kind": "sound", "file": f"voices/{name}.wav", "of": "narrator"}, {"at": at, "kind": "caption", "who": "", "text": SCRIPT[name]["say"]}]
    return [{**e, "at": e["at"] - clip["from"]} for e in sorted(found, key=lambda e: e["at"])]


captions, voices, start = [], [], 0.0  # captions: [from, who, text, pause seconds so far, pause length]
if SHORT:  # the problem, on a card of its own
    problem = sound("voices/s_problem.wav")
    CARD = round(len(problem) / RATE + 1)
    voices.append({"at": 0.4, "x": problem, "of": "narrator"})
    start = CARD
for clip in CLIPS:
    talking = None
    for e in events(clip):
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
    start += round((clip["to"] - clip["from"]) * FPS) / FPS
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

inputs = sum((["-ss", f"{c['from']:.4f}", "-t", f"{c['to'] - c['from']:.4f}", "-i", f"{c['take']}.mp4"] for c in CLIPS), [])
still = ["-loop", "1", "-r", str(FPS), "-t"]
card, first = "", ""
if SHORT:
    card, first = f"[{N + 3}:v]format=yuv420p,setsar=1,fps={FPS}[card];", "[card]"
subprocess.run([
    "ffmpeg", "-y", "-v", "error", *inputs, *still, str(END), "-i", "end.png",
    "-f", "concat", "-safe", "0", "-i", "captions.txt", "-f", "f32le", "-ar", str(RATE), "-ac", "1", "-i", "sound.f32",
    *([*still, str(CARD), "-i", "problem.png"] if SHORT else []),
    "-filter_complex",
    card + "".join(f"[{i}:v]trim=end_frame={round((c['to'] - c['from']) * FPS)},setpts=PTS-STARTPTS,pad=1920:1080:0:0,setsar=1,format=yuv420p[c{i}];" for i, c in enumerate(CLIPS))
    + first + "".join(f"[c{i}]" for i in range(N)) + f"concat=n={N + SHORT}:v=1[app];"
    f"[{N + 1}:v]fps={FPS},format=yuv420p,setsar=1[bar];[app][bar]overlay=0:960:eof_action=repeat:shortest=1" + (f":enable='gte(t,{CARD - 0.01})'" if SHORT else "")
    + f",trim=end={start:.4f},setpts=PTS-STARTPTS,format=yuv420p,setsar=1[film];"
    f"[{N}:v]format=yuv420p,setsar=1,fade=in:0:10[end];[film][end]concat=n=2:v=1[v];[{N + 2}:a]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[s]",
    "-map", "[v]", "-map", "[s]", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", OUT,
], cwd=BUILD, check=True)
print(f"{total:.1f} s")
