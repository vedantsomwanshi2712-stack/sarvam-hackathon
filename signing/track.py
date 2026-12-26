"""Step 1. Watch a video of a signer and write down where everything is.

    python signing/track.py clip.mov tracked.json --models path/to/models

For every frame this saves the body points, 21 points on each hand and 52 face
values such as "left eyebrow up". It saves no picture of the person.

Two kinds of tracker look at every frame, because each fails in different places:
  MediaPipe (Google)         good 3D for open hands, loses fists and touching hands
  RTMW3D and RTMPose (MMPose) always finds both hands, but mostly in 2D
signing/fit.py then finds the one hand shape that agrees with both.

Model files go in one folder. signing/README.md says where each one comes from.
"""
import argparse
import json
import os
import pathlib

import cv2
import mediapipe as mp
import numpy as np
import onnxruntime as ort
from mediapipe.tasks import python as mpt
from mediapipe.tasks.python import vision

# Body point numbers in MediaPipe: (elbow, wrist, index knuckle, pinky knuckle)
ARM = {"left": (13, 15, 19, 17), "right": (14, 16, 20, 18)}


def options(models, name):
    return mpt.BaseOptions(model_asset_path=str(pathlib.Path(models) / name))


def crop_square(img, centre, size):
    """Cut a square out of the frame, padding with the edge colour if it falls outside."""
    half = int(size / 2)
    x, y = int(centre[0]) - half, int(centre[1]) - half
    pad = max(0, -x, -y, x + 2 * half - img.shape[1], y + 2 * half - img.shape[0])
    if pad:
        img = cv2.copyMakeBorder(img, pad, pad, pad, pad, cv2.BORDER_REPLICATE)
    return img[y + pad:y + pad + 2 * half, x + pad:x + pad + 2 * half].copy(), (x, y)


class PointModel:
    """An MMPose model that turns a cut-out of the picture into points with a confidence."""

    def __init__(self, path, size):
        ort.set_default_logger_severity(3)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = int(os.environ.get("THREADS", "0"))  # 0 means use every core
        self.net = ort.InferenceSession(str(path), opts, providers=["CPUExecutionProvider"])
        self.size = size

    def __call__(self, rgb, centre, height, angle=0.0):
        w, h = self.size
        m = cv2.getRotationMatrix2D((float(centre[0]), float(centre[1])), angle, h / height)
        m[:, 2] += np.array([w / 2, h / 2]) - centre
        patch = cv2.warpAffine(rgb, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        x = (patch - [123.675, 116.28, 103.53]) / [58.395, 57.12, 57.375]
        out = self.net.run(None, {self.net.get_inputs()[0].name: x.transpose(2, 0, 1)[None].astype(np.float32)})
        at = np.stack([out[0][0].argmax(1), out[1][0].argmax(1)], 1) / 2
        sure = np.minimum(out[0][0].max(1), out[1][0].max(1))
        back = cv2.invertAffineTransform(m)
        return at @ back[:, :2].T + back[:, 2], sure


def as_image(rgb):
    return mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))


def hand_guesses(detector, rgb, body, shoulder_width):
    """Look for hands in several zoomed and turned cut-outs around each wrist.

    One look often misses a fist or a sideways hand. Several looks usually catch it,
    and looks that agree are averaged, which also makes the points steadier.
    """
    raw = []
    for side, (elbow, wrist, index, pinky) in ARM.items():
        elbow, wrist = body[elbow, :2], body[wrist, :2]
        centre = (wrist + 0.3 * (wrist - elbow) + body[[index, pinky], :2].mean(0)) / 2
        lean = np.degrees(np.arctan2(wrist[0] - elbow[0], elbow[1] - wrist[1]))
        for zoom in (0.8, 1.15, 1.6):
            for angle in (0.0, lean):
                m = cv2.getRotationMatrix2D(tuple(map(float, centre)), angle, 320 / (zoom * shoulder_width))
                m[:, 2] += 160 - centre
                back = cv2.invertAffineTransform(m)
                patch = cv2.warpAffine(rgb, m, (320, 320), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
                found = detector.detect(as_image(patch))
                unturn = np.linalg.inv(m[:, :2] / np.sqrt(abs(np.linalg.det(m[:, :2]))))
                for pts, world, label in zip(found.hand_landmarks, found.hand_world_landmarks, found.handedness):
                    flat = np.array([[q.x * 320, q.y * 320] for q in pts])
                    deep = np.array([[q.x, q.y, q.z] for q in world])
                    deep[:, :2] = deep[:, :2] @ unturn.T
                    # MediaPipe 1.x names the signer's real hand. Older versions named the mirrored one.
                    raw.append((label[0].category_name.lower(), label[0].score,
                                flat @ back[:, :2].T + back[:, 2], deep))
    groups = []
    for r in sorted(raw, key=lambda r: -r[1]):
        for g in groups:
            if g[0][0] == r[0] and np.linalg.norm(g[0][2] - r[2], axis=1).mean() < 0.07 * shoulder_width:
                g.append(r)
                break
        else:
            groups.append([r])
    return [{"label": g[0][0], "score": float(np.mean([r[1] for r in g])), "votes": len(g),
             "image": np.median([r[2] for r in g], axis=0), "world": np.median([r[3] for r in g], axis=0)}
            for g in groups]


def choose_hands(guesses, bodies, widths):
    """Pick the left and right hand in every frame so that the whole path makes sense:
    close to the right wrist, right name, no jumping, and never one hand used twice."""
    steps, before, back = [], None, []
    for guess, body, sw in zip(guesses, bodies, widths):
        guess = [None] + guess
        cost = np.zeros((len(guess), len(guess)))
        for axis, side in enumerate(("left", "right")):
            one = np.full(len(guess), 1.5)
            for i, g in enumerate(guess[1:], 1):
                away = np.linalg.norm(g["image"][0] - body[ARM[side][1], :2]) / sw
                one[i] = 4 * away + (0 if g["label"] == side else 0.9) + 0.9 / g["votes"] + (1 - g["score"])
            cost += one[:, None] if axis == 0 else one[None, :]
        for i, g in enumerate(guess[1:], 1):
            for j, h in enumerate(guess[1:], 1):
                if np.linalg.norm(g["image"] - h["image"], axis=1).mean() < 0.14 * sw:
                    cost[i, j] += 6
        if before is None:
            total, link = cost, None
        else:
            old, old_total = before
            move = np.array([[0.3 if (g is None) != (h is None) else 0 if g is None else
                              min(1.5, 3 * np.linalg.norm(g["image"] - h["image"], axis=1).mean() / sw)
                              for h in guess] for g in old])
            step = old_total[:, :, None, None] + move[:, None, :, None] + move[None, :, None, :]
            flat = step.reshape(-1, len(guess), len(guess))
            link, total = flat.argmin(0), cost + flat.min(0)
        steps.append(guess)
        back.append(link)
        before = (guess, total)
    pick = np.unravel_index(before[1].argmin(), before[1].shape)
    chosen = []
    for t in range(len(steps) - 1, -1, -1):
        chosen.append((steps[t][pick[0]], steps[t][pick[1]]))
        if t:
            pick = np.unravel_index(back[t][pick], (len(steps[t - 1]),) * 2)
    return chosen[::-1]


def repeats(video, every=5):
    """Videos made at 20 pictures a second are often saved at 25 by showing every fifth one twice.
    Returns (5, which one in each five is the copy), or None when there are no such copies."""
    cap, before, change = cv2.VideoCapture(str(video)), None, []
    while True:
        got, bgr = cap.read()
        if not got:
            break
        small = cv2.resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), (480, 270), interpolation=cv2.INTER_AREA).astype(np.int16)
        change.append(np.inf if before is None else np.abs(small - before).mean())
        before = small
    change = np.array(change)
    typical = [np.median(change[k::every]) for k in range(every)]
    k = int(np.argmin(typical))
    return [every, k] if typical[k] < 0.35 * np.median(np.delete(typical, k)) else None


def track(video, models):
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    pose = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
        base_options=options(models, "pose_landmarker_heavy.task"), running_mode=vision.RunningMode.VIDEO))
    hands = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=options(models, "hand_landmarker.task"), num_hands=2,
        min_hand_detection_confidence=0.3, min_hand_presence_confidence=0.3))
    whole = PointModel(next(pathlib.Path(models).glob("rtmw3d*.onnx")), (288, 384))
    close = PointModel(pathlib.Path(models) / "rtmpose-hand.onnx", (256, 256))
    face = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
        base_options=options(models, "face_landmarker.task"), output_face_blendshapes=True,
        output_facial_transformation_matrixes=True, min_face_detection_confidence=0.3))
    frames, seen, n = [], [], 0
    while True:
        ok, bgr = cap.read()
        if not ok:
            break
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        bright = np.percentile(rgb[::8, ::8], 99)
        if 20 < bright < 200:  # the clip is fading in or out
            rgb = cv2.convertScaleAbs(rgb, alpha=235 / bright)
        h, w = rgb.shape[:2]
        out = {"body": None, "left": None, "right": None, "face": None,
               "body2": None, "left2": None, "right2": None}
        found = pose.detect_for_video(as_image(rgb), int(n * 1000 / fps))
        n += 1
        if found.pose_landmarks:
            body = np.array([[p.x * w, p.y * h, p.z * w, p.visibility] for p in found.pose_landmarks[0]])
            world = np.array([[p.x, p.y, p.z] for p in found.pose_world_landmarks[0]])
            sw = max(20.0, np.linalg.norm(body[11, :2] - body[12, :2]))
            out["body"] = {"image": body.round(2).tolist(), "world": world.round(4).tolist()}
            seen.append((len(frames), hand_guesses(hands, rgb, body, sw), body, sw))
            # Second opinion: both hands from the whole-body model, then a close look at each.
            mid = body[[11, 12], :2].mean(0)
            pts, sure = whole(rgb, mid + [0, 0.45 * sw], 3.4 * sw)
            out["body2"] = np.column_stack([pts[:17], sure[:17]]).round(2).tolist()
            for side, k in (("left", 91), ("right", 112)):
                hand, elbow = pts[k:k + 21], pts[7 if side == "left" else 8]
                lean = np.degrees(np.arctan2(hand[0, 0] - elbow[0], elbow[1] - hand[0, 1]))
                views = [np.column_stack([hand, sure[k:k + 21] * 0.1])]
                for zoom in (0.75, 0.95):
                    p, c = close(rgb, hand.mean(0), zoom * sw, lean)
                    views.append(np.column_stack([p, c]))
                out[side + "2"] = [v.round(2).tolist() for v in views]
            patch, _ = crop_square(rgb, body[0, :2], 1.3 * sw)
            got = face.detect(as_image(cv2.resize(patch, (512, 512), interpolation=cv2.INTER_CUBIC)))
            if got.face_blendshapes:
                out["face"] = {
                    "shapes": {c.category_name: round(c.score, 3) for c in got.face_blendshapes[0]
                               if c.category_name != "_neutral"},
                    "head": np.array(got.facial_transformation_matrixes[0])[:3, :3].round(4).tolist()}
        frames.append(out)
    if seen:
        at, guesses, bodies, widths = zip(*seen)
        for i, pair in zip(at, choose_hands(guesses, bodies, [np.median(widths)] * len(widths))):
            for side, g in zip(("left", "right"), pair):
                if g:
                    frames[i][side] = {"image": g["image"].round(2).tolist(), "world": g["world"].round(5).tolist(),
                                       "score": round(g["score"], 3), "votes": g["votes"]}
    return {"fps": fps, "repeats": repeats(video), "size": [w, h], "frames": frames}


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("video")
    a.add_argument("out")
    a.add_argument("--models", default="models")
    a = a.parse_args()
    data = track(a.video, a.models)
    json.dump(data, open(a.out, "w"))
    f = data["frames"]
    print(f"{a.video}: {len(f)} frames.", ", ".join(f"{k} found in {sum(x[k] is not None for x in f)}" for k in ("body", "left", "right", "face")))
