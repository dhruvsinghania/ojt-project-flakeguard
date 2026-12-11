"""Three ways to assert on a chatbot turn. The project compares how flaky each one is."""
import re
from llm import chat
from bot import STATE


def _norm(s):
    return re.sub(r"[^\w\s]", "", (s or "").lower()).strip()


def exact_match(reply, case):
    """Naive UI-test style: reply text must equal the recorded golden reply."""
    return _norm(reply) == _norm(case["golden_reply"])


def _norm_date(v):
    v = str(v).lower().strip()
    return "today" if v in ("today", STATE["date"]) else v


def structured_match(ok, parsed, case):
    """Assert on the JSON action and its parameters, ignoring wording."""
    if not ok or parsed.get("action") != case["expect"]["action"]:
        return False
    got = parsed.get("params") or {}
    for k, want in (case["expect"].get("params") or {}).items():
        val = str(got.get(k, "")).lower().strip()
        if k == "date":
            val = _norm_date(val)
        options = [str(w).lower() for w in (want if isinstance(want, list) else [want])]
        if k == "item":
            if not any(o in val for o in options):
                return False
        elif val not in options:
            return False
    return True


JUDGE_TEMPLATE = """[JUDGE] You are a strict QA checker for a meal-assistant chatbot.
USER MESSAGE: {message}
BOT REPLY: {reply}
CRITERIA: {criteria}
Answer with exactly one word: PASS if the bot reply satisfies the criteria, otherwise FAIL."""


def judge_pass(reply, case, judge_model):
    prompt = JUDGE_TEMPLATE.format(message=case["message"], reply=reply, criteria=case["criteria"])
    out = chat(judge_model, [{"role": "user", "content": prompt}], temperature=0.0, max_tokens=800)
    m = re.search(r"\b(PASS|FAIL)\b", out.upper())
    if not m:
        raise RuntimeError("Judge gave no verdict: " + repr(out[:60]))
    return m.group(1) == "PASS"
