# Interview practice coach

A place for job seekers with disabilities in India to practise interviews in their own language, at their own pace. The coach never interrupts and never grades how someone speaks. It reacts to what they say.

Built for the Sarvam Year-End Hackathon, track "Learn a New Skill".

## Read first

- `docs/interview-app.md`: the main product. This comes first.
- `docs/signing-prototype.md`: a separate experiment, a character that signs a few interview questions in Indian Sign Language.

## Dates (all IST)

- Kickoff: 25 December 2026
- Feature freeze: 28 December, 22:00. Anything not working is removed, not hidden.
- Submit by: 29 December, 21:00. The official closing hour on the 30th is unconfirmed.

## Rules that never bend

1. Never score or comment on pace, pauses, fillers, repetition, accent, pronunciation, voice, eye contact, "confidence", answer length or typing speed. For anyone.
2. Never end an answer because someone went quiet. Only the candidate ends an answer.
3. Never ask for or store a diagnosis. Ask how the interview should work.
4. Every voice feature has a text equivalent, and every action works from the keyboard and with a screen reader.
5. Never invent signs. See the signing doc.
6. Never commit keys, recordings, photos, names of testers or anything about their disability. Git history here is public.
7. Do not store candidate audio or answers. Process and discard.

## Working here

- Python 3.9+, FastAPI backend, one plain HTML, CSS and JavaScript frontend served by it. No frontend framework.
- `sarvam_client.py` has the four Sarvam calls and has been tested against the real API: `think`, `speak`, `listen`, `decide`. Extend it, don't replace it.
- The key comes from the `SARVAM_API_KEY` environment variable or `.env`. It stays on the server and never reaches the browser. In a cloud session a network secret may add the real key to requests, with the variable set to a placeholder.
- Automated tests use a fake Sarvam client. Live calls cost credits: keep live testing under 100 credits per thread, and ask before going over.
- If something you need is missing, such as a key, a domain or a dataset, say exactly what in your first message. Don't fake the result.
- Commit and push small, working steps. Never pad or backdate commits.

## The owner has to be able to explain this

He is a second-year electrical engineering student who will present it himself. For every finished piece of work:

- Add an entry to `BUILDLOG.md`: what was decided and why, what the AI wrote, what broke, what changed.
- End with a plain-language explanation of under 150 words, with one concrete example.
- Prefer simple code he can follow over clever code.

The README must say openly that AI tools wrote much of the code.
