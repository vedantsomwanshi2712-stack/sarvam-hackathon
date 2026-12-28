# Indian Sign Language: real data found (checked 25 December 2026)

Rule for this work: every sign comes from a real signer. Nothing is made up, and full questions are never built by joining single words. Since 26 December, four signs inside the questions come from the ISL Dictionary instead: see [islrtc-changes.md](islrtc-changes.md).

## Closest match: EnAble India interview videos

EnAble India has a set of 13 videos on interview preparation, made for Deaf job seekers and signed in Indian Sign Language.
Page: https://www.enableacademy.org/subcategory6-2/

| Question | Video | Where the question is signed |
|---|---|---|
| Are you ready to work in shifts? | https://youtu.be/qgR8t69bHn0 | about 0:29 to 0:35, facing the camera |
| Why do you want a job? | https://youtu.be/TB3rs13qnmg | about 0:26 to 0:32, facing the camera |
| Why do you want to work in this company? | https://youtu.be/qo7zFmUwtuU | about 0:30 to 0:35, facing the camera |
| How much salary do you want? | https://youtu.be/2q77CrqmWv8 | about 0:29 to 0:33, facing the camera |
| Are you ready to relocate? | https://youtu.be/vQDzgdE4aNk | about 0:30 to 0:34, facing the camera |
| Why did you leave your last job? | https://youtu.be/QrSXlAV7M5U | about 0:33 to 0:39, inside a longer explanation, so where it starts and ends is a guess |
| What did you do after you left your last job? | https://youtu.be/sRn4n2GEk1M | about 1:03 to 1:08, inside a longer explanation, so where it starts and ends is a guess |
| Tell me about yourself | https://youtu.be/7PYmEqA6aOM | about 0:56 and 1:46, by an interpreter who is small in the shot |

Times come from still frames and the on-screen subtitles. A signer has not confirmed them.

Permission: the site's terms say content can't be copied, changed or published without the owner's consent. On 25 December 2026 the project owner reported that EnAble India and the hackathon organisers both agreed to this use on Discord. A written copy of that agreement still needs to be kept with the submission. Only the movement is used. None of the video is shown or stored here.

## Best source of words: the government's ISL Dictionary

The [Indian Sign Language Research and Training Centre](https://islrtc.nic.in/) (ISLRTC) publishes the official ISL Dictionary. The copy we opened has 13,665 clips, most in full HD, with one signer facing the camera on a plain background.

- **Terms:** its [FAQ, question 23](https://islrtc.nic.in/faq/) says it can be used for "development of ISL-related technology". It must not be resold or used for profit, and it must be credited to ISLRTC, the Department of Empowerment of Persons with Disabilities, the Ministry of Social Justice and Empowerment, Government of India. It is also listed on the government's [open data site](https://www.data.gov.in/catalog/indian-sign-language-dictionary).
- **Where the files came from:** a [smaller-file copy on Hugging Face](https://huggingface.co/datasets/silentone0725/Indian_Sign_Language_Data.gov_Rencoded). That page says "MIT licence", but the copier can't change the terms, so we follow ISLRTC's.
- **What we use:** 48 clips, listed in `web/signing/words/index.json`. 9 are complete phrases, such as "What is your name?" and "I don't understand". The rest are single words, such as "salary" and "interpreter". Only the movement is kept.
- **What we left out:** we copied 50 and compared each with its video. Two are still wrong on Kiran, so they are not used: name (a hand is hidden behind the arm) and weak (the hand goes too low). Please, learn and meeting were wrong at first and were fixed on 28 December, by noting the real hand shapes from the videos.
- **Left out on purpose:** "resume" (it means "start again" here), "goal" (it is the football goal), and "shift" (it has several signs, and we can't tell which one means a work shift). "Skill", "employer" and "colleague" are mixed with long explanations, so they need cutting by hand.
- **Not known:** the site does not say whether each signer is Deaf.

## Research datasets

| Dataset | What it has | Licence and access | Use to us |
|---|---|---|---|
| [iSign](https://huggingface.co/datasets/Exploration-Lab/iSign) | About 118,000 video and English pairs, with body and hand points | CC BY-NC-SA 4.0, non-commercial, no re-sharing; sign in and fill a form | Best base for a later signing tool. Mostly education and news, and the pairing is partly automatic. Not opened yet |
| [ISL-CSLTR](https://data.mendeley.com/datasets/kcmpdxky7p/1) | 700 videos of 100 sentences, 7 signers | CC BY 4.0, open | Free to reuse, but its authors describe only two signers as native |
| [ISL-Connect](https://arxiv.org/abs/2612.32802) | About 87,000 videos of 500 single words, 15 Deaf signers | CC BY 4.0, open, [on Hugging Face](https://huggingface.co/spaces/bsenselab/ISL-Connect-DataCard) | The best open source of signs by Deaf people. Has "job" and "manager", but no sentences, so it can't make questions. Its authors plan to add sentences later |
| [ISLRTC course](https://islrtc.nic.in/online-basic-isl-course-in-self-learning-mode/) | Government course in 10 parts, one on conversations in real situations | Free to reproduce, but only after emailing ISLRTC for permission and naming them | The most official source. Not opened, because nobody has asked for permission yet |
| [INCLUDE](https://zenodo.org/records/4010759) | 4,287 videos of 263 single words | CC BY 4.0, open, 57 GB | Single words only, so not enough for questions |

No free, ready-made 3D motion data for Indian Sign Language turned up.

## What the face and head must do

Question words such as WHY usually come at the end of the sentence, though they can also come first or at both ends. The eyebrows and head carry part of the question. Published studies disagree on whether the eyebrows go up or pull together, so copy the signer and don't set a rule.

Sources: [Kulshreshtha, position of question signs](https://www.idgs.uni-hamburg.de/forschung/tagungen/expressing-emotions-in-sign-languages/programm/programm-pdfs/kulshreshtha---the-effect-of-emotional-state-on-the-position-of-wh.pdf); [Kulshreshtha 2020](https://doi.org/10.31009/FEAST.i3.03) (search summary only, the paper would not open).

## What can be built from all this (checked 25 December 2026)

| Part of a signed interview | Possible? | From |
|---|---|---|
| Greeting, "nice to meet you", "what is your name?", "thank you" | Yes, each is one complete signed clip | ISL Dictionary, INCLUDE |
| Eight interview questions | Yes | EnAble India |
| "I don't understand", "repeat", "slow", "wait" | Yes, for a candidate to learn and use | ISL Dictionary |
| Looking up a work word, such as "salary" | Yes, as a word list | ISL Dictionary |
| New questions made up during the interview | No | Nothing found |

Why new questions don't work: they would need signs joined into sentences. Indian Sign Language has its own word order, and the face changes across the whole sentence. Playing dictionary words one after another gives English in signs, not Indian Sign Language. So follow-up questions stay as text and voice.

No open dataset of full questions, confirmed as signed by native signers, turned up. The quickest way to add questions is still to film a signer: `signing/track.py` needs only a phone video, facing the camera, from the hips to above the head, in good light.
