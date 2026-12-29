# How Kiran learns to sign

Kiran copies real signers. Nothing here invents a sign or joins single words into a sentence.

Example: in EnAble India's video, the signer turns both palms up and lowers their eyebrows for "why". The program notes where every finger joint, elbow and eyebrow is, 25 times a second. Kiran then makes the same movement.

**Status:** the eight interview questions were approved on 28 December 2026, from a video of all eight. Seven are in the app. "How much salary do you want?" is left out, like every other salary question. The three greetings and the single words are not checked. They say `"checked": false` in their `index.json` files. Change that to `true` only after a signer has said yes to that clip ([check sheet](../docs/sign-language/signer-check.md)), and don't show unchecked clips to candidates.

## Steps

1. `track.py` watches a video and saves points on the hands, body and face. It saves no picture.
2. `solve.py` turns those points into joint movements for Kiran, using `fit.py` for the hands and the hand shapes written down in `shapes.json`.
3. `web/signing/motion.js` plays the result on Kiran. See it at `/signing/index.html` when the app is started with `SHOW_UNCHECKED_SIGNS=1`. Without that, the pages in this folder stay closed, so visitors never see signs nobody has checked.

```
python signing/track.py question.mov tracked.json --models models
python signing/solve.py tracked.json web/signing/clips/salary.json --source "who signed it, and the licence" --says "How much salary do you want?"
```

Then add the clip to `web/signing/clips/index.json`.

## The sign dictionary

`web/signing/words.html` lets a person look up an interview word and see Kiran sign it. The clips are in `web/signing/words/` and their list is `index.json` there. They come from the Government of India's ISL Dictionary.

These are for learning a word or a set phrase. **Never play them one after another to make a sentence**: sign language has its own grammar.

## Checking the signs

`web/signing/check.html` takes a signer or translator through the questions one at a time. They watch first, without seeing the words, so their answer isn't influenced. At the end they copy a short report. Nothing is sent anywhere.

## Hand shapes

The trackers often turn a tight fist, a pointing finger or a pinch into a loose, half-open hand, and then the sign can't be read. So the hand shapes were looked at in the video, picture by picture, and written down in `shapes.json`. Kiran's fingers hold those shapes while the trackers still give the movement. The same file also holds, for each question:

- `face`: expressions the tracker missed. It loses a frown on a turned head, or behind a hand.
- `meet`: moments where the hands touch in the video, and which points touch. One camera can't tell depth, so without this the hands pass in front of each other.
- `lowered`: a hand that is out of sight, for example under a table, and should rest.

For example, `"right": [[37, 50, "tpfff"]]` says that from picture 37 to 50 the thumb and first finger pinch and the other three are folded. The letters are explained in `shapes.py`.

The notes describe what the signer in the video does. **Never use them to change a sign.** If a sign is wrong, film a signer instead.

## Swapping a sign for the dictionary's

A reviewer could not read "job" and "company", and said "work" looks American. So Vedant asked for ISLRTC's signs, from the government dictionary. `swap.py` puts them into the questions, at the places written in `swaps.json`. The arms come from the dictionary's signer. The word order, head and face stay the question's own. Run it after `solve.py`:

```
python signing/swap.py web/signing/clips/shifts.json tracked.json
```

What was changed, kept and not found is in [islrtc-changes.md](../docs/sign-language/islrtc-changes.md). **Never use this to build a new sentence.**

## What the program corrects

- **Two trackers.** One is good at open hands and loses fists. The other always finds hands but is flat. The hand that best agrees with both is used. If the 3D one misses a pointing finger that the other sees twice, it is ignored for that finger. Fingertips hidden inside a fist are closed onto the palm.
- **Kiran's face is taller than a person's.** A sign made at the chin is moved so it lands on Kiran's chin, because the place of a sign is part of its meaning.
- **Eyebrows and mouth are made stronger**, because Kiran's face moves less than a real one and the face carries the question.
- **A mouth that turns down** is reported by the tracker as a raised chin, which hardly shows on Kiran. It is shown as a frown, unless the lips are pressed together or smiling.
- **Kiran's hands are smaller than the signer's.** When two hands come close, the gap between them is kept the same, so fingertips that touch in the video also touch on Kiran.
- **Hands stay in front of the chest.** A flat video says little about depth, so an arm that would sink into the body is moved forward.
- **Hands that overlap** can confuse a tracker into following the wrong one. The arms show which hand is whose, so a tracker that sits on the other hand counts for less.
- **Resting hands** hang at Kiran's sides, because cameras often cut them off.

## What keeps the movement fluid

- Three of the videos (salary, shifts, why you left) show every fifth picture twice. Copying that froze Kiran five times a second, so `track.py` finds the copies and `solve.py` leaves them out.
- Trackers shake a little on every picture. Slow moments are smoothed a lot and quick ones very little, so a held sign is steady and a fast sign keeps its shape.
- Shoulders follow a raised or reaching arm. This is a rule about bodies, not something measured from the signer. The hands still land where the signer's do.
- `motion.js` follows a curve through the poses, and moves in and out of each clip gently. It plays at 60% of the signer's speed. A deaf viewer found 85% too fast.
- The first and last moments of a clip overlap with the move from and back to resting, so the hands never stop dead.
- Kiran sways from the hips as far as the signer does. While signing, Kiran also breathes and shifts weight a little, unless the person asked for less movement.
- One camera judges depth badly, so depth is smoothed more than the rest. Otherwise the hands bob towards the viewer.
- Between signs the arms hang close to the body with a bent elbow, like the signers', not in the character's wider resting pose.
- Moves into and out of a dictionary sign take as long as the real signers take for that distance (about 0.4 to 0.7 seconds). The upper arm leads, the hand follows, and the fingers are ready just before it arrives. A hand that isn't needed waits low in front, as the EnAble India signer's does.
- After changing any smoothing, compare quick movements with the video. Too much of it can remove a short movement completely.

## Known weak spots

The approval on 28 December covered the video of all eight questions as a whole. These are the places to look at first if a viewer has doubts.

- "Job", "company", "work" and "salary" come from other signers than the rest of their question. A signer should say whether they fit, and whether the hands that circle after "work" in "shifts" are the sign for "change", as we read them.
- Fast, blurred fingers are a best guess.
- "Tell me about yourself" comes from an interpreter who is small in the picture and sits at an angle, so it is the least exact.
- "Why did you leave your last job?" and "What did you do after you left your last job?" and "Are you ready to work in shifts?" are cut out of longer explanations. A reviewer said the opening, "in the interview they will ask", should go, so it was cut. A signer should say whether what is left is a full question.

## Setup

`pip install mediapipe opencv-python numpy scipy torch onnxruntime`

Put these in one folder and pass it as `--models`:

| File | From |
|---|---|
| `pose_landmarker_heavy.task`, `hand_landmarker.task`, `face_landmarker.task` | [MediaPipe models](https://ai.google.dev/edge/mediapipe/solutions/vision/holistic_landmarker) |
| `rtmw3d-x_8xb64_cocktail14-384x288-b0a0eab7_20240626.onnx` | [Soykaf/RTMW3D-x](https://huggingface.co/Soykaf/RTMW3D-x) |
| `rtmpose-hand.onnx` | [RTMPose](https://github.com/open-mmlab/mmpose/tree/main/projects/rtmpose), hand model, `end2end.onnx` renamed |

Videos and model files stay out of this repo.

## Where the movement comes from

- The eight questions: [EnAble India's interview videos](https://www.enableacademy.org/subcategory6-2/). See [sources.md](../docs/sign-language/sources.md) for permission and exact links.
- The greetings: [INCLUDE](https://zenodo.org/records/4010759), AI4Bharat, CC BY 4.0. Movement extracted from the original videos.
- The dictionary signs: [ISL Dictionary](https://islrtc.nic.in/), Indian Sign Language Research and Training Centre (ISLRTC), DEPwD, Ministry of Social Justice and Empowerment, Government of India. Not for resale or profit.
