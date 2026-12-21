#!/usr/bin/env python3
"""Writes ONE new SEO article for the website, 3 times a week.

Monday    -> a full "how to pass" guide for one testing service (NTS, PPSC, FPSC ...)
Wednesday -> a general preparation guide (from data/article_topics.json)
Friday    -> a jobs article: it reads the OFFICIAL website of one testing service
             today and writes only about the jobs that are really written there.

Every article is written in simple English, checked a second time by the AI
(doubtful numbers, dates and claims are removed), and saved to
data/articles/<slug>.json. build.py turns it into a web page.

Run by hand: FORCE_ARTICLE=test|guide|jobs python scripts/write_article.py
Needs GEMINI_API_KEY (same key as the MCQ bot). Standard library only.
"""
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auto_post as ai   # reuse the Gemini helpers (model choice, retries, JSON reading)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ART = DATA / "articles"
TOPICS = DATA / "article_topics.json"
TESTS = json.loads((DATA / "tests.json").read_text(encoding="utf-8"))
TODAY = date.today()

# Official websites only (job news must come from the real source)
OFFICIAL = {
    "ppsc": ["https://www.ppsc.gop.pk/", "https://ppsc.gop.pk/Jobs.aspx"],
    "fpsc": ["https://www.fpsc.gov.pk/jobs", "https://www.fpsc.gov.pk/"],
    "nts": ["https://www.nts.org.pk/new/", "https://www.nts.org.pk/"],
    "kppsc": ["https://www.kppsc.gov.pk/", "https://kppsc.gov.pk/"],
    "spsc": ["https://www.spsc.gov.pk/", "https://spsc.gov.pk/"],
    "bpsc": ["https://bpsc.gob.pk/", "https://www.bpsc.gob.pk/"],
    "etea": ["https://etea.edu.pk/", "https://www.etea.edu.pk/"],
    "pts": ["https://pts.org.pk/", "https://www.pts.org.pk/"],
}

STYLE = """Write for Pakistani students and job seekers. Use simple, clear English (short sentences, easy words).
Be practical: steps, lists, study plans and tips that really help. Write everything in your OWN words.
Do NOT invent exact numbers (marks, fees, dates, age limits, passing percentages, number of seats) unless they are
well known and stable; if something changes from advertisement to advertisement, say "check the official advertisement".
Never claim to be the official body. No emojis. No Urdu script.

Return ONLY JSON in this shape:
{"title": "...(50-62 characters, starts with or contains the main keyword)",
 "desc": "...(meta description, 140-158 characters, contains the main keyword and a reason to click)",
 "keyword": "the main keyword",
 "keywords": ["every extra keyword you used", ...],
 "intro": ["paragraph", "paragraph"],
 "sections": [{"h": "heading", "p": ["paragraph", ...], "list": ["optional bullet", ...]}, ...],
 "faqs": [{"q": "question people search on Google", "a": "2-3 sentence answer"}, ...]}
Write 6-9 sections, 1300-1800 words in total, and 4-6 FAQs."""


def ask(prompt, temperature=0.7):
    """call_gemini already returns the JSON answer as Python data."""
    out = ai.call_gemini(prompt, temperature=temperature)
    return ai.parse_json(out) if isinstance(out, str) else out


KEYWORDS = json.loads((DATA / "keywords.json").read_text(encoding="utf-8"))
SUBJECT_NAMES = {s["slug"]: s["name"] for s in json.loads((DATA / "site.json").read_text(encoding="utf-8"))["subjects"]}


def kw_list(items):
    return [k.replace("{year}", str(TODAY.year)) for k in items]


def pick_keywords(primary, text="", test=None):
    """Main keyword + the most related keywords from our keyword bank (data/keywords.json)."""
    extra = []
    if test:
        extra += kw_list(KEYWORDS["tests"].get(test["slug"], []))
    low = text.lower()
    for t in TESTS:   # other tests named in the topic (exact capital letters, e.g. "PPSC")
        if (test and t["slug"] == test["slug"]) or len(t["short"]) < 3 or t["short"] == "ETC":
            continue
        if re.search(r"\b" + re.escape(t["short"]) + r"\b", text):
            extra += kw_list(KEYWORDS["tests"].get(t["slug"], []))[:3]
    for slug, name in SUBJECT_NAMES.items():   # subjects named in the topic
        if name.lower().split(" & ")[0] in low:
            extra += kw_list(KEYWORDS["subjects"][slug])[:4]
    extra += kw_list(KEYWORDS["site"])
    seen, out = {primary.lower()}, []
    for k in extra:
        if k.lower() not in seen:
            seen.add(k.lower())
            out.append(k)
    return primary, out[:14]


def seo_rules(kw):
    primary, extra = kw
    return (f"\n\nSEO (very important, but always natural and readable, never stuffed):\n"
            f"- MAIN KEYWORD: \"{primary}\". Put it in the title (near the start), in the meta description, in the "
            "first sentence of the intro, in at least one section heading, and 3-6 times in the body in total.\n"
            f"- RELATED KEYWORDS (use at least 8 of them, each once or twice, in headings, paragraphs, lists or FAQs): "
            + "; ".join(extra) + ".\n"
            "- FAQ questions must be written the way people type them in Google (for example 'How to prepare for ... ?'), "
            "and should contain keywords.\n"
            "- Mention practising MCQs, past papers and timed mock tests where it fits (our website offers them free).\n")


def seo_problems(a, kw):
    primary, extra = kw
    p = primary.lower()
    heads = " ".join(sec.get("h", "") for sec in a.get("sections", [])).lower()
    body = json.dumps(a, ensure_ascii=False).lower()
    first = (a.get("intro") or [""])[0].lower()
    probs = []
    if p not in a.get("title", "").lower():
        probs.append(f"the title must contain the main keyword \"{primary}\"")
    if len(a.get("title", "")) > 65:
        probs.append("the title must be 65 characters or shorter")
    if p not in a.get("desc", "").lower():
        probs.append("the meta description must contain the main keyword")
    if not 120 <= len(a.get("desc", "")) <= 160:
        probs.append("the meta description must be 140-158 characters long")
    if p not in first[:400]:
        probs.append("the first intro paragraph must use the main keyword in its first sentence")
    if p not in heads:
        probs.append("at least one section heading must contain the main keyword")
    used = [k for k in extra if k.lower() in body]
    if len(used) < min(8, len(extra)):
        missing = [k for k in extra if k.lower() not in body]
        probs.append("use more of these related keywords naturally: " + "; ".join(missing[:10]))
    return probs, used


def seo_fix(a, kw):
    probs, used = seo_problems(a, kw)
    print("SEO check:", "OK" if not probs else "; ".join(probs)[:300])
    for _ in range(2):   # up to 2 tries to fix what is missing
        if not probs:
            break
        b = ask("Improve the SEO of this article (JSON below). Fix ONLY these points, keep the facts, the meaning, the "
                "simple English, the same JSON keys and about the same length:\n- " + "\n- ".join(probs) +
                f"\n(The main keyword is \"{kw[0]}\". Title: at most 62 characters. Meta description: 140-158 "
                "characters.)\nReturn ONLY the corrected JSON.\n\n" + json.dumps(a, ensure_ascii=False), 0.3)
        if not (isinstance(b, dict) and valid(b)) or words(b) < 0.85 * words(a):
            continue
        probs2, used2 = seo_problems(b, kw)
        if len(probs2) <= len(probs):
            a, probs, used = b, probs2, used2
        print("SEO check after fix:", "OK" if not probs else "; ".join(probs)[:300])
    a["keyword"] = kw[0]
    a["keywords"] = [kw[0]] + used
    return a


def article_kw(x):
    t = {t_["slug"]: t_ for t_ in TESTS}.get(x.get("test") or "")
    if x.get("kind") == "jobs" and t:
        return pick_keywords(f"{t['short']} jobs {TODAY.year}", "", t)
    if x.get("kind") == "test" and t:
        return pick_keywords(f"{t['short']} test preparation", "", t)
    return pick_keywords((x.get("keyword") or x.get("topic") or x["title"]).lower(), x.get("topic", x["title"]))


def slugify(t):
    s = re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")
    return re.sub(r"-+", "-", s)[:70].strip("-")


def existing():
    out = []
    for f in sorted(ART.glob("*.json")):
        try:
            out.append(json.loads(f.read_text(encoding="utf-8")))
        except Exception:
            pass
    return out


def words(a):
    txt = " ".join(a.get("intro", []))
    for s in a.get("sections", []):
        txt += " " + " ".join(s.get("p", [])) + " " + " ".join(s.get("list", []))
    return len(txt.split())


NON_ENGLISH = re.compile(r"[\u0600-\u06FF]")


def valid(a):
    try:
        ok = (isinstance(a.get("title"), str) and 20 <= len(a["title"]) <= 90 and isinstance(a.get("desc"), str)
              and isinstance(a.get("intro"), list) and isinstance(a.get("sections"), list) and len(a["sections"]) >= 5
              and all(isinstance(s.get("h"), str) and isinstance(s.get("p", []), list) for s in a["sections"])
              and words(a) >= 1100)
    except Exception:
        return False
    return ok and not NON_ENGLISH.search(json.dumps(a, ensure_ascii=False))


def review(a, source=""):
    """Second check: remove doubtful facts, keep the article's shape."""
    extra = ("" if not source else
             "\nALSO: below is the official website text. Remove or make general every practical detail (payment method, "
             "bank or app name, portal name, fee, document rule, quote) that is NOT written in this text.\n"
             "--- OFFICIAL WEBSITE TEXT ---\n" + source[:9000] + "\n--- END ---\n")
    prompt = (extra +"You are a careful fact-checker for an education website in Pakistan. Below is an article as JSON. "
              "Find every sentence that states a specific fact that could be wrong or out of date (numbers of marks or "
              "questions, fees, dates, age limits, passing marks, names of officials, website addresses other than the "
              "official ones). Rewrite those sentences to be safe and general (for example: 'check the official "
              "advertisement for the exact number'). Fix any grammar mistakes. Keep everything else, the same JSON keys "
              "and the same length. Return ONLY the corrected JSON.\n\n" + json.dumps(a, ensure_ascii=False))
    b = ask(prompt, temperature=0.2)
    # keep the fact-checked version only if it did not cut the article short
    return b if isinstance(b, dict) and valid(b) and words(b) >= 0.85 * words(a) else a


def write(prompt, source="", kw=None):
    if kw:
        prompt += seo_rules(kw)
    a = ask(prompt, temperature=0.7)
    if not isinstance(a, dict) or not valid(a):
        a = ask(prompt + "\n\nIMPORTANT: the last answer was too short or broken. "
                                         "Follow the JSON shape exactly and write at least 1300 words.", temperature=0.7)
    if not isinstance(a, dict) or not valid(a):
        raise RuntimeError("Article was not valid")
    a = review(a, source)
    return seo_fix(a, kw) if kw else a


def page_text(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; StudyBot/1.0)"})
    with urllib.request.urlopen(req, timeout=40) as r:
        raw = r.read(2_000_000).decode("utf-8", "ignore")
    links = []
    for href, label in re.findall(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', raw, flags=re.S | re.I):
        label = re.sub(r"<[^>]+>", " ", label)
        label = re.sub(r"\s+", " ", html.unescape(label)).strip()
        if label and re.search(r"job|advert|post|recruit|vacanc|apply|test|result|schedule", label + href, re.I):
            links.append(f"{label} -> {urllib.parse.urljoin(url, href)}")
    raw = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", raw)
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw))).strip()
    return text[:14000], links[:80]


def squash(t):
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def check_jobs(jobs, text):
    """Keep only jobs whose quote is really on the official page (the AI cannot invent a job)."""
    page = squash(text)
    kept = []
    for j in jobs if isinstance(jobs, list) else []:
        if not isinstance(j, dict):
            continue
        quote, post = squash(str(j.get("quote", ""))), squash(str(j.get("post", "")))
        if len(quote) < 8 or quote not in page or not post:
            print("  dropped (not found on the page):", str(j.get("post"))[:80])
            continue
        years = [int(y) for y in re.findall(r"\b(20\d\d)\b", " ".join(str(j.get(k, "")) for k in ("post", "quote", "last_date")))]
        oldest_ok = TODAY.year - (1 if TODAY.month <= 2 else 0)
        if years and max(years) < oldest_ok:
            print("  dropped (old listing):", str(j.get("post"))[:80], years)
            continue
        date_ = str(j.get("last_date", "")).strip()
        if date_ and squash(date_) not in page:
            date_ = ""   # a date that is not on the page is removed
        kept.append({"post": str(j["post"])[:140], "dept": str(j.get("department", ""))[:120], "last_date": date_[:40]})
    return kept[:20]


def jobs_article(test):
    for url in OFFICIAL.get(test["slug"], []):
        try:
            text, links = page_text(url)
        except Exception as e:
            print("Could not read", url, "-", str(e)[:120])
            continue
        print(f"Read {url}: {len(text)} characters, {len(links)} job-related links")
        host = urllib.parse.urlparse(url).netloc
        follow = [l.rsplit(" -> ", 1)[1] for l in links
                  if re.search(r"open application|all jobs|jobs|advertis|recruitment|vacanc", l.rsplit(" -> ", 1)[0], re.I)
                  and urllib.parse.urlparse(l.rsplit(" -> ", 1)[1]).netloc == host
                  and not re.search(r"\.(jpe?g|png|gif|webp|pdf|docx?|xlsx?|zip)(\?|$)", l.rsplit(" -> ", 1)[1], re.I)]
        for extra in list(dict.fromkeys(follow))[:2]:   # also read the site's own jobs pages
            try:
                t2, l2 = page_text(extra)
                print(f"Also read {extra}: {len(t2)} characters")
                text = (text + " " + t2)[:24000]
                links += l2
            except Exception as e:
                print("Could not read", extra, "-", str(e)[:100])
        print("Page text (start):", text[:1500])
        if len(text) < 400:
            print("Too little text on", url)
            continue
        month = TODAY.strftime("%B %Y")
        found = ask(
            f"Below is the text copied TODAY ({TODAY.isoformat()}) from the official website of {test['name']} "
            f"({test['short']}): {url}\n\nList the job announcements / recruitment projects written in this text. "
            "For each one give: post (post or project name), department, last_date (only if a last date or closing date "
            "is written for it, else empty), and quote: a short piece of 6-20 words COPIED EXACTLY, letter by letter, from "
            "the text, that shows this job. Do not list admissions, results, answer keys or test schedules. "
            "Do not invent anything. If there are none, return an empty list.\n"
            'Return ONLY JSON: [{"post": "", "department": "", "last_date": "", "quote": ""}]\n\n'
            "--- OFFICIAL WEBSITE TEXT ---\n" + text + "\n\n--- LINKS ON THE PAGE ---\n" + "\n".join(links), 0.1)
        jobs = check_jobs(found, text + " " + " ".join(links))
        print(f"Jobs found on the page: {len(found) if isinstance(found, list) else 0}, kept after checking: {len(jobs)}")
        listed = "\n".join(f"- {j['post']} ({j['dept']})" + (f", last date {j['last_date']}" if j["last_date"] else "")
                           for j in jobs) or "(no clear job list was found on the page today)"
        prompt = (f"Today is {TODAY.isoformat()}. We checked the official website of {test['name']} ({test['short']}) "
                  f"({url}) today. These job announcements are listed there (checked):\n{listed}\n\n"
                  f"Write a helpful article titled like 'Latest {test['short']} Jobs {month}: How to Apply and Prepare'. "
                  "A table of the jobs above is shown on the page already, so do not repeat the full list; you may mention "
                  "some of them by name. Do not say a job is open, active or new unless a last date is given above. Do not "
                  "add any job, date, fee or number that is not given above. Then explain, step by step, how to find and "
                  f"apply for {test['short']} jobs on the official website and how to prepare for the {test['short']} test "
                  "(subjects, past papers, timed practice, interview). Mention the official website address "
                  f"{url} as the place to confirm every detail. For practical details (how to apply, fee payment, banks, "
                  "portals, documents) use ONLY what is written in the official text below; if it is not written there, "
                  "say it in general words and tell readers to follow the advertisement.\n\n" + STYLE +
                  "\n\n--- OFFICIAL WEBSITE TEXT (for facts) ---\n" + text[:9000])
        a = write(prompt, text, pick_keywords(f"{test['short']} jobs {TODAY.year}", listed, test))
        a["sources"] = [{"title": f"Official {test['short']} website", "url": url}]
        a["jobs"] = jobs
        a["checked"] = TODAY.isoformat()
        return a
    return None


def test_guide(test):
    prompt = (f"Write a complete guide: how to prepare for and pass the {test['name']} ({test['short']}) test in Pakistan. "
              f"What we know about it: {test['about']} Usual pattern: {test['pattern']} "
              "Cover: what the test is, who should take it, the usual subjects, a 30-day study plan, how to use past papers, "
              "tips for test day, common mistakes, and what happens after the written test (interview / merit list). "
              "\n\n" + STYLE)
    return write(prompt, kw=pick_keywords(f"{test['short']} test preparation", "", test))


def general_guide(topic):
    plan = ask(f"For an article with the topic \"{topic}\" for Pakistani job test candidates, give the ONE main search "
               "keyword (2-5 words, lowercase, what people really type in Google, e.g. 'pakistan studies mcqs' or "
               "'job test preparation tips'). Return ONLY JSON: {\"keyword\": \"...\"}", 0.2)
    primary = (plan.get("keyword") if isinstance(plan, dict) else "") or topic.lower()
    primary = re.sub(r"[^a-z0-9 ]+", "", primary.lower()).strip()[:60] or topic.lower()
    return write(f"Write a complete article with this topic: \"{topic}\".\n\n" + STYLE, kw=pick_keywords(primary, topic))


def save(a, kind, test_slug=None):
    arts = existing()
    base_text = a.get("keyword") or a.get("title", "article")
    if kind == "jobs":
        base_text = f"{base_text} {TODAY.strftime('%B')}"
    elif kind == "test":
        base_text = f"{base_text} guide"
    slug = slugify(base_text)
    used = {x["slug"] for x in arts}
    n, base = 2, slug
    while slug in used:
        slug = f"{base}-{n}"
        n += 1
    a.update({"slug": slug, "date": TODAY.isoformat(), "kind": kind, "test": test_slug})
    a.setdefault("sources", [])
    (ART / f"{slug}.json").write_text(json.dumps(a, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved article: {a['title']} ({words(a)} words) -> data/articles/{slug}.json")


def main():
    force = os.environ.get("FORCE_ARTICLE", "").strip()
    kind = force or {0: "test", 2: "guide", 4: "jobs"}.get(TODAY.weekday())
    if not kind:
        print("No article today (articles are written on Monday, Wednesday and Friday).")
        return 0
    if not ai.API_KEY:
        print("GEMINI_API_KEY is missing.")
        return 1
    ART.mkdir(parents=True, exist_ok=True)
    arts = existing()
    if kind == "seo":   # improve the SEO of older articles (their web address stays the same)
        ai.pick_model()
        for x in arts:
            kw = article_kw(x)
            if x.get("keywords") and not seo_problems(x, kw)[0]:
                continue
            print("SEO for:", x["slug"], "->", kw[0])
            try:
                y = seo_fix({k: v for k, v in x.items()}, kw)
            except Exception as e:
                print("  failed:", str(e)[:150])
                continue
            for k in ("slug", "date", "kind", "test", "sources", "jobs", "checked", "topic"):
                if k in x:
                    y[k] = x[k]
            (ART / f"{x['slug']}.json").write_text(json.dumps(y, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 0
    if not force and any(x.get("date") == TODAY.isoformat() for x in arts):
        print("An article was already written today.")
        return 0
    ai.pick_model()
    done_tests = {x.get("test") for x in arts if x.get("kind") == "test"}
    week = TODAY.toordinal() // 7

    if kind == "jobs":
        order = [t for t in TESTS if t["slug"] in OFFICIAL]
        for k in range(len(order)):
            t = order[(week + k) % len(order)]
            try:
                a = jobs_article(t)
            except Exception as e:
                print("Jobs article failed for", t["short"], "-", str(e)[:200])
                a = None
            if a:
                save(a, "jobs", t["slug"])
                return 0
            if k >= 2:
                break
        print("Could not read any official jobs page today, writing a guide instead.")
        kind = "guide"

    if kind == "test":
        todo = [t for t in TESTS if t["slug"] not in done_tests]
        if todo:
            save(test_guide(todo[0]), "test", todo[0]["slug"])
            return 0
        kind = "guide"   # every test already has a guide

    topics = json.loads(TOPICS.read_text(encoding="utf-8"))
    titles = {ai.norm(x.get("topic", "")) for x in arts}
    todo = [t for t in topics["general"] if ai.norm(t) not in titles]
    if not todo:   # list finished -> ask for fresh topic ideas
        ideas = ask(
            "Suggest 10 new, useful article topics (titles) for Pakistani students preparing for government job and "
            "entry tests (PPSC, FPSC, NTS, police, teaching, banking). Avoid these: " + "; ".join(topics["general"]) +
            '\nReturn ONLY JSON: ["title", ...]', temperature=0.9)
        new = [i for i in ideas if isinstance(i, str) and ai.norm(i) not in titles][:10]
        topics["general"].extend(new)
        TOPICS.write_text(json.dumps(topics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        todo = new
    topic = todo[0]
    a = general_guide(topic)
    a["topic"] = topic
    save(a, "guide")
    return 0


if __name__ == "__main__":
    sys.exit(main())
