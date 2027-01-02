"""Render the most recent complete Sunday–Saturday issue. No sending."""
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = "https://blog.626733.xyz/"


def digest(posts, today):
    stop = today - timedelta(days=(today.weekday() + 1) % 7)
    start = stop - timedelta(days=7)
    week = [p for p in posts if start <= date.fromisoformat(p["date"]) < stop]
    week.sort(key=lambda p: p["date"], reverse=True)
    if not week:
        return "No new posts this week. Skip this issue."
    subject = f"Field Notes · {start:%b %d} – {stop - timedelta(days=1):%b %d, %Y}"
    lines = [f"# {subject}"]
    seen = set()
    for post in week:
        slug = post["slug"]
        if not re.fullmatch("[a-z0-9-]+", slug) or slug in seen:
            raise ValueError(f"Invalid or duplicate article: {slug}")
        seen.add(slug)
        link = f"[{post['title']}]({ROOT}{slug}/)"
        if len(seen) <= 3:
            lines.extend([f"## {link}", post["summary"]])
        else:
            if len(seen) == 4:
                lines.append("## Also this week")
            lines.append(f"- {link}")
    lines.append("Which experiment would you like me to run next?")
    return "\n\n".join(lines)


if __name__ == "__main__":
    posts = json.loads((Path(__file__).resolve().parents[1] / "blog/posts.json").read_text())
    print(digest(posts, datetime.now(ZoneInfo("America/Los_Angeles")).date()))
