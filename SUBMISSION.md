# Keli (ಕೇಳಿ) - study by ear

**Track:** Resolution: Learn a New Skill
**Entry:** solo. Akash K N, RNS Institute of Technology, final year AI & ML, graduating August 2027.
**Repo:** <public GitHub URL goes here once pushed>
**Demo:** https://drive.google.com/file/d/1vVu5YejW4GS7NGd6oaeIvBRM39Rr_aVR/view (75 seconds, recorded from a live run on 25 December 2026)

## One line

Turn any chapter or past paper into a spoken Kannada lesson, then get quizzed on it out
loud and marked on what you actually said.

## The problem

Plenty of students in Karnataka study from English textbooks but think in Kannada, and
their reading time is the commute, the walk, the queue. Reading is not available then.
Listening is. An audiobook cannot ask you whether you understood, and a quiz app cannot
hear your answer.

## How the demo was recorded

The run in the video is live end to end against the Sarvam API: no mock mode, no stub,
no canned lesson. The one thing that is not a person is the learner's voice. The
recording was made without a human speaker, so the answer you hear is a Bulbul-generated
Kannada voice fed into the browser's microphone input. Saaras transcribed that audio and
105B marked it, exactly as it would a real student.

## What it does

1. Upload a chapter PDF, or paste the text.
2. Document AI reads the page, layout and all.
3. Sarvam 105B writes a short lesson in Kannada, two to four sections, plus five
   questions that can be answered in a sentence.
4. Bulbul v4 Flash speaks the lesson in a Kannada voice. You listen.
5. You press record and answer out loud. Saaras v4 transcribes it.
6. 105B marks the answer correct, partial or incorrect, explains what to fix in Kannada,
   and Bulbul speaks that feedback too. Your best score per question is kept, and a
   retry can only improve it.

## Sarvam products used

| Product | Endpoint | What it does in Keli |
| --- | --- | --- |
| Document AI (Sarvam Vision) | `POST /doc-ai/v1/job/digitise` + status/results | reads the chapter PDF, page by page, in reading order |
| Sarvam 105B | `POST /v2/chat/completions` | writes the lesson and questions, then marks the spoken answer |
| Bulbul (Sarvam's latest TTS model) | `POST /text-to-speech` | speaks the lesson, the questions and the feedback in Kannada |
| Saaras v4 | `POST /speech-to-text` | transcribes the student's spoken answer |

Four products, one key, no other AI provider in the loop. Swap any one for an
English-first model and the product stops working, which is why this is not a wrapper
around a single call.

## The voice model

The speech model is a configuration value, not hard-coded. This build runs on Sarvam's
latest TTS model, which the hackathon gave early access to, and falls back to the public
Bulbul v4 Flash if that model is ever refused, so a clone of this repo always speaks. The
demo recording was made with Bulbul v4 Flash before the switch; the only difference is the
voice, and the pipeline is identical.

## How it is built

FastAPI app with server-rendered pages, browser `MediaRecorder` for the answer, SQLite
for lessons and attempts. Speech is generated once per section and cached, so replaying
a lesson costs nothing. Long text is split on sentence boundaries for Bulbul's 2,500
character limit and the wav chunks are joined. Lesson and grade come back through
`response_format: json_schema`, with a fallback extractor for the rare fenced reply. A
PDF with no text layer falls back to `pypdf`, and if that is empty the app says so rather
than inventing a lesson.

## Run it

```bash
cp .env.example .env      # paste your Indus API key
./run.sh                  # makes the venv, installs, serves on http://127.0.0.1:8000
./run.sh demo             # no key needed: interface only, sample lesson, silent audio
make test                 # 18 tests, no key, no credits spent
```

## What is next

- A revision queue that re-asks the questions you got wrong, days later.
- Hindi and English lesson output with the same pipeline (the language is one env var).
- Share a lesson as a link so a classmate can revise the same chapter.

## Build status, honestly

Live since 25 December 2026, on the Indus account with hackathon credits. Every one of the
four products has been exercised against the real API, not a stub:

- Document AI read a chapter PDF end to end (650 characters out of a printed page).
- Sarvam 105B wrote a three-section Kannada lesson with five questions in about 3 seconds.
- Bulbul v4 Flash spoke a 163-character Kannada answer in 3.5 seconds.
- Saaras v4 transcribed that audio back in 2.3 seconds, and 105B graded it "correct".
- A full run through the browser, with a spoken answer recorded in the page, was marked
  and returned Kannada feedback.

Two things the live API taught us and the code now handles: Saaras takes at most 30
seconds of audio per call, so the app stops the recording by itself at 28 seconds and the
smoke script speaks an answer-length clip rather than a whole section.

## Before submitting, these still need a human

- [ ] Push the repo publicly (`./push-to-github.sh keli`, signed in as github.com/akashknai04). The leaderboard scans public repos for which Sarvam products the code uses and how many days it has commits.
- [x] Run `python3 scripts/live_smoke.py` with credits on the account, then fix anything the live API disagrees with. Done 25 Dec.
- [x] Record the two-minute demo in live mode (script in DEMO.md) and put the link above. Recorded 25 Dec.
- [ ] Join the Sarvam Discord, where the final submission form and any extra fields are posted before Dec 30.
- [ ] Send the leaderboard update form on sarvam.ai/year-end-hackathon with the registered email (akashknai04@gmail.com), and add each progress post made on X or LinkedIn.
