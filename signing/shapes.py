"""Hand shapes read off the video by eye, for the moments that carry a sign.

Trackers guess badly when fingers hide each other. A fist comes out as a half-open hand, and a
finger that points at the camera looks short, so it comes out bent. Those shapes are the sign,
so shapes.json holds what the signer's hand is really doing, written down by looking at the frames.
It describes the signer in the video. It must never be used to change a sign.

Each line is [first frame, last frame, shape] with an optional direction the index finger points,
as x (right in the picture), y (up) and z (towards the camera). Frames are counted in the video.

A shape is five letters: thumb, index, middle, ring, little.
  fingers  1 straight   b slightly bent   c curved   h hooked   p bent to meet the thumb
           f folded into the palm   . leave to the trackers
           "tpppp" is a bunched hand: all five fingertips together
  thumb    s on the side of a fist   a across the folded fingers   o held out   t touching the index tip
"""
import json
import pathlib

import numpy as np
from scipy.ndimage import gaussian_filter1d

BENDS = {"1": (0.0, 0.05, 0.05), "b": (0.2, 0.35, 0.2), "c": (0.45, 0.75, 0.45), "h": (0.75, 1.55, 0.85), "f": (1.45, 1.75, 1.05),
         "p": (0.75, 0.85, 0.30)}
THUMBS = {"s": 0, "a": 1, "t": 2, "o": 3}


def notes(motion_file):
    """What was written down for a clip, or nothing. clips/salary.json and words/salary.json differ."""
    path = pathlib.Path(motion_file)
    every = json.loads(pathlib.Path(__file__).with_name("shapes.json").read_text())
    return every.get(path.resolve().parent.name, {}).get(path.stem, {})


def read_face(face, lines, numbers):
    """Put noted expressions into the tracked face. The tracker misses a frown on a turned head and
    anything behind a hand, so what the signer's face shows in the video is written down instead.
    A line is [first frame, last frame, {"browDown": 0.7, ...}]; a name without Left or Right means both."""
    for first, last, shown in lines:
        weight = gaussian_filter1d(((numbers >= first) & (numbers <= last)).astype(float), 1.5)
        if "browDown" in shown:  # brows can't go up and down at once
            shown = {"browInnerUp": 0, "browOuterUp": 0, **shown}
        for name, value in shown.items():
            for full in (name, name + "Left", name + "Right"):
                if full in face:
                    face[full] = (np.array(face[full]) * (1 - weight) + value * weight).round(3).tolist()


def held(lines, numbers, flip):
    """Turn the notes for one hand into targets for the fit. `numbers` says which video frame each
    solved frame came from. Weights rise and fall over a fifth of a second, about as long as people take to change a hand shape."""
    n = len(numbers)
    bend, bend_w = np.zeros((n, 4, 3)), np.zeros((n, 4))
    firm = np.ones((n, 4, 3))  # how strictly each joint follows the note
    closed = np.zeros((n, 4))  # folded fingers lie side by side, open ones may spread
    bunched = np.zeros(n)  # all five fingertips together
    thumb_w = np.zeros((n, len(THUMBS)))
    aim, aim_w = np.zeros((n, 3)), np.zeros(n)
    for first, last, shape, *point in lines:
        on = (numbers >= first) & (numbers <= last)
        for k, code in enumerate(shape[1:]):
            if code != ".":
                near = (numbers >= first - 6) & (numbers <= last + 6) & (bend_w[:, k] == 0)
                bend[on | near, k] = BENDS[code]
                bend_w[on, k] = 1
                closed[on, k] = code in "fhp"
                if code == "p":  # the thumb and this finger find each other
                    firm[on] *= np.where(np.arange(4)[:, None] == k, 0.1, 1)
                if point and k == 0:  # the knuckle is free, so the finger can point where it should
                    firm[on, 0, 0] = 0.05
        if shape == "tpppp":
            bunched[on], closed[on] = 1, 0
            thumb_w[on, THUMBS["o"]] = 1  # bunching already brings the thumb in
        elif shape[0] != ".":
            thumb_w[on, THUMBS[shape[0]]] = 1
        if point:
            way = np.array(point[0], float) * ([-1, 1, 1] if flip else 1)
            aim[on | (numbers >= first - 6) & (numbers <= last + 6) & (aim_w == 0)] = way / np.linalg.norm(way)
            aim_w[on] = 1
    soft = lambda w: gaussian_filter1d(w, 1.5, axis=0)
    return {"bend": bend, "firm": firm, "closed": soft(closed), "bunched": gaussian_filter1d(bunched, 0.6), "bend_w": soft(bend_w), "thumb_w": soft(thumb_w), "aim": aim, "aim_w": soft(aim_w)}
