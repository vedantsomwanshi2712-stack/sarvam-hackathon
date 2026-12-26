"""Step 3, only for the clips in swaps.json. Replace one sign in a question with the same sign from the dictionary.

  python signing/swap.py web/signing/clips/shifts.json tracked.json

Both signs come from real signers. Swap a sign only when a person has chosen it, and have a signer check the
result: this changes one sign and must never be used to build a sentence.

"take" is the part of the dictionary video to use. "after" is the last picture of the question to keep before it
and "before" is the picture where the question carries on. All of them count pictures in the original videos.
The arms and hands come from the dictionary. The head, body and face stay the question's own.
"""
import argparse
import json
import pathlib

import numpy as np
from scipy.spatial.transform import Rotation as R

HERE = pathlib.Path(__file__).parent
MOVE = 0.32  # seconds to move from one signer's pose to the other's


def sample(track, at):
    """Values of a track at in-between pictures."""
    track, at = np.asarray(track, float), np.clip(at, 0, len(track) - 1)
    low = np.minimum(at.astype(int), len(track) - 2)
    part = at - low
    mixed = track[low] * (1 - part)[..., None] + track[low + 1] * part[..., None]
    return mixed / np.linalg.norm(mixed, axis=1, keepdims=True) if track.shape[1] == 4 else mixed


def blend(a, b, amount):
    """Turn from rotations a towards rotations b."""
    a, b = R.from_quat(a), R.from_quat(b)
    return (a * R.from_rotvec((a.inv() * b).as_rotvec() * amount[:, None])).as_quat()


def soft(x):
    x = np.clip(x, 0, 1)
    return x ** 3 * (x * (6 * x - 15) + 10)


def swap(clip, word, take, after, before):
    """after and before are places in the clip, take is places in the word."""
    fps, move = clip["fps"], round(MOVE * clip["fps"])
    hold = round((take[1] - take[0]) / word["fps"] * fps)
    size = move + hold + move  # reach the dictionary's sign, sign it, and move on
    t = np.arange(1, size + 1)
    from_word = take[0] + np.clip(t - move, 0, hold) * word["fps"] / fps
    leaving = soft((t - move - hold) / move)
    # The question goes on playing while the hands come back to it, so nothing stops and starts.
    resume = before + np.maximum(t - move - hold, 0)
    calm = np.interp(t, [0, move + hold, size], [after, before, before + move])  # head and face, stretched over the new sign
    out = {}
    for name, track in clip["bones"].items():
        track = np.array(track)
        if name.startswith(("left", "right")) and not name.endswith("Shoulder"):
            new = sample(word["bones"][name], from_word)
            new = blend(np.repeat(track[[after]], size, 0), new, soft(t / move))
            new = blend(new, sample(track, resume), leaving)
        else:
            new = sample(track, calm)
        full = np.vstack([track[:after + 1], new, track[before + move + 1:]])
        for i in range(1, len(full)):
            if full[i] @ full[i - 1] < 0:
                full[i] = -full[i]
        out[name] = full.round(4).tolist()
    face = {k: np.concatenate([v[:after + 1], sample(np.array(v)[:, None], calm)[:, 0], v[before + move + 1:]]).round(3).tolist()
            for k, v in clip["face"].items()}
    return {**clip, "count": len(out["head"]), "bones": out, "face": face}


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("clip", type=pathlib.Path)
    a.add_argument("tracked", help="the tracked question, to know which copied pictures were left out")
    a = a.parse_args()
    clip, plan = json.loads(a.clip.read_text()), json.loads((HERE / "swaps.json").read_text())[a.clip.stem]
    if "swapped" in clip:
        raise SystemExit(f"{a.clip.name} already has its {clip['swapped']} sign swapped. Run solve.py first.")
    word = json.loads((a.clip.parent.parent / "words" / f"{plan['word']}.json").read_text())
    repeats = json.load(open(a.tracked)).get("repeats")

    def place(picture):
        copies = sum(i % repeats[0] == repeats[1] for i in range(picture)) if repeats else 0
        return picture - copies - clip["first"]

    clip = swap(clip, word, [p - word["first"] for p in plan["take"]], place(plan["after"]), place(plan["before"]))
    clip["swapped"] = plan["word"]
    clip["source"] += f'. The sign for "{plan["word"]}" is from the {word["source"]}'
    a.clip.write_text(json.dumps(clip, separators=(",", ":")))
    print(f"{a.clip.name}: {plan['word']} swapped, now {clip['count']} pictures")
