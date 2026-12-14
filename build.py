#!/usr/bin/env python3
"""Сборка статического сайта «Основы SQL» из markdown.

markdown (content/) -> pandoc -> html -> docs/ (GitHub Pages готов)
Плюс: общий поисковый индекс, навигация, оглавление.
"""
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
CONTENT = ROOT / "content"
OUT = ROOT / "docs"

SITE_TITLE = "Основы SQL"
SITE_SUB = "рабочая тетрадь аналитика"
REPO_URL = "https://github.com/aleksey-s-lozhkin/osnovy-sql"

# slug, файл, номер, заголовок в меню, группа
PAGES = [
    ("index",       "00-start.md",    "00", "Старт: план и как учиться", "Старт"),
    ("01-schema",   "01-schema.md",   "01", "База данных и схема",       "Основы"),
    ("02-select",   "02-select.md",   "02", "SELECT: что и откуда",      "Основы"),
    ("03-where",    "03-where.md",    "03", "WHERE: фильтр и NULL",      "Основы"),
    ("04-agg",      "04-agg.md",      "04", "Агрегация и GROUP BY",      "Основы"),
    ("05-join",     "05-join.md",     "05", "JOIN: склейка таблиц",      "Запросы"),
    ("06-subq",     "06-subq.md",     "06", "Подзапросы, CTE, UNION",    "Запросы"),
    ("07-window",   "07-window.md",   "07", "Оконные функции",           "Запросы"),
    ("08-frame",    "08-frame.md",    "08", "Рамка окна и скользящее",   "Профи"),
    ("09-date",     "09-date.md",     "09", "Даты, строки, CASE",        "Профи"),
    ("10-traps",    "10-traps.md",    "10", "Ловушки и шпаргалка",       "Профи"),
    ("11-practice", "11-practice.md", "11", "Практика с ответами",       "Практика"),
    ("12-course",   "12-course.md",   "12", "Курсовой: пошаговый план",     "Практика"),
    ("13-course-review", "13-course-review.md", "13", "Курсовой: разбор и термины", "Практика"),
]

GROUPS = ["Старт", "Основы", "Запросы", "Профи", "Практика"]


def pandoc(md_path: pathlib.Path) -> str:
    res = subprocess.run(
        ["pandoc", str(md_path), "-f", "markdown+pipe_tables+task_lists",
         "-t", "html5", "--wrap=none"],
        capture_output=True, text=True,
    )
    if res.returncode != 0:
        sys.exit(f"pandoc failed on {md_path}:\n{res.stderr}")
    return res.stdout


def strip_tags(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def build_search(html_body: str, slug: str, title: str):
    """Режет страницу по h2 и делает записи поиска."""
    entries = []
    parts = re.split(r'<h2 id="([^"]+)">(.*?)</h2>', html_body, flags=re.S)
    # parts: [до, id1, text1, body1, id2, text2, body2, ...]
    for i in range(1, len(parts) - 2, 3):
        hid, htext, body = parts[i], strip_tags(parts[i + 1]), parts[i + 2]
        snippet = strip_tags(body)[:220]
        entries.append({"u": f"{slug}.html", "p": title, "h": htext,
                        "a": f"{slug}.html#{hid}", "s": snippet})
    return entries


def make_nav(active_slug: str) -> str:
    out = []
    for g in GROUPS:
        items = [p for p in PAGES if p[4] == g]
        if not items:
            continue
        out.append(f'<div class="nav-group"><div class="nav-title">{g}</div>')
        for slug, _f, num, title, _g in items:
            cls = "nav-link active" if slug == active_slug else "nav-link"
            out.append(
                f'<a class="{cls}" href="{slug}.html">'
                f'<span class="nav-num">{num}</span><span>{title}</span></a>'
            )
        out.append("</div>")
    return "\n".join(out)


def make_pager(slug: str) -> str:
    slugs = [p[0] for p in PAGES]
    i = slugs.index(slug)
    prev_p = PAGES[i - 1] if i > 0 else None
    next_p = PAGES[i + 1] if i < len(PAGES) - 1 else None
    left = (f'<a class="pager-item prev" href="{prev_p[0]}.html">'
            f'<span class="pager-label">← Назад</span>'
            f'<span class="pager-title">{prev_p[3]}</span></a>') if prev_p else "<span></span>"
    right = (f'<a class="pager-item next" href="{next_p[0]}.html">'
             f'<span class="pager-label">Дальше →</span>'
             f'<span class="pager-title">{next_p[3]}</span></a>') if next_p else "<span></span>"
    return f'<nav class="pager">{left}{right}</nav>'


TEMPLATE = """<!doctype html>
<html lang="ru" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · {site}</title>
<meta name="description" content="{desc}">
<link rel="stylesheet" href="assets/style.css">
</head>
<body>
<header class="topbar">
  <button class="icon-btn" id="menuBtn" aria-label="Меню">☰</button>
  <a class="brand" href="index.html">{site}<span>{sub}</span></a>
  <div class="search-wrap">
    <input id="search" type="search" placeholder="Поиск по теории…  /" autocomplete="off" aria-label="Поиск">
    <div id="results" class="results" hidden></div>
  </div>
  <button class="icon-btn" id="themeBtn" aria-label="Тема">◐</button>
</header>
<div class="layout">
  <aside class="sidebar" id="sidebar">
    {nav}
    <div class="nav-group">
      <div class="nav-title">Ссылки</div>
      <a class="nav-link" href="{repo}" target="_blank" rel="noopener"><span class="nav-num">↗</span><span>Исходники на GitHub</span></a>
    </div>
  </aside>
  <main class="content">
    <article class="prose">
{body}
    </article>
    {pager}
  </main>
</div>
<script src="search-data.js"></script>
<script src="assets/app.js"></script>
</body>
</html>
"""


def main():
    OUT.mkdir(exist_ok=True)
    (OUT / "assets").mkdir(exist_ok=True)
    for f in (ROOT / "assets").iterdir():
        if f.is_file():
            (OUT / "assets" / f.name).write_bytes(f.read_bytes())

    search = []
    for slug, fname, _num, title, _g in PAGES:
        md = CONTENT / fname
        if not md.exists():
            sys.exit(f"нет файла {md}")
        body = pandoc(md)
        html_out = TEMPLATE.format(
            title=title, site=SITE_TITLE, sub=SITE_SUB, desc=title,
            nav=make_nav(slug), body=body, pager=make_pager(slug), repo=REPO_URL,
        )
        (OUT / f"{slug}.html").write_text(html_out, encoding="utf-8")
        search.extend(build_search(body, slug, title))
        print(f"✓ {slug}.html")

    js = "window.SQL_SEARCH = " + json.dumps(search, ensure_ascii=False) + ";\n"
    (OUT / "search-data.js").write_text(js, encoding="utf-8")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    print(f"✓ search-data.js ({len(search)} разделов)")


if __name__ == "__main__":
    main()
