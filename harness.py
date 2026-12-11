"""Run every test case N times per (model, temperature) and store raw outcomes for all 3 assertion styles.
Resumable: re-running skips runs already in the output file (handy with free-tier rate limits)."""
import argparse, json, os, time, threading
from concurrent.futures import ThreadPoolExecutor
import yaml
from bot import ask_bot, parse_response
from assertions import exact_match, structured_match, judge_pass

lock = threading.Lock()


def run_one(model, temp, case, run, judge_model, sleep):
    t0 = time.time()
    rec = {"model": model, "temp": temp, "case": case["id"], "run": run, "message": case["message"],
           "expected": case["expect"]["action"]}
    try:
        raw = ask_bot(case["message"], model, temp)
        ok, parsed = parse_response(raw)
        reply = parsed.get("reply", "") if ok else raw
        rec.update(raw=raw, json_ok=ok, action=parsed.get("action"), params=parsed.get("params"), reply=reply)
        rec["exact"] = bool(exact_match(reply, case))
        rec["struct"] = bool(structured_match(ok, parsed, case))
        rec["judge"] = bool(judge_pass(reply, case, judge_model))
        rec["error"] = None
    except Exception as e:                               # keep going; failed runs are excluded in report.py
        rec["error"] = str(e)[:200]
    rec["latency"] = round(time.time() - t0, 2)
    if sleep:
        time.sleep(sleep)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True, help="model names (use 'mock' for an offline test)")
    ap.add_argument("--temps", nargs="+", type=float, default=[0.0, 0.7])
    ap.add_argument("--n", type=int, default=10, help="repeats per test")
    ap.add_argument("--limit", type=int, default=0, help="only first K cases (quick smoke test)")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--sleep", type=float, default=0.0, help="seconds to wait after each run (rate limits)")
    ap.add_argument("--out", default="results/raw.jsonl")
    a = ap.parse_args()

    cases = yaml.safe_load(open("cases.yaml", encoding="utf-8"))
    if a.limit:
        cases = cases[:a.limit]
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    done = set()
    if os.path.exists(a.out):
        for line in open(a.out, encoding="utf-8"):
            r = json.loads(line)
            if not r.get("error"):
                done.add((r["model"], r["temp"], r["case"], r["run"]))

    jobs = [(m, t, c, i) for m in a.models for t in a.temps for c in cases for i in range(a.n)
            if (m, t, c["id"], i) not in done]
    print(f"{len(jobs)} runs to do ({len(done)} already done)")
    f = open(a.out, "a", encoding="utf-8")
    counter = {"n": 0}

    def work(job):
        m, t, c, i = job
        jm = os.getenv("JUDGE_MODEL", m)
        rec = run_one(m, t, c, i, jm, a.sleep)
        with lock:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n"); f.flush()
            counter["n"] += 1
            if counter["n"] % 25 == 0 or rec.get("error"):
                print(f"[{counter['n']}/{len(jobs)}] {m} T={t} {c['id']} run{i}" + (f"  ERROR {rec['error']}" if rec.get("error") else ""))

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        list(ex.map(work, jobs))
    f.close()
    print("done ->", a.out)


if __name__ == "__main__":
    main()
