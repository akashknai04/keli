.PHONY: run demo test smoke clean

run:            ## live server (needs SARVAM_API_KEY in .env)
	./run.sh

demo:           ## offline demo, no key needed
	./run.sh demo

test:           ## test suite
	python3 -m pytest tests -q

smoke:          ## one live end-to-end check of key, models, voices (needs credits)
	python3 scripts/live_smoke.py

clean:
	rm -rf data/keli.db data/audio/*.wav data/audio/*.webm data/uploads .pytest_cache
