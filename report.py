"""Turn results/raw.jsonl into tables + charts for the project report."""
import json, sys
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SRC = sys.argv[1] if len(sys.argv) > 1 else "results/raw.jsonl"
rows = [json.loads(l) for l in open(SRC, encoding="utf-8")]
df = pd.DataFrame(rows)
errors = int(df["error"].notna().sum())
df = df[df["error"].isna()].copy()
MODES = {"exact": "Exact text match", "struct": "Structured action", "judge": "LLM judge"}

out = []
for (model, temp), g in df.groupby(["model", "temp"]):
    for col, label in MODES.items():
        per = g.groupby("case")[col].agg(["sum", "count"])
        flaky = ((per["sum"] > 0) & (per["sum"] < per["count"])).mean()
        always_pass = (per["sum"] == per["count"]).mean()
        always_fail = (per["sum"] == 0).mean()
        out.append(dict(model=model, temp=temp, assertion=label, tests=len(per), runs=len(g),
                        pass_rate=round(g[col].mean() * 100, 1), flaky_tests_pct=round(flaky * 100, 1),
                        always_pass_pct=round(always_pass * 100, 1), always_fail_pct=round(always_fail * 100, 1)))
    agree = (g["judge"] == g["struct"]).mean()
    out.append(dict(model=model, temp=temp, assertion="(judge agrees with structured)", tests=g["case"].nunique(),
                    runs=len(g), pass_rate=round(agree * 100, 1), flaky_tests_pct=None, always_pass_pct=None, always_fail_pct=None))
s = pd.DataFrame(out)
s.to_csv("results/summary.csv", index=False)

# worst offenders: tests with the most inconsistent outcomes under the structured assertion
w = df.groupby(["model", "temp", "case"])["struct"].agg(["sum", "count"]).reset_index()
w["consistency"] = (w[["sum", "count"]].apply(lambda r: max(r["sum"], r["count"] - r["sum"]) / r["count"], axis=1)).round(2)
w.sort_values("consistency").head(15).to_csv("results/least_consistent_cases.csv", index=False)

with open("results/summary.md", "w", encoding="utf-8") as f:
    f.write(f"Runs analysed: {len(df)} (failed API calls excluded: {errors})\n\n")
    f.write(s.to_markdown(index=False) if hasattr(s, "to_markdown") else s.to_string(index=False))
print(s.to_string(index=False))

# charts
core = s[s["assertion"].isin(MODES.values())].copy()
core["setting"] = core["model"] + " @T=" + core["temp"].astype(str)
for metric, title, fname in [("flaky_tests_pct", "Flaky tests (%) by assertion style", "flake_rate.png"),
                             ("pass_rate", "Run-level pass rate (%) by assertion style", "pass_rate.png")]:
    p = core.pivot(index="setting", columns="assertion", values=metric)[list(MODES.values())]
    ax = p.plot(kind="bar", figsize=(8, 4.5), rot=20)
    ax.set_ylabel("%"); ax.set_title(title); ax.set_xlabel("")
    plt.tight_layout(); plt.savefig("results/" + fname, dpi=200); plt.close()
print("\nSaved results/summary.csv, summary.md, least_consistent_cases.csv, flake_rate.png, pass_rate.png")
