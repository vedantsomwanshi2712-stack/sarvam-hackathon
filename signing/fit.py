"""Finds one steady hand shape per frame that agrees with every tracker.

A hand is not a cloud of 21 loose points. Fingers have fixed lengths and bend only
certain ways. So this starts from a proper hand skeleton (the character's own) and
adjusts its joints until, seen from the camera, it lands on the tracked points in
all frames at once. A tracker that is wrong in one frame is outvoted.

Everything here is a left hand. The right hand is mirrored before and after.
"""
import json
import pathlib
import struct

import numpy as np
import torch

GLB = pathlib.Path(__file__).parent.parent / "web/character/character.glb"
FINGERS = ["Index", "Middle", "Ring", "Little"]
# Which point is the parent of each of the 21 points
PARENT = [-1, 0, 1, 2, 3, 0, 5, 6, 7, 0, 9, 10, 11, 0, 13, 14, 15, 0, 17, 18, 19]


def character_offsets():
    """Joint positions of the character, read from its model file."""
    raw = GLB.read_bytes()
    size = struct.unpack("<I", raw[12:16])[0]
    nodes = json.loads(raw[20:20 + size])["nodes"]
    return {n["name"]: np.array(n.get("translation", [0, 0, 0]), float) for n in nodes if "name" in n}


def hand_offsets():
    o = character_offsets()
    names = ["ThumbMetacarpal", "ThumbProximal", "ThumbDistal", "ThumbTip"]
    names += [f + j for f in FINGERS for j in ("Proximal", "Intermediate", "Distal", "Tip")]
    return torch.tensor(np.array([[0, 0, 0]] + [o["left" + n] for n in names]), dtype=torch.float32)


def turn(axis, angle):
    """Rotation matrices about one axis (0 = x, 1 = y, 2 = z)."""
    c, s, o, i = torch.cos(angle), torch.sin(angle), torch.zeros_like(angle), torch.ones_like(angle)
    rows = {0: [i, o, o, o, c, -s, o, s, c], 1: [c, o, s, o, i, o, -s, o, c], 2: [c, -s, o, s, c, o, o, o, i]}[axis]
    return torch.stack(rows, -1).reshape(*angle.shape, 3, 3)


def six_to_matrix(v):
    x = torch.nn.functional.normalize(v[..., :3], dim=-1)
    y = torch.nn.functional.normalize(v[..., 3:] - (x * v[..., 3:]).sum(-1, keepdim=True) * x, dim=-1)
    return torch.stack([x, y, torch.linalg.cross(x, y)], -1)


def joint_rotations(fingers, thumb):
    """fingers: frames x 4 x (spread, bend, bend, bend). thumb: frames x (turn x, y, z, bend, bend)."""
    out = {}
    for i, f in enumerate(FINGERS):
        out[f + "Proximal"] = turn(1, fingers[:, i, 0]) @ turn(2, -fingers[:, i, 1])
        out[f + "Intermediate"] = turn(2, -fingers[:, i, 2])
        out[f + "Distal"] = turn(2, -fingers[:, i, 3])
    out["ThumbMetacarpal"] = turn(2, thumb[:, 2]) @ turn(1, thumb[:, 1]) @ turn(0, thumb[:, 0])
    out["ThumbProximal"] = turn(1, thumb[:, 3])
    out["ThumbDistal"] = turn(1, thumb[:, 4])
    return out


def pose_hand(offsets, palm, rots):
    """Where the 21 points are, relative to the wrist, for these joint rotations."""
    pts, frame = [torch.zeros(len(palm), 3)] + [None] * 20, {0: palm}
    names = ["ThumbMetacarpal", "ThumbProximal", "ThumbDistal", None]
    names += [n for f in FINGERS for n in (f + "Proximal", f + "Intermediate", f + "Distal", None)]
    for i in range(1, 21):
        up = PARENT[i]
        pts[i] = pts[up] + (frame[up] @ offsets[i])
        frame[i] = frame[up] @ rots[names[i - 1]] if names[i - 1] else frame[up]
    return torch.stack(pts, 1)


def outside(x, low, high):
    return (torch.relu(low - x) ** 2 + torch.relu(x - high) ** 2).sum()


def soft(r2, c):
    """Small misses count fully. Big misses stop mattering, so one bad tracker can't pull the hand away."""
    return r2 / (r2 + c * c)


def trust(views):
    """How far to believe the 3D tracker (view 0), point by point. When both close-ups (views 2
    and 3) agree with each other and not with it, it has mixed up fingers, for example by
    missing a pointing finger on a fist."""
    a, b = views[:, 2], views[:, 3]
    agree = ((a[..., :2] - b[..., :2]).norm(dim=-1) < 0.06) & (torch.minimum(a[..., 2], b[..., 2]).mean(-1, keepdim=True) > 0.25)
    off = (views[:, 0, :, :2] - (a[..., :2] + b[..., :2]) / 2).norm(dim=-1)
    return torch.where(agree, 0.05 + 0.95 * torch.exp(-(off / 0.08) ** 2), torch.ones_like(off))


def fold_thumb(pts, weights):
    """How far the thumb is from where the notes say it rests: side of the fist, across the
    fingers, or touching the index tip. Skin is about 8 mm from the bone line on each side."""
    tip, gap = pts[:, 4], lambda a: torch.relu((pts[:, 4] - a).norm(dim=-1) - 0.016)
    side = (pts[:, 6] + pts[:, 7]) / 2
    across = (pts[:, 10] + pts[:, 11]) / 2
    cost = torch.stack([gap(side), gap(across), gap(pts[:, 8]), torch.zeros(len(tip))], -1)
    return (weights * (cost / 0.02) ** 2).sum()


def fit_hand(views, solid, solid_ok, forearm, start, start_ok, wrist_at, fps=25, steps=500, noted=None):
    """
    views:   frames x trackers x 21 x 3 (x, y, confidence), x right, y up, in shoulder widths
    solid:   frames x 21 x 3 points from the 3D tracker, solid_ok says where it saw the hand
    forearm: frames x 3 x 3, how the forearm is turned
    start:   frames x 3 x 3, first guess for the palm
    wrist_at: frames x 3 (x, y, confidence), the wrist as the body tracker sees it. When a hand
             moves fast its fingers blur and the hand trackers get lost, but the arm is still clear.
    noted:   hand shapes read off the video by eye (see shapes.py), which overrule the finger trackers
    Returns wrist position, palm rotation, joint rotations and how far off the result is.
    """
    torch.manual_seed(0)
    n = len(views)
    t = lambda a: torch.tensor(np.asarray(a), dtype=torch.float32)
    offsets, views, solid, ok, forearm = hand_offsets(), t(views), t(solid), t(solid_ok), t(forearm)
    believe = trust(views)
    views[:, 0, :, 2] *= believe
    xy, sure = views[..., :2], views[..., 2].clamp(0, 1)
    links = torch.tensor(PARENT[1:])
    wrist_at = t(wrist_at)
    if noted:
        noted = {k: t(v) for k, v in noted.items()}
        # Knuckles and wrist still place and turn the hand. The rest of a noted finger is not measured.
        ease = torch.ones(n, 21)
        for k in range(4):
            ease[:, 6 + 4 * k:9 + 4 * k] = 1 - 0.95 * noted["bend_w"][:, k:k + 1]
        ease[:, 2:5] = 1 - 0.8 * noted["thumb_w"][:, :3].sum(-1, keepdim=True).clamp(0, 1)
        sure = sure * ease[:, None]
        believe = believe * ease
    pace = fps / 25  # fewer pictures a second means bigger, not shakier, steps between them
    bone = lambda p: torch.nn.functional.normalize(p[:, 1:] - p[:, links], dim=-1)
    solid_dir = bone(solid)
    bone_trust = torch.minimum(believe[:, 1:], believe[:, links])

    first = t(start)
    palm = torch.cat([first[..., 0], first[..., 1]], -1).requires_grad_()
    # Start at the wrist the hand trackers agree on, and at the arm's wrist where they saw nothing.
    hands = sure[:, :, :1].sum(1)
    arms = 0.2 * wrist_at[:, 2:] + 1e-4
    where = ((xy[:, :, 0] * sure[:, :, :1]).sum(1) + wrist_at[:, :2] * arms) / (hands + arms)
    where = where.clone().requires_grad_()
    fingers = torch.tensor([0.0, 0.5, 0.6, 0.35]).repeat(n, 4, 1).requires_grad_()
    thumb = torch.tensor([0.3, 0.1, 0.0, 0.2, 0.2]).repeat(n, 1).requires_grad_()
    size = torch.tensor(np.log(2.6), dtype=torch.float32).requires_grad_()
    opt = torch.optim.Adam([{"params": [palm, fingers, thumb], "lr": 0.04},
                            {"params": [where, size], "lr": 0.01}])
    for k in range(steps):
        opt.param_groups[0]["lr"] = 0.04 * (1 - 0.9 * k / steps)
        r = six_to_matrix(palm)
        pts = pose_hand(offsets, r, joint_rotations(fingers, thumb)) * size.exp()
        flat = pts[..., :2] + where[:, None]
        width = 0.25 if k < steps * 0.3 else 0.08
        fit = (soft(((flat[:, None] - xy) ** 2).sum(-1), width) * sure).sum() / 21
        shape = ((soft(1 - (bone(pts) * solid_dir).sum(-1), 0.35) * bone_trust).mean(-1) * ok).sum()
        # The wrist: bending is limited, and the palm can't face any way it likes.
        rel = forearm.transpose(-1, -2) @ r
        wrist = torch.relu(0.25 - rel[:, 0, 0]).pow(2).sum() * 4 + torch.relu(-0.3 - rel[:, 1, 1]).pow(2).sum()
        limits = (outside(fingers[..., 0], -0.3, 0.3) + outside(fingers[..., 1], -0.35, 1.6)
                  + outside(fingers[..., 2], 0.0, 1.85) + outside(fingers[..., 3], 0.0, 1.2)
                  + outside(thumb[:, 0], -0.5, 1.1) + outside(thumb[:, 1], -0.6, 0.9) + outside(thumb[:, 2], -0.7, 0.5)
                  + outside(thumb[:, 3], -0.15, 1.0) + outside(thumb[:, 4], -0.25, 1.3))
        usual = ((fingers[..., 3] - 0.6 * fingers[..., 2]) ** 2).sum() * 0.15 + (fingers[..., 0] ** 2).sum() * 0.1
        # In a fist the fingertips are hidden, so trackers leave the finger half closed.
        # Once a finger is clearly folded, close it until it meets the palm.
        folded = ((fingers[..., 1] + fingers[..., 2]).detach() - 2.1).div(0.5).clamp(0, 1)
        close = (folded * ((fingers[..., 2] - 1.8) ** 2 + (fingers[..., 3] - 1.05) ** 2)).sum() * (0.5 if k > steps * 0.5 else 0)
        move = pts + torch.cat([where, torch.zeros(n, 1)], -1)[:, None]
        arm = (soft(((where - wrist_at[:, :2]) ** 2).sum(-1), 0.25) * wrist_at[:, 2]).sum() * 1.5
        jump = move[1:] - move[:-1]
        shake = jump[1:] - jump[:-1]
        steady = (shake ** 2).sum() * 1.2 * pace ** 4 + soft((jump ** 2).sum(-1), 0.5).sum() * 0.05
        bend = ((fingers[1:] - fingers[:-1]) ** 2).sum() * 0.12 + ((thumb[1:] - thumb[:-1]) ** 2).sum() * 0.12
        spin = ((r[1:] - r[:-1]) ** 2).sum() * 0.08
        loss = 2.0 * fit + 1.6 * shape + 6 * limits + 2 * wrist + usual + close + steady + arm + (bend + spin) * pace ** 2
        if noted:
            on = noted["bend_w"]
            loss = loss + 6 * (on * (noted["firm"] * (fingers[..., 1:] - noted["bend"]) ** 2).sum(-1)).sum()
            loss = loss + 2 * (noted["closed"] * fingers[..., 0] ** 2).sum() + 6 * fold_thumb(pts / size.exp(), noted["thumb_w"])
            tips = pts[:, 4::4] / size.exp()  # skin touches when the bones end about 13 mm from the middle
            apart = torch.relu((tips - tips.mean(1, keepdim=True)).norm(dim=-1) - 0.013)
            loss = loss + 6 * (noted["bunched"][:, None] * (apart / 0.02) ** 2).sum()
            point = torch.nn.functional.normalize(pts[:, 8] - pts[:, 5], dim=-1)
            loss = loss + 10 * (noted["aim_w"] * (1 - (point * noted["aim"]).sum(-1))).sum()
        opt.zero_grad()
        loss.backward()
        opt.step()
    with torch.no_grad():
        r = six_to_matrix(palm)
        rots = joint_rotations(fingers, thumb)
        shape3d = pose_hand(offsets, r, rots)
        flat = shape3d[..., :2] * size.exp() + where[:, None]
        miss = torch.where(sure > 0.35, ((flat[:, None] - xy) ** 2).sum(-1).sqrt(), torch.nan)
        miss = torch.nanmedian(miss.reshape(n, -1), 1).values
    # "metres" is the character's own hand: 21 points around the wrist, at its real size.
    return {"metres": shape3d.numpy(), "wrist": where.detach().numpy(), "palm": r.numpy(), "joints": {k: v.numpy() for k, v in rots.items()},
            "size": float(size.detach().exp()), "flat": flat.numpy(), "miss": miss.numpy()}
