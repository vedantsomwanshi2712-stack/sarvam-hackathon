# What I'm building

An interview practice coach for job seekers with disabilities in India. My entry for the [Sarvam Year-End Hackathon](https://www.sarvam.ai/year-end-hackathon), run by Sarvam AI, and I want to win it. That page has the tracks, scoring and rules.

How you build it is up to you. This is what I want and what's been agreed.

## What I want

- A voice AI interviewer that talks to me in whatever language I choose, at a slower pace if I want.
- Different settings for the most common disabilities.
- It's reactive. The interviewer responds to what I actually said, asks follow-ups and gives feedback.
- A friendly character on screen, a robot or simple humanoid, not a realistic human. Doing this with someone on screen is easier to relate to.
- Voice and text together, with captions you can turn off.
- Something ambitious, not just another voice bot.

## Agreed so far

- The voice interview comes first.
- It never cuts people off when they pause, and it gives feedback on what they say, not how they speak.
- It also practises the hard moments, like asking for an interpreter or being asked about your disability.
- Deaf candidates get everything on screen and can type their answers.
- Sarvam does the core work: Saaras for listening, Prism for checking answers, Sarvam 105B for reacting and feedback, Bulbul for the voice.
- People with disabilities will test it, and their reviews go in the submission, named only the way each person chooses. Keep their details and recordings out of this repo, because it's public.
- A job coach is giving me real interview questions and more insight. Leave room for that.

## Separate thread: sign language

A cartoonish figure that signs 4 or 5 set interview questions in Indian Sign Language. A prototype is fine. If it goes well, try a working sign language tool, which I know is harder.

- It needs proper hands and an expressive face, so a humanoid, not an animal.
- The signs come from real signers or real sign language data, not made up. Sign language has its own grammar, so joining single words isn't enough.
- A deaf person or a signer checks it before it's shown to anyone.
- Understanding a candidate's own signing isn't for this week.
- It uses the same character as the voice interview, so design that character with this in mind.
- It runs in the background and must not hold up the voice interview.

## Good to know

- Kickoff is 25 December 2026. I'm submitting by 9 PM IST on 29 December.
- Judges' review is 90% of the score. The rest is a leaderboard: a public repo, commits on each day, Sarvam products used, and a working link or demo video.
- `sarvam_client.py` already works with all four Sarvam products. The key is in `SARVAM_API_KEY` and never goes in the repo. I have about 1,100 credits.
- I have to explain this project myself, so tell me what you did in simple words, with an example.
