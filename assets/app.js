(function () {
  "use strict";
  var L = "ABCD";

  // ---------- small helpers ----------
  function esc(s) { var d = document.createElement("div"); d.textContent = s; return d.innerHTML; }
  function getJ(k, def) { try { var v = JSON.parse(localStorage.getItem(k)); return v == null ? def : v; } catch (e) { return def; } }
  function setJ(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
  function day(offset) {
    var d = new Date(); d.setDate(d.getDate() + (offset || 0));
    return d.getFullYear() + "-" + (d.getMonth() + 1) + "-" + d.getDate();
  }
  function shuffle(a) {
    for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t; }
    return a;
  }
  var ROOT = document.body.dataset.root || "./";
  var PREVIEW = /index\.html$/.test(ROOT);
  function href(path) {   // link to a page of the site from the current page
    var base = ROOT.replace(/index\.html$/, "").replace(/^\.\/$/, "");
    return base + path + (PREVIEW && /\/$/.test(path) ? "index.html" : "") || "./";
  }
  function pageUrl(base, slug, p, preview) {
    var path = "subjects/" + slug + "/" + (p > 1 ? "page-" + p + "/" : "");
    return base.replace(/index\.html$/, "").replace(/^\.\/$/, "") + path + (preview ? "index.html" : "");
  }
  var cache = null;
  function load(src) {
    if (cache) return Promise.resolve(cache);
    return fetch(src).then(function (r) { return r.json(); }).then(function (j) { cache = j; return j; });
  }
  var flame = '<svg class="ico sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 22c4 0 7-2.8 7-7 0-4.5-4-7.5-5-12-2.5 2-4 4.5-4 7-1-1-1.5-2-1.5-3C6.5 9 5 11.8 5 15c0 4.2 3 7 7 7z"/></svg>';

  // ---------- mobile menu ----------
  var btn = document.querySelector(".menu-btn"), menu = document.getElementById("menu");
  if (btn && menu) btn.addEventListener("click", function () {
    var open = menu.classList.toggle("open");
    btn.setAttribute("aria-expanded", open ? "true" : "false");
  });

  // ---------- saved progress, mistakes and streak (only in this browser) ----------
  var KEY = "pm_progress", SKEY = "pm_streak", TKEY = "pm_test";
  function getP() { return getJ(KEY, {}); }
  function streak() {
    var s = getJ(SKEY, { d: "", c: 0, b: 0 });
    if (s.d !== day(0) && s.d !== day(-1)) s.c = 0;   // missed a day -> streak is broken
    return s;
  }
  function bumpStreak() {
    var s = getJ(SKEY, { d: "", c: 0, b: 0 });
    if (s.d === day(0)) return;
    s.c = s.d === day(-1) ? s.c + 1 : 1;
    s.d = day(0); s.b = Math.max(s.b || 0, s.c);
    setJ(SKEY, s);
  }
  function saveAnswer(id, ok) {
    var p = getP(); p[id] = ok ? 1 : 0; setJ(KEY, p); bumpStreak(); updateBadge();
  }
  function mistakeIds() { var p = getP(); return Object.keys(p).filter(function (k) { return p[k] === 0; }); }
  function updateBadge() {
    var n = mistakeIds().length;
    document.querySelectorAll(".nav-badge").forEach(function (b) { b.hidden = !n; b.textContent = n; });
  }
  updateBadge();

  var box = document.getElementById("progress");
  if (box) {
    var p0 = getP(), ids0 = Object.keys(p0), ok0 = ids0.filter(function (k) { return p0[k]; }).length;
    if (ids0.length) {
      box.hidden = false;
      box.innerHTML = "<b>Your progress:</b> you have solved <b>" + ids0.length + "</b> MCQs, <b>" +
        Math.round(ok0 / ids0.length * 100) + "%</b> correct. <a href='" + href("mistakes/") + "'>See your mistakes →</a>";
    }
  }

  // welcome box for students who come back (home page)
  var wel = document.getElementById("welcome");
  if (wel) {
    var s0 = streak(), solved = Object.keys(getP()).length, mk = mistakeIds().length, t0 = getJ(TKEY, null);
    var bits = [];
    if (s0.c) bits.push('<span class="w-streak">' + flame + " " + s0.c + "-day streak" + (s0.d === day(0) ? "" : " – practice today to keep it!") + "</span>");
    if (solved) bits.push("<span>" + solved + " solved</span>");
    var acts = [];
    if (t0 && t0.qs) acts.push('<a class="btn gold sm" href="' + href("random-test/") + '">Continue your test (Q' + (t0.cur + 1) + "/" + t0.qs.length + ")</a>");
    if (mk) acts.push('<a class="btn outline sm" href="' + href("mistakes/") + '">Revise ' + mk + " mistake" + (mk > 1 ? "s" : "") + "</a>");
    if (bits.length || acts.length) {
      wel.hidden = false;
      wel.innerHTML = "<p><b>Welcome back!</b> " + bits.join(" · ") + "</p>" + (acts.length ? '<p class="w-acts">' + acts.join(" ") + "</p>" : "");
    }
  }

  // ---------- practice MCQs (tap an option to check) ----------
  var right = 0, wrong = 0;
  function updateScore() {
    document.querySelectorAll(".sc-right").forEach(function (e) { e.textContent = right; });
    document.querySelectorAll(".sc-wrong").forEach(function (e) { e.textContent = wrong; });
    var total = document.querySelectorAll(".mcq-list .mcq").length;
    document.querySelectorAll(".sc-n").forEach(function (e) { e.textContent = right + wrong; });
    document.querySelectorAll(".sc-bar i").forEach(function (e) { e.style.width = (total ? (right + wrong) / total * 100 : 0) + "%"; });
  }

  // ---------- subject page: earlier answers, filters, show-answers ----------
  var list = document.querySelector(".mcq-list");
  if (list) {
    var prog = getP();
    list.querySelectorAll(".mcq").forEach(function (c) {
      var v = prog[c.dataset.id];
      if (v === undefined) return;
      var tag = document.createElement("span");
      tag.className = "was " + (v ? "was-ok" : "was-bad");
      tag.textContent = v ? "✓ Solved before" : "✗ Wrong before";
      var q = c.querySelector(".q");
      q.parentNode.insertBefore(tag, q.nextSibling);
    });
    var filter = "all";
    function applyFilter() {
      var p = getP(), shown = 0;
      list.querySelectorAll(".mcq").forEach(function (c) {
        var v = p[c.dataset.id], ok = filter === "all" ||
          (filter === "unsolved" && (v === undefined || c.dataset.done)) ||
          (filter === "new" && c.dataset.new) ||
          (filter === "wrong" && v === 0);
        c.hidden = !ok; if (ok) shown++;
      });
      var empty = list.querySelector(".filter-empty"); if (empty) empty.hidden = shown > 0;
      document.querySelectorAll(".seg button").forEach(function (b) { b.classList.toggle("on", b.dataset.f === filter); });
    }
    document.addEventListener("click", function (e) {
      var b = e.target.closest("[data-f]");
      if (!b) return;
      filter = b.dataset.f; applyFilter();
    });
    var study = document.getElementById("study");
    if (study) study.addEventListener("change", function () {
      list.classList.toggle("study", study.checked);
      list.querySelectorAll(".mcq").forEach(function (c) {
        if (c.dataset.done) return;
        var opts = c.querySelectorAll(".opt"), d = c.querySelector(".ans");
        opts[+c.dataset.a].classList.toggle("reveal", study.checked);
        if (d) d.open = study.checked;
      });
    });
  }
  document.addEventListener("click", function (ev) {
    var opt = ev.target.closest(".mcq .opt");
    if (!opt || opt.closest(".rt")) return;
    var card = opt.closest(".mcq");
    if (card.dataset.done) return;
    card.dataset.done = "1";
    var a = +card.dataset.a, i = +opt.dataset.i;
    var all = card.querySelectorAll(".opt");
    all.forEach(function (b) { b.disabled = true; });
    all[a].classList.remove("reveal");
    all[a].classList.add("right");
    if (i === a) { right++; } else { opt.classList.add("wrong"); wrong++; }
    if (card.dataset.id) saveAnswer(card.dataset.id, i === a);
    if (card.classList.contains("mk-card")) {
      var note = document.createElement("p");
      note.className = i === a ? "fixed" : "small";
      note.textContent = i === a ? "Well done! This question is removed from your mistakes." : "Still wrong – read the explanation and try again later.";
      card.appendChild(note);
    }
    var d = card.querySelector(".ans");
    if (d) d.open = true;
    updateScore();
  });
  document.querySelectorAll(".reset").forEach(function (r) {
    r.addEventListener("click", function () {
      right = wrong = 0; updateScore();
      document.querySelectorAll(".mcq").forEach(function (c) {
        delete c.dataset.done;
        c.querySelectorAll(".opt").forEach(function (b) { b.disabled = false; b.classList.remove("right", "wrong", "reveal"); });
        var d = c.querySelector(".ans"); if (d) d.open = false;
      });
    });
  });

  // ---------- search ----------
  var q = document.getElementById("q"), res = document.getElementById("results");
  if (q && res) {
    var preview = /index\.html$/.test(q.dataset.base);
    q.addEventListener("focus", function () { load(q.dataset.src); }, { once: true });
    q.addEventListener("input", function () {
      var t = q.value.trim().toLowerCase();
      if (t.length < 2) { res.innerHTML = ""; return; }
      load(q.dataset.src).then(function (d) {
        var hits = d.mcqs.filter(function (m) {
          return (m.q + " " + m.o.join(" ")).toLowerCase().indexOf(t) !== -1;
        }).slice(0, 8);
        res.innerHTML = hits.length ? hits.map(function (m) {
          return '<a href="' + pageUrl(q.dataset.base, m.s, m.p, preview) + "#q" + m.n + '">' + esc(m.q) +
            "<br><small>" + esc(d.subjects[m.s]) + " · Answer: " + esc(m.o[m.a]) + "</small></a>";
        }).join("") : "<p class='small'>No MCQ found. Try another word.</p>";
      });
    });
  }

  // ---------- timed test / mock test ----------
  var rt = document.getElementById("rt");
  function modeName(d, mode) {
    if (mode.indexOf("test:") === 0) { var t = d.tests[mode.slice(5)]; return t ? t.short + " mock test" : "Mock test"; }
    return mode === "all" ? "Mixed test" : (d.subjects[mode] || "") + " test";
  }
  function pickQuestions(d, mode, n) {
    n = n || 20;
    if (mode.indexOf("test:") === 0) {
      var t = d.tests[mode.slice(5)], subs = t ? t.subjects : Object.keys(d.subjects), groups = {};
      subs.forEach(function (s) { groups[s] = shuffle(d.mcqs.filter(function (m) { return m.s === s; })); });
      var out = [], k = 0;   // take turns from each subject, like a real paper
      while (out.length < n && k < n * subs.length + 50) {
        var g = groups[subs[k % subs.length]];
        if (g && g.length) out.push(g.pop());
        k++;
      }
      return shuffle(out);
    }
    var pool = d.mcqs.filter(function (m) { return mode === "all" || m.s === mode; });
    return shuffle(pool.slice()).slice(0, n);
  }
  var startHTML = rt ? rt.innerHTML : "", keyHandler = null;
  function initStart() {
    var go = document.getElementById("rt-go"), sum = document.getElementById("rt-summary");
    if (!go) return;
    var choices = rt.querySelectorAll(".choice"), counts = rt.querySelectorAll(".count-seg [data-n]");
    var mode = "all", n = 20;
    function label() {
      var c = rt.querySelector('.choice[data-mode="' + mode + '"]');
      sum.innerHTML = "<b>" + esc(c ? (c.dataset.label || c.querySelector("b").textContent) : "Mixed test") + "</b> · " + n + " MCQs · " + n + " min";
    }
    function pick(m) {
      mode = m;
      choices.forEach(function (c) {
        var on = c.dataset.mode === m;
        c.classList.toggle("on", on); c.setAttribute("aria-pressed", on ? "true" : "false");
      });
      label();
    }
    choices.forEach(function (c) { c.addEventListener("click", function () { pick(c.dataset.mode); }); });
    counts.forEach(function (b) {
      b.addEventListener("click", function () {
        n = +b.dataset.n;
        counts.forEach(function (x) { x.classList.toggle("on", x === b); });
        label();
      });
    });
    var want = location.hash.slice(1).replace(/[^a-z-]/g, "");
    if (want && rt.querySelector('.choice[data-mode="' + want + '"]')) pick(want);
    else if (want && rt.querySelector('.choice[data-mode="test:' + want + '"]')) pick("test:" + want);
    else pick("all");
    if (want) { var on = rt.querySelector(".choice.on"); if (on && on.scrollIntoView && window.innerWidth < 860) on.scrollIntoView({ block: "center", inline: "nearest" }); }
    go.addEventListener("click", function () {
      go.disabled = true;
      load(rt.dataset.src).then(function (d) { setJ(TKEY, null); startTest(d, mode, null, n); });
    });
  }
  if (rt) {
    initStart();
    var saved = getJ(TKEY, null), resume = document.getElementById("rt-resume");
    if (saved && saved.qs && resume) {
      var answered = (saved.picks || []).filter(function (x) { return x !== -1; }).length;
      resume.hidden = false;
      resume.innerHTML = "<p><b>You have an unfinished test:</b> " + esc(saved.name || "Test") + " · " + answered + " of " +
        saved.qs.length + " answered · " + Math.ceil(saved.secs / 60) + " min left</p>" +
        '<p><button type="button" class="btn gold" id="rt-continue">Continue test</button> ' +
        '<button type="button" class="btn ghost" id="rt-discard">Start a new test</button></p>';
      document.getElementById("rt-continue").onclick = function () {
        load(rt.dataset.src).then(function (d) { resume.hidden = true; startTest(d, saved.mode, saved); });
      };
      document.getElementById("rt-discard").onclick = function () { setJ(TKEY, null); resume.hidden = true; };
    }
  }
  function startTest(d, mode, saved, count) {
    var byId = {};
    d.mcqs.forEach(function (m) { byId[m.s + "-" + m.n] = m; });
    var qs, picks, cur, secs, total;
    if (saved) {
      qs = saved.qs.map(function (id) { return byId[id]; });
      if (qs.some(function (m) { return !m; })) { setJ(TKEY, null); return startTest(d, mode, null, saved.qs.length); }
      picks = saved.picks; cur = saved.cur; secs = saved.secs; total = saved.total || qs.length * 60;
    } else {
      qs = pickQuestions(d, mode, count); picks = qs.map(function () { return -1; }); cur = 0; secs = total = qs.length * 60;
    }
    if (!qs.length) { rt.innerHTML = "<p>No MCQs found for this test yet.</p>"; return; }
    var name = modeName(d, mode), timerId, confirming = false;
    document.body.classList.add("in-test");
    function save() {
      setJ(TKEY, { mode: mode, name: name, qs: qs.map(function (m) { return m.s + "-" + m.n; }), picks: picks, cur: cur, secs: secs, total: total });
    }
    function clock(x) { var mm = Math.floor(x / 60), ss = x % 60; return mm + ":" + (ss < 10 ? "0" : "") + ss; }
    function doneN() { return picks.filter(function (x) { return x !== -1; }).length; }
    function go(j) { if (j >= 0 && j < qs.length) { cur = j; confirming = false; render(); } }
    function render() {
      save();
      var m = qs[cur], left = qs.length - doneN();
      rt.innerHTML =
        '<div class="rt-top"><p class="rt-name">' + esc(name) + "</p>" +
        '<span class="timer' + (secs < 60 ? " low" : "") + '" role="timer" aria-label="Time left">' + clock(secs) + "</span></div>" +
        '<div class="rt-head"><span>Question <b>' + (cur + 1) + "</b> of " + qs.length + '</span><span class="small">' + doneN() + " answered</span></div>" +
        '<div class="progress"><i style="width:' + (doneN() / qs.length * 100) + '%"></i></div>' +
        '<div class="rt-card"><p class="q"><span class="rt-sub">' + esc(d.subjects[m.s] || "") + "</span>" + esc(m.q) + "</p><ol class='opts'>" +
        m.o.map(function (o, i) {
          return '<li><button type="button" class="opt rt-opt' + (picks[cur] === i ? " picked" : "") + '" data-i="' + i + '" aria-pressed="' + (picks[cur] === i) + '"><b>' + L[i] + "</b> " + esc(o) + "</button></li>";
        }).join("") + "</ol>" +
        '<div class="rt-nav"><button type="button" class="btn ghost" id="rt-prev"' + (cur === 0 ? " disabled" : "") + ">← Back</button>" +
        (cur < qs.length - 1 ? '<button type="button" class="btn" id="rt-next">' + (picks[cur] === -1 ? "Skip →" : "Next →") + "</button>"
          : '<button type="button" class="btn gold" id="rt-finish">Finish test</button>') + "</div></div>" +
        (confirming ? '<div class="rt-confirm" role="alertdialog"><p><b>' + left + " question" + (left > 1 ? "s are" : " is") +
          " not answered.</b> Submit the test anyway?</p><p><button type=\"button\" class=\"btn gold\" id=\"rt-submit\">Yes, submit</button> " +
          '<button type="button" class="btn ghost" id="rt-keep">Keep answering</button></p></div>' : "") +
        '<div class="rt-grid-wrap"><p class="small"><b>All questions</b> — tap a number to jump</p><div class="rt-grid">' +
        qs.map(function (x, j) {
          return '<button type="button" data-j="' + j + '" class="' + (picks[j] !== -1 ? "done" : "") + (j === cur ? " cur" : "") +
            '" aria-label="Question ' + (j + 1) + (picks[j] !== -1 ? ", answered" : "") + '">' + (j + 1) + "</button>";
        }).join("") + '</div><p class="rt-end"><button type="button" class="btn outline sm" id="rt-end">Submit test now</button>' +
        '<span class="small">Keys: A–D to answer, ← → to move</span></p></div>';
      rt.querySelectorAll(".rt-opt").forEach(function (b) {
        b.addEventListener("click", function () { choose(+b.dataset.i); });
      });
      rt.querySelectorAll(".rt-grid [data-j]").forEach(function (b) { b.onclick = function () { go(+b.dataset.j); }; });
      var p = document.getElementById("rt-prev"), n = document.getElementById("rt-next"), f = document.getElementById("rt-finish");
      if (p) p.onclick = function () { go(cur - 1); };
      if (n) n.onclick = function () { go(cur + 1); };
      if (f) f.onclick = tryFinish;
      document.getElementById("rt-end").onclick = tryFinish;
      var y = document.getElementById("rt-submit"), k = document.getElementById("rt-keep");
      if (y) y.onclick = finish;
      if (k) k.onclick = function () {
        confirming = false;
        var j = picks.indexOf(-1); if (j !== -1) cur = j;
        render();
      };
    }
    function choose(i) {
      picks[cur] = i; render();
    }
    function tryFinish() {
      if (doneN() < qs.length && !confirming) { confirming = true; render(); var c = rt.querySelector(".rt-confirm"); if (c && c.scrollIntoView) c.scrollIntoView({ block: "center" }); return; }
      finish();
    }
    keyHandler = function (e) {
      if (e.ctrlKey || e.metaKey || e.altKey || /input|select|textarea/i.test(e.target.tagName)) return;
      var k = e.key.toLowerCase(), i = "abcd".indexOf(k);
      if (i === -1 && /^[1-4]$/.test(k)) i = +k - 1;
      if (i !== -1 && i < qs[cur].o.length) { choose(i); e.preventDefault(); }
      else if (e.key === "ArrowRight") { go(cur + 1); e.preventDefault(); }
      else if (e.key === "ArrowLeft") { go(cur - 1); e.preventDefault(); }
    };
    document.addEventListener("keydown", keyHandler);
    function tick() {
      secs--;
      if (secs <= 0) { secs = 0; finish(); return; }
      if (secs % 5 === 0) save();
      var t = rt.querySelector(".timer");
      if (t) { t.textContent = clock(secs); if (secs < 60) t.classList.add("low"); }
    }
    function finish() {
      clearInterval(timerId);
      document.removeEventListener("keydown", keyHandler);
      document.body.classList.remove("in-test");
      setJ(TKEY, null);
      var score = 0, skipped = 0, per = {}, p = getP();
      qs.forEach(function (m, i) {
        var ok = picks[i] === m.a;
        if (ok) score++;
        if (picks[i] === -1) skipped++;
        per[m.s] = per[m.s] || { r: 0, t: 0 }; per[m.s].t++; if (ok) per[m.s].r++;
        if (picks[i] !== -1) p[m.s + "-" + m.n] = ok ? 1 : 0;
      });
      setJ(KEY, p); bumpStreak(); updateBadge();
      var wrongN = qs.length - score - skipped;
      var pct = Math.round(score / qs.length * 100);
      var grade = pct >= 80 ? ["Excellent!", "You are well prepared. Keep it up."] : pct >= 60 ? ["Good job!", "A little more practice and you will be ready."]
        : pct >= 40 ? ["Fair effort", "Read the explanations below and try again."] : ["Keep practicing", "Read each explanation carefully. You will improve!"];
      var used = total - secs;
      var siteBase = rt.dataset.src.replace(/assets\/all\.json$/, "");
      // subject breakdown + weakest subject
      var keys = Object.keys(per), weak = null;
      keys.forEach(function (s) {
        var r = per[s].r / per[s].t;
        if (per[s].t >= 2 && r < 0.6 && (!weak || r < weak.r)) weak = { s: s, r: r, x: per[s] };
      });
      var bars = keys.length > 1 ? '<div class="rt-break"><h3>Score by subject</h3><div class="bars">' + keys.map(function (s) {
        var r = Math.round(per[s].r / per[s].t * 100);
        return '<div class="bar-row"><span>' + esc(d.subjects[s]) + "</span><span class='pbar'><i style='width:" + r + "%'" + (r < 50 ? " class='lo'" : "") + "></i></span><b>" + per[s].r + "/" + per[s].t + "</b></div>";
      }).join("") + "</div></div>" : "";
      var weakHtml = weak ? '<div class="weak"><b>Your weak subject: ' + esc(d.subjects[weak.s]) + "</b> (" + weak.x.r + "/" + weak.x.t +
        ' correct). <a href="' + pageUrl(siteBase, weak.s, 1, PREVIEW) + '">Practice ' + esc(d.subjects[weak.s]) + " MCQs →</a></div>" : "";
      var share = "I scored " + score + "/" + qs.length + " (" + pct + "%) in a free " + name + " on Pakistan MCQs. Try it: " + rt.dataset.site + "random-test/";
      rt.innerHTML = '<div class="result">' +
        '<div class="res-top"><div class="ring" style="--p:' + pct + '"><div><b>' + pct + '%</b><small>' + score + " / " + qs.length + "</small></div></div>" +
        '<div class="res-txt"><p class="rt-name">' + esc(name) + "</p><h2>" + grade[0] + "</h2><p>" + grade[1] + "</p>" +
        '<ul class="res-stats"><li class="ok"><b>' + score + "</b> right</li><li class=\"bad\"><b>" + wrongN + "</b> wrong</li><li><b>" + skipped +
        "</b> skipped</li><li><b>" + clock(used) + "</b> time</li></ul></div></div>" +
        weakHtml + bars +
        '<p class="res-btns"><button type="button" class="btn gold" id="rt-again">Retry this test</button> ' +
        '<button type="button" class="btn" id="rt-new">Choose another test</button> ' +
        '<a class="btn wa" target="_blank" rel="noopener" href="https://wa.me/?text=' + encodeURIComponent(share) + '">Share on WhatsApp</a> ' +
        (wrongN + skipped ? '<a class="btn ghost" href="' + href("mistakes/") + '">Revise my mistakes</a>' : "") + "</p></div>" +
        '<div class="rt-review"><h2>Check your answers</h2><div class="seg" role="group" aria-label="Show">' +
        '<button type="button" data-r="all" class="on">All (' + qs.length + ')</button><button type="button" data-r="bad">Wrong (' + wrongN +
        ')</button><button type="button" data-r="skip">Skipped (' + skipped + ")</button></div>" +
        qs.map(function (m, i) {
          var st = picks[i] === -1 ? "skip" : picks[i] === m.a ? "ok" : "bad";
          return '<article class="mcq rv-' + st + '" data-st="' + st + '"><p class="q"><span class="rv-tag">' + (st === "ok" ? "✓ Right" : st === "bad" ? "✗ Wrong" : "– Skipped") +
            "</span> Q" + (i + 1) + ". " + esc(m.q) + "</p><ol class='opts'>" +
            m.o.map(function (o, j) {
              var cls = j === m.a ? " right" : (j === picks[i] ? " wrong" : "");
              return '<li><button type="button" class="opt' + cls + '" disabled><b>' + L[j] + "</b> " + esc(o) + "</button></li>";
            }).join("") + "</ol><p class=\"exp\"><b>Explanation:</b> " + esc(m.e) + "</p></article>";
        }).join("") + '<p class="filter-empty" hidden>Nothing here. Well done!</p></div>';
      // one calm ad between the score and the answer review (never during the test)
      if (rt.dataset.adSlot || rt.dataset.adDemo) {
        var ad = document.createElement("aside");
        ad.className = "ad"; ad.setAttribute("aria-label", "Advertisement");
        ad.innerHTML = '<span class="ad-label">Advertisement</span>' + (rt.dataset.adDemo ? '<div class="ad-demo">Ad space</div>' :
          '<ins class="adsbygoogle" style="display:block" data-ad-client="' + esc(rt.dataset.adClient) + '" data-ad-slot="' + esc(rt.dataset.adSlot) +
          '" data-ad-format="auto" data-full-width-responsive="true"></ins>');
        rt.querySelector(".result").after(ad);
        if (!rt.dataset.adDemo) { try { (window.adsbygoogle = window.adsbygoogle || []).push({}); } catch (e) {} }
      }
      rt.querySelectorAll("[data-r]").forEach(function (b) {
        b.onclick = function () {
          var r = b.dataset.r, shown = 0;
          rt.querySelectorAll("[data-r]").forEach(function (x) { x.classList.toggle("on", x === b); });
          rt.querySelectorAll(".rt-review .mcq").forEach(function (a) {
            var vis = r === "all" || a.dataset.st === r; a.hidden = !vis; if (vis) shown++;
          });
          rt.querySelector(".rt-review .filter-empty").hidden = shown > 0;
        };
      });
      document.getElementById("rt-again").onclick = function () { startTest(d, mode, null, qs.length); };
      document.getElementById("rt-new").onclick = function () {
        rt.innerHTML = startHTML; initStart(); window.scrollTo(0, rt.offsetTop - 80);
      };
      window.scrollTo(0, rt.offsetTop - 80);
    }
    render();
    timerId = setInterval(tick, 1000);
    window.scrollTo(0, rt.offsetTop - 80);
  }

  // ---------- My Mistakes & Progress page ----------
  var mkEl = document.getElementById("mk");
  if (mkEl) load(mkEl.dataset.src).then(function (d) {
    var p = getP(), ids = Object.keys(p), s = streak();
    var okN = ids.filter(function (k) { return p[k]; }).length, wrongIds = ids.filter(function (k) { return !p[k]; });
    var byId = {}; d.mcqs.forEach(function (m) { byId[m.s + "-" + m.n] = m; });
    var preview = /index\.html$/.test(mkEl.dataset.base);
    if (!ids.length) {
      mkEl.innerHTML = '<div class="empty"><h2>No answers yet</h2><p>Solve some MCQs or take a test. Every question you get wrong will be saved here so you can practice it again.</p>' +
        '<p><a class="btn gold" href="' + href("random-test/") + '">Start a free test</a> <a class="btn ghost" href="' + href("subjects/") + '">Practice by subject</a></p></div>';
      return;
    }
    var stats = '<div class="mk-stats"><div><b>' + flame + " " + s.c + "</b><span>Day streak (best " + (s.b || s.c) + ")</span></div>" +
      "<div><b>" + ids.length + "</b><span>MCQs solved</span></div>" +
      "<div><b>" + Math.round(okN / ids.length * 100) + "%</b><span>Correct</span></div>" +
      "<div><b>" + wrongIds.length + "</b><span>Mistakes to revise</span></div></div>";
    // accuracy per subject
    var per = {};
    ids.forEach(function (k) { var sl = k.replace(/-\d+$/, ""); per[sl] = per[sl] || { r: 0, t: 0 }; per[sl].t++; if (p[k]) per[sl].r++; });
    var subs = Object.keys(per).filter(function (sl) { return d.subjects[sl]; }).sort(function (a, b) { return per[a].r / per[a].t - per[b].r / per[b].t; });
    var bars = subs.map(function (sl, i) {
      var pc = Math.round(per[sl].r / per[sl].t * 100);
      return '<a class="bar-row' + (i === 0 && pc < 60 ? " weakest" : "") + '" href="' + pageUrl(mkEl.dataset.base, sl, 1, preview) + '">' +
        "<span>" + esc(d.subjects[sl]) + (i === 0 && pc < 60 ? " <em>weakest</em>" : "") + "</span>" +
        '<span class="pbar"><i style="width:' + pc + '%"></i></span><b>' + pc + "%</b></a>";
    }).join("");
    var list = wrongIds.map(function (k) { return byId[k]; }).filter(Boolean);
    var cards = list.map(function (m) {
      return '<article class="mcq mk-card" data-a="' + m.a + '" data-id="' + m.s + "-" + m.n + '">' +
        '<h3 class="q"><span class="num">Q' + m.n + ".</span> " + esc(m.q) + "</h3>" +
        '<a class="tag" href="' + pageUrl(mkEl.dataset.base, m.s, m.p, preview) + "#q" + m.n + '">' + esc(d.subjects[m.s]) + "</a>" +
        "<ol class='opts'>" + m.o.map(function (o, i) {
          return '<li><button type="button" class="opt" data-i="' + i + '"><b>' + L[i] + "</b> " + esc(o) + "</button></li>";
        }).join("") + "</ol>" +
        '<details class="ans"><summary>Show answer &amp; explanation</summary><p class="right">✔ Correct answer: <strong>' +
        L[m.a] + ". " + esc(m.o[m.a]) + "</strong></p><p>" + esc(m.e) + "</p></details></article>";
    }).join("");
    mkEl.innerHTML = stats + "<h2>Your subjects</h2><div class='bars'>" + bars + "</div>" +
      "<h2>Your mistakes <span class='count'>" + list.length + "</span></h2>" +
      (list.length ? "<p class='small'>Answer them again. When you get one right, it leaves this list.</p>" + cards +
        '<p><button type="button" class="btn ghost" id="mk-clear">Clear all saved progress</button></p>'
        : '<div class="empty"><p><b>No mistakes left — great work!</b></p><p><a class="btn gold" href="' + href("random-test/") + '">Take another test</a></p></div>');
    var clr = document.getElementById("mk-clear");
    if (clr) clr.onclick = function () {
      if (confirm("Delete all your saved answers and mistakes on this device?")) { setJ(KEY, {}); location.reload(); }
    };
  });

  // ---------- install as an app (PWA) ----------
  var sw = document.body.dataset.sw;
  if (sw && "serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost")) {
    navigator.serviceWorker.register(sw).catch(function () {});
  }
  var installEvt = null;
  window.addEventListener("beforeinstallprompt", function (e) {
    e.preventDefault(); installEvt = e;
    document.querySelectorAll(".install-btn").forEach(function (b) { b.hidden = false; });
  });
  document.addEventListener("click", function (e) {
    var b = e.target.closest(".install-btn");
    if (!b || !installEvt) return;
    installEvt.prompt();
    installEvt.userChoice.then(function () {
      installEvt = null;
      document.querySelectorAll(".install-btn").forEach(function (x) { x.hidden = true; });
    });
  });
})();
