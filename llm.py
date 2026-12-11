"""Tiny OpenAI-compatible chat client + an offline 'mock' model for testing the pipeline."""
import os, re, json, time, random
import requests

BASE_URL = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
API_KEY = os.getenv("LLM_API_KEY", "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")


def chat(model, messages, temperature=0.0, max_tokens=800, retries=6):
    if model == "mock":
        return _mock(messages, temperature)
    url = BASE_URL.rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}
    body = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    last = None
    for attempt in range(retries):
        try:
            r = requests.post(url, headers=headers, json=body, timeout=90)
            if r.status_code == 429 or r.status_code >= 500:   # rate limit / server hiccup -> back off
                time.sleep(min(2 ** attempt * 2, 60))
                last = f"HTTP {r.status_code}"
                continue
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"] or ""
        except requests.RequestException as e:
            last = str(e)
            time.sleep(min(2 ** attempt, 30))
    raise RuntimeError(f"LLM call failed after {retries} tries: {last}")


# ---------------------------------------------------------------- mock model (offline, for smoke tests only)
_ITEMS = ["paneer", "milk", "doodh", "atta", "tomato", "tomatoes", "onion", "onions", "rice", "dahi", "curd", "dal"]
_RULES = [
    (r"(maid|bai|helper|kaamwali|मेड|बाई).*(nahi aayi|absent|chutti|not come|did not come|didn't come|नहीं आई)", "mark_helper_absent"),
    (r"(skip|nahi khaunga|nahi khana|mat banao|मत बनाओ)", "skip_meal"),
    (r"(swap|change|badal|kuch aur|don't want)", "swap_meal"),
    (r"(remove|hata|delete)", "remove_grocery_item"),
    (r"(add|daal do|jodo|\blao\b)", "add_grocery_item"),
    (r"(show|dikhao|menu|what is for|plan)", "show_plan"),
]
_REPLIES = {
    "skip_meal": ["Okay, I have skipped that meal.", "Done! Skipped that meal for you.", "Sure, that meal is skipped.", "Got it. I've skipped it."],
    "swap_meal": ["Sure, I will change that meal for you.", "Okay, here is a new option to swap in.", "Done, swapped it with something new."],
    "add_grocery_item": ["Added to your grocery list.", "Okay, I have added it to the list.", "Done! Added."],
    "remove_grocery_item": ["Removed it from your grocery list.", "Okay, removed from the list.", "Done, I have removed it."],
    "mark_helper_absent": ["Noted, I have marked your helper absent.", "Okay, marked as absent.", "Got it, absence noted for your maid."],
    "show_plan": ["Here is your plan: Poha, Dal rice, Paneer tikka masala.", "Your menu has Poha, dal rice and paneer.", "Sure, here is the plan."],
    "unknown": ["Sorry, can you tell me which meal you mean?", "I can only help with meals, groceries and your helper. Which would you like?"],
}


def _mock(messages, temperature):
    text = messages[-1]["content"]
    if "[JUDGE]" in text:
        reply = re.search(r"BOT REPLY:(.*)\nCRITERIA:", text, re.S).group(1).lower()
        crit = text.split("CRITERIA:")[1].lower()
        stems = [("skipped", r"skip"), ("swapped", r"chang|swap|new"), ("added", r"add"), ("removed", r"remov"),
                 ("marked", r"mark|absent|noted"), ("shows", r"plan|menu"), ("clarifying", r"\?|sorry|can only")]
        ok = True
        for word, pat in stems:
            if word in crit:
                ok = bool(re.search(pat, reply))
        if random.random() < 0.04:
            ok = not ok
        return "PASS" if ok else "FAIL"
    msg = text.split("USER MESSAGE:")[-1].lower() if "USER MESSAGE:" in text else text.lower()
    action = "unknown"
    for pat, act in _RULES:
        if re.search(pat, msg):
            action = act
            break
    if random.random() < 0.03 + 0.12 * temperature:   # temperature-dependent mistakes
        action = random.choice(list(_REPLIES))
    params = {}
    if action in ("skip_meal", "swap_meal", "show_plan", "mark_helper_absent"):
        params["date"] = "tomorrow" if re.search(r"tomorrow|kal|कल", msg) else "today"
    if action in ("skip_meal", "swap_meal"):
        params["meal"] = "breakfast" if re.search(r"breakfast|nashta|नाश्ता", msg) else ("lunch" if "lunch" in msg else "dinner")
    if action in ("add_grocery_item", "remove_grocery_item"):
        params["item"] = next((i for i in _ITEMS if i in msg), "item")
    reply = random.choice(_REPLIES[action])
    out = json.dumps({"action": action, "params": params, "reply": reply})
    if random.random() < 0.02 * temperature:
        out = out[:-3]            # malformed JSON
    return out
