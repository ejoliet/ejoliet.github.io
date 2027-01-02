"""Build the standalone Cloudflare Pages site in a fresh dist/ directory.

Run python3 blog/build_pages.py from the repo root. GitHub Pages still
serves blog/ directly. Never change the identifiers of existing feed items.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

BLOG = Path(__file__).resolve().parent
OLD = "https://ejoliet.github.io/blog/"
NEW = "https://blog.626733.xyz/"


def build(out):
    for script in ("build_blog.py", "check_blog.py"):
        subprocess.run([sys.executable, BLOG / script], check=True)
    posts = json.loads((BLOG / "posts.json").read_text())
    dirs = {"categories", "preprint-field-notes", "assets", "images"}
    for post in posts:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", post["slug"]):
            raise ValueError(f"Invalid post slug: {post['slug']}")
        dirs.add(post["slug"])
    out.mkdir()
    for path in BLOG.rglob("*"):
        rel = path.relative_to(BLOG)
        if path.is_symlink():
            raise ValueError(f"Unexpected symlink: {rel}")
        if not path.is_file() or any(s.startswith(".") for s in rel.parts):
            continue
        if rel.parts[0] not in dirs | {"index.html", "posts.json", "feed.xml"}:
            continue
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if rel == Path("feed.xml"):
            lines = path.read_text().splitlines(keepends=True)
            dest.write_text("".join(
                line if "<guid " in line else line.replace(OLD, NEW) for line in lines
            ))
        elif path.suffix == ".html" and "code" not in rel.parts:
            html = path.read_text().replace(OLD, NEW)
            # Pages serves HTML without the file extension.
            if path.name != "index.html":
                url = NEW + rel.as_posix()
                html = html.replace(url + '"', url[:-5] + '"')
            dest.write_text(html)
        else:
            shutil.copyfile(path, dest)
    shutil.copyfile(BLOG / "published.mjs", out / "_worker.js")
    (out / "_routes.json").write_text(json.dumps({
        "version": 1, "include": ["/*"], "exclude": ["/blog", "/blog/*"]
    }))
    (out / "_redirects").write_text("/blog / 301\n/blog/* /:splat 301\n")
    (out / "404.html").write_text(
        '<!doctype html><title>Page not found</title><h1>Page not found</h1>'
        '<a href="/">Browse all posts</a>\n'
    )


if __name__ == "__main__":
    build(Path("dist"))
