# Launch film

An 86 second film for the interview practice coach, made in code. The idea is one voice line. A bot cuts it off when the speaker pauses. Kiran waits, and hears the best sentence.

| File | What it does |
|---|---|
| `timeline.json` | The one clock. Picture and sound both read it, so they cannot drift apart. |
| `film.html`, `film.js` | The room, Kiran, the lettering and the camera, in three.js |
| `fonts.py` | Cuts the Anek font into 51 widths, so that "waited" and "time" can stretch |
| `practice.py` | Two real practice runs with the app, saved for the film |
| `capture.js` | Takes pictures of the real app for the sheets of paper. The replies come from `practice.py`. |
| `voices.py` | Records the voices with Sarvam's Bulbul |
| `sound.py` | Writes the music and effects from scratch, and mixes them with the voices |
| `mix.sh` | Joins picture and sound into `build/launch.mp4` |
| `render.js` | Films it frame by frame: `node render.js still 10 33` for single pictures, `node render.js film` for all of it |

Recordings, pictures and videos go in `build/`, which stays out of the repo.

## Good to know

- Every voice is a computer voice, including the person answering. The answer itself is made up.
- The screens are the real app, and Kiran's note and the message to an employer are real replies from it.
- No tester, result or signed question is shown, because none has been checked yet.

## Sounds that are not our own

Page turn, switch and mouse click come from Remotion's sound effects (`remotion.media`). Remotion says they can be used without attribution.
