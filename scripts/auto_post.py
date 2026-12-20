#!/usr/bin/env python3
"""Daily auto-posting: adds a few NEW, checked MCQs to one subject.

How it works (simple):
 1. Picks today's subject (a different subject each day, in rotation).
 2. Asks the Gemini AI for new MCQs on topics that are often asked in
    PPSC / FPSC / NTS / ETEA past papers (written in our own words).
 3. Asks the AI a SECOND time to solve each question without seeing the answer.
    If the two answers do not match, the question is thrown away.
 4. Removes duplicates and broken questions, then saves the good ones.

Needs: environment variable GEMINI_API_KEY (free key from Google AI Studio).
Optional: GEMINI_MODEL (default: newest available Gemini flash model), MCQS_PER_DAY (default 10).
Standard library only — no pip install needed.
"""
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
MODEL = os.environ.get("GEMINI_MODEL", "").strip()   # empty = choose automatically
COUNT = int(os.environ.get("MCQS_PER_DAY", "10"))
URL = ""

TOPICS = {
    "pakistan-studies": "Pakistan Movement (1857-1947), constitutional history, geography (rivers, passes, dams, mountains, deserts), provinces, national symbols, important personalities, economy, CPEC, foreign relations",
    "general-knowledge": "world geography, capitals and currencies, international organizations and their headquarters, famous books and authors, inventions, important world events, sports basics",
    "islamiat": "Quran (surahs, revelation, compilation), Seerah of the Holy Prophet (PBUH), battles (Ghazwat), Caliphs, pillars of Islam, prophets, Islamic history, Islamic terms",
    "everyday-science": "human body, vitamins and diseases, physics units and laws, chemistry basics, space and planets, inventions and discoveries, environment",
    "english": "synonyms, antonyms, correct spelling, tenses, prepositions, articles, active/passive voice, idioms and phrases, one-word substitutes, subject-verb agreement",
    "computer": "computer basics, hardware and software, MS Word, MS Excel, MS PowerPoint, shortcuts, internet, networking, operating systems, data units, cyber security basics, databases (MIS)",
    "urdu": "famous Urdu poets and prose writers, their real names and pen names, titles (alqabat), poetry collections, novels, short stories, autobiographies, literary movements (Aligarh Movement, Progressive Writers), Urdu language history",
    "math-reasoning": "percentage, ratio, average, profit and loss, simple interest, time and work, speed-distance-time, number series, coding-decoding, odd one out, basic geometry",
}


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


CANDIDATES = []   # models to try, best first


def set_model(name):
    global MODEL, URL
    MODEL = name
    URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"


def pick_model():
    """Google retires old model names. Build a list of working 'flash' models, best first."""
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                                 headers={"x-goog-api-key": API_KEY})
    with urllib.request.urlopen(req, timeout=60) as r:
        models = json.loads(r.read()).get("models", [])
    names = [m["name"].split("/", 1)[-1] for m in models
             if "generateContent" in m.get("supportedGenerationMethods", [])]

    def score(n):
        # prefer stable (non-preview) flash models with the highest version number
        nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", n)[:1]] or [0]
        return ("preview" not in n and "exp" not in n, nums[0], "lite" not in n, "latest" in n)

    flash = [n for n in names if n.startswith("gemini") and "flash" in n
             and not any(x in n for x in ("image", "tts", "audio", "live", "embedding"))]
    CANDIDATES[:] = sorted(flash, key=score, reverse=True)
    if MODEL in CANDIDATES:   # a model chosen in GEMINI_MODEL goes first
        CANDIDATES.remove(MODEL)
        CANDIDATES.insert(0, MODEL)
    elif MODEL:
        CANDIDATES.insert(0, MODEL)
    if not CANDIDATES:
        raise RuntimeError("No usable Gemini model found. Available: " + ", ".join(names[:30]))
    set_model(CANDIDATES[0])
    print("Model order:", ", ".join(CANDIDATES[:6]))


def next_model(error_text):
    """Switch to the model Google suggests in its error message, or to the next one in our list."""
    if MODEL in CANDIDATES:
        CANDIDATES.remove(MODEL)
    m = re.search(r"use models/([\w.-]+)", error_text)
    if m and m.group(1) != MODEL:
        CANDIDATES.insert(0, m.group(1))
    if not CANDIDATES:
        return False
    set_model(CANDIDATES[0])
    print("Switching to model:", MODEL)
    return True


def call_gemini(prompt, temperature=0.8):
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"},
    }).encode()
    attempt = 0
    while attempt < 4:
        req = urllib.request.Request(URL, data=body, headers={
            "Content-Type": "application/json", "x-goog-api-key": API_KEY})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                data = json.loads(r.read())
            parts = data["candidates"][0]["content"]["parts"]
            text = [p["text"] for p in parts if "text" in p and not p.get("thought")][-1]
            return json.loads(text)
        except urllib.error.HTTPError as e:
            msg = e.read()[:800].decode("utf-8", "replace")
            # 404/400 = this model is gone or not allowed -> try another model
            if e.code in (400, 403, 404) and "model" in msg.lower() and next_model(msg):
                continue
            # 429 = too many requests, 5xx = server busy -> wait and retry
            if e.code in (429, 500, 502, 503, 504) and attempt < 3:
                attempt += 1
                time.sleep(20 * attempt)
                continue
            # still busy after 3 tries -> try another model
            if e.code in (500, 502, 503, 504) and next_model(""):
                attempt = 0
                continue
            print("Gemini error:", e.code, msg)
            raise
        except (KeyError, IndexError, json.JSONDecodeError):
            attempt += 1
            if attempt < 4:
                time.sleep(5)
                continue
            raise
    raise RuntimeError("Gemini did not answer")


def generate(subject_name, topics, existing_questions, n):
    sample_existing = "\n".join("- " + q for q in random.sample(existing_questions, min(60, len(existing_questions))))
    prompt = f"""You write MCQs for Pakistani competitive job tests (PPSC, FPSC, NTS, KPPSC, SPSC, BPSC, ETEA).
Subject: {subject_name}
Topics to cover: {topics}

Write {n + 4} NEW multiple-choice questions on facts and skills that are often asked in past papers of these tests.
Rules:
- Write EVERYTHING (question, options and explanation) in simple English only, using English letters.
  Never use Urdu or Arabic script. For Urdu/Islamic names and titles, write them in English letters (e.g. 'Bang-e-Dra', 'Surah Al-Kawthar').
- Write every question in your OWN words. Do not copy from any website.
- Only use well-established facts that will not change. No current affairs, no "current" office holders, no recent statistics.
- Exactly 4 options. Exactly one option is clearly correct. Wrong options must be believable but clearly wrong.
- Mix easy and medium difficulty. Do not repeat these existing questions:
{sample_existing}
- "e" is a short, simple explanation (1-3 sentences, easy English) that teaches WHY the answer is correct.
Return a JSON array of objects: {{"q": "question", "o": ["opt1","opt2","opt3","opt4"], "a": index_of_correct_option_0_to_3, "e": "explanation"}}"""
    out = call_gemini(prompt)
    return out if isinstance(out, list) else []


def verify(items):
    """Second check: the AI solves each question blind. Keep only questions where both answers match."""
    blind = [{"id": i, "q": m["q"], "o": m["o"]} for i, m in enumerate(items)]
    prompt = ("You are a careful examiner. Solve each MCQ below. If a question is ambiguous, has more than one "
              "correct option, has no correct option, or contains a factual error, set ok to false.\n"
              'Return a JSON array: [{"id": number, "answer": index_0_to_3, "ok": true/false}]\n\n'
              + json.dumps(blind, ensure_ascii=False))
    res = call_gemini(prompt, temperature=0.0)
    by_id = {r.get("id"): r for r in res if isinstance(r, dict)}
    good = []
    for i, m in enumerate(items):
        r = by_id.get(i)
        if r and r.get("ok") is True and r.get("answer") == m["a"]:
            good.append(m)
    return good


NON_ENGLISH = re.compile("[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF\u0900-\u097F]")


def valid(m):
    text = " ".join([str(m.get("q", "")), str(m.get("e", ""))] + [str(o) for o in m.get("o", [])])
    if NON_ENGLISH.search(text):   # website is English-only
        return False
    return (isinstance(m, dict) and isinstance(m.get("q"), str) and len(m["q"]) > 8
            and isinstance(m.get("o"), list) and len(m["o"]) == 4
            and all(isinstance(o, str) and o.strip() for o in m["o"])
            and len({norm(o) for o in m["o"]}) == 4
            and isinstance(m.get("a"), int) and 0 <= m["a"] <= 3
            and isinstance(m.get("e"), str) and len(m["e"]) > 10)


def main():
    if not API_KEY:
        print("GEMINI_API_KEY is not set. Skipping auto-post (site will still build).")
        return 0
    pick_model()
    site = json.loads((DATA / "site.json").read_text(encoding="utf-8"))
    subjects = site["subjects"]
    today = date.today()
    subj = subjects[today.toordinal() % len(subjects)]
    f = DATA / "mcqs" / f"{subj['slug']}.json"
    items = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    seen = {norm(m["q"]) for m in items}

    new = [m for m in generate(subj["name"], TOPICS.get(subj["slug"], subj["desc"]), [m["q"] for m in items], COUNT)
           if valid(m)]
    new = [m for m in new if norm(m["q"]) not in seen]
    checked = verify(new) if new else []
    checked = checked[:COUNT]

    added = 0
    for m in checked:
        # shuffle options so the correct answer is not always in the same place
        correct = m["o"][m["a"]]
        opts = m["o"][:]
        random.shuffle(opts)
        entry = {"q": m["q"].strip(), "o": [o.strip() for o in opts], "a": opts.index(correct),
                 "e": m["e"].strip(), "added": today.isoformat()}
        if norm(entry["q"]) in seen:
            continue
        seen.add(norm(entry["q"]))
        items.append(entry)
        added += 1

    f.write_text("[\n" + ",\n".join(json.dumps(m, ensure_ascii=False) for m in items) + "\n]\n", encoding="utf-8")
    print(f"{subj['name']}: generated {len(new)}, passed double-check {len(checked)}, added {added}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
