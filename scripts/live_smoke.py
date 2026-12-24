"""One-command live check of the whole Keli stack, using your own key.

    set -a; source .env; set +a
    python3 scripts/live_smoke.py

It writes a short lesson, speaks it with Bulbul, then feeds Bulbul's own audio back
into Saaras and prints what came back. A round trip that returns Kannada text means
the key, the models, the voices and the network path are all good.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, pipeline, sarvam  # noqa: E402

SOURCE = (
    "Overfitting happens when a model learns the training data too closely, including its "
    "noise, and then performs badly on new data. Training error falls while validation error "
    "rises. Regularisation, dropout, early stopping and more data all reduce it. Always "
    "measure on a held-out set."
)


def main() -> int:
    if not config.SARVAM_API_KEY:
        print("SARVAM_API_KEY is not set. Put your Indus key in .env first.")
        return 2
    out = config.AUDIO_DIR / "smoke.wav"

    t0 = time.time()
    lesson = pipeline.build_lesson(SOURCE, subject="Machine Learning")
    t1 = time.time()
    print(f"[1/3] 105B wrote the lesson in {t1 - t0:.1f}s: {lesson['title']}")
    print(f"      {len(lesson['sections'])} sections, {len(lesson['questions'])} questions")

    # Saaras takes 30 seconds of audio per call, so the round trip uses an answer-length
    # sentence rather than a whole lesson section.
    script = (
        "ಓವರ್‌ಫಿಟ್ಟಿಂಗ್ ಎಂದರೆ ಮಾದರಿಯು ತರಬೇತಿ ಡೇಟಾವನ್ನು ಅತಿಯಾಗಿ ಕಲಿತು, ಹೊಸ ಡೇಟಾದಲ್ಲಿ "
        "ಕೆಟ್ಟದಾಗಿ ಕಾರ್ಯನಿರ್ವಹಿಸುವುದು. ನಿಯಮಿತಗೊಳಿಸುವಿಕೆ ಮತ್ತು ಹೆಚ್ಚು ಡೇಟಾ ಇದನ್ನು ಕಡಿಮೆ ಮಾಡುತ್ತದೆ."
    )
    sarvam.tts(script, out, speaker=config.VOICE_LESSON)
    t2 = time.time()
    print(f"[2/3] Bulbul spoke {len(script)} characters in {t2 - t1:.1f}s -> {out} ({out.stat().st_size} bytes)")

    heard = sarvam.transcribe(out, language_code=config.LESSON_LANG)
    t3 = time.time()
    print(f"[3/3] Saaras heard it back in {t3 - t2:.1f}s:")
    print(f"      said:  {script[:120]}...")
    print(f"      heard: {heard['transcript'][:120]}...")

    grade = pipeline.grade_answer(lesson["questions"][0], heard["transcript"])
    print(f"[4/4] graded as {grade['verdict']}: {grade['feedback']}")
    print(f"total {time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
