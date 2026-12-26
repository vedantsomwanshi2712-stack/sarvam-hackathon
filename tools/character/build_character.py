"""Builds the shared 3D character and writes web/character/character.glb.

    pip install -r tools/character/requirements.txt
    python tools/character/build_character.py

The whole figure is described with simple rounded shapes, so it is original
work and can be changed by editing numbers here. Space is glTF space, in
metres: +Y is up, +Z is the way the character faces, +X is ITS left.

It stands in a T-pose (arms straight out, palms down). Every bone starts with
no rotation, and bones use the VRM 1.0 humanoid names. The face has the 52
ARKit blendshape names, so face-tracking data can drive it directly.
"""
import json
import struct
from pathlib import Path

import numpy as np
from skimage.measure import marching_cubes

OUT = Path(__file__).resolve().parents[2] / "web" / "character" / "character.glb"

SKIN = "#b87a50"
PALM = "#d9a27c"
NAIL = "#ecc3aa"
SWEATER = "#173a56"
TRIM = "#102a40"
HAIR = "#241a1a"
LIP = "#b0604c"
BROW = "#1f1616"


def rgb(hex_colour):
    """sRGB hex to the linear colour that glTF expects."""
    c = np.array([int(hex_colour[i : i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- shapes
# Each shape is a signed distance: negative inside, positive outside.


def round_cone(p, a, b, ra, rb):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ab = b - a
    t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(p - a - t[..., None] * ab, axis=-1) - (ra + (rb - ra) * t)


def ellipsoid(p, c, r):
    q = p - np.asarray(c, float)
    r = np.asarray(r, float)
    k0 = np.linalg.norm(q / r, axis=-1)
    k1 = np.linalg.norm(q / (r * r), axis=-1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-9)


def round_box(p, c, half, r):
    q = np.abs(p - np.asarray(c, float)) - (np.asarray(half, float) - r)
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r


def join(a, b, k):
    """Union of two shapes with a soft seam of size k."""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def cut(a, b, k):
    """Keep only where both shapes overlap, with a soft edge."""
    return -join(-a, -b, k)


def surface(f, lo, hi, step):
    """Turn a shape into triangles."""
    axes = [np.arange(l, h + step, step) for l, h in zip(lo, hi)]
    grid = np.stack(np.meshgrid(*axes, indexing="ij"), -1)
    v, faces, _, _ = marching_cubes(f(grid), 0.0, spacing=(step,) * 3)
    v = v + np.array([a[0] for a in axes])
    e = 1e-4
    n = np.stack([f(v + d) - f(v - d) for d in np.eye(3) * e], -1)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    tri = v[faces]
    cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    flip = (cross * n[faces].mean(1)).sum(1) < 0
    faces[flip] = faces[flip][:, ::-1]
    return v, n, faces


# ---------------------------------------------------------------- skeleton

BONES = {}  # name -> (parent, world position)


def bone(name, parent, pos):
    BONES[name] = (parent, np.asarray(pos, float))


SHOULDER = np.array([0.172, 1.375, 0.0])
ELBOW = np.array([0.436, 1.375, 0.0])
WRIST = np.array([0.678, 1.375, 0.0])
HEAD_BASE = np.array([0, 1.475, 0.0])
HEAD_SIZE = 1.10  # a slightly large head keeps the face easy to read


def place_head(p):
    """The head is drawn a little high and small, then set on the neck."""
    return (np.asarray(p, float) - [0, 1.530, 0]) * HEAD_SIZE + HEAD_BASE + [0, 0.006, 0]



def direction(degrees):
    a = np.radians(degrees)
    return np.array([np.cos(a), 0, np.sin(a)])


# base point from the wrist, direction, three bone lengths, base and tip radius
FINGERS = {
    "Index": ([0.100, 0, 0.0345], direction(5), (0.044, 0.029, 0.025), 0.0113, 0.0093),
    "Middle": ([0.105, 0, 0.0115], direction(1), (0.049, 0.033, 0.026), 0.0115, 0.0095),
    "Ring": ([0.101, 0, -0.0115], direction(-3), (0.045, 0.030, 0.026), 0.0111, 0.0092),
    "Little": ([0.091, 0, -0.0335], direction(-8), (0.035, 0.023, 0.022), 0.0101, 0.0084),
}
THUMB_DIR = np.array([0.66, -0.22, 0.72]) / np.linalg.norm([0.66, -0.22, 0.72])
FINGERS["Thumb"] = ([0.026, -0.006, 0.026], THUMB_DIR, (0.050, 0.037, 0.030), 0.0145, 0.0112)

PARTS = {f: ("Proximal", "Intermediate", "Distal") for f in FINGERS}
PARTS["Thumb"] = ("Metacarpal", "Proximal", "Distal")


def joints(finger):
    """The four points along a finger: base, two joints and the tip."""
    base, d, lengths, _, _ = FINGERS[finger]
    return [WRIST + base + d * s for s in np.cumsum((0,) + lengths)]


EYE = np.array([0.0355, 1.660, 0.0])


def build_skeleton():
    bone("hips", None, [0, 0.95, 0])
    bone("spine", "hips", [0, 1.04, 0])
    bone("chest", "spine", [0, 1.16, 0])
    bone("upperChest", "chest", [0, 1.28, 0])
    bone("neck", "upperChest", [0, 1.420, 0])
    bone("head", "neck", [0, 1.475, 0.005])
    for side, s in (("left", 1), ("right", -1)):
        m = np.array([s, 1, 1])
        bone(f"{side}Eye", "head", place_head([s * EYE[0], EYE[1], 0.055]))
        bone(f"{side}Shoulder", "upperChest", [s * 0.045, 1.375, 0])
        bone(f"{side}UpperArm", f"{side}Shoulder", SHOULDER * m)
        bone(f"{side}LowerArm", f"{side}UpperArm", ELBOW * m)
        bone(f"{side}Hand", f"{side}LowerArm", WRIST * m)
        for f in FINGERS:
            parent = f"{side}Hand"
            pts = joints(f)
            for part, p in zip(PARTS[f], pts):
                bone(f"{side}{f}{part}", parent, p * m)
                parent = f"{side}{f}{part}"
            bone(f"{side}{f}Tip", parent, pts[3] * m)


def chain_weights(x, stops, names, blend):
    """Share points along a line between bones, softly at each joint."""
    w = {n: np.zeros(len(x)) for n in names}
    left = np.ones(len(x))
    for i in range(len(names) - 1, 0, -1):
        k = smoothstep(stops[i] - blend[i], stops[i] + blend[i], x)
        w[names[i]] += left * k
        left = left * (1 - k)
    w[names[0]] += left
    return w


# ---------------------------------------------------------------- body


def sweater(p):
    q = p * np.array([1, 1, 1.32])  # flatter front to back
    d = round_cone(q, [0, 0.93, 0], [0, 1.235, 0], 0.142, 0.158)
    d = join(d, round_cone(p, [-0.140, 1.362, 0], [0.140, 1.362, 0], 0.064, 0.064), 0.08)
    ax = np.stack([np.abs(p[..., 0]), p[..., 1], p[..., 2]], -1)
    arm = np.minimum(
        round_cone(ax, SHOULDER, ELBOW, 0.060, 0.049),
        round_cone(ax, ELBOW, WRIST - [0.028, 0, 0], 0.049, 0.040),
    )
    d = join(d, arm, 0.045)
    # collar and cuffs
    ring = np.hypot(np.hypot(p[..., 0], p[..., 2]) - 0.056, (p[..., 1] - 1.432) * 0.8) - 0.014
    d = join(d, ring, 0.012)
    cuff = np.hypot(np.hypot(p[..., 1] - WRIST[1], p[..., 2]) - 0.032, (ax[..., 0] - WRIST[0] + 0.024) * 0.6) - 0.012
    return join(d, cuff, 0.006)


def sweater_part():
    v, n, f = surface(sweater, (-0.73, 0.76, -0.18), (0.73, 1.50, 0.18), 0.0085)
    ax = np.abs(v[:, 0])
    w = {}
    spine = chain_weights(
        v[:, 1], [0, 1.04, 1.16, 1.28], ["hips", "spine", "chest", "upperChest"], [0, 0.05, 0.05, 0.05]
    )
    arm = smoothstep(0.115, 0.228, ax + 0.25 * (v[:, 1] - 1.375))
    shoulder = smoothstep(0.02, 0.10, ax) * smoothstep(1.27, 1.36, v[:, 1]) * (1 - arm) * 0.7
    body = 1 - arm - shoulder
    for name, value in spine.items():
        w[name] = value * body
    low = smoothstep(ELBOW[0] - 0.05, ELBOW[0] + 0.05, ax)
    for side, s in (("left", 1), ("right", -1)):
        on = (v[:, 0] * s > 0).astype(float)
        w[f"{side}Shoulder"] = shoulder * on
        w[f"{side}UpperArm"] = arm * (1 - low) * on
        w[f"{side}LowerArm"] = arm * low * on
    trim = np.maximum(smoothstep(WRIST[0] - 0.042, WRIST[0] - 0.038, ax), smoothstep(1.4225, 1.4255, v[:, 1]) * (ax < 0.09))
    colour = rgb(SWEATER) * (1 - trim[:, None]) + rgb(TRIM) * trim[:, None]
    return dict(v=v, n=n, f=f, w=w, c=colour, material="cloth")


def neck_part():
    v, n, f = surface(
        lambda p: round_cone(p, [0, 1.36, 0], [0, 1.55, 0.000], 0.051, 0.043),
        (-0.07, 1.30, -0.07), (0.07, 1.62, 0.08), 0.005,
    )
    w = chain_weights(v[:, 1], [0, 1.42, 1.475], ["upperChest", "neck", "head"], [0, 0.025, 0.03])
    return dict(v=v, n=n, f=f, w=w, c=np.tile(rgb(SKIN), (len(v), 1)), material="skin")


# ---------------------------------------------------------------- hands


def finger_shape(p, name):
    pts = joints(name)
    ra, rb = FINGERS[name][3:]
    # A little fuller in the middle. Fingers lie apart there, so a closed fist looks solid and not like a claw.
    radii = np.linspace(ra, rb, 4) * [1, 1.09, 1.10, 1.08]
    d = round_cone(p, pts[0], pts[1], radii[0], radii[1])
    for i in (1, 2):
        end = pts[i + 1] - FINGERS[name][1] * (radii[3] if i == 2 else 0)
        d = np.minimum(d, round_cone(p, pts[i], end, radii[i], radii[i + 1]))
    return d


def palm_shape(p):
    d = round_box(p, WRIST + [0.054, 0, 0.0], [0.052, 0.0150, 0.0445], 0.0145)
    d = join(d, ellipsoid(p, WRIST + [0.040, -0.008, 0.026], [0.038, 0.015, 0.020]), 0.012)
    d = join(d, ellipsoid(p, WRIST + [0.040, -0.007, -0.024], [0.040, 0.013, 0.018]), 0.012)
    q = (p - WRIST) * np.array([1, 1.25, 1])
    return join(d, round_cone(q, [-0.05, 0, 0], [0.012, 0, 0], 0.027, 0.029), 0.022)


def hand_shape(p):
    palm = palm_shape(p)
    # fingers blend into the palm but never into each other
    d = join(palm, finger_shape(p, "Thumb"), 0.012)
    for name in ("Index", "Middle", "Ring", "Little"):
        d = np.minimum(d, join(palm, finger_shape(p, name), 0.007))
    return d


def hand_part():
    """The left hand. The right one is its mirror image."""
    v, n, f = surface(hand_shape, WRIST + [-0.082, -0.042, -0.066], WRIST + [0.240, 0.034, 0.125], 0.0020)
    names = list(FINGERS)
    near = np.stack([finger_shape(v, k) for k in names], -1)
    owner = near.argmin(1)
    w = {"leftHand": np.zeros(len(v))}
    nail = np.zeros(len(v))
    for i, name in enumerate(names):
        base, d, lengths, ra, rb = FINGERS[name]
        mine = owner == i
        s = (v - (WRIST + base)) @ d
        stops = np.cumsum((0,) + lengths)
        bones = [f"left{name}{p}" for p in PARTS[name]]
        cw = chain_weights(s, [0, stops[1], stops[2]], bones, [0, 0.0085, 0.0075])
        if name == "Thumb":
            attach = 1 - smoothstep(0.002, 0.016, near[:, i])
            attach *= smoothstep(-0.012, 0.022, s)
        else:
            attach = smoothstep(-0.010, 0.011, s)
        attach = attach * mine
        for b in bones:
            w[b] = cw[b] * attach
        w["leftHand"] += (1 - attach) * mine
        # a fingernail on the back of each fingertip
        back = np.array([0, 1.0, 0]) if name != "Thumb" else np.array([-0.45, 0.62, 0.62])
        back = back - (back @ d) * d
        back /= np.linalg.norm(back)
        side = np.cross(d, back)
        r = v - (WRIST + base) - np.outer(s, d)
        along = (s - (stops[3] - 0.0125)) / 0.0085
        across = (r @ side) / (rb * 0.80)
        oval = np.sqrt(np.abs(along) ** 3 + np.abs(across) ** 3)
        nail += mine * (1 - smoothstep(0.88, 1.06, oval)) * (r @ back > 0)
    # The bit of arm hidden in the sleeve stays with the forearm, or it pokes through when the wrist bends.
    hidden = 1 - smoothstep(-0.030, 0.004, v[:, 0] - WRIST[0])
    w["leftLowerArm"] = w["leftHand"] * hidden
    w["leftHand"] = w["leftHand"] * (1 - hidden)
    # lighter palm side, so front and back of the hand read clearly
    palm = smoothstep(0.05, 0.55, -n[:, 1]) * smoothstep(-0.005, 0.02, v[:, 0] - WRIST[0])
    c = rgb(SKIN) + palm[:, None] * (rgb(PALM) - rgb(SKIN))
    c = c + nail[:, None] * (rgb(NAIL) - c)
    return dict(v=v, n=n, f=f, w=w, c=c, material="skin")


def mirror(part):
    m = np.array([-1, 1, 1])
    w = {k.replace("left", "right"): x for k, x in part["w"].items()}
    return {**part, "v": part["v"] * m, "n": part["n"] * m, "f": part["f"][:, ::-1], "w": w}


# ---------------------------------------------------------------- head and face


def skull(p):
    """The smooth head that eyes, brows and mouth are laid onto."""
    ax = np.stack([np.abs(p[..., 0]), p[..., 1], p[..., 2]], -1)
    d = ellipsoid(p, [0, 1.676, -0.010], [0.092, 0.110, 0.108])
    d = join(d, ellipsoid(p, [0, 1.604, 0.024], [0.074, 0.074, 0.074]), 0.050)
    d = join(d, ellipsoid(p, [0, 1.545, 0.066], [0.022, 0.013, 0.015]), 0.030)  # chin
    d = join(d, ellipsoid(ax, [0.049, 1.622, 0.058], [0.026, 0.022, 0.025]), 0.030)  # cheekbones
    return d


def head_shape(p):
    ax = np.stack([np.abs(p[..., 0]), p[..., 1], p[..., 2]], -1)
    d = skull(p)
    # nose: bridge, tip and wings
    d = join(d, round_cone(p, [0, 1.670, 0.088], [0, 1.634, 0.1045], 0.0050, 0.0075), 0.016)
    d = join(d, ellipsoid(p, [0, 1.6285, 0.1070], [0.0102, 0.0086, 0.0098]), 0.008)
    d = join(d, ellipsoid(ax, [0.0100, 1.6255, 0.0985], [0.0062, 0.0058, 0.0080]), 0.007)
    ear = ellipsoid(ax, [0.0925, 1.640, -0.010], [0.0125, 0.0320, 0.0200])
    dent = ellipsoid(ax, [0.1040, 1.642, -0.002], [0.0080, 0.0200, 0.0110])
    return join(d, -join(-ear, dent, 0.005), 0.008)


def hair_shape(p):
    """Chin-length hair, side-parted and tucked behind the ears."""
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    ax = np.abs(x)
    shell = skull(p) - 0.0165
    fall = ellipsoid(p, [0, 1.622, -0.046], [0.108, 0.122, 0.074])
    shell = join(shell, fall, 0.035)
    # hairline: over the forehead, in front of the ears, then behind them
    line = 1.733 - 0.052 * smoothstep(0.046, 0.088, ax) + 0.012 * np.exp(-(((x - 0.026) / 0.018) ** 2))
    behind = smoothstep(-0.052, -0.026, z)
    low = 1.490
    d = cut(shell, (low + (line - low) * behind - y) * 0.62, 0.012)
    # soft locks sweeping away from the parting
    for a, b, ra, rb in (
        ([0.022, 1.774, 0.052], [-0.052, 1.758, 0.060], 0.021, 0.020),
        ([-0.046, 1.760, 0.058], [-0.092, 1.704, 0.018], 0.019, 0.009),
        ([0.028, 1.772, 0.050], [0.072, 1.746, 0.044], 0.020, 0.018),
        ([0.068, 1.750, 0.042], [0.095, 1.698, 0.008], 0.018, 0.008),
    ):
        d = join(d, round_cone(p, a, b, ra, rb), 0.026)
    return d


ARKIT = """browDownLeft browDownRight browInnerUp browOuterUpLeft browOuterUpRight cheekPuff
cheekSquintLeft cheekSquintRight eyeBlinkLeft eyeBlinkRight eyeLookDownLeft eyeLookDownRight
eyeLookInLeft eyeLookInRight eyeLookOutLeft eyeLookOutRight eyeLookUpLeft eyeLookUpRight
eyeSquintLeft eyeSquintRight eyeWideLeft eyeWideRight jawForward jawLeft jawOpen jawRight
mouthClose mouthDimpleLeft mouthDimpleRight mouthFrownLeft mouthFrownRight mouthFunnel mouthLeft
mouthLowerDownLeft mouthLowerDownRight mouthPressLeft mouthPressRight mouthPucker mouthRight
mouthRollLower mouthRollUpper mouthShrugLower mouthShrugUpper mouthSmileLeft mouthSmileRight
mouthStretchLeft mouthStretchRight mouthUpperUpLeft mouthUpperUpRight noseSneerLeft noseSneerRight
tongueOut""".split()


class Face:
    """Draws every face part for one expression.

    Eyes, lids, brows and mouth are thin pieces that follow the skin. A
    blendshape is simply "the face drawn with this expression" minus "the
    face at rest".
    """

    def __init__(self, **expression):
        unknown = set(expression) - set(ARKIT)
        assert not unknown, unknown
        self.e = expression

    def get(self, name):
        return self.e.get(name, 0.0)

    def pair(self, name, s):
        return self.get(name + ("Left" if s > 0 else "Right"))

    # how the skin itself moves
    def push(self, p):
        d = np.zeros_like(p)

        def bump(c, r):
            return np.exp(-(((p - np.asarray(c)) / np.asarray(r)) ** 2).sum(-1))

        front = smoothstep(-0.02, 0.06, p[..., 2])
        chin = smoothstep(1.594, 1.545, p[..., 1]) * front
        d[..., 1] -= 0.017 * self.get("jawOpen") * chin
        d[..., 2] += 0.010 * self.get("jawForward") * chin
        d[..., 0] += 0.010 * (self.get("jawLeft") - self.get("jawRight")) * chin
        for s in (1, -1):
            cheek = bump([s * 0.052, 1.594, 0.072], [0.022, 0.024, 0.040])
            puff = 0.013 * self.get("cheekPuff")
            lift = 0.006 * self.pair("cheekSquint", s) + 0.005 * self.pair("mouthSmile", s)
            d[..., 0] += s * cheek * (puff * 0.8 + lift * 0.5)
            d[..., 2] += cheek * (puff * 0.7 + lift)
            d[..., 1] += cheek * lift
            nose = bump([s * 0.010, 1.624, 0.106], [0.009, 0.010, 0.02])
            d[..., 1] += 0.005 * self.pair("noseSneer", s) * nose
        return d

    def on_skin(self, x, y, lift):
        """Place flat (x, y) points on the front of the face."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        # find the skin that ends up here once the jaw has moved
        px, py = x, y
        for _ in range(6):
            move = self.push(np.stack([px, py, np.full(x.shape, 0.10)], -1))
            px, py = x - move[..., 0], y - move[..., 1]
        final = x, y
        x, y = px, py
        lo, hi = np.zeros(x.shape), np.full(x.shape, 0.22)
        for _ in range(26):
            mid = (lo + hi) / 2
            inside = skull(np.stack([x, y, mid], -1)) < 0
            lo, hi = np.where(inside, mid, lo), np.where(inside, hi, mid)
        p = np.stack([x, y, lo], -1)
        e = 1e-4
        n = np.stack([skull(p + d) - skull(p - d) for d in np.eye(3) * e], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        moved = self.push(p)
        moved[..., :2] = 0  # sideways motion is already in the drawn shape
        p[..., 0], p[..., 1] = final
        return p + moved + n * np.asarray(lift)[..., None], n

    def eye_edges(self, s, t):
        """Upper and lower lid height (from the eye centre) at t in -1..1."""
        arch = np.sqrt(np.maximum(1 - t * t, 0))
        top, bottom = 0.0188 * arch ** 0.92, -0.0150 * arch
        wide = self.pair("eyeWide", s)
        squint = self.pair("eyeSquint", s)
        blink = self.pair("eyeBlink", s)
        cover = np.clip(0.20 - 0.24 * wide + 0.24 * squint + 0.24 * self.pair("eyeLookDown", s), 0, 1)
        lift = 0.03 + 0.46 * squint + 0.14 * self.pair("cheekSquint", s) + 0.10 * self.pair("mouthSmile", s)
        shut = bottom * 0.50
        lid = top * (1 - cover)
        low = bottom * (1 - np.clip(lift, 0, 1))
        return top, bottom, lid + (shut - lid) * blink, low + (shut + 0.0012 - low) * blink

    # --- eyes
    def eyes(self, s, parts):
        cx, cy = s * EYE[0], EYE[1]
        half = 0.0202
        t = np.linspace(-1, 1, 33)[:, None]
        v = np.linspace(0, 1, 13)[None]
        top, bottom, lid, low = self.eye_edges(s, t)
        parts.sheet("white", "#fbf7f0", cx + half * t, cy + bottom + (top - bottom) * v, 0.0010, self, bone_name="head")
        # iris, pupil and two highlights slide over the white
        side = self.pair("eyeLookOut", s) - self.pair("eyeLookIn", s)
        ix = cx - s * 0.0006 + s * 0.0070 * side
        iy = cy + 0.0012 + 0.0048 * (self.pair("eyeLookUp", s) - self.pair("eyeLookDown", s))
        eye = "leftEye" if s > 0 else "rightEye"
        for colour, r, dx, dy, lift in (
            ("#4a2a18", 0.0112, 0, 0, 0.0018),
            ("#120c0b", 0.0062, 0, 0, 0.0025),
            ("#ffffff", 0.0028, 0.0034, 0.0042, 0.0032),
            ("#ffffff", 0.0012, -0.0036, -0.0038, 0.0032),
        ):
            a = np.linspace(0, 2 * np.pi, 29)[:, None]
            rad = np.linspace(0, 1, 4)[None] * r
            parts.sheet("gloss", colour, ix + dx - np.cos(a) * rad, iy + dy + np.sin(a) * rad, lift, self, bone_name=eye)
        # lids are skin-coloured shutters in front of the eye
        grow = 1.10
        parts.sheet("skin", SKIN, cx + half * grow * t, cy + lid + (top * grow + 0.0012 - lid) * v, 0.0042 - 0.0034 * v ** 3, self)
        parts.sheet("skin", SKIN, cx + half * grow * t, cy + bottom * grow - 0.0015 + (low - bottom * grow + 0.0015) * v, 0.0042 - 0.0034 * (1 - v) ** 3, self)
        parts.tube("dark", BROW, cx + half * 1.03 * t[:, 0], cy + lid[:, 0], 0.0044, 0.0014 * (1 - 0.55 * t[:, 0] ** 4), self)

    def brow(self, s, parts):
        t = np.linspace(0, 1, 22)  # 0 is next to the nose
        up_in = self.get("browInnerUp")
        up_out = self.pair("browOuterUp", s)
        down = self.pair("browDown", s)
        x = s * (0.0155 + 0.0430 * t - 0.0050 * down * (1 - t))
        y = 1.6885 + 0.0066 * np.sin(np.pi * (0.12 + 0.72 * t)) - 0.004 * t
        y = y + 0.0150 * up_in * (1 - t) ** 1.2 + 0.0145 * up_out * t ** 0.8 - down * (0.0100 * (1 - t) + 0.0035 * t)
        r = 0.0034 * np.sqrt(np.clip(1.15 - (1.5 * t - 0.62) ** 2, 0.05, 1))
        parts.tube("dark", BROW, x, y, 0.0014, r, self, flat=0.60)

    # --- mouth
    def mouth(self, parts):
        g = self.get
        t = np.linspace(-1, 1, 41)
        L, R = np.clip(t, 0, 1), np.clip(-t, 0, 1)  # its left is +X
        side = lambda name: self.pair(name, 1) * L + self.pair(name, -1) * R
        # lips lift as a whole on each side, so the middle moves with both
        half = smoothstep(-0.6, 0.6, t)
        lips = lambda name: self.pair(name, 1) * half + self.pair(name, -1) * (1 - half)
        open_jaw = g("jawOpen") * (1 - 0.92 * g("mouthClose"))
        narrow = 1 - 0.50 * g("mouthPucker") - 0.34 * g("mouthFunnel") - 0.10 * g("jawOpen")
        wide = 1 + 0.17 * side("mouthSmile") + 0.20 * side("mouthStretch") + 0.09 * side("mouthDimple")
        x = 0.0232 * t * narrow * wide
        x = x + 0.013 * (g("mouthLeft") - g("mouthRight")) + 0.007 * (g("jawLeft") - g("jawRight"))
        corner = 0.0026 + 0.0105 * side("mouthSmile") - 0.0110 * side("mouthFrown") - 0.004 * side("mouthStretch")
        base = 1.5830 + corner * np.abs(t) ** 1.7 + 0.004 * g("mouthShrugLower")
        base = base - 0.0065 * open_jaw * np.abs(t) ** 1.7
        bow = np.sqrt(np.maximum(1 - np.abs(t) ** 2.2, 0))
        up = 0.0035 * open_jaw + 0.0085 * g("mouthFunnel") + 0.0035 * g("mouthPucker") + 0.0110 * lips("mouthUpperUp") + 0.003 * g("mouthShrugUpper")
        dn = 0.0235 * open_jaw + 0.0085 * g("mouthFunnel") + 0.0030 * g("mouthPucker") + 0.0100 * lips("mouthLowerDown")
        top, low = base + up * bow, base - dn * bow
        gap = top - low
        out = 0.007 * g("mouthPucker") + 0.0055 * g("mouthFunnel")
        v = np.linspace(0, 1, 9)[None]
        X = x[:, None]
        parts.sheet("dark", "#3a1114", X, low[:, None] + gap[:, None] * v, 0.0012, self)
        # with the jaw shut, parted lips show closed teeth and not a dark mouth
        shut = 0.0110 * lips("mouthUpperUp") + 0.0100 * lips("mouthLowerDown")
        teeth = np.maximum(np.minimum(gap * 0.36, 0.0062), 0.92 * shut * bow)
        parts.sheet("white", "#fffaf2", X * 0.90, top[:, None] - teeth[:, None] * (1 - v), 0.0020, self)
        # tongue rests low inside, and can come out over the lip
        out_t = g("tongueOut")
        c = np.sqrt(np.maximum(1 - t ** 2, 0))
        height = np.minimum(gap * 0.42, 0.012) * c
        t_top = low + height + 0.0025 * out_t * c
        t_low = low - 0.021 * out_t * c
        parts.sheet("skin", "#c65f5f", X * (0.70 - 0.08 * out_t), t_low[:, None] + (t_top - t_low)[:, None] * v, 0.0016 + 0.0062 * out_t * np.sin(np.pi * np.clip(v, 0.02, 0.98)), self)
        taper = 0.24 + 0.76 * np.sqrt(np.maximum(1 - t ** 2, 0))
        press = 0.5 * (self.pair("mouthPress", 1) + self.pair("mouthPress", -1))
        full = 1 + 0.38 * g("mouthPucker") + 0.25 * g("mouthFunnel") - 0.35 * press
        parts.tube("skin", LIP, x, top + 0.0018, 0.0008 + out, 0.0036 * taper * full * (1 - 0.75 * g("mouthRollUpper")), self)
        parts.tube("skin", LIP, x, low - 0.0022, 0.0010 + out, 0.0045 * taper * full * (1 - 0.75 * g("mouthRollLower")), self)

    def draw(self):
        parts = Pieces()
        for s in (1, -1):
            self.eyes(s, parts)
            self.brow(s, parts)
        self.mouth(parts)
        return parts.items


class Pieces:
    def __init__(self):
        self.items = []

    def add(self, material, colour, p, n, bone_name):
        rows, cols = p.shape[:2]
        i = np.arange(rows * cols).reshape(rows, cols)
        a, b, c, d = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel()
        faces = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
        v = p.reshape(-1, 3)
        self.items.append(dict(
            v=v, n=n.reshape(-1, 3), f=faces, material=material,
            c=np.tile(rgb(colour), (len(v), 1)), w={bone_name: np.ones(len(v))},
        ))

    def sheet(self, material, colour, x, y, lift, face, bone_name="head"):
        x, y, lift = np.broadcast_arrays(x, y, np.asarray(lift, float))
        p, n = face.on_skin(x, y, lift)
        self.add(material, colour, p, n, bone_name)

    def tube(self, material, colour, x, y, lift, radius, face, flat=1.0):
        path, n = face.on_skin(x, y, np.full(np.shape(x), lift))
        along = np.gradient(path, axis=0)
        along /= np.maximum(np.linalg.norm(along, axis=1, keepdims=True), 1e-9)
        across = np.cross(n, along)
        a = np.linspace(0, 2 * np.pi, 13)[None, :, None]
        r = np.asarray(radius)[:, None, None]
        ring = np.cos(a) * across[:, None] + np.sin(a) * n[:, None] * flat
        self.add(material, colour, path[:, None] + ring * r, ring, "head")


def face_parts():
    """Head skin, hair and features, each with 52 blendshape offsets."""
    v, n, f = surface(head_shape, (-0.12, 1.49, -0.13), (0.12, 1.80, 0.14), 0.0036)
    blush = sum(np.exp(-(((v - [s * 0.056, 1.608, 0.075]) / [0.021, 0.016, 0.05]) ** 2).sum(1)) for s in (1, -1))
    c = rgb(SKIN) + 0.26 * blush[:, None] * (rgb("#cf6a4c") - rgb(SKIN))
    head = dict(v=v, n=n, f=f, c=c, material="skin", w={"head": np.ones(len(v))})
    v2, n2, f2 = surface(hair_shape, (-0.14, 1.47, -0.15), (0.14, 1.84, 0.12), 0.0032)
    hair = dict(v=v2, n=n2, f=f2, c=np.tile(rgb(HAIR), (len(v2), 1)), material="hair", w={"head": np.ones(len(v2))})
    parts = [head, hair] + Face().draw()
    for p in parts:
        p["morph"] = []
    for name in ARKIT:
        face = Face(**{name: 1.0})
        drawn = [head["v"] + face.push(head["v"]), hair["v"]] + [q["v"] for q in face.draw()]
        for p, target in zip(parts, drawn):
            p["morph"].append(target - p["v"])
    for p in parts:
        p["v"] = place_head(p["v"])
        p["morph"] = [m * HEAD_SIZE for m in p["morph"]]
    return parts


# ---------------------------------------------------------------- GLB file

MATERIALS = {
    "skin": dict(roughnessFactor=0.62),
    "cloth": dict(roughnessFactor=0.92),
    "hair": dict(roughnessFactor=0.55),
    # The glint in the eye is painted on. Shiny eyes also catch the lamp when the head turns, which hides the pupil.
    "white": dict(roughnessFactor=0.65),
    "gloss": dict(roughnessFactor=0.75),
    "dark": dict(roughnessFactor=0.80),
}


def merge(parts):
    """Join parts that share a material, to keep drawing fast."""
    out = {}
    for p in parts:
        out.setdefault(p["material"], []).append(p)
    merged = []
    for material, group in out.items():
        offset, faces = 0, []
        for p in group:
            faces.append(p["f"] + offset)
            offset += len(p["v"])
        names = sorted({k for p in group for k in p["w"]})
        item = dict(
            material=material, f=np.concatenate(faces),
            v=np.concatenate([p["v"] for p in group]),
            n=np.concatenate([p["n"] for p in group]),
            c=np.concatenate([p["c"] for p in group]),
            w={k: np.concatenate([p["w"].get(k, np.zeros(len(p["v"]))) for p in group]) for k in names},
        )
        if "morph" in group[0]:
            item["morph"] = [np.concatenate(m) for m in zip(*[p["morph"] for p in group])]
        merged.append(item)
    return merged


def rounded(metres):
    """To the nearest 1/16384 m (0.06 mm). Nobody can see it, and the file compresses much better."""
    return (np.round(metres * 16384) / 16384).astype("<f4")


class Glb:
    def __init__(self):
        self.blob = bytearray()
        self.views, self.accessors = [], []

    def view(self, data, target=None, stride=None):
        while len(self.blob) % 4:
            self.blob.append(0)
        view = dict(buffer=0, byteOffset=len(self.blob), byteLength=data.nbytes)
        if target:
            view["target"] = target
        if stride:
            view["byteStride"] = stride
        self.blob += data.tobytes()
        self.views.append(view)
        return len(self.views) - 1

    def accessor(self, data, component, kind, bounds=False, **extra):
        a = dict(bufferView=self.view(data, extra.pop("target", None), extra.pop("stride", None)), componentType=component, count=len(data), type=kind, **extra)
        if bounds:
            a["min"], a["max"] = data.min(0).tolist(), data.max(0).tolist()
        self.accessors.append(a)
        return len(self.accessors) - 1

    def sparse(self, delta):
        """Store only the points that a blendshape moves."""
        delta = rounded(delta)
        moved = np.flatnonzero(np.abs(delta).max(1) > 0)
        a = dict(componentType=5126, count=len(delta), type="VEC3",
                 min=np.minimum(delta.min(0), 0).tolist(), max=np.maximum(delta.max(0), 0).tolist())
        if len(moved):
            a["sparse"] = dict(
                count=len(moved),
                indices=dict(bufferView=self.view(moved.astype("<u4")), componentType=5125),
                values=dict(bufferView=self.view(delta[moved])),
            )
        self.accessors.append(a)
        return len(self.accessors) - 1

    def primitive(self, part, order, material):
        w = np.stack([part["w"].get(k, np.zeros(len(part["v"]))) for k in order], 1)
        top = np.argsort(-w, axis=1)[:, :4]
        share = np.take_along_axis(w, top, 1)
        share /= share.sum(1, keepdims=True)
        top = np.where(share > 0, top, 0)
        # whole numbers out of 255 that still add up to 255
        share = np.floor(share * 255 + 0.5).astype(int)
        share[:, 0] += 255 - share.sum(1)
        normal = np.zeros((len(part["n"]), 4), "i1")
        normal[:, :3] = np.round(part["n"] * 127)
        colour = np.clip(np.round(part["c"] * 65535 / 128) * 128, 0, 65535).astype("<u2")
        colour = np.concatenate([colour, np.full((len(colour), 1), 65535, "<u2")], 1)
        prim = dict(
            material=material,
            indices=self.accessor(part["f"].astype("<u4").ravel(), 5125, "SCALAR", target=34963),
            attributes=dict(
                POSITION=self.accessor(rounded(part["v"]), 5126, "VEC3", True, target=34962),
                NORMAL=self.accessor(normal, 5120, "VEC3", normalized=True, target=34962, stride=4),
                COLOR_0=self.accessor(colour, 5123, "VEC4", normalized=True, target=34962),
                JOINTS_0=self.accessor(top.astype("u1"), 5121, "VEC4", target=34962),
                WEIGHTS_0=self.accessor(share.astype("u1"), 5121, "VEC4", normalized=True, target=34962),
            ),
        )
        if "morph" in part:
            prim["targets"] = [dict(POSITION=self.sparse(m)) for m in part["morph"]]
        return prim


def write(meshes):
    glb = Glb()
    names = list(BONES)
    skin_joints = [n for n in names if not n.endswith("Tip")]
    nodes = []
    for n in names:
        parent, pos = BONES[n]
        rel = pos - (BONES[parent][1] if parent else 0)
        node = dict(name=n, translation=np.round(rel, 6).tolist())
        children = [names.index(c) for c in names if BONES[c][0] == n]
        if children:
            node["children"] = children
        nodes.append(node)
    inverse = np.tile(np.eye(4, dtype="<f4"), (len(skin_joints), 1, 1))
    for i, n in enumerate(skin_joints):
        inverse[i, 3, :3] = -BONES[n][1]  # column-major
    inverse_id = glb.accessor(inverse.reshape(-1, 16), 5126, "MAT4")
    materials = [dict(name=k, doubleSided=True, pbrMetallicRoughness=dict(metallicFactor=0, **v)) for k, v in MATERIALS.items()]
    out, roots = [], [0]
    for name, parts in meshes.items():
        prims = [glb.primitive(p, skin_joints, list(MATERIALS).index(p["material"])) for p in merge(parts)]
        mesh = dict(name=name, primitives=prims)
        if "targets" in prims[0]:
            mesh["weights"] = [0.0] * len(ARKIT)
            mesh["extras"] = dict(targetNames=ARKIT)
        out.append(mesh)
        nodes.append(dict(name=name, mesh=len(out) - 1, skin=0))
        roots.append(len(nodes) - 1)
    doc = dict(
        asset=dict(version="2.0", generator="tools/character/build_character.py"),
        extensionsUsed=["KHR_mesh_quantization"], extensionsRequired=["KHR_mesh_quantization"],
        scene=0, scenes=[dict(nodes=roots)], nodes=nodes, meshes=out, materials=materials,
        skins=[dict(joints=[names.index(n) for n in skin_joints], inverseBindMatrices=inverse_id, skeleton=0)],
        accessors=glb.accessors, bufferViews=glb.views, buffers=[dict(byteLength=len(glb.blob))],
    )
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    glb.blob += b"\0" * (-len(glb.blob) % 4)
    size = 12 + 8 + len(text) + 8 + len(glb.blob)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, size))
        f.write(struct.pack("<I4s", len(text), b"JSON") + text)
        f.write(struct.pack("<I4s", len(glb.blob), b"BIN\0") + bytes(glb.blob))
    points = sum(len(p["v"]) for parts in meshes.values() for p in parts)
    print(f"{OUT.name}: {size / 1e6:.1f} MB, {points:,} points, {len(skin_joints)} bones, {len(ARKIT)} blendshapes")


if __name__ == "__main__":
    build_skeleton()
    left = hand_part()
    write({
        "Body": [sweater_part(), neck_part()],
        "LeftHand": [left],
        "RightHand": [mirror(left)],
        "Face": face_parts(),
    })
