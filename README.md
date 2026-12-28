# Interview practice coach

Interview practice for job seekers with disabilities, in 11 languages: Hindi, Bengali, Marathi, Telugu, Tamil, Gujarati, Kannada, Malayalam, Odia, Punjabi and English. It never cuts you off, and it never grades how you speak.

Built for the [Sarvam Year-End Hackathon](https://www.sarvam.ai/year-end-hackathon), Learn a New Skill track.

[![Tests](https://github.com/vedantsomwanshi2712-stack/sarvam-hackathon/actions/workflows/tests.yml/badge.svg)](https://github.com/vedantsomwanshi2712-stack/sarvam-hackathon/actions/workflows/tests.yml)

**[Try it live](https://interview-practice-coach-7k6p.onrender.com)** or **[watch the demo video](https://youtu.be/oQncGFR0pic)** (3 minutes). The live site runs on a free plan, so the first visit after a quiet spell can take about a minute to open.

![Kiran, a cartoon interviewer, sits at a desk with a card that says Asha, and asks about the job. The answer is being typed.](docs/images/interview.jpg)

## Two-minute tour

**The problem.** A person who stammers, uses a speech device or needs time to find words gets cut off by most voice bots. A deaf person cannot use them at all. And few practice tools prepare anyone for "What support do you need in the workplace?"

**See it for yourself** on the [live site](https://interview-practice-coach-7k6p.onrender.com). There is no sign-in.

1. On the home page, pick "Deaf or hard of hearing" and then "Speech disability". The same question changes for each.
2. Press "Start practising" and choose "A short practice". It is two questions.
3. Stop talking for ten seconds in the middle of an answer. Kiran keeps waiting.
4. Leave something out, for example "I am good with numbers." Kiran asks about what is missing.
5. Under "Also show in", pick Urdu. Each question then appears in Urdu too.
6. Read your notes, then try one question again.

**What is different here**

| | Where to look |
|---|---|
| Silence never ends your turn. Only you do. | [`web/ears.js`](web/ears.js), and `ends_turn` in [`coach/brain.py`](coach/brain.py) |
| One Sarvam model checks another: 105B writes, and Prism refuses anything unfair, made up or about how you speak. | `write_follow_up` and `feedback_is_good` in [`coach/brain.py`](coach/brain.py) |
| You practise asking for support, and leave with a message you can send to a real employer. | `write_request` in [`coach/brain.py`](coach/brain.py) |
| Kiran can sign seven interview questions in Indian Sign Language, with movement copied from real signers. | "An interview in sign language" in the app, and [`signing/README.md`](signing/README.md) |
| Five setups change how the interview works, not only how it looks. | [`content/setups.json`](content/setups.json) |
| We tested it, and wrote down what failed too. | [Test results](docs/results.md) |

## How it works

1. The home page shows what a practice is like. You can pick one of five setups and watch the same question change, play an example, hear Kiran say hello, and choose one of 11 languages. Kiran's desk also has a small bowl of water to fiddle with, for anyone who feels restless or nervous. It does nothing until you touch it, and it is gone with "Less movement on screen". Then Kiran asks three short things, one at a time: your name if you want to give it, what would help you, and what to practise. A short practice is two questions.
2. Kiran, a cartoon interviewer, asks which job you want. Then one of the questions is about that job. For data entry, it might be: "If a record shows a different address from the form, what would you do?" You can also paste a job description, and Kiran asks two questions from it: one about a skill it asks for, and one about a problem in that job. Demands about age, gender or health are kept out of the questions. Questions are spoken, with captions.
3. Kiran starts listening by itself after each question, so your first words are not lost. You can also type, which pauses the listening. If something is missing, Kiran asks one short question about it, and never asks for something you already said.
4. At the end you get feedback on the whole interview: what went well and what to work on. Then there is a note on each answer, with your own words that worked and one thing to add if something was missing. One question is picked to practise next.
5. You can try a question again. The notes then show what your new answer says that the first did not.
6. If you asked for support, Kiran turns it into a short message for a real employer. It asks only for what you asked for, such as an interpreter or extra time. It is written not to name your disability, because telling an employer that is your choice.

**When you are stuck,** press "Help me answer". Kiran asks the question in simpler words and gives you ways to start, such as "One of my strengths is …". Press one to put it in your answer, then go on in your own words. These beginnings are written in advance, so Kiran never makes up facts about you.

**When a second language helps,** pick one under "Also show in". Each question then also appears in that language, under Kiran's words. You can practise in English and read the question in Urdu, for example. It offers the 11 languages that Kiran speaks, and Assamese, Konkani, Maithili, Nepali and Urdu.

**When you practise in your own language,** each note has "Say it in English". It shows your answer in simple English and says it aloud, because many real interviews in India are in English.

**Example.** You say "I managed the college fest." Prism sees that the result is missing, so Sarvam 105B asks what happened in the end.

## Where the questions come from

Most of the fixed questions come from real interviews and a job coach's own lists, some with kinder or clearer wording. Two ordinary ones, about working with others and learning something new, are our own. Questions about disability come only from the real lists. No person or company is named.

A whole interview has eight questions, in the order a real one goes: you, the job, your work or studies so far, your skills, a problem from that job, practical things such as shifts, what you need from the employer, and your questions for them. Several can take the same place, so practising again brings different ones. With the simple wording there are seven.

**What you say decides what comes next.** "What did you do in your last job?" is only for people who have had one. If you have not worked yet, Kiran asks about something useful you learnt instead. Nobody has to explain why they need support.

## An interview in Indian Sign Language

Choose "An interview in sign language". Kiran asks in writing which job you want, and then signs the questions that fit you, such as "Are you ready to work in shifts?" There are seven signed questions, and one interview uses four to six of them. "Why did you leave your last job?" comes up only if you have left one. The words are on screen too, and you can type your answers. Follow-up questions are only in writing, because we never build new signed sentences by joining single words.

The movement is copied from real signers: [EnAble India's interview videos](https://www.enableacademy.org/subcategory6-2/) for Deaf job seekers, and three signs ("job", "company" and "work") from the [ISL Dictionary](https://islrtc.nic.in/) by the Indian Sign Language Research and Training Centre, Department of Empowerment of Persons with Disabilities, Ministry of Social Justice and Empowerment, Government of India. None of their video is shown. Our reviewer approved the questions on 28 December 2026. [How it is made](signing/README.md).

## Practising the hard moments

If you choose the setup for ADHD, autism or learning disability, the questions are shorter and there are no imagined situations: "What kind of work are you comfortable doing?" instead of "Tell me about a problem you solved." Kiran asks at most one follow-up for each question, and does not repeat your answer back to you.

You can also practise only the questions about disability and support, such as "Do you use any assistive devices or software for work or study?" You never have to share anything private, and saying so politely counts as a good answer.

**Example.** You say "I'd rather keep the details private, but captions and written instructions work well for me." Kiran thanks you, and your notes help you add how you work.

| The home page | The notes at the end |
|---|---|
| ![The home page: Interview practice that adapts to you. Built for job seekers with disabilities. Kiran sits at a desk, beside a list of 11 languages](docs/images/welcome.jpg) | ![Notes on the whole interview: what went well, what to work on, and one question to practise next. The light in the room is now evening light.](docs/images/notes.jpg) |

## If someone is in distress

Looking for work can be very hard. If a person's words suggest that they do not want to live, Kiran stops asking questions, and a card with free helplines stays on screen: [Tele MANAS](https://telemanas.mohfw.gov.in/) on 14416, and the [Vandrevala Foundation](https://www.vandrevalafoundation.com/free-counseling), which also answers on WhatsApp, for people who prefer to write. Those words are left out of the notes. Prism does the spotting, so it can miss something. It is a safety net, not a counsellor.

## Why your turn ends only when you say so

Most voice bots decide you have finished when you go quiet. That cuts off people who stammer, who need time to find words, or who use a speech device. Here a pause never ends a turn. It ends when you press "I'm done" or say a phrase such as "That is my answer".

The notes follow the same idea. They are only about what you said. Prism checks each note, and one that judges how you speak is never shown.

## Under the hood

What happens after each answer:

```mermaid
flowchart TB
    A[Microphone] -->|clips cut at pauses| B[Saaras<br/>speech to text]
    B --> C[Prism<br/>what did the answer cover?]
    T[Typed answer] --> C
    C --> D{Python<br/>what happens next?}
    D -->|something is missing| E[Sarvam 105B<br/>asks one question]
    E --> F[Prism<br/>fair, clear, not yet answered?]
    F -->|no: up to 3 tries| E
    F -->|yes| G[Bulbul<br/>speaks it]
    D -->|covered| G
```

- **A pause only cuts the audio.** [`web/ears.js`](web/ears.js) closes a clip after 0.9 seconds of quiet and keeps listening. Silence is not sent, so long pauses cost nothing.
- **Code decides, not a model.** Prism gives a probability for each point an answer should cover. [`coach/interview.py`](coach/interview.py) uses those to follow up, repeat, skip or move on.
- **Every follow-up is checked before it is spoken.** Prism looks for pity, medical questions, remarks about speech and anything already answered. If three tries fail, Kiran moves on.
- **Notes are written during the interview.** They are prepared in the background after each answer, so there is less to wait for at the end.
- **The key stays on the server.** The browser talks only to [`coach/server.py`](coach/server.py), which also limits spending per day and per interview.

## Sarvam products used

| Product | Model | Used for | Where in the code |
|---|---|---|---|
| Saaras | `saaras:v4` | Turning spoken answers into text. The `codemix` mode keeps English work words as they are: "मुझे written instructions चाहिए". | `listen_bytes` in [`sarvam_client.py`](sarvam_client.py), called by `listen` in [`coach/server.py`](coach/server.py) |
| Prism | `sarvam-prism` | Checking what an answer covered, whether the person wants to repeat, skip or stop, and whether what Kiran says and writes is fair | `check`, `is_respectful` and `feedback_is_good` in [`coach/brain.py`](coach/brain.py) |
| Sarvam 105B | `sarvam-105b` | Asking follow-ups, writing the job question, the notes and the overall feedback (with reasoning turned on), and translating the screens | `write_follow_up`, `write_job_question`, `write_note` and `write_overall` in [`coach/brain.py`](coach/brain.py) |
| Bulbul | `bulbul:v4-flash` | The interviewer's voice, at four speeds | `speak_bytes` in [`sarvam_client.py`](sarvam_client.py), called by `voice` in [`coach/server.py`](coach/server.py) |
| Sarvam Translate | `sarvam-translate:v1` | Showing each question in a second language, under Kiran's words | `in_second_language` in [`coach/brain.py`](coach/brain.py), called by `also` in [`coach/server.py`](coach/server.py) |

## Languages

The whole interview works in each of these: the screens, Kiran's voice, listening, follow-ups and feedback.

| Language | On screen | Say this to end your turn |
|---|---|---|
| Hindi | हिन्दी | मेरा जवाब पूरा हुआ |
| Bengali | বাংলা | আমার উত্তর শেষ |
| Marathi | मराठी | माझं उत्तर पूर्ण झालं |
| Telugu | తెలుగు | నా సమాధానం పూర్తయింది |
| Tamil | தமிழ் | என் பதில் முடிந்தது |
| Gujarati | ગુજરાતી | મારો જવાબ પૂરો થયો |
| Kannada | ಕನ್ನಡ | ನನ್ನ ಉತ್ತರ ಮುಗಿಯಿತು |
| Malayalam | മലയാളം | എന്റെ ഉത്തരം കഴിഞ്ഞു |
| Odia | ଓଡ଼ିଆ | ମୋର ଉତ୍ତର ସରିଲା |
| Punjabi | ਪੰਜਾਬੀ | ਮੇਰਾ ਜਵਾਬ ਪੂਰਾ ਹੋਇਆ |
| English | English | that is my answer |

We checked all 11 on 27 December 2026 with `python -m tests.check_languages`. In each language, Bulbul read out a sample answer, Saaras wrote it down, Sarvam 105B asked a follow-up and wrote a note, and Prism checked both. That was a computer voice, which is easier to understand than a person. Native speakers have not checked the wording yet.

## Setup

Needs Python 3.9 or newer.

**1. Get the code.** Every later command must run inside the `sarvam-hackathon` folder.

```bash
git clone https://github.com/vedantsomwanshi2712-stack/sarvam-hackathon.git
cd sarvam-hackathon
```

**2. Install what it needs.**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

**3. Add your key.** Open the new `.env` file in a text editor (on a Mac: `open -e .env`), replace `paste_your_key_here` with your Sarvam API key, and save.

**4. Check it and start it.**

```bash
python try_it.py        # checks that all five Sarvam products answer
python -m uvicorn coach.server:app
```

Open http://localhost:8000 in Chrome. Leave the terminal open while you use it, and press Ctrl+C there to stop.

Next time, only `cd sarvam-hackathon`, `source .venv/bin/activate` and the last command are needed.

Run the tests, which need no key: `python -m unittest discover tests`. To check how Prism sorts sample replies and catches unfair lines, run `python -m tests.check_prism` (needs a key). To try every language, run `python -m tests.check_languages` (needs a key). [What each test found](docs/results.md).

## Put it online for free

`render.yaml` sets up [Render](https://render.com)'s free plan: choose New, then Blueprint, pick this repo and paste your Sarvam key when asked. If you give Render the public address of the repo instead of connecting GitHub, new commits do not go live by themselves: press Manual Deploy. The site stops for the day after spending `DAILY_RUPEES`, and one interview can spend at most `INTERVIEW_RUPEES`, so strangers cannot use up the credits. Anyone already in an interview can still finish it. The count starts again at midnight in India, and also when the site restarts, so it is a guard and not an exact bill. The free plan sleeps after 15 idle minutes, takes about a minute to wake, and forgets running interviews when it sleeps. [`live-site.yml`](.github/workflows/live-site.yml) is set to visit the site every 10 minutes in December and January to keep it awake, but GitHub often starts it late, so it can still fall asleep. If you run your own copy, change the address there or delete the file.

## Where things are

| Path | What it is |
|---|---|
| `content/` | The questions, setups and languages. Change these without touching code. |
| `content/words/` | Every line on screen in each language. `python tools/translate_words.py` fills in missing lines, and leaves a language alone once a native speaker has checked it. |
| `coach/` | The interviewer's thinking and the web server |
| `web/` | The screens and the microphone |
| `web/hello/`, `web/sample/`, `web/try/` | Kiran's hello, the example and the question to try on the home page, in 11 languages. Computer voices, made by `python tools/home_voices.py`. |
| `docs/results.md` | [What we tested, and what happened](docs/results.md) |
| `web/character/` | [Kiran, the shared 3D character](web/character/README.md) |
| `sarvam_client.py` | The only file that talks to Sarvam |

## Not finished yet

- A job coach has not reviewed the questions yet.
- Translations of the screens, the words used for disabilities (`content/words/terms.json`) and the "I'm done" phrases still need a check by native speakers.
- No disabled person has tested it yet.
- Kiran can sign only the seven fixed questions. 48 single words and three greetings are made too, but stay hidden until a deaf person or a signer has checked them. To see them while testing, start the app with `SHOW_UNCHECKED_SIGNS=1`.

## Privacy

Voice and answers go to Sarvam AI to be turned into text and answered. This app keeps an interview in memory only, and forgets it an hour after its last use. Nothing is remembered between visits, because a shared computer could give away someone's disability. The one exception is your choice: "Keep these notes on this device" at the end saves the notes in that browser only, and "Delete" removes them.

## Demo

[Live link](https://interview-practice-coach-7k6p.onrender.com). [Demo video](https://youtu.be/oQncGFR0pic), 3 minutes, with English captions. The answers in it are made up, and the voices are computer voices. [How it was filmed](tools/demo-video/README.md).
