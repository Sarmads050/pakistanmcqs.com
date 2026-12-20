(function () {
  "use strict";
  var L = "ABCD";

  // ---- mobile menu ----
  var btn = document.querySelector(".menu-btn"), menu = document.getElementById("menu");
  if (btn && menu) btn.addEventListener("click", function () {
    var open = menu.classList.toggle("open");
    btn.setAttribute("aria-expanded", open ? "true" : "false");
  });

  // ---- practice MCQs (tap an option to check) ----
  var right = 0, wrong = 0;
  // saved progress (only in this browser)
  var KEY = "pm_progress";
  function getP() { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; } }
  function saveAnswer(id, ok) {
    try { var p = getP(); p[id] = ok ? 1 : 0; localStorage.setItem(KEY, JSON.stringify(p)); } catch (e) {}
  }
  var box = document.getElementById("progress");
  if (box) {
    var p = getP(), ids = Object.keys(p), ok = ids.filter(function (k) { return p[k]; }).length;
    if (ids.length) {
      box.hidden = false;
      box.innerHTML = "📈 <b>Your progress:</b> you have solved <b>" + ids.length + "</b> MCQs, <b>" +
        Math.round(ok / ids.length * 100) + "%</b> correct. Keep going!";
    }
  }
  function updateScore() {
    document.querySelectorAll(".sc-right").forEach(function (e) { e.textContent = right; });
    document.querySelectorAll(".sc-wrong").forEach(function (e) { e.textContent = wrong; });
  }
  document.addEventListener("click", function (ev) {
    var opt = ev.target.closest(".mcq .opt");
    if (!opt) return;
    var card = opt.closest(".mcq");
    if (card.dataset.done) return;
    card.dataset.done = "1";
    var a = +card.dataset.a, i = +opt.dataset.i;
    var all = card.querySelectorAll(".opt");
    all.forEach(function (b) { b.disabled = true; });
    all[a].classList.add("right");
    if (i === a) { right++; } else { opt.classList.add("wrong"); wrong++; }
    if (card.dataset.id) saveAnswer(card.dataset.id, i === a);
    var d = card.querySelector(".ans");
    if (d) d.open = true;
    updateScore();
  });
  document.querySelectorAll(".reset").forEach(function (r) {
    r.addEventListener("click", function () {
      right = wrong = 0; updateScore();
      document.querySelectorAll(".mcq").forEach(function (c) {
        delete c.dataset.done;
        c.querySelectorAll(".opt").forEach(function (b) { b.disabled = false; b.classList.remove("right", "wrong"); });
        var d = c.querySelector(".ans"); if (d) d.open = false;
      });
    });
  });

  // ---- data loader ----
  var cache = null;
  function load(src) {
    if (cache) return Promise.resolve(cache);
    return fetch(src).then(function (r) { return r.json(); }).then(function (j) { cache = j; return j; });
  }
  function esc(s) { var d = document.createElement("div"); d.textContent = s; return d.innerHTML; }
  function pageUrl(base, slug, p, preview) {
    var path = "subjects/" + slug + "/" + (p > 1 ? "page-" + p + "/" : "");
    return base.replace(/index\.html$/, "").replace(/^\.\/$/, "") + path + (preview ? "index.html" : "");
  }

  // ---- search ----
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

  // ---- timed random test ----
  var rt = document.getElementById("rt");
  if (rt) {
    var go = document.getElementById("rt-go");
    var want = location.hash.slice(1), sel = document.getElementById("rt-subj");
    if (want && sel.querySelector('option[value="' + want.replace(/[^a-z-]/g, "") + '"]')) sel.value = want;
    go.addEventListener("click", function () {
      var subj = document.getElementById("rt-subj").value;
      load(rt.dataset.src).then(function (d) { startTest(d, subj); });
    });
  }
  function shuffle(a) {
    for (var i = a.length - 1; i > 0; i--) { var j = Math.floor(Math.random() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t; }
    return a;
  }
  function startTest(d, subj) {
    var pool = d.mcqs.filter(function (m) { return subj === "all" || m.s === subj; });
    var qs = shuffle(pool.slice()).slice(0, 20);
    var picks = qs.map(function () { return -1; });
    var cur = 0, secs = qs.length * 60, timerId;

    function render() {
      var m = qs[cur];
      var mm = Math.floor(secs / 60), ss = secs % 60;
      rt.innerHTML =
        '<div class="rt-head"><span>Question ' + (cur + 1) + " / " + qs.length + "</span>" +
        '<span class="timer' + (secs < 60 ? " low" : "") + '">⏱ ' + mm + ":" + (ss < 10 ? "0" : "") + ss + "</span></div>" +
        '<div class="progress"><i style="width:' + ((cur + 1) / qs.length * 100) + '%"></i></div>' +
        '<p class="q"><b>' + esc(m.q) + "</b></p><ol class='opts'>" +
        m.o.map(function (o, i) {
          return '<li><button type="button" class="opt rt-opt' + (picks[cur] === i ? " picked" : "") + '" data-i="' + i + '"><b>' + L[i] + "</b> " + esc(o) + "</button></li>";
        }).join("") + "</ol>" +
        '<div class="rt-nav"><button type="button" class="btn ghost" id="rt-prev"' + (cur === 0 ? " disabled" : "") + ">← Back</button>" +
        (cur < qs.length - 1 ? '<button type="button" class="btn" id="rt-next">Next →</button>'
          : '<button type="button" class="btn" id="rt-finish">Finish test</button>') + "</div>";
      rt.querySelectorAll(".rt-opt").forEach(function (b) {
        b.addEventListener("click", function () { picks[cur] = +b.dataset.i; render(); });
      });
      var p = document.getElementById("rt-prev"), n = document.getElementById("rt-next"), f = document.getElementById("rt-finish");
      if (p) p.onclick = function () { cur--; render(); };
      if (n) n.onclick = function () { cur++; render(); };
      if (f) f.onclick = finish;
    }
    function tick() {
      secs--;
      var t = rt.querySelector(".timer");
      if (secs <= 0) { finish(); return; }
      if (t) { var mm = Math.floor(secs / 60), ss = secs % 60; t.textContent = "⏱ " + mm + ":" + (ss < 10 ? "0" : "") + ss; if (secs < 60) t.classList.add("low"); }
    }
    function finish() {
      clearInterval(timerId);
      var score = 0;
      qs.forEach(function (m, i) { if (picks[i] === m.a) score++; });
      var pct = Math.round(score / qs.length * 100);
      var msg = pct >= 80 ? "Excellent! You are well prepared. 🎉" : pct >= 50 ? "Good effort! Read the explanations below and try again." : "Keep practicing — read each explanation carefully. You will improve! 💪";
      rt.innerHTML = '<div class="result"><div class="big">' + score + " / " + qs.length + "</div><p>" + pct + "% · " + msg + "</p>" +
        '<button type="button" class="btn" id="rt-again">Take another test</button></div>' +
        qs.map(function (m, i) {
          var ok = picks[i] === m.a;
          return '<article class="mcq"><p class="q">' + (ok ? "✅" : "❌") + " Q" + (i + 1) + ". " + esc(m.q) + "</p><ol class='opts'>" +
            m.o.map(function (o, j) {
              var cls = j === m.a ? " right" : (j === picks[i] ? " wrong" : "");
              return '<li><button type="button" class="opt' + cls + '" disabled><b>' + L[j] + "</b> " + esc(o) + "</button></li>";
            }).join("") + "</ol>" + (picks[i] === -1 ? "<p class='small'>Not answered.</p>" : "") +
            "<p>" + esc(m.e) + "</p></article>";
        }).join("");
      document.getElementById("rt-again").onclick = function () { startTest(d, subj); };
      window.scrollTo(0, rt.offsetTop - 70);
    }
    render();
    timerId = setInterval(tick, 1000);
  }
})();
