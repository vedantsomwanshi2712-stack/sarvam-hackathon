"""Step 3, only for the clips in swaps.json. Replace signs in a question with the same signs from the ISL Dictionary.

  python signing/swap.py web/signing/clips/shifts.json tracked.json

Both signs come from real signers. Swap a sign only when a person has chosen it, and have a signer check the
result: this keeps the question's own order and must never be used to build a new sentence.

"after" is the last picture of the question to keep and "before" is the picture where the question carries on.
"words" are the dictionary signs that go between them, each with "take", the part of its video to use. All of
them count pictures in the original videos. The arms and hands come from the dictionary. The head, body and
face stay the question's own.
"""
import argparse
import json
import pathlib

import numpy as np
from scipy.spatial.transform import Rotation as R

from fit import character_offsets

HERE = pathlib.Path(__file__).parent
OFFSETS = character_offsets()
WIDTH = 2 * (OFFSETS["leftShoulder"][0] + OFFSETS["leftUpperArm"][0])
SETTLE = 0.16  # seconds a sign needs to get going and to come to rest
WAITING = "shifts", 50  # clip and place where the EnAble India signer's left hand waits low while the right one signs


def sample(track, at):
    """Values of a track at in-between pictures."""
    track, at = np.asarray(track, float), np.clip(at, 0, len(track) - 1)
    low = np.minimum(at.astype(int), len(track) - 2)
    part = at - low
    mixed = track[low] * (1 - part)[..., None] + track[low + 1] * part[..., None]
    return mixed / np.linalg.norm(mixed, axis=1, keepdims=True) if track.shape[1] == 4 else mixed


def blend(a, b, amount, arm):
    """Turn from rotations a towards rotations b. For an arm bone, where it points and how it is rolled
    are blended separately, or a forearm that also rolls over would swing out sideways."""
    def split(q):
        roll = 2 * np.arctan2(q[:, 0], q[:, 3])
        return (R.from_quat(q) * R.from_rotvec(np.outer(roll, [-1, 0, 0]))), roll
    if not arm:
        a, b = R.from_quat(a), R.from_quat(b)
        return (a * R.from_rotvec((a.inv() * b).as_rotvec() * amount[:, None])).as_quat()
    (a, roll), (b, other) = split(a), split(b)
    turn = (other - roll + np.pi) % (2 * np.pi) - np.pi
    pointed = a * R.from_rotvec((a.inv() * b).as_rotvec() * amount[:, None])
    return (pointed * R.from_rotvec(np.outer(roll + turn * amount, [1, 0, 0]))).as_quat()


def soft(x):
    """From 0 to 1, starting and stopping gently. People speed up a little faster than they slow down."""
    x = np.clip(x, 0, 1) ** 0.9
    return x ** 3 * (x * (6 * x - 15) + 10)


def part_of_move(name):
    """When each joint starts and ends inside a move. The upper arm leads, the hand follows, and the
    fingers are in their new shape just before the hand arrives. All at once looks like a machine."""
    if name.endswith("UpperArm"):
        return 0.0, 0.92
    if name.endswith("LowerArm"):
        return 0.03, 0.96
    if name.endswith("Hand"):
        return 0.10, 1.0
    return (0.10, 0.84) if name.endswith(("Proximal", "Metacarpal")) else (0.15, 0.90)


def wrists(bones, at):
    """Where both wrists are for one pose, in shoulder widths."""
    out = []
    for side in ("left", "right"):
        turn = [R.from_quat(sample(bones[side + part], np.array([float(at)]))[0]) for part in ("Shoulder", "UpperArm", "LowerArm")]
        lengths = [OFFSETS[side + part] for part in ("UpperArm", "LowerArm", "Hand")]
        spot, whole = np.zeros(3), R.identity()
        for joint, length in zip(turn, lengths):
            whole = whole * joint
            spot = spot + whole.apply(length)
        out.append(spot)
    return np.array(out) / WIDTH


def time_for(distance):
    """Seconds a signer takes to move a hand this far (shoulder widths), measured in the videos:
    about 0.36 for 0.6, 0.5 for 1.1 and 0.55 to 0.9 for more."""
    return float(np.clip(0.20 + 0.32 * distance, 0.28, 0.85))


def let_wait(bones, first, last, resting):
    """One-handed words leave the other arm hanging. Between two-handed signs people don't drop that hand
    and lift it again. They let it wait low in front of them, so do the same."""
    low = wrists(bones, (first + last) / 2)[:, 1]
    out = dict(bones)
    for side, height in zip(("left", "right"), low):
        for name in out:
            if height < -1.05 and name.startswith(side) and not name.endswith("Shoulder"):
                q = resting["left" + name[len(side):]]
                out[name] = [q if side == "left" else [q[0], -q[1], -q[2], q[3]]] * len(out[name])
    return out


def run(x, length):
    """How far into a sign we are, x pictures after the hands arrive. It is already moving a little when
    they arrive and runs on a little as they leave, so nothing stops dead."""
    ahead = np.exp(np.minimum(x, 0)) - 1
    behind = 1 - np.exp(-np.maximum(x - length, 0))
    return np.clip(x, 0, length) + ahead + behind


def swap(clip, words, after, before, resting):
    """after and before are places in the clip. words is a list of (motion, first place, last place)."""
    fps, settle = clip["fps"], SETTLE * clip["fps"]
    words = [({**word, "bones": let_wait(word["bones"], first, last, resting)}, first, last) for word, first, last in words]
    stops = [(clip["bones"], after)]
    for word, first, last in words:
        stops += [(word["bones"], first), (word["bones"], last)]
    stops.append((clip["bones"], before))
    moves = []
    for (a, i), (b, j) in zip(stops[::2], stops[1::2]):
        far = np.linalg.norm(wrists(a, i) - wrists(b, j), axis=1).max()
        moves.append(max(3, round(time_for(far) * fps)))
    holds = [round((last - first) / word["fps"] * fps) for word, first, last in words]
    size = sum(moves) + sum(holds)
    t = np.arange(1, size + 1)
    leaving = size - moves[-1]

    resume = before + np.maximum(t - leaving, 0)
    calm = np.interp(t, [0, leaving, size], [after, before, before + moves[-1]])  # head and body, stretched over the new signs
    going = after + settle * run(t / settle, 0)
    out = {}
    for name, track in clip["bones"].items():
        track = np.array(track)
        if name.startswith(("left", "right")) and not name.endswith("Shoulder"):
            arm = name.endswith("Arm")
            first_part, last_part = part_of_move(name)
            share = lambda begin, length: soft(((t - begin) / length - first_part) / (last_part - first_part))
            new, begin = sample(track, going), 0
            for (word, first, _), hold, move in zip(words, holds, moves):
                at = first + settle * run((t - begin - move) / settle, hold / settle) * word["fps"] / fps
                new = blend(new, sample(word["bones"][name], at), share(begin, move), arm)
                begin += move + hold
            new = blend(new, sample(track, resume), share(leaving, moves[-1]), arm)
        else:
            new = sample(track, calm)
        full = np.vstack([track[:after + 1], new, track[before + moves[-1] + 1:]])
        for i in range(1, len(full)):
            if full[i] @ full[i - 1] < 0:
                full[i] = -full[i]
        out[name] = full.round(4).tolist()
    face = {k: np.concatenate([v[:after + 1], sample(np.array(v)[:, None], calm)[:, 0], v[before + moves[-1] + 1:]]).round(3).tolist()
            for k, v in clip["face"].items()}
    return {**clip, "count": len(out["head"]), "bones": out, "face": face}


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("clip", type=pathlib.Path)
    a.add_argument("tracked", help="the tracked question, to know which copied pictures were left out")
    a = a.parse_args()
    clip, plan = json.loads(a.clip.read_text()), json.loads((HERE / "swaps.json").read_text())[a.clip.stem]
    if "swapped" in clip:
        raise SystemExit(f"{a.clip.name} already has dictionary signs in it. Run solve.py first.")
    words = []
    for part in plan["words"]:
        word = json.loads((a.clip.parent.parent / "words" / f"{part['word']}.json").read_text())
        words.append((word, *(picture - word["first"] for picture in part["take"])))
    repeats = json.load(open(a.tracked)).get("repeats")

    def place(picture):
        copies = sum(i % repeats[0] == repeats[1] for i in range(picture)) if repeats else 0
        return picture - copies - clip["first"]

    name, at = WAITING
    resting = {k: v[at] for k, v in json.loads((a.clip.parent / f"{name}.json").read_text())["bones"].items()}
    clip = swap(clip, words, place(plan["after"]), place(plan["before"]), resting)
    clip["swapped"] = [part["word"] for part in plan["words"]]
    clip["source"] += f". Signs from the {words[0][0]['source']}: {', '.join(clip['swapped'])}"
    a.clip.write_text(json.dumps(clip, separators=(",", ":")))
    print(f"{a.clip.name}: {', '.join(clip['swapped'])} swapped, now {clip['count']} pictures")
