# Interview app

## The scene the demo must get right

On a phone, the interviewer asks in Hindi or English what support the candidate needs at work. The candidate pauses for a long time. The character visibly waits. The candidate finishes when they choose, fixes anything misheard, and the interviewer reacts to what they actually said with a relevant follow-up question. Then come specific notes on the content.

## Yes, the interviewer reacts

This is a conversation, not a list of questions. After each answer the interviewer does three things:

1. **Acknowledges** one real detail from the answer, in one short sentence.
2. **Follows up** once, chosen by what was missing. A clear example with no outcome gets "What changed after you did that?" A complete answer moves on.
3. **Gives notes** after the follow-up, on content only.

Example:

> **Interviewer:** Tell me about a time you solved a problem.
> **Candidate:** The billing sheet kept breaking, so I rebuilt it.
> **Interviewer:** You rebuilt the billing sheet yourself. What changed after that?
> **Candidate:** The team stopped losing half a day each month.
> **Notes:** You gave a specific example and a clear result. You could add which tool you used.

A "real interview" setting holds all notes until the end. The default gives notes after each question.

## Flow

1. **Set up.** Language, voice speed, captions, voice or typed answers, and plain-words questions. All can be changed at any time. No questions about disability.
2. **Ask.** Bulbul speaks the question. The text is on screen.
3. **Answer.** Record or type, for up to 3 minutes. The candidate taps Done. No silence detection.
4. **Transcribe.** Saaras, `saaras:v4`. A simple request takes 30 seconds at most, so split longer audio into pieces of about 25 seconds at quiet points and join the text.
5. **Confirm.** Show "Here's what I heard" in an editable box. Nothing is judged before the candidate confirms.
6. **Check.** Prism answers the yes or no questions below.
7. **React.** Sarvam 105B writes the acknowledgement and follow-up from the confirmed answer and Prism's results only. It must not add judgements of its own.
8. **Notes.** Three at most, spoken and shown.

## What Prism checks

For ordinary questions:

- Did they answer the question that was asked?
- Did they give a specific example?
- Did they say what they did themselves?
- Did they say what the result was?

For hard moments:

- Did they name the specific support they need?
- Did they link it to doing the job well?

These are a starting draft. A job coach will revise them, so keep them in one editable file, `rubric.json`, with the questions in `questions.json`.

Show probabilities as words, never numbers:

| Probability | Shown as |
|---|---|
| Above 0.8 | I heard this |
| 0.4 to 0.8 | I may have missed this |
| Below 0.4 | I didn't hear this yet |

The bands are guesses until checked. Write `calibrate.py` to compare Prism with a job coach's labels on about 30 answers, and report the result honestly.

## Hard moments

Role-plays general interview tools skip. Start with two:

- Asking for an interpreter, extra time or a screen reader
- An awkward question, such as "So what exactly is wrong with you?"

The interviewer plays it realistically but never cruelly. The candidate can stop at any point. Notes never tell anyone they must disclose a disability.

## The character

Friendly, simple, clearly not human. Three states: speaking, listening, waiting. Waiting must look patient: a slow blink, a small nod, never a clock or a tapping foot. Respect reduced-motion settings. Half a day at most.

## Reliability and cost

- Generate the fixed questions as audio once, at three speeds, and reuse them.
- Server-side daily spending limit. When it is reached, show a saved sample session.
- Limit requests per device. No login.
- Host somewhere that doesn't sleep. The microphone needs HTTPS.

## Order of work

1. One question working on a phone through a public link.
2. A full reactive three-question session in Hindi and English.
3. Hard moments, character, accessibility pass, spending limit.
4. Fixes from testers. The top three problems only.
5. README, sample session, submission.

## Done means

- A person who has never seen it finishes a session without help on an Android phone.
- It can be completed using only a keyboard, and separately using only a screen reader.
- A test proves that a 20-second silence in the middle of an answer does not end it.
- A test proves that the same answer, with and without fillers and repetitions, gets the same notes.
- The repo runs from the README on a clean machine.
