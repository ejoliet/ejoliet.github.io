#!/usr/bin/env python3
"""Validate the blog tree before publishing. Stdlib only.

    python3 blog/check_blog.py

Checks: posts.json schema, post files + canonical tags, no private-repo
links or Draft labels, feed.xml parses with one item per post, category
pages exist, and every internal href/src resolves to a file.
Exit 0 = publishable, 1 = problems listed on stdout.
"""
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
FORBIDDEN = ["roman-ssc-labs", ">Draft<", "· Draft"]
problems = []


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


posts = json.loads((HERE / "posts.json").read_text())
slugs = set()
for post in posts:
    for key in ("slug", "title", "date", "categories", "summary"):
        if not post.get(key):
            problems.append(f"posts.json: {post.get('slug', '?')} missing {key}")
    slug = post.get("slug", "")
    if slug in slugs:
        problems.append(f"posts.json: duplicate slug {slug}")
    slugs.add(slug)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", post.get("date", "")):
        problems.append(f"{slug}: date must be YYYY-MM-DD")
    page = HERE / slug / "index.html"
    if not page.exists():
        problems.append(f"{slug}: missing {slug}/index.html")
        continue
    html = page.read_text(errors="replace")
    canonical = f'rel="canonical" href="https://ejoliet.github.io/blog/{slug}/"'
    if canonical not in html:
        problems.append(f"{slug}: canonical tag missing or wrong")
    for cat in post.get("categories", []):
        if not (HERE / "categories" / slugify(cat) / "index.html").exists():
            problems.append(f"{slug}: category page missing for {cat!r} "
                            "(run build_blog.py)")

feed = HERE / "feed.xml"
if not feed.exists():
    problems.append("feed.xml missing (run build_blog.py)")
else:
    try:
        items = ET.parse(feed).getroot().findall(".//item")
        if len(items) != len(posts):
            problems.append(f"feed.xml: {len(items)} items, "
                            f"{len(posts)} posts (run build_blog.py)")
    except ET.ParseError as exc:
        problems.append(f"feed.xml: XML parse error {exc}")

for path in HERE.rglob("*"):
    if path.suffix not in (".html", ".md", ".xml", ".json"):
        continue
    if path.name in ("AGENTS.md", "check_blog.py"):
        continue  # the contract itself names the forbidden strings
    text = path.read_text(errors="replace")
    for needle in FORBIDDEN:
        if needle in text:
            problems.append(f"{path.relative_to(HERE)}: contains {needle!r}")
    if path.suffix == ".html":
        for ref in re.findall(r'(?:href|src)="([^"#]+)"', text):
            if ref.startswith(("http://", "https://", "mailto:", "data:")):
                continue
            target = (path.parent / ref.split("#")[0]).resolve()
            if ref.endswith("/"):
                target = target / "index.html"
            if not target.exists():
                problems.append(f"{path.relative_to(HERE)}: broken link {ref}")

if problems:
    print("check_blog: FAIL")
    for problem in problems:
        print(" -", problem)
    sys.exit(1)
print(f"check_blog: OK ({len(posts)} post(s), feed, categories, links)")
