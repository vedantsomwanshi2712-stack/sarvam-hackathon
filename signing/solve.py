"""Step 2. Turn tracked points into joint movements any humanoid character can play.

    python signing/solve.py tracked.json motion.json --source "who signed it, licence"

Output: one rotation per joint per frame, plus face values. Joint names follow the
VRM standard (leftUpperArm, rightIndexProximal and so on), measured from a T-pose
with the character facing +Z. Any character with those joints can use the file.

The right arm is solved as a mirrored left arm, so there is only one set of rules.
"""
import argparse
import json

import numpy as np
from scipy.ndimage import gaussian_filter1d, median_filter
from scipy.spatial.transform import Rotation as R

FINGERS = {"Index": 5, "Middle": 9, "Ring": 13, "Little": 17}
THUMB_REST = np.array([np.sqrt(0.5), 0.0, np.sqrt(0.5)])  # half way between sideways and forwards
MIRROR = np.array([-1.0, 1.0, 1.0])


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def basis(x, y_hint):
    """Rotation whose X axis is x and whose Y axis is as close to y_hint as possible."""
    x = unit(x)
    z = unit(np.cross(x, y_hint))
    return R.from_matrix(np.stack([x, np.cross(z, x), z], axis=-1))


def swing(a, b):
    """Shortest rotation from direction a to direction b."""
    a, b = unit(a), unit(b)
    q = np.concatenate([np.cross(a, b), [1.0 + a @ b]])
    return R.from_quat(q / np.linalg.norm(q)) if np.linalg.norm(q) > 1e-6 else R.from_rotvec([0, np.pi, 0])


def fill(values, known):
    """Fill gaps by moving smoothly between the frames on each side."""
    t = np.arange(len(values))
    if not known.any():
        return np.zeros_like(values)
    return np.stack([np.interp(t, t[known], c[known]) for c in values.reshape(len(t), -1).T], -1).reshape(values.shape)


def steady(values, sigma):
    """Drop one-frame glitches, then smooth lightly. Works on plain numbers."""
    values = median_filter(values, size=(3,) + (1,) * (values.ndim - 1), mode="nearest")
    return gaussian_filter1d(values, sigma, axis=0, mode="nearest")


def steady_rot(quats, known, sigma):
    """The same for rotations: line up signs, fill, smooth, make unit length again."""
    q = quats.copy()
    last = None
    for i in np.flatnonzero(known):
        if last is not None and q[i] @ last < 0:
            q[i] = -q[i]
        last = q[i]
    if last is None:
        q[:] = [0, 0, 0, 1]
        return R.from_quat(q)
    return R.from_quat(unit(steady(fill(q, known), sigma)))


def arm_points(body, world, side_ids, scale, flip):
    """Shoulder, elbow and wrist in 3D. The picture gives left-right and up-down.
    Depth comes from bone length: an arm that looks short must point at the camera."""
    ids = list(side_ids)
    flat = body[:, ids, :2] * [1, -1] / scale
    depth = -world[:, ids, 2]
    out = np.zeros((len(body), 3, 3))
    out[..., :2] = flat
    for k, floor in ((1, 0.80), (2, 0.68)):
        d = flat[:, k] - flat[:, k - 1]
        seen = np.linalg.norm(d, axis=1)
        length = max(np.percentile(seen, 95), floor)
        size = np.sqrt(np.maximum(0, length**2 - seen**2))
        toward = depth[:, k] - depth[:, k - 1]
        # Signing happens in front of the body, so go backwards only on clear evidence.
        sign = np.tanh((toward + 0.06) / 0.04)
        out[:, k, 2] = out[:, k - 1, 2] + size * gaussian_filter1d(sign, 1.5)
    return out * (MIRROR if flip else 1)


def solve_hand(p):
    """One hand's 21 points (left-hand convention) to hand rotation and finger rotations."""
    along = unit(p[[5, 9, 13]].mean(0) - p[0])
    across = p[5] - p[17]
    hand = basis(along, np.cross(across, along))
    q = hand.inv().apply(p - p[0])
    rots = {}
    for name, k in FINGERS.items():
        a, b, c = (unit(q[k + i + 1] - q[k + i]) for i in range(3))
        curl = np.arctan2(-a[1], a[0] if abs(a[0]) > 0.15 else 0.15 * (1 if a[0] >= 0 else -1))
        spread = np.arctan2(-a[2], max(a[0], 0.2)) * np.clip(np.cos(curl), 0, 1)
        curl, spread = np.clip(curl, -0.45, 1.75), np.clip(spread, -0.45, 0.45)
        rots[name + "Proximal"] = R.from_euler("YZ", [spread, -curl])
        side = R.from_euler("Y", spread).apply([0, 0, 1])
        for joint, u, v, top in (("Intermediate", a, b, 1.95), ("Distal", b, c, 1.4)):
            bend = np.arctan2(-np.cross(u, v) @ side, u @ v)
            rots[name + joint] = R.from_euler("Z", -np.clip(bend, -0.15, top))
    parent = R.identity()
    for joint, i in (("Metacarpal", 1), ("Proximal", 2), ("Distal", 3)):
        want = parent.inv().apply(unit(q[i + 1] - q[i]))
        rots["Thumb" + joint] = swing(THUMB_REST, want)
        parent = parent * rots["Thumb" + joint]
    return hand, rots


def solve(data, sigma=0.9):
    frames = data["frames"]
    n = len(frames)
    have = np.array([f["body"] is not None for f in frames])
    blank = {"image": np.zeros((33, 4)), "world": np.zeros((33, 3))}
    body = fill(np.array([(f["body"] or blank)["image"] for f in frames], float), have)
    world = fill(np.array([(f["body"] or blank)["world"] for f in frames], float), have)
    body[..., :2] = steady(body[..., :2], sigma * 0.8)
    world = steady(world, sigma * 1.5)
    scale = np.percentile(np.linalg.norm(body[:, 11, :2] - body[:, 12, :2], axis=1), 80)
    bones = {}

    # Upper body: lean from the shoulder line, and a damped turn because depth is unsure.
    line = body[:, 11, :2] - body[:, 12, :2]
    turn = np.arctan2(world[:, 11, 2] - world[:, 12, 2], np.abs(world[:, 11, 0] - world[:, 12, 0]))
    lean = -np.arctan2(line[:, 1], line[:, 0])
    chest = R.from_euler("YZ", np.stack([(turn - np.median(turn)) * 0.5, lean - np.median(lean)], 1))
    half = R.from_rotvec(chest.as_rotvec() * 0.5)
    bones["spine"], bones["chest"] = half, half

    # Hands count as resting when they hang below the elbows. Used to find a neutral head.
    resting = np.all(body[:, [15, 16], 1] > body[:, [13, 14], 1] + 0.4 * scale, axis=1)
    head_ok = np.array([f["face"] is not None for f in frames])
    head = R.from_matrix([f["face"]["head"] if f["face"] else np.eye(3) for f in frames])
    head = steady_rot(head.as_quat(), head_ok, sigma)
    if (resting & head_ok).sum() >= 3:
        head = head[np.flatnonzero(resting & head_ok)].mean().inv() * head
    local = chest.inv() * head
    bones["neck"] = R.from_rotvec(local.as_rotvec() * 0.4)
    bones["head"] = bones["neck"].inv() * local

    points = {"nose": body[:, 0, :2] * [1, -1] / scale}
    for side, ids in (("left", (11, 13, 15)), ("right", (12, 14, 16))):
        flip = side == "right"
        arm = arm_points(body, world, ids, scale, flip)
        points[side] = arm * (MIRROR if flip else 1)
        torso = chest if not flip else R.from_quat(chest.as_quat() * [1, -1, -1, 1])
        upper, fore = unit(arm[:, 1] - arm[:, 0]), unit(arm[:, 2] - arm[:, 1])

        # The elbow is a hinge. When the arm is straight the hinge can't be seen, so use a usual one.
        hinge = -np.cross(upper, fore)
        usual = np.cross([0.0, 0.0, 1.0], upper)
        weight = np.clip(np.linalg.norm(hinge, axis=1, keepdims=True) / 0.5, 0, 1)
        up = unit(gaussian_filter1d(unit(hinge) * weight + unit(usual) * (1 - weight), sigma, axis=0))
        upper_rot, fore_rot = basis(upper, up), basis(fore, up)

        ok = np.zeros(n, bool)
        hand_q, finger_q = np.tile([0.0, 0, 0, 1], (n, 1)), {}
        for i, f in enumerate(frames):
            if not f[side] or f[side]["score"] < 0.5:
                continue
            p = np.array(f[side]["world"]) * [1, -1, -1] * (MIRROR if flip else 1)
            hand, fingers = solve_hand(p)
            rel = fore_rot[i].inv() * hand
            if rel.magnitude() > np.radians(178):
                continue
            ok[i] = True
            hand_q[i] = rel.as_quat()
            for k, r in fingers.items():
                finger_q.setdefault(k, np.tile([0.0, 0, 0, 1], (n, 1)))[i] = r.as_quat()
        rel = steady_rot(hand_q, ok, sigma)

        # Turning the palm is done by the forearm. Give it most of the twist, the wrist the rest.
        q = rel.as_quat()
        twist = 2 * np.arctan2(q[:, 0], q[:, 3])
        twist = np.unwrap((twist + np.pi) % (2 * np.pi) - np.pi)
        fore_twist = R.from_rotvec(np.outer(twist * 0.7, [1, 0, 0]))
        solved = {"UpperArm": torso.inv() * upper_rot,
                  "LowerArm": upper_rot.inv() * fore_rot * fore_twist,
                  "Hand": fore_twist.inv() * rel}
        for k, v in finger_q.items():
            solved[k] = steady_rot(v, ok, sigma)
        for k, r in solved.items():
            q = r.as_quat() * ([1, -1, -1, 1] if flip else [1, 1, 1, 1])
            bones[side + k] = R.from_quat(q)

    face_ok = head_ok
    face = {}
    if face_ok.any():
        for name in next(f["face"] for f in frames if f["face"])["shapes"]:
            raw = np.array([f["face"]["shapes"][name] if f["face"] else 0.0 for f in frames])
            v = steady(fill(raw[:, None], face_ok), sigma)[:, 0]
            # Take away the signer's resting face, so only real expression is copied.
            if name.startswith("brow") and (resting & face_ok).sum() >= 3:
                v = v - np.median(v[resting & face_ok])
            face[name] = np.clip(v, 0, 1).round(3).tolist()
    out = {}
    for name, r in bones.items():
        q = r.as_quat()
        for i in range(1, n):
            if q[i] @ q[i - 1] < 0:
                q[i] = -q[i]
        out[name] = q.round(4).tolist()
    return {"version": 1, "fps": data["fps"], "count": n, "thumbRest": THUMB_REST.round(4).tolist(),
            "bones": out, "face": face, "points": {k: v.round(3).tolist() for k, v in points.items()}}


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("tracked")
    a.add_argument("out")
    a.add_argument("--source", required=True, help="who signed it and the licence, kept with the motion")
    a.add_argument("--says", default="", help="what is being signed")
    a = a.parse_args()
    motion = solve(json.load(open(a.tracked)))
    motion["source"], motion["says"] = a.source, a.says
    json.dump(motion, open(a.out, "w"), separators=(",", ":"))
    print(f"{a.out}: {motion['count']} frames, {len(motion['bones'])} joints, {len(motion['face'])} face values")
