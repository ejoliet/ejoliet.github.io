#!/usr/bin/env python3
"""Generate the blog index, category pages and RSS feed from posts.json.

Stdlib only, no dependencies, no external assets. Run from anywhere:
    python3 blog/build_blog.py
Outputs (relative to this file): index.html, categories/<slug>/index.html,
feed.xml. Idempotent: same posts.json -> byte-identical outputs.
"""
import html
import json
import re
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = "https://ejoliet.github.io"
BASE = f"{SITE}/blog"
TITLE = "Emmanuel Joliet — Blog"
DESC = "Field notes on datasets, tools and things measured rather than assumed."

CSS = """
*{box-sizing:border-box}
:root{--bg:#fcfbf7;--ink:#182e3b;--accent:#00677b;--muted:#415e6b;--rule:#a5b6b7;--chip:#eef3f1}
@media (prefers-color-scheme:dark){:root{--bg:#10181d;--ink:#e6ecec;--accent:#6fc3d4;--muted:#a7b8bd;--rule:#3a4a50;--chip:#1a262c}}
body{margin:0;background:var(--bg);color:var(--ink);font:clamp(17px,2.2vw,20px)/1.58 Georgia,serif}
main{width:min(715px,90vw);margin:0 auto;padding:42px 0 70px}
header,footer,.meta,.filters{font-family:system-ui,sans-serif}
header,footer{display:flex;justify-content:space-between;gap:14px;font-size:12px;color:var(--accent);letter-spacing:.095em;font-weight:700;text-transform:uppercase}
header{padding-bottom:15px;border-bottom:2px solid}
footer{margin-top:44px;border-top:1px solid var(--rule);padding-top:18px}
header a,footer a{color:inherit;text-decoration:none}
a{color:var(--accent);text-underline-offset:3px}
a:focus-visible,button:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
h1{margin:34px 0 8px;font-size:clamp(38px,6vw,60px);line-height:1.05;font-weight:500;letter-spacing:-.04em}
.lede{color:var(--accent);font-style:italic;margin:0 0 30px}
.filters{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 34px}
.filters button{font:inherit;font-size:13px;font-weight:600;color:var(--accent);background:var(--chip);border:1px solid var(--rule);border-radius:999px;padding:6px 14px;cursor:pointer;min-height:35px}
.filters button[aria-pressed="true"]{background:var(--accent);color:var(--bg);border-color:var(--accent)}
article{padding:22px 0;border-top:1px solid var(--rule)}
article h2{margin:0 0 6px;font-size:1.45em;line-height:1.2;font-weight:500;letter-spacing:-.02em}
article h2 a{color:inherit;text-decoration:none}
article h2 a:hover{text-decoration:underline}
.meta{font-size:12px;color:var(--muted);letter-spacing:.06em;text-transform:uppercase;margin:0 0 8px}
.meta a{color:var(--accent)}
.summary{margin:0;color:var(--ink)}
.empty{color:var(--muted);font-style:italic}
@media(max-width:540px){header,footer{font-size:10px}main{padding-top:22px}}
"""

JS = """
const buttons=document.querySelectorAll('.filters button');
const posts=document.querySelectorAll('article[data-categories]');
function apply(cat){
  buttons.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.filter===cat)));
  posts.forEach(p=>{
    const cats=p.dataset.categories.split('|');
    p.hidden=cat!=='*'&&!cats.includes(cat);
  });
  history.replaceState(null,'',cat==='*'?'#':'#'+encodeURIComponent(cat));
}
buttons.forEach(b=>b.addEventListener('click',()=>apply(b.dataset.filter)));
const start=decodeURIComponent(location.hash.slice(1));
if(start&&[...buttons].some(b=>b.dataset.filter===start))apply(start);
"""


def slugify(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def esc(text):
    return html.escape(str(text), quote=True)


def load_posts():
    posts = json.loads((HERE / "posts.json").read_text(encoding="utf-8"))
    for p in posts:
        for key in ("slug", "title", "date", "categories", "summary"):
            if key not in p:
                raise ValueError(f"posts.json entry missing {key!r}: {p!r}")
        datetime.strptime(p["date"], "%Y-%m-%d")  # validate
    return sorted(posts, key=lambda p: (p["date"], p["slug"]), reverse=True)


def post_article(p, prefix):
    date = datetime.strptime(p["date"], "%Y-%m-%d")
    cats = " · ".join(
        f'<a href="{prefix}categories/{slugify(c)}/">{esc(c)}</a>'
        for c in p["categories"]
    )
    series = f' · {esc(p["series"])}' if p.get("series") else ""
    return (
        f'<article data-categories="{esc("|".join(p["categories"]))}">\n'
        f'<p class="meta"><time datetime="{p["date"]}">'
        f'{date.strftime("%d %B %Y")}</time> · {cats}{series}</p>\n'
        f'<h2><a href="{prefix}{esc(p["slug"])}/">{esc(p["title"])}</a></h2>\n'
        f'<p class="summary">{esc(p["summary"])}</p>\n</article>'
    )


def page(title, description, canonical, body, feed_href):
    return f"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="website">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canonical)}">
<link rel="alternate" type="application/rss+xml" title="{esc(TITLE)}" href="{esc(feed_href)}">
<style>{CSS}</style>
<main>
{body}
<footer><span><a href="{SITE}/">Emmanuel Joliet</a></span><span><a href="{esc(feed_href)}">RSS</a></span></footer>
</main>
</html>
"""


def build_index(posts, categories):
    buttons = ['<button data-filter="*" aria-pressed="true">All</button>'] + [
        f'<button data-filter="{esc(c)}" aria-pressed="false">{esc(c)}</button>'
        for c in categories
    ]
    articles = "\n".join(post_article(p, "") for p in posts) or (
        '<p class="empty">No posts yet.</p>'
    )
    body = f"""<header><span><a href="{SITE}/">&larr; Emmanuel Joliet</a></span><span>Blog</span></header>
<h1>Blog</h1>
<p class="lede">{esc(DESC)}</p>
<nav class="filters" aria-label="Filter by category">{''.join(buttons)}</nav>
{articles}
<script>{JS}</script>"""
    return page(TITLE, DESC, f"{BASE}/", body, "feed.xml")


def build_category(name, posts):
    articles = "\n".join(post_article(p, "../../") for p in posts)
    body = f"""<header><span><a href="../../">&larr; Blog</a></span><span>Category</span></header>
<h1>{esc(name)}</h1>
<p class="lede">{len(posts)} post{'s' if len(posts) != 1 else ''} filed under {esc(name)}.</p>
{articles}"""
    return page(
        f"{name} · {TITLE}",
        f"Posts filed under {name}.",
        f"{BASE}/categories/{slugify(name)}/",
        body,
        "../../feed.xml",
    )


def build_feed(posts):
    items = []
    for p in posts:
        url = f"{BASE}/{p['slug']}/"
        date = datetime.strptime(p["date"], "%Y-%m-%d").replace(
            tzinfo=timezone.utc
        )
        cats = "".join(
            f"      <category>{esc(c)}</category>\n" for c in p["categories"]
        )
        items.append(
            "    <item>\n"
            f"      <title>{esc(p['title'])}</title>\n"
            f"      <link>{url}</link>\n"
            f'      <guid isPermaLink="true">{url}</guid>\n'
            f"      <pubDate>{format_datetime(date)}</pubDate>\n"
            f"{cats}"
            f"      <description>{esc(p['summary'])}</description>\n"
            "    </item>"
        )
    newest = posts[0]["date"] if posts else "1970-01-01"
    built = format_datetime(
        datetime.strptime(newest, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        f"    <title>{esc(TITLE)}</title>\n"
        f"    <link>{BASE}/</link>\n"
        f"    <description>{esc(DESC)}</description>\n"
        "    <language>en</language>\n"
        f'    <atom:link href="{BASE}/feed.xml" rel="self" '
        'type="application/rss+xml"/>\n'
        f"    <lastBuildDate>{built}</lastBuildDate>\n"
        + "\n".join(items)
        + "\n  </channel>\n</rss>\n"
    )


def main():
    posts = load_posts()
    categories = sorted({c for p in posts for c in p["categories"]})
    (HERE / "index.html").write_text(
        build_index(posts, categories), encoding="utf-8"
    )
    for name in categories:
        out = HERE / "categories" / slugify(name)
        out.mkdir(parents=True, exist_ok=True)
        (out / "index.html").write_text(
            build_category(name, [p for p in posts if name in p["categories"]]),
            encoding="utf-8",
        )
    (HERE / "feed.xml").write_text(build_feed(posts), encoding="utf-8")
    print(f"blog: {len(posts)} post(s), {len(categories)} categories, feed.xml")


if __name__ == "__main__":
    main()
