"""Step 1. Watch a video of a signer and write down where everything is.

    python signing/track.py clip.mov tracked.json --models path/to/models

For every frame this saves the body points, 21 points on each hand and 52 face
values such as "left eyebrow up". It saves no picture of the person.

Uses Google's MediaPipe. The three model files come from
https://ai.google.dev/edge/mediapipe/solutions/guide
"""
import argparse
import json
import pathlib

import cv2
import mediapipe as mp
import numpy as np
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


def as_image(rgb):
    return mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))


def find_hand(detector, rgb, body, side, shoulder_width):
    """Zoom in on where the body says the hand is, then look for the hand there."""
    elbow, wrist, index, pinky = (body[i, :2] for i in ARM[side])
    centre = wrist + 0.35 * (wrist - elbow) if np.linalg.norm(index - wrist) < 1 else (wrist + index + pinky) / 3
    best = None
    for zoom in (1.15, 1.7):
        size = zoom * shoulder_width
        patch, (ox, oy) = crop_square(rgb, centre, size)
        scale = 384 / patch.shape[0]
        found = detector.detect(as_image(cv2.resize(patch, (384, 384), interpolation=cv2.INTER_CUBIC)))
        for pts, world, label in zip(found.hand_landmarks, found.hand_world_landmarks, found.handedness):
            p = np.array([[q.x * 384 / scale + ox, q.y * 384 / scale + oy, q.z * 384 / scale] for q in pts])
            # MediaPipe 1.x names the signer's real hand. Older versions named the mirrored one.
            right_name = label[0].category_name.lower() == side
            away = np.linalg.norm(p[0, :2] - wrist) / shoulder_width
            cost = away + (0 if right_name else 0.35)
            if away < 0.45 and (best is None or cost < best[0]):
                best = (cost, p, np.array([[q.x, q.y, q.z] for q in world]), label[0].score if right_name else 0.3)
        if best:
            break
    return best


def track(video, models):
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    pose = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
        base_options=options(models, "pose_landmarker_heavy.task"), running_mode=vision.RunningMode.VIDEO))
    hands = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=options(models, "hand_landmarker.task"), num_hands=2,
        min_hand_detection_confidence=0.3, min_hand_presence_confidence=0.3))
    face = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
        base_options=options(models, "face_landmarker.task"), output_face_blendshapes=True,
        output_facial_transformation_matrixes=True, min_face_detection_confidence=0.3))
    frames, n = [], 0
    while True:
        ok, bgr = cap.read()
        if not ok:
            break
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        out = {"body": None, "left": None, "right": None, "face": None}
        found = pose.detect_for_video(as_image(rgb), int(n * 1000 / fps))
        n += 1
        if found.pose_landmarks:
            body = np.array([[p.x * w, p.y * h, p.z * w, p.visibility] for p in found.pose_landmarks[0]])
            world = np.array([[p.x, p.y, p.z] for p in found.pose_world_landmarks[0]])
            sw = max(20.0, np.linalg.norm(body[11, :2] - body[12, :2]))
            out["body"] = {"image": body.round(2).tolist(), "world": world.round(4).tolist()}
            for side in ARM:
                hand = find_hand(hands, rgb, body, side, sw)
                if hand:
                    out[side] = {"image": hand[1].round(2).tolist(), "world": hand[2].round(5).tolist(),
                                 "score": round(float(hand[3]), 3)}
            patch, _ = crop_square(rgb, body[0, :2], 1.3 * sw)
            got = face.detect(as_image(cv2.resize(patch, (512, 512), interpolation=cv2.INTER_CUBIC)))
            if got.face_blendshapes:
                out["face"] = {
                    "shapes": {c.category_name: round(c.score, 3) for c in got.face_blendshapes[0]
                               if c.category_name != "_neutral"},
                    "head": np.array(got.facial_transformation_matrixes[0])[:3, :3].round(4).tolist()}
        frames.append(out)
    return {"fps": fps, "size": [w, h], "frames": frames}


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("video")
    a.add_argument("out")
    a.add_argument("--models", default="models")
    a = a.parse_args()
    data = track(a.video, a.models)
    json.dump(data, open(a.out, "w"))
    f = data["frames"]
    print(f"{a.video}: {len(f)} frames.", ", ".join(f"{k} found in {sum(x[k] is not None for x in f)}" for k in f[0]))
