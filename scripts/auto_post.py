#!/usr/bin/env python3
"""Daily auto-posting: adds a few NEW, checked MCQs to one subject.

How it works (simple):
 1. Picks today's subjects (different subjects each day, in rotation).
 2. From data/topics.json (topics that are asked again and again in past
    papers) it picks the topics we have covered the LEAST so far.
 3. SEARCH: Gemini searches Google for past papers of PPSC / FPSC / NTS /
    KPPSC / SPSC / BPSC / ETEA on those topics and notes the FACTS that are
    asked (only facts, never the other website's wording).
 4. REPHRASE: Gemini writes new MCQs on those facts in its own words.
 5. CHECK: Gemini solves every question again without seeing the answer
    (with Google Search to check facts). If answers do not match -> thrown away.
 6. Removes duplicates, near-duplicates and broken questions, then saves.
 7. Once a week it also searches for NEW often-asked topics and adds them to
    data/topics.json, so the topic list keeps growing.
If Google Search is not available (quota), it still works without it.

Needs: environment variable GEMINI_API_KEY (free key from Google AI Studio).
Optional: GEMINI_MODEL (default: newest available Gemini flash model), MCQS_PER_DAY (default 12),
          SUBJECTS_PER_DAY (default 2), USE_SEARCH (default 1).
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
COUNT = int(os.environ.get("MCQS_PER_DAY", "12"))
SUBJECTS_PER_DAY = int(os.environ.get("SUBJECTS_PER_DAY", "2"))
USE_SEARCH = os.environ.get("USE_SEARCH", "1") != "0"
TESTS = "PPSC, FPSC, NTS, KPPSC, SPSC, BPSC, ETEA, OTS, PTS"
URL = ""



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


def parse_json(text):
    """Read JSON even if the model wrapped it in ```json fences or added words around it."""
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    for a, b in (("[", "]"), ("{", "}")):
        i, j = text.find(a), text.rfind(b)
        if i != -1 and j > i:
            try:
                return json.loads(text[i:j + 1])
            except json.JSONDecodeError:
                continue
    raise json.JSONDecodeError("no JSON found", text[:200], 0)


SOURCES = []   # web pages Google Search used (kept in the log only)


def call_gemini(prompt, temperature=0.8, search=False, model=None):
    """search=True lets Gemini use Google Search (grounding). Errors with search are raised,
    so the caller can fall back to working without search."""
    cfg = {"temperature": temperature}
    payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": cfg}
    if search:
        payload["tools"] = [{"google_search": {}}]
    else:
        cfg["responseMimeType"] = "application/json"
    body = json.dumps(payload).encode()
    attempt = 0
    while attempt < 4:
        url = URL if not model else f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        req = urllib.request.Request(url, data=body, headers={
            "Content-Type": "application/json", "x-goog-api-key": API_KEY})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                data = json.loads(r.read())
            cand = data["candidates"][0]
            if search:
                for ch in cand.get("groundingMetadata", {}).get("groundingChunks", []):
                    title = ch.get("web", {}).get("title")
                    if title:
                        SOURCES.append(title)
            parts = cand["content"]["parts"]
            text = "".join(p["text"] for p in parts if "text" in p and not p.get("thought"))
            return parse_json(text)
        except urllib.error.HTTPError as e:
            msg = e.read()[:800].decode("utf-8", "replace")
            if search and e.code in (400, 403, 404, 429):
                raise   # search not allowed / free search quota used up -> caller tries another model
            # 404/400 = this model is gone or not allowed -> try another model
            if e.code in (400, 403, 404) and "model" in msg.lower() and next_model(msg):
                continue
            # 429 with a daily free limit = this model is used up for today -> use the next model
            if e.code == 429 and ("PerDay" in msg or "free_tier" in msg) and not model and next_model(""):
                attempt = 0
                continue
            # 429 = too many requests, 5xx = server busy -> wait and retry
            if e.code in (429, 500, 502, 503, 504) and attempt < 3:
                attempt += 1
                time.sleep(20 * attempt)
                continue
            # still busy after 3 tries -> try another model
            if e.code in (500, 502, 503, 504) and not search and next_model(""):
                attempt = 0
                continue
            print("Gemini error:", e.code, msg)
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            # no answer in time / connection broke -> try again, then use another model
            print("Gemini did not answer in time:", str(e)[:120])
            if search:
                raise
            attempt += 1
            if attempt >= 2 and not model and next_model(""):
                attempt = 0
            continue
        except (KeyError, IndexError, json.JSONDecodeError):
            attempt += 1
            if attempt < 4:
                time.sleep(5)
                continue
            raise
    raise RuntimeError("Gemini did not answer")


SEARCH_MODEL = None   # the model whose Google Search worked today


def try_search(prompt, temperature):
    """Call with Google Search. The free search quota is different for each model, so if one model
    refuses, try a few others (light models first). If none works, call again without search.
    Returns (result, used_search)."""
    global USE_SEARCH, SEARCH_MODEL
    if USE_SEARCH:
        if SEARCH_MODEL:
            order = [SEARCH_MODEL]
        else:
            lite = [m for m in CANDIDATES if "lite" in m]
            order = [MODEL] + lite + [m for m in CANDIDATES if m not in lite and m != MODEL]
        for m in order[:3]:
            try:
                out = call_gemini(prompt, temperature, search=True, model=m)
                SEARCH_MODEL = m
                return out, True
            except Exception as e:   # quota over, not supported, bad JSON ...
                print(f"Google Search with {m} failed: {str(e)[:120]}")
        print("Google Search not available today, continuing without search.")
        USE_SEARCH = False
    return call_gemini(prompt, temperature), False


def pick_topics(bank, items, k):
    """Topics covered the least so far come first (random order among equals)."""
    used = {}
    for m in items:
        if m.get("t"):
            used[m["t"]] = used.get(m["t"], 0) + 1
    topics = bank[:]
    random.shuffle(topics)
    return sorted(topics, key=lambda t: used.get(t, 0))[:k]


def research(subject_name, topics):
    """SEARCH step: find which facts about these topics are asked in past papers."""
    prompt = f"""Use Google Search to look at past papers and "most repeated MCQs" of Pakistani job tests
({TESTS}) for the subject "{subject_name}".
Topics: {json.dumps(topics, ensure_ascii=False)}
For EACH topic, find 4 to 6 specific facts that these tests ask again and again.
Important:
- Write each fact as a plain fact in your own simple English words (for example "The Lahore Resolution was passed on 23 March 1940").
  Do NOT copy any website's question text, options or wording.
- Only stable, well-established facts that you are sure are correct. No current affairs, no "current" office holders, no recent figures.
- English letters only (write Urdu/Islamic names in English letters).
Reply with ONLY a JSON array, nothing else:
[{{"topic": "one of the topics above", "fact": "the fact", "tests": ["PPSC", "FPSC"]}}]"""
    out, used = try_search(prompt, 0.3)
    facts = [f for f in (out if isinstance(out, list) else [])
             if isinstance(f, dict) and isinstance(f.get("fact"), str) and f.get("topic") in topics]
    print(f"  research ({'with' if used else 'without'} Google Search): {len(facts)} facts")
    return facts


def write_mcqs(subject_name, facts, existing_questions, n):
    """REPHRASE step: write NEW MCQs from the facts, in our own words."""
    sample_existing = "\n".join("- " + q for q in random.sample(existing_questions, min(60, len(existing_questions))))
    prompt = f"""You write MCQs for Pakistani competitive job tests ({TESTS}).
Subject: {subject_name}
Below are facts that are often asked in past papers of these tests:
{json.dumps(facts, ensure_ascii=False)}

Write {n + 4} NEW multiple-choice questions based on these facts (one fact per question, spread over the topics).
Rules:
- Write EVERYTHING (question, options and explanation) in simple English only, using English letters.
  Never use Urdu or Arabic script. For Urdu/Islamic names and titles, write them in English letters (e.g. 'Bang-e-Dra', 'Surah Al-Kawthar').
- Rephrase: write every question in your OWN words and sentence style. Never copy wording from any website or book.
- Only use well-established facts that will not change. Skip any fact you are not sure about.
- Exactly 4 options. Exactly one option is clearly correct. Wrong options must be believable but clearly wrong.
- Mix easy and medium difficulty. Do not repeat these existing questions:
{sample_existing}
- "e" is a short, simple explanation (1-3 sentences, easy English) that teaches WHY the answer is correct.
- "t" is the topic name exactly as given in the facts.
Return a JSON array of objects: {{"q": "question", "o": ["opt1","opt2","opt3","opt4"], "a": index_of_correct_option_0_to_3, "e": "explanation", "t": "topic"}}"""
    out = call_gemini(prompt)
    return out if isinstance(out, list) else []


def find_new_topics(subject_name, bank):
    """Weekly: search for often-asked topics that are not in our list yet."""
    prompt = f"""Use Google Search to find which topics of "{subject_name}" are asked most often in recent
past papers of Pakistani job tests ({TESTS}).
We already have these topics: {json.dumps(bank, ensure_ascii=False)}
Give up to 5 NEW, different, stable (not current affairs) topics that are often asked and are NOT already in our list.
Short topic names in simple English, English letters only.
Reply with ONLY a JSON array of strings."""
    out, used = try_search(prompt, 0.3)
    if not used:
        return []
    have = {norm(t) for t in bank}
    new = []
    for t in out if isinstance(out, list) else []:
        if isinstance(t, str) and 3 < len(t) < 120 and not NON_ENGLISH.search(t) and norm(t) not in have:
            have.add(norm(t))
            new.append(t.strip())
    return new[:5]


def verify(items):
    """CHECK step: the AI solves each question blind (with Google Search to check facts).
    Keep only questions where both answers match."""
    blind = [{"id": i, "q": m["q"], "o": m["o"]} for i, m in enumerate(items)]
    prompt = ("You are a careful examiner. Solve each MCQ below. If a question is ambiguous, has more than one "
              "correct option, has no correct option, or contains a factual error, set ok to false.\n"
              'Return a JSON array: [{"id": number, "answer": index_0_to_3, "ok": true/false}]\n\n'
              + json.dumps(blind, ensure_ascii=False))
    prompt += "\nReply with ONLY the JSON array."
    res, _ = try_search(prompt, 0.0)
    res = res if isinstance(res, list) else []
    by_id = {r.get("id"): r for r in res if isinstance(r, dict)}
    good = []
    for i, m in enumerate(items):
        r = by_id.get(i)
        if r and r.get("ok") is True and r.get("answer") == m["a"]:
            good.append(m)
    return good


NON_ENGLISH = re.compile("[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF\u0900-\u097F]")


def words(s):
    stop = {"the", "of", "a", "an", "in", "is", "was", "which", "what", "who", "to", "and", "by", "for", "on", "are", "were", "following"}
    return {w for w in norm(s).split() if w not in stop}


def near_duplicate(q, existing):
    """True if the question is almost the same as one we already have (same words, other order)."""
    a = words(q)
    for b in existing:
        if a and b and len(a & b) / len(a | b) >= 0.7:
            return True
    return False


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


def add_subject(subj, bank, count, today):
    f = DATA / "mcqs" / f"{subj['slug']}.json"
    items = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    seen = {norm(m["q"]) for m in items}
    seen_words = [words(m["q"]) for m in items]
    topics = pick_topics(bank, items, 4) if bank else [subj["desc"]]
    print(f"{subj['name']}: topics -> {topics}")

    facts = research(subj["name"], topics)
    if not facts:   # search gave nothing -> let the AI use the topic names directly
        facts = [{"topic": t, "fact": "(choose often-asked facts about this topic)"} for t in topics]
    new = [m for m in write_mcqs(subj["name"], facts, [m["q"] for m in items], count) if valid(m)]
    new = [m for m in new if norm(m["q"]) not in seen and not near_duplicate(m["q"], seen_words)]
    checked = verify(new)[:count] if new else []

    added = 0
    for m in checked:
        if near_duplicate(m["q"], seen_words):   # also no near-duplicates inside today's batch
            continue
        # shuffle options so the correct answer is not always in the same place
        correct = m["o"][m["a"]]
        opts = m["o"][:]
        random.shuffle(opts)
        entry = {"q": m["q"].strip(), "o": [o.strip() for o in opts], "a": opts.index(correct),
                 "e": m["e"].strip(), "added": today.isoformat()}
        if m.get("t") in bank:
            entry["t"] = m["t"]
        seen.add(norm(entry["q"]))
        seen_words.append(words(entry["q"]))
        items.append(entry)
        added += 1

    f.write_text("[\n" + ",\n".join(json.dumps(m, ensure_ascii=False) for m in items) + "\n]\n", encoding="utf-8")
    print(f"{subj['name']}: written {len(new)}, passed check {len(checked)}, added {added}.")
    return added


def main():
    if not API_KEY:
        print("GEMINI_API_KEY is not set. Skipping auto-post (site will still build).")
        return 0
    pick_model()
    site = json.loads((DATA / "site.json").read_text(encoding="utf-8"))
    subjects = site["subjects"]
    topics_file = DATA / "topics.json"
    bank = json.loads(topics_file.read_text(encoding="utf-8")) if topics_file.exists() else {}
    today = date.today()
    k = max(1, min(SUBJECTS_PER_DAY, len(subjects)))
    start = (today.toordinal() * k) % len(subjects)
    todays = [subjects[(start + i) % len(subjects)] for i in range(k)]
    per = max(1, -(-COUNT // k))   # share today's count between the subjects

    total = 0
    for subj in todays:
        try:
            total += add_subject(subj, bank.get(subj["slug"], []), per, today)
        except Exception as e:   # one subject failing must not stop the others
            print(f"{subj['name']}: skipped because of an error: {str(e)[:300]}")

    # once a week (Sunday): look for new often-asked topics for one subject
    if today.weekday() == 6 and bank:
        subj = subjects[(today.toordinal() // 7) % len(subjects)]
        try:
            extra = find_new_topics(subj["name"], bank.get(subj["slug"], []))
            everywhere = {norm(t) for lst in bank.values() for t in lst}
            extra = [t for t in extra if norm(t) not in everywhere]
            if extra:
                bank.setdefault(subj["slug"], []).extend(extra)
                topics_file.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                print(f"New topics for {subj['name']}: {extra}")
        except Exception as e:
            print("Topic search skipped:", str(e)[:200])

    if SOURCES:
        print("Web pages used by Google Search:", "; ".join(sorted(set(SOURCES))[:30]))
    print(f"Total new MCQs today: {total}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
