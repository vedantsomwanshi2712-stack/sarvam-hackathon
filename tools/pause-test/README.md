# The pause test

A 31 second film. One interview answer with 6 seconds of silence in the middle of a sentence is played to Gemini Live and to Kiran.

| Who | Tries | What happened in the pause |
|---|---|---|
| Gemini Live 1 (Google AI Studio, default settings, told to act as an interviewer) | 3 | Spoke after 2.1, 1.5 and 1.9 seconds. The film shows the third try, where it said "Please, go ahead and finish your thought." |
| Kiran (this app, no special setup) | 3 | Waited every time, until "That is my answer" |

Tested on 27 December 2026. `answer.mp3` is a computer voice (Bulbul) and the answer is made up. In the film, Gemini's screen is shown at about 4 pictures a second, and its reply after the answer is left out.

```bash
# start the app on port 8000 and put answer.wav and done.wav in build/voices, then from tools/demo-video:
TAKES=../pause-test node film.js record && TAKES=../pause-test node film.js film
# in this folder, with Gemini's recording in build/gemini.wav and build/g, and Kiran's pictures in build/k:
python sound.py && node render.js film
```
