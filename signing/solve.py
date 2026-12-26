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

from fit import character_offsets, fit_hand
from shapes import held, notes, read_face

MIRROR = np.array([-1.0, 1.0, 1.0])


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def basis(x, y_hint):
    """Rotation whose X axis is x and whose Y axis is as close to y_hint as possible."""
    x = unit(x)
    z = unit(np.cross(x, y_hint))
    return R.from_matrix(np.stack([x, np.cross(z, x), z], axis=-1))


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


def arm_points(body, world, side_ids, scale, flip, fps):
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
    # One camera sees depth badly, and its small errors make the hands bob towards the viewer and back.
    out[..., 2] = gaussian_filter1d(out[..., 2], 0.12 * fps, axis=0, mode="nearest")
    return out * (MIRROR if flip else 1)


def fade(x, low, high):
    x = np.clip((x - low) / (high - low), 0, 1)
    return x * x * (3 - 2 * x)


class Build:
    """The character's own measurements, in units of its shoulder width."""
    o = character_offsets()
    width = 2 * (o["leftShoulder"][0] + o["leftUpperArm"][0])
    upper, fore = o["leftLowerArm"][0] / width, o["leftHand"][0] / width
    back = float(np.linalg.norm(o["chest"]) + np.linalg.norm(o["upperChest"])) / width  # waist to between the shoulders
    neck = np.array([0, 0.045, 0]) / width            # from between the shoulders up to the neck joint
    head = o["head"] / width                          # neck joint to head joint
    mouth = np.array([0, 0.064, 0.09]) / width        # head joint to mouth
    blade = o["leftShoulder"] / width                 # from between the shoulders to where the collarbone starts
    collar = o["leftUpperArm"] / width                # along the collarbone to the arm
    chest = np.array([0.6, 0.35])                     # half width and depth of the chest, seen from above
    skull = np.array([0, 0.12, -0.005]) / width       # head joint to the middle of the head
    skull_size = np.array([0.10, 0.13, 0.115]) / width


def elbow_axis(upper, fore, sigma):
    """The line the elbow bends about. A straight arm doesn't show it, so nearly straight
    frames borrow it from bent frames nearby, and only then from a usual one."""
    hinge = -np.cross(upper, fore)
    usual = np.cross([0.0, 0.0, 1.0], upper) + [0, 0.1, 0]
    return unit(gaussian_filter1d(hinge, sigma, axis=0) + 0.4 * gaussian_filter1d(hinge, 6.0, axis=0) + 0.03 * usual)


def reach(target, elbow_was, upper, fore):
    """Bend an arm so the wrist lands on target, keeping the elbow on the side it was on."""
    far = np.linalg.norm(target, axis=1, keepdims=True)
    d = np.clip(far, abs(upper - fore) + 0.12, (upper + fore) * 0.995)
    way = target / np.maximum(far, 1e-6)
    along = (upper**2 - fore**2 + d**2) / (2 * d)
    out = elbow_was - (elbow_was * way).sum(1, keepdims=True) * way
    # A straight arm shows no elbow direction, so lean on "down and a little back" there.
    # Not made unit length until after smoothing, so frames that show the elbow clearly count for more.
    out = gaussian_filter1d(out + 0.03 * np.array([0.3, -1.0, -0.2]), 2.0, axis=0)
    out = unit(out - (out * way).sum(1, keepdims=True) * way)
    elbow = way * along + out * np.sqrt(np.maximum(upper**2 - along**2, 0))
    return elbow, way * d


def gap_points(views, flat):
    """Where a hand is for judging the gap to the other hand. The first two trackers look at each hand
    on its own and can put touching fingertips apart. The last two see both hands in one picture, so
    trust them where they are sure and agree, and the fitted hand elsewhere."""
    a, b = views[:, 2], views[:, 3]
    sure = np.minimum(a[..., 2], b[..., 2]).mean(1)
    differ = np.linalg.norm(a[..., :2] - b[..., :2], axis=-1).mean(1)
    trust = gaussian_filter1d(fade(sure, 0.12, 0.28) * (1 - fade(differ, 0.05, 0.12)), 1.0)[:, None, None]
    return flat + trust * ((a[..., :2] + b[..., :2]) / 2 - flat)


def together(left, right):
    """The character's hands are not the signer's size, so fingertips that touch in the video would
    miss each other. When two hands are close, keep the gap between their nearest points the same.
    Returns how much to change that gap by, as x and y."""
    signer = left["points"][:, :, None] - right["points"][:, None]
    far = np.linalg.norm(signer, axis=-1)
    mine = [(h["own"] + h["wrist"][:, None])[..., :2] * m for h, m in ((left, 1), (right, MIRROR[:2]))]
    character = mine[0][:, :, None] - mine[1][:, None]
    share = np.exp(-(far - far.min((1, 2), keepdims=True)) / 0.03)
    share /= share.sum((1, 2), keepdims=True)
    change = ((signer - character) * share[..., None]).sum((1, 2)).clip(-0.3, 0.3)
    close = 1 - fade(far.min((1, 2)), 0.10, 0.35)
    return gaussian_filter1d(change * close[:, None], 1.0, axis=0)


def meet(left, right, lines, numbers):
    """Bring two hands together where the video shows them touching. One camera can't tell how far away
    each hand is, so without this they pass in front of each other. A line is [first frame, last frame,
    point on the right hand, point on the left hand], with the usual 21 hand points. "palm" also works."""
    def point(hand, name, side):
        own = hand["own"][:, [0, 5, 9, 13, 17]].mean(1) if name == "palm" else hand["own"][:, name]
        return (hand["wrist"] + own) * side
    for first, last, on_right, on_left in lines:
        share = gaussian_filter1d(((numbers >= first) & (numbers <= last)).astype(float), 1.5)[:, None]
        gap = point(left, on_left, 1) - point(right, on_right, MIRROR)
        size = np.linalg.norm(gap, axis=1, keepdims=True)
        gap *= (1 - 0.05 / np.maximum(size, 0.05)) * share  # skin meets skin a finger's width before the bones do
        left["wrist"] -= gap / 2
        right["wrist"] += gap / 2 * MIRROR


def sunk(upright, shoulder, elbow, wrist, hand):
    """How far the wrist must come forward so the forearm and hand stay in front of the chest."""
    along = [(t, shoulder + elbow + (wrist - elbow) * t, 0.12) for t in (0.4, 0.6, 0.8, 1.0)]
    along += [(1.0, shoulder + wrist + hand[:, k], 0.05) for k in (5, 9, 17, 8, 12, 20)]
    need = np.zeros(len(wrist))
    for share, point, thick in along:
        x, y, z = upright.apply(point).T
        front = Build.chest[1] * np.sqrt(np.clip(1 - (x / Build.chest[0]) ** 2, 0, None))
        here = fade(y, -1.75, -1.5) * (1 - fade(y, 0.0, 0.15)) * (np.abs(x) < Build.chest[0])
        need = np.maximum(need, here * (front + thick - z) / share)
    return np.maximum(gaussian_filter1d(need.clip(0, 0.8), 1.2), 0)


def resting_arm():
    """A relaxed arm (left) between signs. It hangs closer to the body than REST in character.js, with the
    elbow a little bent and the palm turned in, the way the signers in the videos stand."""
    turn = lambda x, y, z: R.from_euler("ZYX", [z, y, x], degrees=True).as_quat()
    out = {"Shoulder": turn(0, 0, 0), "UpperArm": turn(8, 0, -80), "LowerArm": turn(0, -24, 0), "Hand": turn(0, 0, 0)}
    c = 0.22
    for f in ("Index", "Middle", "Ring", "Little"):
        for joint, most in (("Proximal", 82), ("Intermediate", 98), ("Distal", 62)):
            out[f + joint] = turn(0, 0, -most * c)
    out["ThumbMetacarpal"] = turn(48 * c, 22 * c, -6 * c)
    out["ThumbProximal"], out["ThumbDistal"] = turn(0, 42 * c, 0), turn(0, 52 * c, 0)
    return out


def ease_between(a, b, w):
    """Rotations a turned towards the single rotation b, by w (0 to 1) in each frame."""
    q = (a.inv() * R.from_quat(b)).as_quat()
    for i in range(1, len(q)):  # keep going round the same way, or a half-turn flips in one frame
        if q[i] @ q[i - 1] < 0:
            q[i] = -q[i]
    if (w > 0.5).any() and np.median(q[w > 0.5, 3]) < 0:
        q = -q
    angle = 2 * np.arctan2(np.linalg.norm(q[:, :3], axis=1), q[:, 3])
    return a * R.from_rotvec(unit(q[:, :3]) * (angle * w)[:, None])


def ease_arm(a, b, w):
    """ease_between for a bone that lies along x. Where the bone points and how it is rolled are
    blended separately. Blended as one, a forearm that also has to roll over would swing out sideways."""
    def split(q):
        roll = 2 * np.arctan2(q[..., 0], q[..., 3])
        return R.from_quat(q) * R.from_rotvec(np.multiply.outer(roll, [-1.0, 0, 0])), roll
    points, roll = split(a.as_quat())
    rest_points, rest_roll = split(np.asarray(R.from_quat(b).as_quat()))
    roll = np.unwrap(roll)
    moving = (w > 0.05) & (w < 0.95)
    near = np.median(roll[moving]) if moving.any() else roll[0]
    rest_roll += 2 * np.pi * np.round((near - rest_roll) / (2 * np.pi))
    return ease_between(points, rest_points.as_quat(), w) * R.from_rotvec(np.outer(roll + (rest_roll - roll) * w, [1, 0, 0]))


def calm_down(rotations, seconds, fps):
    """Take the tremble out of slow moments and leave quick ones sharp.

    Trackers shake a little on every frame. While a hand is held still that shows as
    trembling, so smooth a lot there. While it moves fast the shake is invisible and
    smoothing would cut the corners off the sign, so smooth very little there.
    All joints passed in together share one speed, so they stay in step.
    """
    n = len(next(iter(rotations.values())))
    light, heavy = {}, {}
    speed = np.zeros(n)
    for name, r in rotations.items():
        q = r.as_quat()
        for i in range(1, n):
            if q[i] @ q[i - 1] < 0:
                q[i] = -q[i]
        light[name] = R.from_quat(unit(gaussian_filter1d(q, 0.028 * fps, axis=0, mode="nearest")))
        heavy[name] = R.from_quat(unit(gaussian_filter1d(q, seconds * fps, axis=0, mode="nearest")))
        # Speed is read from a smoothed copy, or the tremble itself would count as movement.
        middle = R.from_quat(unit(gaussian_filter1d(q, 0.06 * fps, axis=0, mode="nearest")))
        rate = np.zeros(n)
        rate[1:-1] = (middle[:-2].inv() * middle[2:]).magnitude() * fps / 2
        speed = np.maximum(speed, rate)
    still = gaussian_filter1d(1 - fade(speed, 0.5, 2.5), 0.05 * fps, mode="nearest")
    return {k: light[k] * R.from_rotvec((light[k].inv() * heavy[k]).as_rotvec() * still[:, None]) for k in rotations}


def shoulder_blade(upper, fps):
    """A raised or forward-reaching arm takes its shoulder along. Without this the arms look
    like they are pinned to a block. Left-hand convention, as an angle for the shoulder joint."""
    raised = np.arcsin(np.clip(upper[:, 1], -1, 1)) + np.radians(60)   # 0 when the arm hangs
    lift = np.radians(20) * fade(raised, 0.0, np.radians(140))
    ahead = np.radians(12) * np.clip(upper[:, 2], 0, 1)
    turns = gaussian_filter1d(np.stack([-ahead, lift], 1), 0.08 * fps, axis=0, mode="nearest")
    return R.from_euler("YZ", turns)


def palm_of(p):
    """Which way a hand faces, from its 21 points (left-hand convention)."""
    along = unit(p[[5, 9, 13]].mean(0) - p[0])
    return basis(along, np.cross(p[5] - p[17], along))


RESTING = resting_arm()


def wrist_seen(frames, side, scale, flip):
    """The wrist from the whole-body tracker, in the same measure as views_of."""
    at = [f["body2"][9 if side == "left" else 10] if f.get("body2") else [0, 0, 0] for f in frames]
    out = np.array(at, float) * [1 / scale, -1 / scale, 1]
    return out * ([-1, 1, 1] if flip else 1)


def views_of(frame, side, scale, flip):
    """Every tracker's picture of one hand, as x right, y up, in shoulder widths, plus confidence."""
    first = frame[side]
    rows = [np.column_stack([np.array(first["image"])[:, :2], np.full(21, 0.9)]) if first else np.zeros((21, 3))]
    rows += [np.array(v, float) for v in frame[side + "2"]] if frame.get(side + "2") else [np.zeros((21, 3))] * 3
    out = np.array(rows)
    out[..., :2] *= np.array([-1 if flip else 1, -1]) / scale
    out[..., 2] = np.where(out[..., 2] < 0.15, out[..., 2] * 0.3, out[..., 2])
    return out


def solve(data, sigma=0.9, start=None, end=None, noted=None):
    # Some videos were stretched to 25 pictures a second by showing every fifth one twice.
    # Copying that would freeze the character five times a second, so leave the copies out.
    frames, fps, noted = data["frames"], data["fps"], noted or {}
    numbers = np.arange(len(frames))
    if data.get("repeats"):
        every, at = data["repeats"]
        new = np.array([i % every != at for i in range(len(frames))])
        frames, fps, numbers = [f for f, k in zip(frames, new) if k], fps * (every - 1) / every, numbers[new]
        start, end = (None if x is None else int(new[:x].sum()) for x in (start, end))
    n = len(frames)
    have = np.array([f["body"] is not None for f in frames])
    blank = {"image": np.zeros((33, 4)), "world": np.zeros((33, 3))}
    body = fill(np.array([(f["body"] or blank)["image"] for f in frames], float), have)
    world = fill(np.array([(f["body"] or blank)["world"] for f in frames], float), have)
    for i, f in enumerate(frames):  # average the two trackers for shoulders, elbows and wrists
        for a, b in ((11, 5), (12, 6), (13, 7), (14, 8), (15, 9), (16, 10)):
            if f.get("body2") and f["body2"][b][2] > 0.3:
                body[i, a, :2] = (body[i, a, :2] + np.array(f["body2"][b][:2])) / 2
    body[..., :2] = steady(body[..., :2], sigma * 0.8)
    world = steady(world, sigma * 1.5)
    scale = np.percentile(np.linalg.norm(body[:, 11, :2] - body[:, 12, :2], axis=1), 80)
    bones, report, lowered = {}, {}, {}

    # Upper body: lean from the shoulder line, and a damped turn because depth is unsure.
    line = body[:, 11, :2] - body[:, 12, :2]
    turn = np.arctan2(world[:, 11, 2] - world[:, 12, 2], np.abs(world[:, 11, 0] - world[:, 12, 0]))
    lean = -np.arctan2(line[:, 1], line[:, 0])
    chest = R.from_euler("YZ", np.stack([(turn - np.median(turn)) * 0.5, lean - np.median(lean)], 1))
    # People also sway from the hips. The shoulders move sideways in the picture, so lean the spine
    # until Kiran's shoulders have moved as far. The chest then turns back to the angle measured above.
    across = steady((body[:, 11, 0] + body[:, 12, 0]) / 2 / scale, sigma * 1.5)
    sway = -np.arctan2(across - np.median(across), Build.back).clip(-0.2, 0.2)
    bones["spine"] = R.from_rotvec(chest.as_rotvec() * 0.5) * R.from_rotvec(np.outer(sway, [0, 0, 1]))
    bones["chest"] = bones["spine"].inv() * chest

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
    bones.update(calm_down(bones, 0.11, fps))

    # Where the mouth is, on the signer and on the character. A sign made at the chin must
    # land on the character's chin, even though the character has a taller face.
    middle = (body[:, 11, :2] + body[:, 12, :2]) / 2
    signer_mouth = (body[:, [9, 10], :2].mean(1) - middle) * [1, -1] / scale
    neck_rot = chest * bones["neck"]
    head_joint = chest.apply(Build.neck) + neck_rot.apply(Build.head)
    head_rot = neck_rot * bones["head"]
    mouth, skull = head_joint + head_rot.apply(Build.mouth), head_joint + head_rot.apply(Build.skull)
    face_shift = mouth[:, :2] - signer_mouth

    sides = {"left": (11, 13, 15), "right": (12, 14, 16)}
    seen_as = {}
    for side, ids in sides.items():
        flip = side == "right"
        arm = arm_points(body, world, ids, scale, flip, fps)
        torso = chest if not flip else R.from_quat(chest.as_quat() * [1, -1, -1, 1])
        upper, fore = unit(arm[:, 1] - arm[:, 0]), unit(arm[:, 2] - arm[:, 1])

        up = elbow_axis(upper, fore, sigma)
        upper_rot, fore_rot = basis(upper, up), basis(fore, up)

        # Hands: agree with all trackers at once. Frames where the 3D tracker saw the hand give the first guess.
        ok = np.array([bool(f[side]) for f in frames])
        solid = np.array([np.array(f[side]["world"]) * [1, -1, -1] * (MIRROR if flip else 1) if f[side]
                          else np.zeros((21, 3)) for f in frames])
        guess = np.tile([0.0, 0, 0, 1], (n, 1))
        for i in np.flatnonzero(ok):
            guess[i] = (fore_rot[i].inv() * palm_of(solid[i])).as_quat()
        palm_guess = fore_rot * steady_rot(guess, ok, 2.0)
        views = np.array([views_of(f, side, scale, flip) for f in frames])
        at = wrist_seen(frames, side, scale, flip)
        # When hands overlap, a tracker can follow the wrong one. The arm shows which hand is whose.
        other = wrist_seen(frames, "right" if side == "left" else "left", scale, flip)
        own, theirs = (np.linalg.norm(views[:, :, 0, :2] - w[:, None, :2], axis=-1) for w in (at, other))
        lost = (own > 0.3) & (theirs < own * 0.5) & (np.minimum(at[:, None, 2], other[:, None, 2]) > 0.5)
        views[lost, :, 2] *= 0.25
        hand = fit_hand(views, solid, ok, fore_rot.as_matrix(), palm_guess.as_matrix(), ok, at, fps,
                        noted=held(noted[side], numbers, flip) if noted.get(side) else None)
        report[side] = hand

        # Now move from the signer's proportions to the character's: put the character's hand
        # where the signer's hand was, then bend the arm to reach it.
        side_x = MIRROR[:2] if flip else np.ones(2)
        own = hand["metres"] / Build.width
        centre = own[:, [0, 5, 9, 13, 17]].mean(1)
        seen = hand["flat"][:, [0, 5, 9, 13, 17]].mean(1) - middle * [1, -1] / scale * side_x
        near_face = fade(seen[:, 1], -0.05, 0.30)[:, None]
        goal = np.column_stack([seen + near_face * face_shift * side_x, arm[:, 2, 2] + centre[:, 2]])
        seen_as[side] = {"hand": hand, "own": own, "wrist": goal - centre, "arm": arm, "torso": torso, "upper": upper,
                         "points": (gap_points(views, hand["flat"]) - middle[:, None] * [1, -1] / scale * side_x) * side_x}

    apart = together(seen_as["left"], seen_as["right"])
    seen_as["left"]["wrist"][:, :2] += apart / 2
    seen_as["right"]["wrist"][:, :2] -= apart / 2 * MIRROR[:2]
    meet(seen_as["left"], seen_as["right"], noted.get("meet", []), numbers)

    for side, ids in sides.items():
        flip = side == "right"
        hand, own, wrist, arm, torso, upper = (seen_as[side][k] for k in ("hand", "own", "wrist", "arm", "torso", "upper"))
        # Keep fingers out of the head: push the hand forward until every point is in front of it.
        about = own + wrist[:, None] - (skull * (MIRROR if flip else 1))[:, None]
        inside = 1 - (about[..., 0] / Build.skull_size[0]) ** 2 - (about[..., 1] / Build.skull_size[1]) ** 2
        surface = Build.skull_size[2] * np.sqrt(np.maximum(inside, 0))
        push = np.where(inside > 0, surface + 0.05 - about[..., 2], 0).max(1).clip(0, 0.6)
        wrist[:, 2] += np.maximum(gaussian_filter1d(push, 1.5), 0)
        collar = torso * shoulder_blade(torso.inv().apply(upper), fps)
        shoulder = torso.apply(Build.blade * [1, 0, 0]) + collar.apply(Build.collar)
        target = wrist - shoulder
        elbow, wrist = reach(target, arm[:, 1] - arm[:, 0], Build.upper, Build.fore)
        for _ in range(3):  # depth is the least sure measure, so an arm that would sink into the chest comes forward
            target[:, 2] += sunk(torso.inv(), shoulder, elbow, wrist, own)
            elbow, wrist = reach(target, arm[:, 1] - arm[:, 0], Build.upper, Build.fore)
        upper, fore = unit(elbow), unit(wrist - elbow)
        up = elbow_axis(upper, fore, sigma)
        upper_rot, fore_rot = basis(upper, up), basis(fore, up)
        rel = fore_rot.inv() * R.from_matrix(hand["palm"])

        # Turning the palm is done by the forearm. Share the twist between them so the wrist doesn't pinch.
        q = rel.as_quat()
        twist = 2 * np.arctan2(q[:, 0], q[:, 3])
        twist = np.unwrap((twist + np.pi) % (2 * np.pi) - np.pi)
        fore_twist = R.from_rotvec(np.outer(twist * 0.55, [1, 0, 0]))
        solved = {"Shoulder": torso.inv() * collar,
                  "UpperArm": collar.inv() * upper_rot,
                  "LowerArm": upper_rot.inv() * fore_rot * fore_twist,
                  "Hand": fore_twist.inv() * rel}
        solved = calm_down(solved, 0.11, fps)
        solved.update(calm_down({k: R.from_matrix(v) for k, v in hand["joints"].items()}, 0.11, fps))
        # A hand hanging by the hips says nothing and is often out of the picture, so the
        # trackers guess. Let the character stand relaxed there instead.
        height = (middle[:, 1] - body[:, ids[2], 1]) / scale
        down = gaussian_filter1d(1 - fade(height, -1.15, -0.85), 1.5)
        if side in noted.get("raised", {}):  # a flat hand held low is part of the sign, not a resting hand
            first_up, last_up = noted["raised"][side]
            down *= 1 - gaussian_filter1d(((numbers >= first_up) & (numbers <= last_up)).astype(float), 1.5)
        if side in noted.get("lowered", {}):  # a hand that is under a table in the video should not be guessed at
            first_down, last_down = noted["lowered"][side]
            down = np.maximum(down, gaussian_filter1d(((numbers >= first_down) & (numbers <= last_down)).astype(float), 1.5))
        lowered[side] = down
        for k, r in solved.items():
            r = (ease_arm if k in ("UpperArm", "LowerArm", "Hand") else ease_between)(r, RESTING[k], down)
            q = r.as_quat() * ([1, -1, -1, 1] if flip else [1, 1, 1, 1])
            bones[side + k] = R.from_quat(q)

    face_ok = head_ok
    face = {}
    if face_ok.any():
        for name in next(f["face"] for f in frames if f["face"])["shapes"]:
            raw = np.array([f["face"]["shapes"][name] if f["face"] else 0.0 for f in frames])
            v = steady(fill(raw[:, None], face_ok), sigma)[:, 0]
            # Take away how this signer's brows sit when relaxed. Use their calmest moments,
            # not their resting hands: a question face is often held after the hands drop.
            if name.startswith("eyeBlink"):  # looking down lowers the lids, but the eyes are still open
                look = np.array([f["face"]["shapes"][name.replace("Blink", "LookDown")] if f["face"] else 0.0 for f in frames])
                v = np.clip(v - 0.35 * steady(fill(look[:, None], face_ok), sigma)[:, 0], 0, 1) * 1.4
            if name.startswith("brow"):
                v = v - np.percentile(v, 10)
            face[name] = np.clip(v, 0, 1).round(3).tolist()
    # Pushing the chin up bends the mouth down. The tracker calls that a "shrug", which hardly shows
    # on the character, so show it as the frown people see.
    if "mouthShrugLower" in face:
        # Lips pressed together or smiling push the chin up too, and that is not a frown.
        other = np.max([face[k] for k in ("mouthPressLeft", "mouthPressRight", "mouthSmileLeft", "mouthSmileRight") if k in face], 0)
        bent = 0.9 * np.clip(np.array(face["mouthShrugLower"]) - 0.25, 0, 1) * (1 - np.clip(other / 0.25, 0, 1))
        for name in ("mouthFrownLeft", "mouthFrownRight"):
            face[name] = np.clip(np.array(face[name]) + bent, 0, 1).round(3).tolist()
    # On a turned head the far eye is measured badly, so both eyes close together.
    for kind in ("eyeBlink", "eyeSquint"):
        if kind + "Left" in face:
            both = np.mean([face[kind + "Left"], face[kind + "Right"]], axis=0).round(3).tolist()
            face[kind + "Left"] = face[kind + "Right"] = both
    read_face(face, noted.get("face", []), numbers)
    # Keep the signing, plus a moment on each side. The question face is held a little longer.
    up = np.flatnonzero(np.minimum(lowered["left"], lowered["right"]) < 0.5)
    first = max(0, int(up[0]) - 5) if start is None else start
    last = min(n, int(up[-1]) + 13) if end is None else end
    keep = slice(first, last)
    out = {}
    for name, r in bones.items():
        q = r.as_quat()
        for i in range(1, n):
            if q[i] @ q[i - 1] < 0:
                q[i] = -q[i]
        out[name] = q[keep].round(4).tolist()
    face = {k: v[keep] for k, v in face.items() if max(v[keep]) > 0.02}
    motion = {"version": 1, "fps": fps, "first": first, "count": last - first, "bones": out, "face": face}
    return motion, report


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("tracked")
    a.add_argument("out")
    a.add_argument("--source", required=True, help="who signed it and the licence, kept with the motion")
    a.add_argument("--says", default="", help="what is being signed")
    a.add_argument("--start", type=int, help="first frame to keep, if the automatic trim is wrong")
    a.add_argument("--end", type=int, help="frame to stop before, if the automatic trim is wrong")
    a = a.parse_args()
    motion, report = solve(json.load(open(a.tracked)), start=a.start, end=a.end,
                           noted=notes(a.out))
    motion["source"], motion["says"] = a.source, a.says
    json.dump(motion, open(a.out, "w"), separators=(",", ":"))
    miss = {k: round(float(np.nanmedian(v["miss"])), 3) for k, v in report.items()}
    print(f"typical miss in shoulder widths: {miss}")
    print(f"{a.out}: {motion['count']} frames, {len(motion['bones'])} joints, {len(motion['face'])} face values")
