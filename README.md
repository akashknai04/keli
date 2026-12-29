# ಕೇಳಿ · Keli

**Study by ear.** Give it a chapter, a set of notes or a past paper. It reads the
material with Sarvam Document AI, writes a spoken lesson in Kannada with Sarvam 105B,
speaks it with Bulbul, then asks you questions. You answer out loud, Saaras transcribes
your answer, and 105B marks it and explains what to fix, also out loud.

Built for the Sarvam Year-End Hackathon (Dec 25-30, 2026), track: **Learn a New Skill**.

![Home](docs/home.png)
![Lesson](docs/lesson.png)

## Why

Most study material is text. A lot of students in Karnataka read English textbooks but
think in Kannada, and long commutes, walks and chores are dead time for reading. Keli
turns a chapter into something you can listen to and be quizzed on, in the language you
actually think in, and it marks spoken answers instead of making you type.

## The pipeline

```
PDF / pasted text
   └─ Document AI  (/doc-ai/v1/job/digitise)   layout-aware text, async job
        └─ Sarvam 105B  (/v2/chat/completions)  lesson + questions, JSON schema output
             └─ Bulbul v4 Flash  (/text-to-speech)  spoken lesson, Kannada voice
                  └─ student answers out loud (browser MediaRecorder)
                       └─ Saaras v4  (/speech-to-text)  transcript
                            └─ Sarvam 105B  grades it, feedback spoken by Bulbul
```

Four Sarvam products, one API key, no other AI provider in the loop.

## Run it

One command. It makes the virtualenv, installs the dependencies, loads `.env` and
starts the server:

```bash
cp .env.example .env     # paste your Indus API key into SARVAM_API_KEY
./run.sh
```

Open http://127.0.0.1:8000. Microphone capture needs `localhost` or https, so do not
open it over a plain-HTTP LAN address.

### Demo without a key

```bash
./run.sh demo            # or: make demo
```

Mock mode serves a hand-written sample lesson, a fixed transcript and a fixed grade,
with silent placeholder audio, so the whole interface can be walked through offline.
It never calls Sarvam, so nothing is actually spoken or marked: it is for looking at
the interface, not for showing the product working.

Prefer doing it by hand? `make test` runs the suite and `make smoke` runs the live check.


## Public demo deployment

A public deployment should never expose the API key to strangers. Set `KELI_ACCESS_CODE`
and the app asks for it once, then keeps it in a cookie; set `KELI_DAILY_LESSON_CAP` to
cap how many lessons can be built in a rolling 24 hours. Both are optional and off by
default, which is what local use wants.

```bash
KELI_ACCESS_CODE=some-code KELI_DAILY_LESSON_CAP=25 ./run.sh
```

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `SARVAM_API_KEY` | — | Indus API key, sent as `api-subscription-key` |
| `KELI_MOCK` | off | `1` runs the offline demo |
| `KELI_LESSON_LANG` | `kn-IN` | lesson and feedback language (`kn-IN`, `hi-IN`, `en-IN`) |
| `KELI_VOICE_LESSON` | `chaitra_kn_conversation` | Bulbul v4 Flash voice for the lesson |
| `KELI_VOICE_FEEDBACK` | `chaitra_kn_narration` | Bulbul voice for feedback |
| `KELI_QUESTIONS` | `5` | questions per lesson |
| `KELI_MAX_SOURCE_CHARS` | `12000` | source cap so one lesson stays one sitting |

## Design notes

- **Cost control.** Speech is generated once per section at lesson creation and cached
  as wav files, so replaying a lesson costs nothing. Question audio and feedback audio
  are cached per question too.
- **Long text.** Bulbul takes 2500 characters per call, so `sarvam.tts()` splits on
  sentence boundaries and joins the wav chunks into one file.
- **Structured output.** Lesson and grade come back through `response_format:
  json_schema`, so there is no brittle parsing of prose; a fallback extractor handles
  the rare fenced-JSON reply.
- **Failures.** A PDF with no text layer falls back to `pypdf`; if that is empty the API
  says so instead of inventing a lesson. Grading an empty recording skips the model and
  asks the student to try again.
- **No secrets in code.** The key is read from the environment only.

## Live check

```bash
set -a; source .env; set +a
python3 scripts/live_smoke.py
```

One command, no UI: it writes a lesson with 105B, speaks it with Bulbul, then feeds
Bulbul's own audio back into Saaras and prints what came back. If the round trip returns
Kannada text, the key, models, voices and network path all work.

## Tests

```bash
python3 -m pytest tests -q
```

- `tests/test_client_contract.py` runs a local stub server and checks the exact paths,
  headers and bodies the client sends for chat, TTS, STT and the Document AI job flow,
  including the documented 401/403/402 behaviour. No key, no credits spent.
- `tests/test_pipeline.py` covers source cleanup, JSON recovery, schema use, empty-answer
  handling and the TTS splitter.
- `tests/test_app.py` drives the FastAPI app end to end in mock mode.

The endpoint paths and auth behaviour were also checked against the live API on
2026-12-23: `/v2/chat/completions`, `/text-to-speech` and `/speech-to-text` answer 403
`invalid_api_key_error` with a dummy key, `/doc-ai/v1/job/digitise` answers 401, and
`/v2/models` answers 200 without a key. A 403/401 rather than a 404 means the routes are
right and only the key is missing.

## Limits

- Every product has been exercised against the live API: Document AI on a printed PDF,
  105B writing lessons, Bulbul speaking them and Saaras transcribing a spoken answer.
  See SUBMISSION.md for what was run and when.
- One lesson covers up to 12,000 characters of source, roughly a chapter section.
- The STT endpoint takes clips up to 30 seconds, so answers are short by design.
- Progress lives in SQLite on the machine that runs it; there are no accounts yet.

## Built with

Sarvam Document AI (Sarvam Vision), Sarvam 105B, Bulbul v4 Flash, Saaras v4.
Docs used: https://docs.sarvam.ai (models, speech-to-text, text-to-speech, chat,
document intelligence reference pages, fetched 2026-12-23).
