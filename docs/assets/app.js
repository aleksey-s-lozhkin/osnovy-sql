(function () {
  "use strict";

  // ---------- тема ----------
  var root = document.documentElement;
  var saved = localStorage.getItem("sql-theme");
  if (saved) root.setAttribute("data-theme", saved);
  else if (window.matchMedia("(prefers-color-scheme: dark)").matches)
    root.setAttribute("data-theme", "dark");

  var themeBtn = document.getElementById("themeBtn");
  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      localStorage.setItem("sql-theme", next);
    });
  }

  // ---------- мобильное меню ----------
  var menuBtn = document.getElementById("menuBtn");
  var sidebar = document.getElementById("sidebar");
  if (menuBtn && sidebar) {
    menuBtn.addEventListener("click", function () {
      sidebar.classList.toggle("open");
    });
    document.addEventListener("click", function (e) {
      if (window.innerWidth < 1000 && sidebar.classList.contains("open") &&
          !sidebar.contains(e.target) && e.target !== menuBtn) {
        sidebar.classList.remove("open");
      }
    });
  }

  // ---------- поиск ----------
  var input = document.getElementById("search");
  var box = document.getElementById("results");
  var data = window.SQL_SEARCH || [];

  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  function render(q) {
    q = q.trim().toLowerCase();
    if (q.length < 2) { box.hidden = true; box.innerHTML = ""; return; }
    var words = q.split(/\s+/);
    var hits = [];
    for (var i = 0; i < data.length; i++) {
      var d = data[i];
      var hay = (d.p + " " + d.h + " " + d.s).toLowerCase();
      var ok = true;
      for (var w = 0; w < words.length; w++) if (hay.indexOf(words[w]) === -1) { ok = false; break; }
      if (!ok) continue;
      var score = d.h.toLowerCase().indexOf(q) === 0 ? 0 : 1;
      hits.push({ d: d, score: score });
    }
    hits.sort(function (a, b) { return a.score - b.score; });
    hits = hits.slice(0, 12);
    if (!hits.length) {
      box.innerHTML = '<div class="result-empty">Ничего не нашлось</div>';
      box.hidden = false;
      return;
    }
    box.innerHTML = hits.map(function (h) {
      return '<a class="result" href="' + esc(h.d.a) + '">' +
        '<span class="result-page">' + esc(h.d.p) + '</span>' +
        '<span class="result-head">' + esc(h.d.h) + '</span>' +
        '<span class="result-snip">' + esc(h.d.s.slice(0, 120)) + '…</span></a>';
    }).join("");
    box.hidden = false;
  }

  if (input && box) {
    input.addEventListener("input", function () { render(input.value); });
    input.addEventListener("focus", function () { if (input.value.trim().length >= 2) render(input.value); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "/" && document.activeElement !== input) { e.preventDefault(); input.focus(); }
      if (e.key === "Escape") { box.hidden = true; input.blur(); }
    });
    document.addEventListener("click", function (e) {
      if (!box.contains(e.target) && e.target !== input) box.hidden = true;
    });
  }

  // ---------- подсветка текущего раздела в меню ----------
  var links = Array.prototype.slice.call(document.querySelectorAll(".nav-link"));
  var current = location.pathname.split("/").pop() || "index.html";
  links.forEach(function (a) {
    if (a.getAttribute("href") === current) a.classList.add("active");
  });
})();
