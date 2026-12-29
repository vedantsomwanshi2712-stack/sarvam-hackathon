# Demo video

Films the real app and turns it into a video of about 5 and a half minutes.

| File | What it does |
|---|---|
| `script.json` | What the narrator and the candidate say |
| `takes.js` | What is clicked, typed and said, step by step |
| `voices.py` | Records those voices with Bulbul |
| `film.js` | Plays the takes in the real app and films them |
| `clock.js` | Gives the page a clock that moves one picture at a time, so a slow computer still films smoothly |
| `english.json` | What Kiran says, in English, for the caption bar |
| `edit.py`, `captions.js` | Add the caption bar, the sound and the last card |
| `short.json` | Which parts go into the 2 minute version, in seconds of each take |

Start the app on port 8000 first (see the main README). This also needs Node with Playwright, ffmpeg and numpy.

```bash
python voices.py
node film.js record    # talks to Sarvam once, about two short interviews
node film.js film      # films with the same replies, and costs no credits (about 40 minutes)
python edit.py         # writes build/demo-video.mp4
python edit.py short   # writes build/demo-video-short.mp4, about 2 minutes, from the parts listed in short.json
```

The film has six parts: `start` (the home page and setup), `hindi`, `advert` (a pasted job description, with a second language under each question), `ways` (setup for a deaf person), `deaf` and `signed` (two questions in Indian Sign Language). After a change to one screen, name the part to redo it alone, such as `node film.js film start`.

**What is real.** The app, Kiran, and every reply, note and message come from the running app and Sarvam. Parts of the interview are left out between questions. The answers are made up, and the candidate's voice is a computer voice. To use a real person, save their recordings over `build/voices/c_*.wav`, delete `build/replies` and record again. Kiran may then reply differently, so check `english.json` and the three notes at the top of `edit.py`.
