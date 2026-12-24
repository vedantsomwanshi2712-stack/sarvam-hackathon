# Signing prototype

An experiment that runs beside the interview app. A cartoon character signs four or five interview questions in Indian Sign Language (ISL). It must never delay or break the main app.

## The one rule

**The character only performs movement recorded from a real signer.** Never generate, guess or hand-animate a sign. If no trustworthy source exists for a question, that question is not signed. ISL has its own word order, and the face carries grammar, so a string of dictionary words is not a sentence.

## The questions

1. What is your name?
2. Tell me about yourself.
3. What work have you done before?
4. Why do you want this job?
5. What support do you need at work?

If a source has a close equivalent, prefer the real recorded sentence and change the English wording to match it.

## Where the movement comes from, in order

1. **A fluent signer's recording**, if the owner provides one. Best by far.
2. **Whole signed sentences** from open research data. Search the English text for sentences that match the questions. Starting point: `pedroodb/glosl-isl` on Hugging Face, about 127,000 clips with English text and MediaPipe Holistic poses, listed as CC BY-NC 4.0. It is about 232 GB in 1 GB pieces, so read `annotations.csv` first and download only the pieces you need.
3. **Dictionary signs joined together**, only as a labelled experiment and only if 1 and 2 fail.

Check and record the licence and source of every clip in `signing/SOURCES.md`. Non-commercial terms may matter for a contest with prizes, so flag that to the owner rather than deciding it.

Open projects worth studying: `MathewsV-Manoj/isl-avatar-mvp`, `DAG-21/ai-sign-language-isl-text2sign-dict-corpus`, `chinmayirai2510-dotcom/signbridge`. No licence file was found in any of them, so learn from them but don't copy code, models or data.

## The character

A friendly cartoon person with two real five-fingered hands and an expressive face. Not an animal: wings and paws can't form handshapes.

- **First version:** draw the character directly from the recorded landmarks, on a canvas. This keeps the signer's exact movement and avoids most joint errors.
- **Upgrade, only if the first version is approved:** map the same movement onto a 3D character.
- Hands large and high contrast against the body. Eyebrows, eyes, mouth and head tilt must all move.
- Controls: replay, slower, and captions.
- Where a hand is missing from the recording, mark the clip as unusable. Don't fill long gaps.

## Stretch: a small signing tool

Only after the set questions pass review. Type a sentence, find the closest real signed sentence, and play it with its original English shown. If nothing is close enough, say "No signed version available". This is search, not translation, and must be described that way.

Understanding a candidate's own signing is out of scope.

## Review before anyone sees it

Prepare `signing/review.html`: each clip without its English meaning, then "What did you understand?", then the meaning, then "What looked wrong?". It needs a deaf ISL user or a qualified interpreter.

- Understood without help: may be shown, labelled "early prototype".
- Not understood: stays out of the demo and goes in the roadmap.

No AI, including the one building this, can pass this review.

## How it connects

Everything lives in `signing/`, on the branch `signing-prototype`. The interview app will look for:

- `signing/clips/<question-id>.json`: the movement, with source and review status
- `signing/player.js`: `playSign(questionId, canvas, { speed })`

If a clip is missing or not reviewed, the app shows text and captions instead.

## Checkpoints

1. Report which questions have a real signed source, with links and licences. Stop there if none do.
2. One question playing beside its original recording.
3. All usable questions, plus the review page.
4. The stretch tool.

Commit and push at every checkpoint.
