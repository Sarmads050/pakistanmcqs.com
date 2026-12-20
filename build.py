#!/usr/bin/env python3
"""Builds the static MCQ website into ./dist

Usage:
  python3 build.py            # normal build (clean URLs, for real hosting)
  python3 build.py --preview  # links point to index.html files (for previews)
"""
import html
import json
import random
import shutil
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
DIST = ROOT / "dist"
PREVIEW = "--preview" in sys.argv

SITE = json.loads((DATA / "site.json").read_text(encoding="utf-8"))
TESTS = json.loads((DATA / "tests.json").read_text(encoding="utf-8"))
SUBJECTS = SITE["subjects"]
SUBJ = {s["slug"]: s for s in SUBJECTS}
BASE = SITE["site_url"].rstrip("/")
NAME = SITE["site_name"]
TODAY = date.today().isoformat()
PER_PAGE = SITE.get("per_page", 25)
LETTERS = "ABCD"

esc = html.escape


def load_mcqs():
    out = {}
    for s in SUBJECTS:
        f = DATA / "mcqs" / f"{s['slug']}.json"
        items = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
        for i, m in enumerate(items, 1):
            m["n"] = i
            m["subject"] = s["slug"]
            m.setdefault("added", "")   # empty = part of the starting set
        out[s["slug"]] = items
    return out


MCQS = load_mcqs()
ALL = [m for s in SUBJECTS for m in MCQS[s["slug"]]]


# ---------- URL helpers ----------
def page_path(subject, page):
    return f"subjects/{subject}/" + ("" if page == 1 else f"page-{page}/")


def mcq_page(m):
    return (m["n"] - 1) // PER_PAGE + 1


def link(cur_depth, target):
    """Relative link from a page at depth cur_depth to a site path like 'subjects/x/'."""
    if target == "":
        target = "index.html" if PREVIEW else ""
    elif target.endswith("/") and PREVIEW:
        target += "index.html"
    return ("../" * cur_depth + target) or "./"


def absurl(path):
    return f"{BASE}/{path}"


# ---------- layout ----------
def ld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def breadcrumbs(items):
    """items: list of (name, path)"""
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, "item": absurl(p)} for i, (n, p) in enumerate(items)
        ],
    }


def crumb_html(depth, items):
    parts = []
    for i, (n, p) in enumerate(items):
        if i == len(items) - 1:
            parts.append(f"<span aria-current=\"page\">{esc(n)}</span>")
        else:
            parts.append(f'<a href="{link(depth, p)}">{esc(n)}</a>')
    return '<nav class="crumbs" aria-label="Breadcrumb">' + " › ".join(parts) + "</nav>"


def layout(path, title, desc, body, schemas=(), og_type="website"):
    depth = path.count("/")
    a = lambda p: link(depth, p)
    canonical = absurl(path)
    adsense = ""
    if SITE.get("adsense_client"):
        adsense = (f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client='
                   f'{esc(SITE["adsense_client"])}" crossorigin="anonymous"></script>')
    nav_subjects = "".join(f'<a href="{a(page_path(s["slug"], 1))}">{esc(s["name"])}</a>' for s in SUBJECTS)
    insta = ""
    if SITE.get("instagram"):
        insta = f' · <a href="{esc(SITE["instagram"])}" rel="noopener" target="_blank">Instagram</a>'
    schema_html = "\n".join(ld(s) for s in schemas)
    verify = ""
    if SITE.get("google_site_verification"):
        verify = f'<meta name="google-site-verification" content="{esc(SITE["google_site_verification"])}">'
    return f"""<!DOCTYPE html>
<html lang="{SITE.get('language', 'en')}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canonical}">
<meta name="robots" content="index, follow, max-snippet:-1, max-image-preview:large">
<meta name="theme-color" content="#0b6b3a">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{esc(NAME)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{BASE}/assets/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{BASE}/assets/og.png">
<link rel="apple-touch-icon" href="{a('assets/icon.png')}">
{verify}
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>✅</text></svg>">
<link rel="stylesheet" href="{a('assets/style.css')}">
{adsense}
{schema_html}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top">
  <div class="wrap bar">
    <a class="logo" href="{a('')}"><span>✅</span> {esc(NAME)}</a>
    <button class="menu-btn" aria-expanded="false" aria-controls="menu">☰ Menu</button>
    <nav id="menu" class="menu" aria-label="Main">
      {nav_subjects}
      <a href="{a('daily-mcqs/')}">Daily MCQs</a>
      <a href="{a('tests/')}">Tests</a>
      <a class="cta" href="{a('random-test/')}">Take a Test</a>
    </nav>
  </div>
</header>
<main id="main" class="wrap">
{body}
</main>
<footer class="foot">
  <div class="wrap">
    <p><strong>{esc(NAME)}</strong> — {esc(SITE['tagline'])}.</p>
    <p class="links"><a href="{a('about/')}">About</a> · <a href="{a('contact/')}">Contact</a> · <a href="{a('privacy-policy/')}">Privacy Policy</a> · <a href="{a('terms/')}">Terms</a> · <a href="{a('disclaimer/')}">Disclaimer</a>{insta}</p>
    <p class="small">We are an independent study website and are not connected with NTS, PPSC, FPSC or any other testing body. Always check the official advertisement for the latest syllabus.</p>
    <p class="small">© {date.today().year} {esc(NAME)}</p>
  </div>
</footer>
<script src="{a('assets/app.js')}" defer></script>
</body>
</html>
"""


def write(path, content):
    f = DIST / path / "index.html" if (path == "" or path.endswith("/")) else DIST / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(content, encoding="utf-8")


# ---------- MCQ rendering ----------
def mcq_html(m, depth, show_subject=False, heading="h2"):
    opts = "".join(
        f'<li><button type="button" class="opt" data-i="{i}"><b>{LETTERS[i]}</b> {esc(o)}</button></li>'
        for i, o in enumerate(m["o"])
    )
    sub = ""
    if show_subject:
        s = SUBJ[m["subject"]]
        sub = f'<a class="tag" href="{link(depth, page_path(s["slug"], mcq_page(m)))}#q{m["n"]}">{esc(s["name"])}</a>'
    correct = f'{LETTERS[m["a"]]}. {esc(m["o"][m["a"]])}'
    qid = f'{m["subject"]}-{m["n"]}'
    return f"""<article class="mcq" id="q{m['n']}" data-a="{m['a']}" data-id="{qid}">
<{heading} class="q"><span class="num">Q{m['n']}.</span> {esc(m['q'])}</{heading}>{sub}
<ol class="opts">{opts}</ol>
<details class="ans"><summary>Show answer &amp; explanation</summary>
<p class="right">✔ Correct answer: <strong>{correct}</strong></p>
<p>{esc(m['e'])}</p>
</details>
</article>"""


def quiz_schema(items, name, path):
    return {
        "@context": "https://schema.org",
        "@type": "Quiz",
        "name": name,
        "url": absurl(path),
        "inLanguage": "en",
        "educationalLevel": "Competitive exams (Pakistan)",
        "about": {"@type": "Thing", "name": name},
        "hasPart": [
            {
                "@type": "Question",
                "eduQuestionType": "Multiple choice",
                "learningResourceType": "Practice problem",
                "name": m["q"],
                "text": m["q"],
                "encodingFormat": "text/html",
                "suggestedAnswer": [
                    {"@type": "Answer", "position": i, "text": o}
                    for i, o in enumerate(m["o"]) if i != m["a"]
                ],
                "acceptedAnswer": {
                    "@type": "Answer",
                    "position": m["a"],
                    "text": m["o"][m["a"]],
                    "answerExplanation": {"@type": "Comment", "text": m["e"]},
                },
            }
            for m in items
        ],
    }


def faq_schema(faqs):
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs
        ],
    }


def faq_html(faqs):
    return '<section class="faq"><h2>Frequently Asked Questions</h2>' + "".join(
        f"<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>" for q, a in faqs
    ) + "</section>"


def ad_slot():
    if not SITE.get("adsense_client"):
        return ""
    return (f'<div class="ad"><ins class="adsbygoogle" style="display:block" data-ad-client="{esc(SITE["adsense_client"])}" '
            'data-ad-format="auto" data-full-width-responsive="true"></ins>'
            '<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script></div>')


SCOREBAR = ('<div class="scorebar" aria-live="polite">Score: <b class="sc-right">0</b> right · '
            '<b class="sc-wrong">0</b> wrong <button type="button" class="reset">Reset</button></div>')


# ---------- pages ----------
def build_subject_pages():
    for s in SUBJECTS:
        items = MCQS[s["slug"]]
        pages = max(1, (len(items) + PER_PAGE - 1) // PER_PAGE)
        for p in range(1, pages + 1):
            path = page_path(s["slug"], p)
            depth = path.count("/")
            chunk = items[(p - 1) * PER_PAGE: p * PER_PAGE]
            first, last = (chunk[0]["n"], chunk[-1]["n"]) if chunk else (0, 0)
            suffix = "" if p == 1 else f" (Page {p})"
            title = f"{s['name']} MCQs with Answers & Explanations{suffix} | {NAME}"
            desc = (f"Solve {s['name']} MCQs {first}-{last} with correct answers and easy explanations. "
                    f"Useful for PPSC, FPSC, NTS, KPPSC, SPSC, BPSC and ETEA tests.")
            crumbs = [("Home", ""), ("Subjects", "subjects/"), (s["name"], page_path(s["slug"], 1))]
            if p > 1:
                crumbs.append((f"Page {p}", path))
            pager = ""
            if pages > 1:
                links = []
                for i in range(1, pages + 1):
                    if i == p:
                        links.append(f'<span class="cur">{i}</span>')
                    else:
                        links.append(f'<a href="{link(depth, page_path(s["slug"], i))}">{i}</a>')
                pager = '<nav class="pager" aria-label="Pages">' + "".join(links) + "</nav>"
            body_parts = []
            for i, m in enumerate(chunk):
                body_parts.append(mcq_html(m, depth))
                if i == 9:
                    body_parts.append(ad_slot())
            others = "".join(
                f'<a class="chip" href="{link(depth, page_path(o["slug"], 1))}">{o["icon"]} {esc(o["name"])}</a>'
                for o in SUBJECTS if o["slug"] != s["slug"]
            )
            body = f"""{crumb_html(depth, crumbs)}
<h1>{s['icon']} {esc(s['name'])} MCQs{esc(suffix)}</h1>
<p class="lead">{esc(s['desc'])} Tap an option to check your answer. Every question has a short explanation so you learn the reason, not just the answer.</p>
<p class="meta">Questions {first}–{last} of {len(items)} · Updated {TODAY} · <a href="{link(depth, 'random-test/')}#{s['slug']}">Timed {esc(s['name'])} test</a></p>
{SCOREBAR}
{"".join(body_parts)}
{pager}
<section class="more"><h2>Practice other subjects</h2><div class="chips">{others}</div>
<p><a class="btn" href="{link(depth, 'random-test/')}#{s['slug']}">Take a timed {esc(s['name'])} test →</a></p></section>"""
            write(path, layout(path, title, desc, body,
                               [breadcrumbs(crumbs), quiz_schema(chunk, f"{s['name']} MCQs{suffix}", path)]))


def build_subjects_index():
    path = "subjects/"
    depth = 1
    cards = "".join(
        f'<a class="card" href="{link(depth, page_path(s["slug"], 1))}"><span class="ic">{s["icon"]}</span>'
        f'<h2>{esc(s["name"])}</h2><p>{esc(s["desc"])}</p><span class="count">{len(MCQS[s["slug"]])} MCQs</span></a>'
        for s in SUBJECTS
    )
    crumbs = [("Home", ""), ("Subjects", path)]
    body = f"""{crumb_html(depth, crumbs)}<h1>All Subjects</h1>
<p class="lead">Choose a subject and start practicing. All MCQs come with answers and simple explanations.</p>
<div class="grid">{cards}</div>"""
    write(path, layout(path, f"All Subjects – MCQs with Answers | {NAME}",
                       "Practice MCQs subject-wise: Pakistan Studies, General Knowledge, Islamiat, Everyday Science, English, Computer and Math.",
                       body, [breadcrumbs(crumbs)]))


def build_tests():
    depth = 1
    cards = "".join(
        f'<a class="card" href="{link(depth, "tests/" + t["slug"] + "/")}"><span class="ic">📋</span>'
        f'<h2>{esc(t["short"])}</h2><p><b>{esc(t["name"])}</b><br>{esc(t["type"])}</p></a>'
        for t in TESTS
    )
    crumbs = [("Home", ""), ("Tests", "tests/")]
    body = f"""{crumb_html(depth, crumbs)}<h1>Testing Services &amp; Commissions in Pakistan</h1>
<p class="lead">Pick your test to see its usual pattern, the subjects you should prepare and sample MCQs.</p>
<div class="grid">{cards}</div>"""
    write("tests/", layout("tests/", f"Pakistan Testing Services: NTS, PPSC, FPSC, ETEA & more | {NAME}",
                           "Guide to the main testing services and public service commissions in Pakistan with test patterns and practice MCQs.",
                           body, [breadcrumbs(crumbs)]))

    for t in TESTS:
        path = f"tests/{t['slug']}/"
        depth = 2
        pool = [m for sl in t["subjects"] for m in MCQS.get(sl, [])]
        rnd = random.Random(t["slug"])
        sample = rnd.sample(pool, min(10, len(pool)))
        subj_links = "".join(
            f'<a class="chip" href="{link(depth, page_path(sl, 1))}">{SUBJ[sl]["icon"]} {esc(SUBJ[sl]["name"])}</a>'
            for sl in t["subjects"]
        )
        faqs = [
            (f"What is {t['short']}?", f"{t['short']} stands for {t['name']}. {t['about']}"),
            (f"What is the {t['short']} test pattern?", t["pattern"]),
            (f"Which subjects should I prepare for the {t['short']} test?",
             "Focus on: " + ", ".join(SUBJ[s]["name"] for s in t["subjects"]) + ", plus the subject of your post."),
            (f"How can I prepare for the {t['short']} test for free?",
             f"Practice daily MCQs subject-wise on {NAME}, read the explanation of every wrong answer, "
             "and take a timed 20-question test to build speed. Check the official advertisement for the exact syllabus."),
        ]
        crumbs = [("Home", ""), ("Tests", "tests/"), (t["short"], path)]
        body = f"""{crumb_html(depth, crumbs)}
<h1>{esc(t['short'])} Test Preparation – MCQs, Pattern &amp; Syllabus</h1>
<p class="lead"><b>{esc(t['name'])}</b> ({esc(t['type'])}). {esc(t['about'])}</p>
<h2>{esc(t['short'])} test pattern</h2><p>{esc(t['pattern'])}</p>
<h2>Subjects to prepare</h2><div class="chips">{subj_links}</div>
<h2>{esc(t['short'])} practice MCQs</h2>
{SCOREBAR}
{"".join(mcq_html(m, depth, show_subject=True, heading="h3") for m in sample)}
<p><a class="btn" href="{link(depth, 'random-test/')}">Take a timed 20-question test →</a></p>
{faq_html(faqs)}
<p class="small">{esc(NAME)} is an independent study website and is not affiliated with {esc(t['name'])}. Please confirm dates and syllabus from the official website or advertisement.</p>"""
        write(path, layout(path, f"{t['short']} Test Preparation: MCQs, Pattern & Syllabus | {NAME}",
                           f"Free {t['short']} ({t['name']}) test preparation: test pattern, subjects to prepare and practice MCQs with answers and explanations.",
                           body, [breadcrumbs(crumbs), faq_schema(faqs), quiz_schema(sample, f"{t['short']} practice MCQs", path)]))


def build_home():
    depth = 0
    subj_cards = "".join(
        f'<a class="card" href="{link(depth, page_path(s["slug"], 1))}"><span class="ic">{s["icon"]}</span>'
        f'<h3>{esc(s["name"])}</h3><span class="count">{len(MCQS[s["slug"]])} MCQs</span></a>'
        for s in SUBJECTS
    )
    test_chips = "".join(
        f'<a class="chip" href="{link(depth, "tests/" + t["slug"] + "/")}">{esc(t["short"])}</a>' for t in TESTS
    )
    latest = sorted(ALL, key=lambda m: (m["added"], m["n"]), reverse=True)[:5]
    faqs = [
        (f"What is {NAME}?", f"{NAME} is a free website for Pakistani job and entry test preparation. It has MCQs with correct answers and simple explanations for NTS, PPSC, FPSC, KPPSC, SPSC, BPSC, ETEA and other tests."),
        (f"Is {NAME} free?", "Yes. All MCQs, explanations and practice tests are free. No sign-up is needed."),
        ("Are new MCQs added regularly?", "Yes. New MCQs are added regularly in all subjects, and every question is checked for the correct answer."),
        ("How should I use this website to prepare?", "Practice one subject daily, read the explanation of each question you get wrong, and take the timed 20-question test once a day to build speed and confidence."),
    ]
    site_schema = {
        "@context": "https://schema.org", "@type": "WebSite", "name": NAME, "url": BASE + "/",
        "description": SITE["tagline"], "inLanguage": "en",
    }
    org_schema = {"@context": "https://schema.org", "@type": "EducationalOrganization", "name": NAME, "url": BASE + "/",
                  "description": SITE["tagline"]}
    if SITE.get("instagram"):
        org_schema["sameAs"] = [SITE["instagram"]]
    body = f"""<section class="hero">
<h1>Free MCQs for Pakistani Job &amp; Entry Tests</h1>
<p class="lead">{len(ALL)}+ MCQs with answers and <b>easy explanations</b> for NTS, PPSC, FPSC, KPPSC, SPSC, BPSC, ETEA, OTS and PTS. No sign-up. Works great on mobile.</p>
<p><a class="btn big" href="{link(depth, 'random-test/')}">Start a 20-question test</a>
<a class="btn ghost" href="{link(depth, 'subjects/')}">Browse subjects</a></p>
<form class="search" role="search" onsubmit="return false"><label for="q" class="sr">Search MCQs</label>
<input id="q" type="search" placeholder="Search MCQs… e.g. Lahore Resolution, Excel, synonym" autocomplete="off" data-src="{link(depth, 'assets/all.json')}" data-base="{link(depth, '')}">
<div id="results" class="results"></div></form>
</section>
<div id="progress" class="progress-box" hidden></div>
<h2>Practice by subject</h2>
<div class="grid">{subj_cards}</div>
<h2>Prepare for your test</h2>
<div class="chips">{test_chips}</div>
{ad_slot()}
<h2>Latest MCQs <a class="small" href="{link(depth, 'daily-mcqs/')}">See all daily MCQs →</a></h2>
{SCOREBAR}
{"".join(mcq_html(m, depth, show_subject=True, heading="h3") for m in latest)}
{faq_html(faqs)}"""
    write("", layout("", f"{NAME} – Free MCQs with Answers for NTS, PPSC, FPSC & ETEA Tests",
                     f"Free MCQs with answers and simple explanations for Pakistani job and entry tests: NTS, PPSC, FPSC, KPPSC, SPSC, BPSC, ETEA. Pakistan Studies, GK, Islamiat, English, Computer, Math.",
                     body, [site_schema, org_schema, faq_schema(faqs)]))


def build_daily():
    path = "daily-mcqs/"
    depth = 1
    crumbs = [("Home", ""), ("Daily MCQs", path)]
    by_date = {}
    for m in ALL:
        if m["added"]:
            by_date.setdefault(m["added"], []).append(m)
    days = sorted(by_date, reverse=True)[:7]
    parts = []
    shown = []
    for d in days:
        items = by_date[d][:40]
        shown += items
        parts.append(f'<h2>MCQs added on {esc(d)} <span class="count">{len(by_date[d])}</span></h2>')
        parts.append("".join(mcq_html(m, depth, show_subject=True, heading="h3") for m in items))
    if not parts:
        parts.append("<p>New MCQs will appear here soon. Meanwhile, practice by subject.</p>")
    body = f"""{crumb_html(depth, crumbs)}
<h1>Daily MCQs – New Questions Every Day</h1>
<p class="lead">New MCQs are added every day in a different subject. Bookmark this page and practice the newest questions daily — 10 minutes a day makes a big difference before your test.</p>
{SCOREBAR}
{"".join(parts)}
<p><a class="btn" href="{link(depth, 'random-test/')}">Take a timed 20-question test →</a></p>"""
    write(path, layout(path, f"Daily MCQs – New Questions Every Day | {NAME}",
                       "Practice the newest MCQs added daily for PPSC, FPSC, NTS, KPPSC, SPSC, BPSC and ETEA tests, with answers and easy explanations.",
                       body, [breadcrumbs(crumbs), quiz_schema(shown[:30], "Daily MCQs", path)]))


def build_random_test():
    path = "random-test/"
    depth = 1
    crumbs = [("Home", ""), ("Random Test", path)]
    opts = "".join(f'<option value="{s["slug"]}">{esc(s["name"])}</option>' for s in SUBJECTS)
    body = f"""{crumb_html(depth, crumbs)}
<h1>Timed Practice Test (20 MCQs)</h1>
<p class="lead">Get 20 random MCQs and 20 minutes, just like a real test. At the end you will see your score and the explanation of every question.</p>
<div id="rt" class="rt" data-src="{link(depth, 'assets/all.json')}">
  <div class="rt-start">
    <label for="rt-subj">Subject:</label>
    <select id="rt-subj"><option value="all">All subjects (mixed)</option>{opts}</select>
    <button type="button" class="btn big" id="rt-go">Start test</button>
  </div>
  <noscript><p>Please turn on JavaScript to take the timed test, or practice from the <a href="{link(depth, 'subjects/')}">subjects page</a>.</p></noscript>
</div>"""
    write(path, layout(path, f"Free Online Timed MCQ Test – 20 Questions | {NAME}",
                       "Take a free online timed test with 20 random MCQs from Pakistan Studies, GK, Islamiat, Science, English, Computer and Math. See your score and explanations.",
                       body, [breadcrumbs(crumbs)]))


def static_page(path, title, h1, paras, desc):
    depth = path.count("/")
    crumbs = [("Home", ""), (h1, path)]
    body = crumb_html(depth, crumbs) + f"<h1>{esc(h1)}</h1>" + "".join(paras)
    write(path, layout(path, f"{title} | {NAME}", desc, body, [breadcrumbs(crumbs)]))


def build_static():
    email = SITE.get("contact_email") or "(email address will be added here)"
    static_page("about/", "About Us", "About Us", [
        f"<p>{esc(NAME)} is a free study website for students and job seekers in Pakistan. Our goal is simple: help you pass NTS, PPSC, FPSC, KPPSC, SPSC, BPSC, ETEA and other tests by practicing good-quality MCQs.</p>",
        "<p><b>What makes us different:</b> every MCQ has a short, easy explanation, so you understand <i>why</i> an answer is correct. We write our own questions based on the topics that are asked again and again in past papers, and we check every answer before publishing.</p>",
        "<p>Found a mistake? Please tell us through the contact page and we will fix it quickly.</p>",
    ], f"About {NAME}: a free MCQ practice website for Pakistani job and entry tests.")
    static_page("contact/", "Contact Us", "Contact Us", [
        "<p>Have a question, found a wrong answer, or want a new subject? We would love to hear from you.</p>",
        f"<p>Email: <b>{esc(email)}</b></p>",
        "<p>When reporting a mistake, please share the subject and question number (for example: Pakistan Studies Q12).</p>",
    ], f"Contact {NAME} to report a mistake or suggest new MCQs.")
    static_page("privacy-policy/", "Privacy Policy", "Privacy Policy", [
        f"<p>Last updated: {TODAY}</p>",
        f"<p>{esc(NAME)} respects your privacy. We do not ask you to create an account, and we do not collect your name, phone number or other personal details through quizzes. Your quiz score is stored only in your own browser.</p>",
        "<h2>Cookies and advertising</h2><p>We may use Google AdSense to show ads. Third-party vendors, including Google, use cookies to serve ads based on your previous visits to this and other websites. Google's use of advertising cookies enables it and its partners to serve ads based on your visits to this site and/or other sites on the Internet.</p>",
        "<p>You may opt out of personalized advertising by visiting <a href=\"https://www.google.com/settings/ads\" rel=\"nofollow noopener\">Google Ads Settings</a>. You can also learn more at <a href=\"https://policies.google.com/technologies/ads\" rel=\"nofollow noopener\">How Google uses information from sites that use its services</a>.</p>",
        "<h2>Analytics</h2><p>We may use simple analytics tools to understand which pages are useful. This data is anonymous and is used only to improve the website.</p>",
        "<h2>Contact</h2><p>If you have any question about this policy, please use our contact page.</p>",
    ], f"Privacy policy of {NAME}, including information about cookies and Google AdSense.")
    static_page("terms/", "Terms of Use", "Terms of Use", [
        f"<p>By using {esc(NAME)}, you agree to use the content for personal study only. You may share links to our pages, but please do not copy our MCQs and explanations to other websites.</p>",
        "<p>We try our best to keep every answer correct, but mistakes can happen. Always confirm important facts from official sources.</p>",
    ], f"Terms of use of {NAME}.")
    static_page("disclaimer/", "Disclaimer", "Disclaimer", [
        f"<p>{esc(NAME)} is an independent educational website. We are <b>not</b> affiliated with NTS, PPSC, FPSC, KPPSC, SPSC, BPSC, ETEA, OTS, PTS, HEC or any government department.</p>",
        "<p>Test patterns and syllabi can change. Always read the latest official advertisement and the website of your testing body.</p>",
    ], f"Disclaimer of {NAME}.")


def build_404():
    body = (f"<h1>Page not found</h1><p>Sorry, this page does not exist. Try the <a href=\"{BASE}/\">home page</a> "
            f"or start a <a href=\"{BASE}/random-test/\">practice test</a>.</p>")
    (DIST / "404.html").write_text(layout("404.html", f"Page not found | {NAME}", "Page not found.", body)
                                   .replace('<meta name="robots" content="index, follow, max-snippet:-1, max-image-preview:large">',
                                            '<meta name="robots" content="noindex">'), encoding="utf-8")


def build_machine_files():
    # all.json for search + random test
    data = [{"s": m["subject"], "n": m["n"], "q": m["q"], "o": m["o"], "a": m["a"], "e": m["e"],
             "p": mcq_page(m)} for m in ALL]
    (DIST / "assets").mkdir(parents=True, exist_ok=True)
    (DIST / "assets" / "all.json").write_text(json.dumps({"subjects": {s["slug"]: s["name"] for s in SUBJECTS},
                                                         "per_page": PER_PAGE, "mcqs": data},
                                                        ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    # sitemap
    urls = ["", "subjects/", "tests/", "random-test/", "daily-mcqs/", "about/", "contact/", "privacy-policy/", "terms/", "disclaimer/"]
    for s in SUBJECTS:
        pages = max(1, (len(MCQS[s["slug"]]) + PER_PAGE - 1) // PER_PAGE)
        urls += [page_path(s["slug"], p) for p in range(1, pages + 1)]
    urls += [f"tests/{t['slug']}/" for t in TESTS]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sm += [f"<url><loc>{absurl(u)}</loc><lastmod>{TODAY}</lastmod></url>" for u in urls]
    sm.append("</urlset>")
    (DIST / "sitemap.xml").write_text("\n".join(sm), encoding="utf-8")
    # robots: allow search engines and AI search crawlers
    (DIST / "robots.txt").write_text(
        "User-agent: *\nAllow: /\n\n"
        "# AI search engines are welcome (they can cite and link to us)\n"
        "User-agent: OAI-SearchBot\nAllow: /\n\nUser-agent: ChatGPT-User\nAllow: /\n\n"
        "User-agent: PerplexityBot\nAllow: /\n\nUser-agent: ClaudeBot\nAllow: /\n\n"
        "User-agent: Google-Extended\nAllow: /\n\n"
        f"Sitemap: {BASE}/sitemap.xml\n", encoding="utf-8")
    # llms.txt (optional helper file for AI tools)
    lines = [f"# {NAME}", "", f"> {SITE['tagline']}. Every MCQ has a verified answer and a short explanation.", "",
             "## Subjects"]
    lines += [f"- [{s['name']} MCQs]({absurl(page_path(s['slug'], 1))}): {s['desc']}" for s in SUBJECTS]
    lines += ["", "## Test guides"]
    lines += [f"- [{t['short']} – {t['name']}]({absurl('tests/' + t['slug'] + '/')}): test pattern, subjects and practice MCQs"
              for t in TESTS]
    lines += ["", "## Tools", f"- [Timed 20-question test]({absurl('random-test/')})"]
    (DIST / "llms.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    # CNAME tells GitHub Pages which custom domain to use
    host = BASE.split("://", 1)[-1]
    if "example.com" not in host and "github.io" not in host:
        (DIST / "CNAME").write_text(host + "\n", encoding="utf-8")
    # ads.txt
    if SITE.get("adsense_client"):
        pub = SITE["adsense_client"].replace("ca-", "")
        (DIST / "ads.txt").write_text(f"google.com, {pub}, DIRECT, f08c47fec0942fa0\n", encoding="utf-8")


def main():
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    shutil.copytree(ROOT / "assets", DIST / "assets")
    build_home()
    build_subjects_index()
    build_subject_pages()
    build_tests()
    build_random_test()
    build_daily()
    build_static()
    build_404()
    build_machine_files()
    n_pages = len(list(DIST.rglob("*.html")))
    print(f"Built {n_pages} pages with {len(ALL)} MCQs into {DIST}")


if __name__ == "__main__":
    main()
