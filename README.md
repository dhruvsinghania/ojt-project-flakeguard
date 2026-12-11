# ojt-project-flakeguard
It's a tool that tells a team which of their chatbot tests they can trust, and which failures are real bugs.
# FlakeGuard
Measures how flaky three kinds of assertions are when testing a non-deterministic AI chatbot
(exact text match, structured action match, LLM-as-judge), across models and temperatures.

The chatbot under test is a small synthetic meal assistant (`bot.py`). It contains no company code or data.

## Run it
```bash
pip install -r requirements.txt
source .env.example            # edit the URL / key first
python harness.py --models mock --temps 0 --n 2 --limit 5     # offline smoke test, no API needed
python harness.py --models YOUR_MODEL --temps 0 0.7 --n 3 --limit 5 --sleep 1   # tiny real run
python harness.py --models YOUR_MODEL_A YOUR_MODEL_B --temps 0 0.7 --n 10 --sleep 1  # full run (resumable)
python report.py               # tables + charts in results/
```
Delete `results/raw.jsonl` after the mock smoke test so fake data never mixes with real data.

## Files
- `bot.py` chatbot under test · `cases.yaml` 25 test cases · `assertions.py` the 3 assertion styles
- `harness.py` runs experiments · `report.py` builds results/summary.csv, summary.md, flake_rate.png, pass_rate.png
- `llm.py` OpenAI-compatible client (+ offline mock model for testing the pipeline only)
