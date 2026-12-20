#!/usr/bin/env python3
"""Makes Instagram Reels (1080x1920 MP4) from the website's MCQs.

One reel per day: 3 MCQs. Each question shows with a 6-second countdown, then
the right answer and a short explanation, and the reel ends with a card that
sends people to the website. A ready caption with hashtags is made too.

The reels of the last 7 days are put in dist/reels/ with a simple page
(dist/reels/index.html) where you can watch, download and copy the caption.
That page is hidden from Google (noindex) and is not linked in the menu.

Needs: Pillow (pip install pillow) and ffmpeg. Run after build.py:
    python scripts/make_reels.py
"""
import json
import random
import shutil
import subprocess
import sys
import tempfile
import textwrap
from datetime import date, timedelta
from html import escape as esc
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "dist" / "reels"
CACHE = ROOT / ".reels-cache"   # kept between runs by the workflow cache
FONT = Path(__file__).resolve().parent / "fonts" / "PlusJakartaSans.ttf"
SITE = json.loads((DATA / "site.json").read_text(encoding="utf-8"))
SUBJECTS = {s["slug"]: s["name"] for s in SITE["subjects"]}
URL_TEXT = SITE["site_url"].split("://", 1)[-1].rstrip("/")
W, H = 1080, 1920
DAYS = 7
PER_REEL = 3
GREEN, GREEN_D, GOLD, WHITE = (10, 92, 51), (6, 50, 28), (244, 182, 63), (255, 255, 255)
INK, MUTED, LINE = (18, 32, 25), (90, 107, 98), (225, 232, 228)
RIGHT, RIGHT_BG = (22, 137, 74), (226, 246, 234)
_fonts = {}


def font(size, weight=700):
    k = (size, weight)
    if k not in _fonts:
        f = ImageFont.truetype(str(FONT), size)
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
        _fonts[k] = f
    return _fonts[k]


def background():
    img = Image.new("RGB", (W, H), GREEN)
    d = ImageDraw.Draw(img)
    for y in range(H):   # soft vertical gradient
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(GREEN[i] * (1 - t) + GREEN_D[i] * t) for i in range(3)))
    d.ellipse([W - 380, -300, W + 380, 460], fill=(16, 110, 63))
    return img


def wrap(d, text, f, width):
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        test = (cur + " " + w_).strip()
        if d.textlength(test, font=f) <= width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    return lines


def fit(d, text, width, max_lines, sizes, weight=800):
    for s in sizes:
        f = font(s, weight)
        lines = wrap(d, text, f, width)
        if len(lines) <= max_lines:
            return f, lines
    f = font(sizes[-1], weight)
    lines = wrap(d, text, f, width)[:max_lines]
    lines[-1] = lines[-1].rstrip(".,") + "…"
    return f, lines


def header(d, n, total, subject):
    d.rounded_rectangle([60, 90, 470, 170], 40, fill=WHITE)
    d.rounded_rectangle([80, 106, 128, 154], 12, fill=GREEN)
    d.line([(92, 131), (101, 140), (117, 120)], fill=WHITE, width=7, joint="curve")
    d.text((145, 108), "Pakistan", font=font(40, 800), fill=INK)
    d.text((145 + d.textlength("Pakistan ", font=font(40, 800)), 108), "MCQs", font=font(40, 800), fill=(200, 140, 20))
    q = f"Q{n}/{total}"
    tw = d.textlength(q, font=font(40, 800))
    d.rounded_rectangle([W - 100 - tw - 40, 90, W - 60, 170], 40, fill=GOLD)
    d.text((W - 80 - tw - 20, 108), q, font=font(40, 800), fill=(43, 29, 0))
    d.text((60, 205), subject.upper(), font=font(34, 800), fill=(180, 230, 200))


def question_frame(m, n, total, subject, hook, left=None, total_s=6, reveal=False):
    img = background()
    d = ImageDraw.Draw(img)
    header(d, n, total, subject)
    y = 270
    if hook:
        f, lines = fit(d, hook, W - 120, 2, [64, 56], 800)
        for ln in lines:
            d.text((60, y), ln, font=f, fill=GOLD)
            y += f.size + 12
        y += 20
    # question card
    fq, qlines = fit(d, m["q"], W - 200, 6, [66, 60, 54, 48, 42], 800)
    card_h = 80 + len(qlines) * (fq.size + 16) + 50
    d.rounded_rectangle([50, y, W - 50, y + card_h], 36, fill=WHITE)
    ty = y + 60
    for ln in qlines:
        d.text((100, ty), ln, font=fq, fill=INK)
        ty += fq.size + 16
    y += card_h + 44
    # options
    fo = font(50, 600)
    for i, o in enumerate(m["o"]):
        lines = wrap(d, o, fo, W - 360)[:2]
        h = 80 + len(lines) * 60
        good = reveal and i == m["a"]
        dim = reveal and i != m["a"]
        fill = RIGHT_BG if good else ((235, 241, 238) if dim else WHITE)
        d.rounded_rectangle([50, y, W - 50, y + h], 30, fill=fill, outline=RIGHT if good else None, width=6)
        cx, cy = 125, y + h // 2
        d.ellipse([cx - 42, cy - 42, cx + 42, cy + 42], fill=RIGHT if good else (GREEN if not dim else LINE))
        letter = "ABCD"[i]
        lw = d.textlength(letter, font=font(40, 800))
        d.text((cx - lw / 2, cy - 26), letter, font=font(40, 800), fill=WHITE if not dim else MUTED)
        oy = cy - len(lines) * 30 - 2
        for ln in lines:
            d.text((195, oy), ln, font=fo, fill=MUTED if dim else INK)
            oy += 60
        if good:
            d.line([(W - 150, cy), (W - 128, cy + 22), (W - 88, cy - 22)], fill=RIGHT, width=10, joint="curve")
        y += h + 22
    y += 30
    if not reveal:
        # countdown
        d.text((60, y), "Comment your answer before time runs out!", font=font(40, 700), fill=WHITE)
        y += 70
        d.rounded_rectangle([60, y, W - 60, y + 26], 13, fill=(40, 120, 80))
        frac = max(0.0, left / total_s)
        if frac > 0:
            d.rounded_rectangle([60, y, 60 + int((W - 120) * frac), y + 26], 13, fill=GOLD)
        secs = str(max(1, int(left + 0.999)))
        sw = d.textlength(secs, font=font(150, 800))
        d.text(((W - sw) / 2, y + 50), secs, font=font(150, 800), fill=WHITE)
    else:
        d.text((60, y), "Correct answer: " + "ABCD"[m["a"]], font=font(46, 800), fill=GOLD)
        y += 76
        exp = m.get("e", "")
        if len(exp) > 230:
            exp = exp[:227].rsplit(" ", 1)[0] + "…"
        fe = font(42, 500)
        lines = wrap(d, exp, fe, W - 200)[:5]
        if lines:
            box_h = 56 + len(lines) * 58
            d.rounded_rectangle([50, y, W - 50, y + box_h], 30, fill=GREEN_D)
            ty = y + 26
            for ln in lines:
                d.text((100, ty), ln, font=fe, fill=WHITE)
                ty += 58
    return img


def end_frame(total):
    img = background()
    d = ImageDraw.Draw(img)
    y = 430
    for text, f, col in (("How many did you", font(84, 800), WHITE), ("get right?", font(84, 800), WHITE),
                         (f"Write your score /{total} in the comments", font(42, 600), (200, 235, 215))):
        tw = d.textlength(text, font=f)
        d.text(((W - tw) / 2, y), text, font=f, fill=col)
        y += f.size + 26
    y += 80
    top = y
    fu, ulines = None, [URL_TEXT]
    for size in (46, 42, 38):
        if d.textlength(URL_TEXT, font=font(size, 700)) <= W - 280:
            fu = font(size, 700)
            break
    if fu is None:   # too long for one line: break it after the domain
        fu = font(44, 700)
        host, _, rest = URL_TEXT.partition("/")
        ulines = [host, "/" + rest] if rest else [host]
    card_h = 60 + 2 * 66 + 30 + 100 + len(ulines) * (fu.size + 50) + 30
    d.rounded_rectangle([60, top, W - 60, top + card_h], 48, fill=WHITE)
    lines = [("More free MCQs with answers,", font(46, 700), INK), ("timed mock tests & guides:", font(46, 700), INK)]
    ty = top + 60
    for text, f, col in lines:
        tw = d.textlength(text, font=f)
        d.text(((W - tw) / 2, ty), text, font=f, fill=col)
        ty += 66
    ty += 30
    f = font(64, 800)
    name = "Pakistan MCQs"
    tw = d.textlength(name, font=f)
    d.text(((W - tw) / 2, ty), name, font=f, fill=GREEN)
    ty += 100
    for ln in ulines:
        tw = d.textlength(ln, font=fu)
        d.rounded_rectangle([(W - tw) / 2 - 26, ty - 12, (W + tw) / 2 + 26, ty + fu.size + 18], 24, fill=GOLD)
        d.text(((W - tw) / 2, ty), ln, font=fu, fill=(43, 29, 0))
        ty += fu.size + 50
    y = top + card_h + 80
    t = "Follow for new MCQs every day"
    tw = d.textlength(t, font=font(44, 700))
    d.text(((W - tw) / 2, y), t, font=font(44, 700), fill=GOLD)
    y += 70
    t = "PPSC  ·  FPSC  ·  NTS  ·  KPPSC  ·  SPSC  ·  ETEA"
    tw = d.textlength(t, font=font(36, 600))
    d.text(((W - tw) / 2, y), t, font=font(36, 600), fill=(200, 235, 215))
    return img


def make_video(qs, path):
    tmp = Path(tempfile.mkdtemp())
    items = []   # (file, seconds)
    k = 0

    def add(img, secs):
        nonlocal k
        f = tmp / f"f{k:04d}.png"
        img.save(f, optimize=False, compress_level=1)
        items.append((f, secs))
        k += 1

    subject = SUBJECTS.get(qs[0]["s"], "")
    for n, m in enumerate(qs, 1):
        hook = f"Can you answer all {len(qs)}?" if n == 1 else None
        sub = SUBJECTS.get(m["s"], subject)
        steps = 30   # countdown: 6 seconds, smooth bar
        for j in range(steps):
            add(question_frame(m, n, len(qs), sub, hook, left=6 * (1 - j / steps)), 6 / steps)
        add(question_frame(m, n, len(qs), sub, hook, reveal=True), 4.5)
    add(end_frame(len(qs)), 4)
    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{f}'\nduration {s:.3f}\n" for f, s in items) + f"file '{items[-1][0]}'\n")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
           "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
           "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "23",
           "-c:a", "aac", "-b:a", "64k", "-shortest", "-movflags", "+faststart", str(path)]
    subprocess.run(cmd, check=True)
    Image.open(items[0][0]).convert("RGB").resize((360, 640)).save(path.with_suffix(".jpg"), quality=80)
    shutil.rmtree(tmp, ignore_errors=True)


def load_mcqs():
    out = []
    for s in SUBJECTS:
        f = DATA / "mcqs" / f"{s}.json"
        if f.exists():
            for i, m in enumerate(json.loads(f.read_text(encoding="utf-8")), 1):
                if len(m.get("o", [])) == 4 and len(m["q"]) <= 220:
                    out.append(dict(m, s=s, n=i))
    return out


def caption(qs, day):
    subj = sorted({SUBJECTS[m["s"]] for m in qs})
    tags = ["#MCQs", "#PPSC", "#FPSC", "#NTS", "#KPPSC", "#SPSC", "#ETEA", "#PakistanJobs", "#JobTestPreparation",
            "#GeneralKnowledge", "#PakistanStudies", "#Islamiat", "#CompetitiveExams", "#StudyWithMe", "#Pakistan"]
    lines = [f"Can you answer these {len(qs)} {' & '.join(subj)} MCQs? Comment your score!", "",
             "Answers are shown in the reel. Practise more free MCQs with explanations and timed mock tests on "
             f"Pakistan MCQs: {URL_TEXT}", "", "Save this reel for revision and follow for new MCQs every day.", "",
             " ".join(tags)]
    return "\n".join(lines)


def main():
    if not shutil.which("ffmpeg"):
        print("ffmpeg is not installed; skipping reels.")
        return 0
    if not (ROOT / "dist").exists():
        print("Run build.py first.")
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(exist_ok=True)
    pool = load_mcqs()
    today = date.today()
    days = [today - timedelta(days=i) for i in range(DAYS)]
    used = set()
    reels = []
    for day in sorted(days):   # oldest first, so each day's picks stay the same
        rnd = random.Random(day.toordinal())
        fresh = [m for m in pool if m.get("added") == day.isoformat() and (m["s"], m["n"]) not in used]
        rnd.shuffle(fresh)
        rest = [m for m in pool if (m["s"], m["n"]) not in used and m not in fresh]
        rnd.shuffle(rest)
        qs = (fresh + rest)[:PER_REEL]
        used.update((m["s"], m["n"]) for m in qs)
        name = f"pakistan-mcqs-{day.isoformat()}"
        key = "-".join(f"{m['s']}{m['n']}" for m in qs)
        cached = CACHE / f"{name}.mp4"
        meta = CACHE / f"{name}.key"
        if not (cached.exists() and meta.exists() and meta.read_text() == key):
            print("Making reel", name)
            make_video(qs, cached)
            meta.write_text(key)
        shutil.copy(cached, OUT / f"{name}.mp4")
        shutil.copy(cached.with_suffix(".jpg"), OUT / f"{name}.jpg")
        reels.append((day, name, caption(qs, day)))
    for f in CACHE.glob("pakistan-mcqs-*"):   # forget reels older than 7 days
        if f.stem.replace("pakistan-mcqs-", "") < days[-1].isoformat():
            f.unlink()
    cards = "".join(
        f'<div class="r"><h2>{d.strftime("%a %d %b %Y")}{" · Today" if d == today else ""}</h2>'
        f'<video src="{n}.mp4" poster="{n}.jpg" controls preload="none" playsinline></video>'
        f'<p><a class="b" href="{n}.mp4" download>Download video</a> <button class="b c" data-i="{i}">Copy caption</button></p>'
        f'<textarea id="c{i}" readonly>{esc(c)}</textarea></div>'
        for i, (d, n, c) in enumerate(sorted(reels, reverse=True)))
    (OUT / "index.html").write_text(f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex, nofollow">
<title>Reels for Instagram – Pakistan MCQs</title><style>
body{{font-family:system-ui,Arial,sans-serif;background:#f4f7f5;color:#122019;margin:0;padding:16px}}
h1{{font-size:1.3rem}}.g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px}}
.r{{background:#fff;border-radius:16px;padding:14px;box-shadow:0 4px 16px rgba(0,0,0,.06)}}.r h2{{font-size:1rem;margin:0 0 8px}}
video{{width:100%;aspect-ratio:9/16;background:#0a5c33;border-radius:12px}}
.b{{display:inline-block;background:#0b6b3a;color:#fff;border:0;border-radius:10px;padding:10px 14px;font:inherit;font-weight:700;text-decoration:none;cursor:pointer}}
.c{{background:#f4b63f;color:#2b1d00}}textarea{{width:100%;box-sizing:border-box;height:110px;border-radius:10px;border:1px solid #ddd;padding:8px;font:inherit;font-size:.85rem}}
</style></head><body><h1>Instagram Reels (last {DAYS} days)</h1>
<p>Download a reel, copy its caption, and post it on Instagram. Add a trending sound in Instagram for more reach.</p>
<div class="g">{cards}</div>
<script>document.querySelectorAll(".c").forEach(function(b){{b.onclick=function(){{var t=document.getElementById("c"+b.dataset.i);t.select();
(navigator.clipboard?navigator.clipboard.writeText(t.value):Promise.reject()).catch(function(){{document.execCommand("copy");}});b.textContent="Copied!";}};}});</script>
</body></html>""", encoding="utf-8")
    print(f"Reels ready: {len(reels)} in dist/reels/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
