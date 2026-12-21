#!/usr/bin/env python3
"""Builds the static MCQ website into ./dist

Usage:
  python3 build.py            # normal build (clean URLs, for real hosting)
  python3 build.py --preview  # links point to index.html files (for previews)
"""
import html
import json
import random
import re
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


def load_articles():
    out = []
    for f in sorted((DATA / "articles").glob("*.json")) if (DATA / "articles").exists() else []:
        try:
            a = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if a.get("slug") and a.get("title") and a.get("sections"):
            out.append(a)
    return sorted(out, key=lambda a: (a.get("date", ""), a["slug"]), reverse=True)


ARTICLES = load_articles()


# ---------- icons (simple line icons, drawn with SVG) ----------
_ICON_PATHS = {
    "pakistan-studies": '<path d="M5 21V4"/><path d="M5 4h11l-2.5 4L16 12H5"/>',
    "general-knowledge": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3a14 14 0 0 1 0 18a14 14 0 0 1 0-18z"/>',
    "islamiat": '<path d="M20 14.5A8 8 0 1 1 10.5 4a6.5 6.5 0 0 0 9.5 10.5z"/><path d="M17 4.5l.6 1.4 1.4.6-1.4.6-.6 1.4-.6-1.4-1.4-.6 1.4-.6z"/>',
    "everyday-science": '<path d="M9 3h6"/><path d="M10 3v6.5L4.8 18.2A2 2 0 0 0 6.5 21h11a2 2 0 0 0 1.7-2.8L14 9.5V3"/><path d="M7.5 15h9"/>',
    "english": '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 20.5A2.5 2.5 0 0 0 6.5 23"/><path d="M9 8h7M9 12h5"/>',
    "computer": '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>',
    "urdu": '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
    "math-reasoning": '<rect x="4" y="2.5" width="16" height="19" rx="2"/><path d="M8 6.5h8"/><path d="M8 11h.01M12 11h.01M16 11h.01M8 15h.01M12 15h.01M16 15h.01M8 18.5h.01M12 18.5h.01M16 18.5h.01"/>',
    "test": '<path d="M9 3h6v3H9z"/><path d="M8 4.5H6a1 1 0 0 0-1 1V20a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V5.5a1 1 0 0 0-1-1h-2"/><path d="M9 12l2 2 4-4"/>',
    "clock": '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2"/><path d="M9 2h6"/>',
    "book": '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5"/><path d="M8 7h8M8 11h6"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "flame": '<path d="M12 22c4 0 7-2.8 7-7 0-4.5-4-7.5-5-12-2.5 2-4 4.5-4 7-1-1-1.5-2-1.5-3C6.5 9 5 11.8 5 15c0 4.2 3 7 7 7z"/>',
    "x": '<path d="M6 6l12 12M18 6L6 18"/>',
    "share": '<path d="M12 3v13"/><path d="M7 8l5-5 5 5"/><path d="M5 14v5a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-5"/>',
    "download": '<path d="M12 3v13"/><path d="M7 11l5 5 5-5"/><path d="M5 21h14"/>',
    "play": '<path d="M7 4.5v15l12-7.5z"/>',
}


def icon(name, cls="ico"):
    d = _ICON_PATHS.get(name, _ICON_PATHS["test"])
    return (f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{d}</svg>')


LOGO = ('<svg class="logo-mark" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="9" fill="#fff"/>'
        '<path d="M9 16.5l4.5 4.5L23 11.5" fill="none" stroke="#0a5c33" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def page_head(depth, crumbs, title, lead="", extra="", ic=None):
    ico = f'<span class="head-ico">{icon(ic)}</span>' if ic else ""
    return (f'<section class="pagehead"><div class="wrap">{crumb_html(depth, crumbs)}'
            f'<div class="head-row">{ico}<div><h1>{title}</h1>'
            + (f'<p class="lead">{lead}</p>' if lead else "") + f'{extra}</div></div></div></section>')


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


def layout(path, title, desc, body, schemas=(), og_type="website", head=""):
    depth = path.count("/")
    a = lambda p: link(depth, p)
    canonical = absurl(path)
    adsense = ""
    if AD_CLIENT:
        adsense = (f'<meta name="google-adsense-account" content="{esc(AD_CLIENT)}">'
                   f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client='
                   f'{esc(AD_CLIENT)}" crossorigin="anonymous"></script>')
    nav_subjects = "".join(f'<a href="{a(page_path(s["slug"], 1))}">{esc(s["name"])}</a>' for s in SUBJECTS)
    insta = ""
    if SITE.get("instagram"):
        insta = f'<a href="{esc(SITE["instagram"])}" rel="noopener" target="_blank">Instagram</a>'
    foot_subjects = "".join(f'<a href="{a(page_path(s["slug"], 1))}">{esc(s["name"])}</a>' for s in SUBJECTS)
    foot_tests = "".join(f'<a href="{a("tests/" + t["slug"] + "/")}">{esc(t["short"])} Test Preparation</a>' for t in TESTS[:7])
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
<meta name="theme-color" content="#0a5c33">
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
<link rel="manifest" href="{a('manifest.webmanifest')}">
{verify}
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><rect width='32' height='32' rx='9' fill='%230a5c33'/><path d='M9 16.5l4.5 4.5L23 11.5' fill='none' stroke='white' stroke-width='3.4' stroke-linecap='round' stroke-linejoin='round'/></svg>">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap">
<link rel="stylesheet" href="{a('assets/style.css')}">
{adsense}
{schema_html}
</head>
<body data-sw="{a('sw.js')}" data-root="{a('')}">
<a class="skip" href="#main">Skip to content</a>
<header class="top">
  <div class="wrap bar">
    <a class="logo" href="{a('')}">{LOGO}<span>Pakistan <b>MCQs</b></span></a>
    <button class="menu-btn" aria-expanded="false" aria-controls="menu" aria-label="Open menu"><span></span><span></span><span></span></button>
    <nav id="menu" class="menu" aria-label="Main">
      <a href="{a('subjects/')}">Subjects</a>
      <a href="{a('daily-mcqs/')}">Daily MCQs</a>
      <a href="{a('tests/')}">Tests</a>
      <a href="{a('guides/')}">Guides</a>
      <a href="{a('mistakes/')}" class="nav-mistakes">My Mistakes<span class="nav-badge" hidden></span></a>
      <a class="cta" href="{a('random-test/')}">Take a Test</a>
    </nav>
  </div>
</header>
{head}
<main id="main" class="wrap">
{body}
</main>
<footer class="foot">
  <div class="wrap foot-grid">
    <div class="foot-brand">
      <a class="logo" href="{a('')}">{LOGO}<span>Pakistan <b>MCQs</b></span></a>
      <p>{esc(SITE['tagline'])}. New MCQs every day.</p>
      <a class="btn gold" href="{a('random-test/')}">Take a free test</a>
      <button type="button" class="btn outline sm install-btn" hidden>Install app</button>
    </div>
    <div><h4>Subjects</h4>{foot_subjects}</div>
    <div><h4>Tests</h4>{foot_tests}</div>
    <div><h4>Website</h4><a href="{a('daily-mcqs/')}">Daily MCQs</a><a href="{a('guides/')}">Test Guides</a><a href="{a('about/')}">About</a><a href="{a('contact/')}">Contact</a><a href="{a('privacy-policy/')}">Privacy Policy</a><a href="{a('terms/')}">Terms</a><a href="{a('disclaimer/')}">Disclaimer</a>{insta}</div>
  </div>
  <div class="wrap foot-bottom">
    <p>We are an independent study website and are not connected with NTS, PPSC, FPSC or any other testing body. Always check the official advertisement for the latest syllabus.</p>
    <p>© {date.today().year} {esc(NAME)}</p>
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
    pp = f'<span class="pp" title="{esc(m["t"])}">{icon("test", "ico sm")} Past paper topic</span>' if m.get("t") else ""
    is_new = bool(m["added"]) and (date.fromisoformat(TODAY) - date.fromisoformat(m["added"])).days <= 6
    if is_new:
        pp = '<span class="newb">New</span>' + pp
    correct = f'{LETTERS[m["a"]]}. {esc(m["o"][m["a"]])}'
    qid = f'{m["subject"]}-{m["n"]}'
    return f"""<article class="mcq" id="q{m['n']}" data-a="{m['a']}" data-id="{qid}"{' data-new="1"' if is_new else ''}>
<{heading} class="q"><span class="num">Q{m['n']}.</span> {esc(m['q'])}</{heading}>{sub}{pp}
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


ADS_DEMO = "--ads-demo" in sys.argv   # local check only: shows grey boxes where ads will go
AD_CLIENT = SITE.get("adsense_client", "").strip()
AD_SLOT = SITE.get("adsense_slot", "").strip()


def ads_on():
    return ADS_DEMO or bool(AD_CLIENT and AD_SLOT)


def ad_slot(kind="in-feed"):
    """One calm ad box. Ads only go BETWEEN content (never on top of a question,
    never inside a running test, never sticky or pop-up), and the box keeps its
    space so the page does not jump while the ad loads."""
    if not ads_on():
        return ""
    if ADS_DEMO and not (AD_CLIENT and AD_SLOT):
        inner = '<div class="ad-demo">Ad space</div>'
    else:
        inner = (f'<ins class="adsbygoogle" style="display:block" data-ad-client="{esc(AD_CLIENT)}" '
                 f'data-ad-slot="{esc(AD_SLOT)}" data-ad-format="auto" data-full-width-responsive="true"></ins>'
                 '<script>(adsbygoogle=window.adsbygoogle||[]).push({});</script>')
    return f'<aside class="ad ad-{kind}" aria-label="Advertisement"><span class="ad-label">Advertisement</span>{inner}</aside>'


CUR = ' aria-current="page"'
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
                if p > 1:
                    links.append(f'<a class="pg-nav" href="{link(depth, page_path(s["slug"], p - 1))}" rel="prev">← Prev</a>')
                for i in range(1, pages + 1):
                    if i == p:
                        links.append(f'<span class="cur" aria-current="page">{i}</span>')
                    else:
                        links.append(f'<a href="{link(depth, page_path(s["slug"], i))}">{i}</a>')
                if p < pages:
                    links.append(f'<a class="pg-nav" href="{link(depth, page_path(s["slug"], p + 1))}" rel="next">Next →</a>')
                pager = '<nav class="pager" aria-label="Pages">' + "".join(links) + "</nav>"
            body_parts = []
            for i, m in enumerate(chunk):
                body_parts.append(mcq_html(m, depth))
                if (i == 4 and len(chunk) > 8) or (i == 14 and len(chunk) > 18):
                    body_parts.append(ad_slot())
            tabs = "".join(
                f'<a class="stab{" on" if o["slug"] == s["slug"] else ""}" href="{link(depth, page_path(o["slug"], 1))}"'
                f'{CUR if o["slug"] == s["slug"] else ""}>{icon(o["slug"], "ico sm")} {esc(o["name"])}</a>'
                for o in SUBJECTS
            )
            others = "".join(
                f'<a class="hs-row" href="{link(depth, page_path(o["slug"], 1))}"><span class="hs-ic">{icon(o["slug"])}</span>'
                f'<span class="hs-name">{esc(o["name"])}</span><span class="hs-count">{len(MCQS[o["slug"]])} MCQs</span></a>'
                for o in SUBJECTS if o["slug"] != s["slug"]
            )
            last_hint = (f' · <a href="{link(depth, page_path(s["slug"], pages))}">Newest MCQs are on page {pages}</a>'
                         if p < pages else "")
            n_new = sum(1 for m in items if m["added"] == TODAY)
            meta = f'<span>{len(items)} MCQs</span>'
            if n_new:
                meta += f'<span class="meta-new">+{n_new} new today</span>'
            if pages > 1:
                meta += f'<span>Page {p} of {pages}</span>'
            head = page_head(depth, crumbs, f"{esc(s['name'])} MCQs{esc(suffix)}", esc(s["desc"]),
                             f'<div class="head-meta">{meta}</div>'
                             f'<p class="head-btns"><a class="btn gold" href="{link(depth, "random-test/")}#{s["slug"]}">{icon("clock", "ico sm")} Timed {esc(s["name"])} test</a></p>',
                             ic=s["slug"])
            if p < pages:
                nxt = (f'<a class="btn gold big" href="{link(depth, page_path(s["slug"], p + 1))}">Next {PER_PAGE} MCQs (page {p + 1}) →</a>'
                       f'<a class="btn ghost" href="{link(depth, "random-test/")}#{s["slug"]}">Take a timed test</a>')
            else:
                nxt = (f'<a class="btn gold big" href="{link(depth, "random-test/")}#{s["slug"]}">{icon("clock", "ico sm")} Take a timed {esc(s["name"])} test</a>'
                       f'<a class="btn ghost" href="{link(depth, "mistakes/")}">Revise my mistakes</a>')
            body = f"""<nav class="stabs" aria-label="Subjects">{tabs}</nav>
<div class="toolbar">
  <div class="seg" role="group" aria-label="Show questions">
    <button type="button" class="on" data-f="all">All</button><button type="button" data-f="unsolved">Unsolved</button><button type="button" data-f="new">New</button><button type="button" data-f="wrong">My mistakes</button>
  </div>
  <label class="switch"><input type="checkbox" id="study"> <span></span> Show answers</label>
</div>
<div class="scorebar" aria-live="polite"><span>Score: <b class="sc-right">0</b> right · <b class="sc-wrong">0</b> wrong</span>
<span class="sc-done">Answered <b class="sc-n">0</b>/{len(chunk)}</span><span class="sc-bar"><i></i></span><button type="button" class="reset">Reset</button></div>
<div class="mcq-list">
{"".join(body_parts)}
<p class="filter-empty" hidden>No questions here on this page. <button type="button" class="linkbtn" data-f="all">Show all questions</button>{last_hint}</p>
</div>
{pager}
<section class="next-step"><h2>Finished this page?</h2><p class="ns-btns">{nxt}</p></section>
{ad_slot("end")}
<section class="more"><h2>Practice other subjects</h2><div class="other-subjects">{others}</div></section>"""
            write(path, layout(path, title, desc, body, head=head, schemas=
                               [breadcrumbs(crumbs), quiz_schema(chunk, f"{s['name']} MCQs{suffix}", path)]))


def build_subjects_index():
    path = "subjects/"
    depth = 1
    cards = "".join(
        f'<a class="card" href="{link(depth, page_path(s["slug"], 1))}"><span class="ic">{icon(s["slug"])}</span>'
        f'<h2>{esc(s["name"])}</h2><p>{esc(s["desc"])}</p><span class="count">{len(MCQS[s["slug"]])} MCQs</span></a>'
        for s in SUBJECTS
    )
    crumbs = [("Home", ""), ("Subjects", path)]
    head = page_head(depth, crumbs, "All Subjects", "Choose a subject and start practicing. All MCQs come with answers and simple explanations.")
    body = f"""
<div class="grid">{cards}</div>
{ad_slot("end")}"""
    write(path, layout(path, f"All Subjects – MCQs with Answers | {NAME}",
                       "Practice MCQs subject-wise: Pakistan Studies, General Knowledge, Islamiat, Everyday Science, English, Computer and Math.",
                       body, [breadcrumbs(crumbs)], head=head))


def build_tests():
    depth = 1
    cards = "".join(
        f'<a class="card" href="{link(depth, "tests/" + t["slug"] + "/")}"><span class="ic">{icon("test")}</span>'
        f'<h2>{esc(t["short"])}</h2><p><b>{esc(t["name"])}</b><br>{esc(t["type"])}</p></a>'
        for t in TESTS
    )
    crumbs = [("Home", ""), ("Tests", "tests/")]
    head = page_head(depth, crumbs, "Testing Services &amp; Commissions in Pakistan", "Pick your test to see its usual pattern, the subjects you should prepare and sample MCQs.", ic="test")
    body = f"""
<div class="grid">{cards}</div>"""
    write("tests/", layout("tests/", f"Pakistan Testing Services: NTS, PPSC, FPSC, ETEA & more | {NAME}",
                           "Guide to the main testing services and public service commissions in Pakistan with test patterns and practice MCQs.",
                           body, [breadcrumbs(crumbs)], head=head))

    for t in TESTS:
        path = f"tests/{t['slug']}/"
        depth = 2
        pool = [m for sl in t["subjects"] for m in MCQS.get(sl, [])]
        rnd = random.Random(t["slug"])
        sample = rnd.sample(pool, min(10, len(pool)))
        subj_links = "".join(
            f'<a class="chip" href="{link(depth, page_path(sl, 1))}">{icon(sl, "ico sm")} {esc(SUBJ[sl]["name"])}</a>'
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
        mock = (f'<p class="head-meta"><a class="btn gold" href="{link(depth, "random-test/")}#{t["slug"]}">'
                f'{icon("play", "ico sm")} Start free {esc(t["short"])} mock test</a></p>')
        head = page_head(depth, crumbs, f"{esc(t['short'])} Test Preparation – MCQs, Pattern &amp; Syllabus",
                         f"<b>{esc(t['name'])}</b> · {esc(t['type'])}", extra=mock, ic="test")
        body = f"""<h2>About {esc(t['short'])}</h2><p>{esc(t['about'])}</p>
<h2>{esc(t['short'])} test pattern</h2><p>{esc(t['pattern'])}</p>
<h2>Subjects to prepare</h2><div class="chips">{subj_links}</div>
{guide_cards([x for x in ARTICLES if x.get("test") == t["slug"]][:3], depth, f"{esc(t['short'])} guides and jobs")}
{ad_slot()}
<h2>{esc(t['short'])} practice MCQs</h2>
{SCOREBAR}
{"".join(mcq_html(m, depth, show_subject=True, heading="h3") for m in sample)}
<p><a class="btn" href="{link(depth, 'random-test/')}#{t['slug']}">Take a timed {esc(t['short'])} mock test (20 MCQs) →</a></p>
{ad_slot("end")}
{faq_html(faqs)}
<p class="small">{esc(NAME)} is an independent study website and is not affiliated with {esc(t['name'])}. Please confirm dates and syllabus from the official website or advertisement.</p>"""
        write(path, layout(path, f"{t['short']} Test Preparation: MCQs, Pattern & Syllabus | {NAME}",
                           f"Free {t['short']} ({t['name']}) test preparation: test pattern, subjects to prepare and practice MCQs with answers and explanations.",
                           body, [breadcrumbs(crumbs), faq_schema(faqs), quiz_schema(sample, f"{t['short']} practice MCQs", path)], head=head))


def build_home():
    depth = 0
    subj_cards = "".join(
        f'<a class="card" href="{link(depth, page_path(s["slug"], 1))}"><span class="ic">{icon(s["slug"])}</span>'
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
    demo = next((m for m in MCQS["pakistan-studies"] if m["n"] == 1), ALL[0])
    dated = [m["added"] for m in ALL if m["added"]]
    last_day = max(dated) if dated else ""
    new_today = sum(1 for m in ALL if m["added"] == last_day) if last_day == TODAY else 0
    fresh = (f'<b>{new_today} new MCQs today</b> · Free · No sign-up' if new_today
             else "Free · No sign-up · Mobile friendly")
    hero_subj = ""
    for sj in SUBJECTS:
        n_new = sum(1 for m in MCQS[sj["slug"]] if m["added"] == TODAY)
        badge = f'<span class="hs-new">+{n_new} new</span>' if n_new else ""
        hero_subj += (f'<a class="hs-row" href="{link(depth, page_path(sj["slug"], 1))}"><span class="hs-ic">{icon(sj["slug"])}</span>'
                      f'<span class="hs-name">{esc(sj["name"])}</span>{badge}<span class="hs-count">{len(MCQS[sj["slug"]])} MCQs</span></a>')
    main_tests = ["ppsc", "fpsc", "nts", "kppsc", "spsc", "etea"]
    pick = "".join(f'<a class="pick" href="{link(depth, "random-test/")}#{t["slug"]}"><b>{esc(t["short"])}</b>'
                   f'<small>Mock test</small></a>' for sl in main_tests for t in TESTS if t["slug"] == sl)
    pick += f'<a class="pick more-tests" href="{link(depth, "tests/")}"><b>More</b><small>All tests</small></a>'
    stats = [(f"{len(ALL)}+", "MCQs with answers"), (str(len(SUBJECTS)), "Subjects"), (str(len(TESTS)), "Test guides"), ("12", "New MCQs daily")]
    stats_html = "".join(f'<div><b>{esc(n)}</b><span>{esc(l)}</span></div>' for n, l in stats)
    head = f"""<section class="hero"><div class="wrap hero-grid">
<div class="hero-text">
<h1>Free MCQs for <span>PPSC, FPSC &amp; NTS</span> tests</h1>
<form class="search hero-search" role="search" onsubmit="return false"><label for="q" class="sr">Search MCQs</label>
{icon("search", "ico s-ico")}<input id="q" type="search" placeholder="Search any MCQ… e.g. Lahore Resolution" autocomplete="off" data-src="{link(depth, 'assets/all.json')}" data-base="{link(depth, '')}">
<div id="results" class="results"></div></form>
<p class="pick-label">Which test are you preparing for?</p>
<div class="picks">{pick}</div>
<p class="hero-btns"><a class="btn gold big" href="{link(depth, 'random-test/')}">{icon("play", "ico sm")} Start free test – no sign-up</a></p>
<nav class="quick" aria-label="Quick links"><a href="{link(depth, 'daily-mcqs/')}">{icon("calendar", "ico sm")} Daily MCQs</a><a href="{link(depth, 'mistakes/')}">{icon("flame", "ico sm")} My Mistakes</a><a href="{link(depth, 'tests/')}">{icon("test", "ico sm")} All Tests</a></nav>
</div>
<div class="hero-subjects"><p class="demo-label">Practice by subject</p>{hero_subj}</div>
</div>
<div class="wrap stats">{stats_html}</div></section>"""
    body = f"""<div id="progress" class="progress-box" hidden></div>
<h2>Prepare for your test</h2>
<div class="chips">{test_chips}</div>
{ad_slot()}
<h2>Latest MCQs <a class="small" href="{link(depth, 'daily-mcqs/')}">See all daily MCQs →</a></h2>
{SCOREBAR}
{"".join(mcq_html(m, depth, show_subject=True, heading="h3") for m in latest)}
{guide_cards(ARTICLES[:3], depth, "Latest preparation guides", True)}
{ad_slot("end")}
{faq_html(faqs)}"""
    write("", layout("", f"{NAME} – Free MCQs with Answers for NTS, PPSC, FPSC & ETEA Tests",
                     f"Free MCQs with answers and simple explanations for Pakistani job and entry tests: NTS, PPSC, FPSC, KPPSC, SPSC, BPSC, ETEA. Pakistan Studies, GK, Islamiat, English, Computer, Math.",
                     body, [site_schema, org_schema, faq_schema(faqs)], head=head))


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
    n_groups = 0
    for d in days:
        items = by_date[d][:40]
        shown += items
        parts.append(f'<h2>MCQs added on {esc(d)} <span class="count">{len(by_date[d])}</span></h2>')
        for sub in SUBJECTS:   # group each day's MCQs under their own subject
            group = [m for m in items if m in MCQS[sub["slug"]]]
            if not group:
                continue
            parts.append(f'<h3 class="day-sub"><a href="{link(depth, "subjects/" + sub["slug"] + "/")}">'
                         f'{icon(sub["slug"], "ico sm")} {esc(sub["name"])}</a> <span class="count">{len(group)}</span></h3>')
            parts.append("".join(mcq_html(m, depth, heading="h4") for m in group))
            n_groups += 1
            if n_groups % 2 == 0 and n_groups <= 6:
                parts.append(ad_slot())
    if not parts:
        parts.append("<p>New MCQs will appear here soon. Meanwhile, practice by subject.</p>")
    head = page_head(depth, crumbs, "Daily MCQs – New Questions Every Day",
                     "New MCQs are added every day and also saved in their own subject. Bookmark this page — 10 minutes a day makes a big difference before your test.", ic="calendar")
    body = f"""
{SCOREBAR}
{"".join(parts)}
<p><a class="btn" href="{link(depth, 'random-test/')}">Take a timed 20-question test →</a></p>"""
    write(path, layout(path, f"Daily MCQs – New Questions Every Day | {NAME}",
                       "Practice the newest MCQs added daily for PPSC, FPSC, NTS, KPPSC, SPSC, BPSC and ETEA tests, with answers and easy explanations.",
                       body, [breadcrumbs(crumbs), quiz_schema(shown[:30], "Daily MCQs", path)], head=head))


KIND_LABEL = {"test": "Test guide", "guide": "Preparation tips", "jobs": "Jobs"}


def guide_cards(items, depth, title, more=False):
    if not items:
        return ""
    cards = "".join(
        f'<a class="g-card" href="{link(depth, "guides/" + x["slug"] + "/")}"><span class="g-kind g-{esc(x.get("kind", "guide"))}">'
        f'{KIND_LABEL.get(x.get("kind"), "Guide")}</span><h3>{esc(x["title"])}</h3><p>{esc(x.get("desc", ""))}</p>'
        f'<small>{esc(x.get("date", ""))} · {read_min(x)} min read</small></a>' for x in items)
    all_link = f' <a class="small" href="{link(depth, "guides/")}">All guides →</a>' if more else ""
    return f'<section class="guides"><h2>{title}{all_link}</h2><div class="g-grid">{cards}</div></section>'


def art_words(x):
    t = " ".join(x.get("intro", []))
    for sec in x.get("sections", []):
        t += " " + " ".join(sec.get("p", [])) + " " + " ".join(sec.get("list", []))
    return len(t.split())


def read_min(x):
    return max(2, round(art_words(x) / 200))


def build_guides():
    depth = 1
    path = "guides/"
    crumbs = [("Home", ""), ("Guides", path)]
    head = page_head(depth, crumbs, "Test Preparation Guides &amp; Jobs",
                     "Simple, step-by-step guides on how to pass PPSC, FPSC, NTS and other tests in Pakistan, plus job "
                     "updates read from official websites. New guides every Monday, Wednesday and Friday.", ic="book")
    if ARTICLES:
        body = guide_cards(ARTICLES, depth, "All guides")
    else:
        body = (f'<p>New guides are coming soon. Meanwhile, read our <a href="{link(depth, "tests/")}">test pages</a> or '
                f'<a href="{link(depth, "random-test/")}">take a free test</a>.</p>')
    schema = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Test Preparation Guides",
              "url": absurl(path), "hasPart": [{"@type": "Article", "headline": x["title"],
                                               "url": absurl("guides/" + x["slug"] + "/")} for x in ARTICLES[:30]]}
    write(path, layout(path, f"Test Preparation Guides for PPSC, FPSC & NTS | {NAME}",
                       "Free step-by-step guides on how to prepare for and pass PPSC, FPSC, NTS, KPPSC, SPSC, BPSC and ETEA tests, with job updates from official websites.",
                       body, [breadcrumbs(crumbs), schema], head=head))
    depth = 2
    by_test = {t["slug"]: t for t in TESTS}
    for x in ARTICLES:
        p = f"guides/{x['slug']}/"
        crumbs = [("Home", ""), ("Guides", "guides/"), (x["title"], p)]
        linked = set()

        targets = [(re.compile(r"(?<![A-Za-z>/-])" + re.escape(t_["short"]) + r"(?![A-Za-z<-])"), "tests/" + t_["slug"] + "/", t_["slug"])
                   for t_ in sorted(TESTS, key=lambda t_: -len(t_["short"])) if t_["short"] != "ETC"]
        SUBJ_WORDS = {"pakistan-studies": r"Pakistan Studies|Pakistan Affairs", "general-knowledge": r"General Knowledge|Current Affairs",
                      "islamiat": r"Islamiat|Islamic Studies", "everyday-science": r"Everyday Science|General Science",
                      "english": r"English grammar|English MCQs|English vocabulary", "computer": r"basic computer|computer knowledge|Computer & IT|IT MCQs",
                      "urdu": r"Urdu", "math-reasoning": r"analytical reasoning|basic math(?:ematics)?|quantitative reasoning"}
        targets += [(re.compile(r"(?<![\w>/-])(?:" + w_ + r")(?![\w<])", re.I), page_path(sl, 1), sl) for sl, w_ in SUBJ_WORDS.items() if sl in MCQS]
        targets += [(re.compile(r"(?<![\w>/-])(?:timed (?:mock )?tests?|mock tests?|online tests?)(?![\w<])", re.I), "random-test/", "rt"),
                    (re.compile(r"(?<![\w>/-])daily MCQs(?![\w<])", re.I), "daily-mcqs/", "daily"),
                    (re.compile(r"(?<![\w>/-])(?:solved MCQs|MCQs with answers)(?![\w<])", re.I), "subjects/", "subj")]

        def linkify(text):
            out = esc(text)
            for pat, target, key in targets:
                if key in linked or len(linked) >= 14:
                    continue
                for m in pat.finditer(out):
                    before = out[:m.start()]
                    if before.count("<a ") > before.count("</a>"):
                        continue   # already inside a link
                    out = out[:m.start()] + f'<a href="{link(depth, target)}">{m.group(0)}</a>' + out[m.end():]
                    linked.add(key)
                    break
            return out

        secs = x.get("sections", [])
        toc = "".join(f'<li><a href="#s{i + 1}">{esc(sec["h"])}</a></li>' for i, sec in enumerate(secs))
        t = by_test.get(x.get("test") or "")
        cta_link = link(depth, "random-test/") + (f'#{t["slug"]}' if t else "")
        cta_name = f'{t["short"]} mock test' if t else "free timed test"
        cta = (f'<aside class="g-cta"><b>Practice while you read</b><p>Try a {esc(cta_name)} with answers and explanations. Free, no sign-up.</p>'
               f'<a class="btn gold" href="{cta_link}">{icon("play", "ico sm")} Start {esc(cta_name)}</a></aside>')
        parts = [f'<div class="g-intro">' + "".join(f"<p>{linkify(q)}</p>" for q in x.get("intro", [])) + "</div>"]
        if x.get("kind") == "jobs" and "jobs" in x:
            src = (x.get("sources") or [{}])[0].get("url", "")
            short = t["short"] if t else "official"
            if x["jobs"]:
                rows = "".join(f'<tr><td>{esc(j["post"])}</td><td>{esc(j.get("dept", ""))}</td><td>{esc(j.get("last_date") or "See advertisement")}</td></tr>'
                               for j in x["jobs"])
                parts.append(f'<section class="jobs-box"><h2>Jobs listed on the {esc(short)} website</h2>'
                             f'<p class="small">Checked on {esc(x.get("checked", x.get("date", "")))} from the <a href="{esc(src)}" rel="nofollow noopener" target="_blank">official website</a>. '
                             'Some listings may be older projects. Open the official advertisement to see if a post is still open.</p>'
                             f'<div class="tbl"><table><thead><tr><th>Post / project</th><th>Department</th><th>Last date</th></tr></thead><tbody>{rows}</tbody></table></div></section>')
            else:
                parts.append(f'<p class="g-note">On {esc(x.get("checked", x.get("date", "")))} we could not find a clear list of jobs on the '
                             f'<a href="{esc(src)}" rel="nofollow noopener" target="_blank">official website</a>. Please check it directly for new advertisements.</p>')
        if len(secs) > 3:
            parts.append(f'<nav class="toc" aria-label="In this guide"><b>In this guide</b><ol>{toc}</ol></nav>')
        for i, sec in enumerate(secs):
            body_sec = "".join(f"<p>{linkify(q)}</p>" for q in sec.get("p", []))
            if sec.get("list"):
                body_sec += "<ul>" + "".join(f"<li>{linkify(li)}</li>" for li in sec["list"]) + "</ul>"
            parts.append(f'<section id="s{i + 1}"><h2>{esc(sec["h"])}</h2>{body_sec}</section>')
            if i == 1:
                parts.append(cta)
            if i in (2, 5) and i < len(secs) - 1:
                parts.append(ad_slot())
        if x.get("kind") == "jobs":
            parts.append('<p class="g-note">Job details change quickly. Always confirm posts, eligibility and last dates on the official website and in the official advertisement before you apply.</p>')
        if x.get("sources"):
            parts.append('<p class="g-src">Source: ' + ", ".join(
                f'<a href="{esc(s_["url"])}" rel="nofollow noopener" target="_blank">{esc(s_["title"])}</a>' for s_ in x["sources"]) + "</p>")
        faqs = [(f["q"], f["a"]) for f in x.get("faqs", []) if f.get("q") and f.get("a")]
        if faqs:
            parts.append(faq_html(faqs))
        parts.append(ad_slot("end"))
        if t:
            parts.append(f'<p><a class="btn" href="{link(depth, "tests/" + t["slug"] + "/")}">{esc(t["short"])} pattern, subjects &amp; practice MCQs →</a></p>')
        others = [o for o in ARTICLES if o["slug"] != x["slug"]]
        others = sorted(others, key=lambda o: (o.get("test") != x.get("test"), o.get("kind") != x.get("kind")))[:3]
        parts.append(guide_cards(others, depth, "Read next"))
        meta = (f'<p class="g-meta"><span class="g-kind g-{esc(x.get("kind", "guide"))}">{KIND_LABEL.get(x.get("kind"), "Guide")}</span> '
                f'Updated {esc(x.get("date", ""))} · {read_min(x)} min read</p>')
        head = page_head(depth, crumbs, esc(x["title"]), esc(x.get("desc", "")), extra=meta, ic="book")
        art_schema = {"@context": "https://schema.org", "@type": "Article", "headline": x["title"][:110],
                      "description": x.get("desc", ""), "datePublished": x.get("date"), "dateModified": x.get("date"),
                      "image": f"{BASE}/assets/og.png", "inLanguage": "en",
                      "author": {"@type": "Organization", "name": NAME, "url": absurl("")},
                      "publisher": {"@type": "Organization", "name": NAME, "logo": {"@type": "ImageObject", "url": f"{BASE}/assets/icon.png"}},
                      "mainEntityOfPage": absurl(p), "wordCount": art_words(x),
                      "keywords": ", ".join(x.get("keywords") or ([x["keyword"]] if x.get("keyword") else [])),
                      "about": [{"@type": "Thing", "name": n_} for n_ in ([by_test[x["test"]]["name"]] if x.get("test") in by_test else [])]}
        schemas = [breadcrumbs(crumbs), art_schema] + ([faq_schema(faqs)] if faqs else [])
        title = x["title"] if len(x["title"]) > 50 else f'{x["title"]} | {NAME}'
        write(p, layout(p, title, x.get("desc", ""), '<article class="g-art">' + "".join(parts) + "</article>",
                        schemas, og_type="article", head=head))


def build_random_test():
    path = "random-test/"
    depth = 1
    crumbs = [("Home", ""), ("Take a Test", path)]
    mocks = "".join(
        f'<button type="button" class="choice" data-mode="test:{t["slug"]}" data-label="{esc(t["short"])} mock test" aria-pressed="false">'
        f'<span class="ch-ic">{icon("test")}</span><span class="ch-t"><b>{esc(t["short"])}</b>'
        f'<small>{esc(t["name"])}</small></span></button>' for t in TESTS)
    subs = ('<button type="button" class="choice" data-mode="all" aria-pressed="false"><span class="ch-ic">'
            f'{icon("general-knowledge")}</span><span class="ch-t"><b>Mixed test</b><small>All subjects · {len(ALL)} MCQs</small></span></button>')
    subs += "".join(
        f'<button type="button" class="choice" data-mode="{s["slug"]}" aria-pressed="false">'
        f'<span class="ch-ic">{icon(s["slug"])}</span><span class="ch-t"><b>{esc(s["name"])}</b>'
        f'<small>{len(MCQS[s["slug"]])} MCQs</small></span></button>' for s in SUBJECTS)
    ad_attrs = ""
    if ads_on():
        ad_attrs = f' data-ad-client="{esc(AD_CLIENT)}" data-ad-slot="{esc(AD_SLOT)}"' if (AD_CLIENT and AD_SLOT) else ' data-ad-demo="1"'
    head = page_head(depth, crumbs, "Free Timed Test &amp; Mock Tests",
                     "Practice like the real exam: choose your test, answer within time, then see your score, "
                     "your weak subject and the explanation of every question.", ic="clock")
    body = f"""
<div id="rt-resume" class="resume" hidden></div>
<div id="rt" class="rt" data-src="{link(depth, 'assets/all.json')}" data-site="{BASE}/"{ad_attrs}>
  <div class="rt-start">
    <h2 class="step"><span>1</span> Choose your test</h2>
    <p class="grp">Mock test for your exam <small>(questions mixed from that exam's subjects)</small></p>
    <div class="choice-grid">{mocks}</div>
    <p class="grp">Or practice one subject</p>
    <div class="choice-grid">{subs}</div>
    <h2 class="step"><span>2</span> How many questions?</h2>
    <div class="seg count-seg" role="group" aria-label="Number of questions">
      <button type="button" data-n="10">10</button><button type="button" data-n="20" class="on">20</button><button type="button" data-n="30">30</button><button type="button" data-n="50">50</button>
    </div>
    <ul class="rules">
      <li>{icon("clock", "ico sm")} 1 minute for each question. The test ends by itself when time is over.</li>
      <li>{icon("check", "ico sm")} Tap an option to choose it. You can go back and change answers.</li>
      <li>{icon("test", "ico sm")} No negative marking here. Your score and explanations come at the end.</li>
    </ul>
    <div class="start-bar"><p id="rt-summary">Mixed test · 20 MCQs · 20 min</p>
      <button type="button" class="btn gold big" id="rt-go">{icon("play", "ico sm")} Start test</button></div>
  </div>
  <noscript><p>Please turn on JavaScript to take the timed test, or practice from the <a href="{link(depth, 'subjects/')}">subjects page</a>.</p></noscript>
</div>"""
    body += f'\n<div class="rt-ad">{ad_slot("end")}</div>'
    write(path, layout(path, f"Free Online Timed MCQ Test & Mock Tests (PPSC, FPSC, NTS) | {NAME}",
                       "Take a free online timed test or a mock test for PPSC, FPSC, NTS, KPPSC, SPSC, BPSC and ETEA. Choose 10 to 50 MCQs and see your score, weak subject and explanations.",
                       body, [breadcrumbs(crumbs)], head=head))


def build_mistakes():
    path = "mistakes/"
    depth = 1
    crumbs = [("Home", ""), ("My Mistakes", path)]
    head = page_head(depth, crumbs, "My Mistakes &amp; Progress",
                     "Every question you got wrong is saved here. Practice them again until you get them right — "
                     "this is the fastest way to improve. Saved only on this device.", ic="flame")
    body = f"""<div id="mk" class="mk" data-src="{link(depth, 'assets/all.json')}" data-base="{link(depth, '')}">
<p class="small">Loading your progress…</p>
<noscript><p>Please turn on JavaScript to see your saved mistakes.</p></noscript>
</div>
{ad_slot("end")}"""
    html_ = layout(path, f"My Mistakes & Progress | {NAME}", "Your saved wrong answers and progress.", body,
                   [breadcrumbs(crumbs)], head=head)
    write(path, html_.replace('<meta name="robots" content="index, follow, max-snippet:-1, max-image-preview:large">',
                              '<meta name="robots" content="noindex">'))


def static_page(path, title, h1, paras, desc):
    depth = path.count("/")
    crumbs = [("Home", ""), (h1, path)]
    head = page_head(depth, crumbs, esc(h1))
    body = '<div class="prose">' + "".join(paras) + "</div>"
    write(path, layout(path, f"{title} | {NAME}", desc, body, [breadcrumbs(crumbs)], head=head))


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
    body = (f'<div class="notfound"><div class="nf-code">404</div><h1>Page not found</h1>'
            f'<p class="lead">Sorry, this page does not exist or has moved.</p>'
            f'<p><a class="btn" href="{BASE}/">Go to home page</a> <a class="btn outline" href="{BASE}/random-test/">Take a practice test</a></p></div>')
    (DIST / "404.html").write_text(layout("404.html", f"Page not found | {NAME}", "Page not found.", body)
                                   .replace('<meta name="robots" content="index, follow, max-snippet:-1, max-image-preview:large">',
                                            '<meta name="robots" content="noindex">'), encoding="utf-8")


def build_machine_files():
    # all.json for search + random test
    data = [{"s": m["subject"], "n": m["n"], "q": m["q"], "o": m["o"], "a": m["a"], "e": m["e"],
             "p": mcq_page(m)} for m in ALL]
    (DIST / "assets").mkdir(parents=True, exist_ok=True)
    (DIST / "assets" / "all.json").write_text(json.dumps({"subjects": {s["slug"]: s["name"] for s in SUBJECTS},
                                                         "tests": {t["slug"]: {"short": t["short"], "subjects": t["subjects"]} for t in TESTS},
                                                         "per_page": PER_PAGE, "mcqs": data},
                                                        ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    # sitemap
    urls = ["", "subjects/", "tests/", "random-test/", "daily-mcqs/", "about/", "contact/", "privacy-policy/", "terms/", "disclaimer/"]
    for s in SUBJECTS:
        pages = max(1, (len(MCQS[s["slug"]]) + PER_PAGE - 1) // PER_PAGE)
        urls += [page_path(s["slug"], p) for p in range(1, pages + 1)]
    urls += [f"tests/{t['slug']}/" for t in TESTS]
    urls += ["guides/"] + [f"guides/{x['slug']}/" for x in ARTICLES]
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
    if ARTICLES:
        lines += ["", "## Preparation guides"]
        lines += [f"- [{x['title']}]({absurl('guides/' + x['slug'] + '/')}): {x.get('desc', '')}" for x in ARTICLES[:40]]
    lines += ["", "## Tools", f"- [Timed 20-question test]({absurl('random-test/')})"]
    (DIST / "llms.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    # app install (PWA): manifest + service worker
    (DIST / "manifest.webmanifest").write_text(json.dumps({
        "name": NAME, "short_name": "PK MCQs", "description": SITE["tagline"],
        "start_url": "./", "scope": "./", "display": "standalone", "orientation": "portrait",
        "background_color": "#f4f7f5", "theme_color": "#0a5c33",
        "icons": [{"src": "assets/app-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "assets/app-512.png", "sizes": "512x512", "type": "image/png"},
                  {"src": "assets/app-maskable.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}],
    }, indent=1), encoding="utf-8")
    sw = (ROOT / "assets" / "sw.js").read_text(encoding="utf-8").replace("__VERSION__", TODAY + "-" + str(len(ALL)))
    (DIST / "sw.js").write_text(sw, encoding="utf-8")
    (DIST / "assets" / "sw.js").unlink(missing_ok=True)
    # CNAME tells GitHub Pages which custom domain to use
    host = BASE.split("://", 1)[-1]
    if "example.com" not in host and "github.io" not in host:
        (DIST / "CNAME").write_text(host + "\n", encoding="utf-8")
    # ads.txt
    if AD_CLIENT:
        pub = AD_CLIENT.replace("ca-", "")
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
    build_mistakes()
    build_daily()
    build_guides()
    build_static()
    build_404()
    build_machine_files()
    n_pages = len(list(DIST.rglob("*.html")))
    print(f"Built {n_pages} pages with {len(ALL)} MCQs into {DIST}")


if __name__ == "__main__":
    main()
