# Demo script (about 90 seconds)

Run it first:

```bash
KELI_MOCK=1 python3 -m uvicorn app.main:app --port 8000     # interface only
# or, with a key in .env, the real thing:
set -a; source .env; set +a; python3 -m uvicorn app.main:app --port 8000
```

| # | On screen | Say |
| --- | --- | --- |
| 1 | Home page | "This is Keli. Study by ear. You give it a chapter, it teaches you out loud in Kannada and then quizzes you." |
| 2 | Paste a paragraph of a GATE chapter, subject "Machine Learning" | "No formatting needed. Document AI reads the PDF, or paste the text like this." |
| 3 | Click "ಪಾಠ ಮಾಡಿ" | "Sarvam 105B writes the lesson and five questions, Bulbul records it, all before the page loads." |
| 4 | Lesson page, press play on section 1 | "Three short sections. This is Bulbul v4 Flash in a Kannada voice." |
| 5 | Open "ಪಠ್ಯ ನೋಡಿ" | "The script is there if you want to read along." |
| 6 | Press "ಪ್ರಶ್ನೆ ಕೇಳಿ" on question 1 | "The question is spoken too." |
| 7 | Press "ಉತ್ತರಿಸಿ" and answer in Kannada | "Now I answer out loud, not by typing." |
| 8 | Result appears | "Saaras transcribed what I said, 105B marked it correct or partial, and the feedback is spoken back in Kannada." |
| 9 | Point at the score chip | "Score per question is kept, and a retry can only improve it." |

Recorded copy (live run, 25 December 2026):
https://drive.google.com/file/d/1vVu5YejW4GS7NGd6oaeIvBRM39Rr_aVR/view

To record it again, run live mode with a key that has credits, use OBS or a
phone screen recording, and keep it under two minutes. Live mode is the only honest one
to show: mock mode has silent placeholder audio and a fixed transcript, so it demonstrates
the interface, not the product. If the recording is made before any live run has happened,
say so in the video description instead of letting it look like real output.
