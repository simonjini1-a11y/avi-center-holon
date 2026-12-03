#!/usr/bin/env python3
"""Refresh sitemap.xml <lastmod> dates from each page's real last-commit date.

Runs from the repo root (where sitemap.xml and the .html files live).
Matches each <url><loc>...</loc><lastmod>...</lastmod> block, maps the URL
path to its local HTML file (homepage -> index.html, /foo -> foo.html),
and replaces the date with `git log -1 --format=%cd --date=short -- <file>`.
Leaves every other part of the sitemap (images, changefreq, priority,
ordering) untouched. Exits with status 1 if nothing changed, 0 otherwise,
so a CI step can skip the commit when there's no diff.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITEMAP = ROOT / "sitemap.xml"
BASE_URL = "https://avi-center-holon.com"


def git_last_modified(path: Path) -> str | None:
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%cd", "--date=short", "--", str(path)],
            cwd=ROOT, capture_output=True, text=True, check=True,
        ).stdout.strip()
        return out or None
    except subprocess.CalledProcessError:
        return None


def url_to_file(loc: str) -> Path | None:
    path = loc[len(BASE_URL):].lstrip("/")
    if path == "" or path == "/":
        return ROOT / "index.html"
    if "." in path.rsplit("/", 1)[-1]:
        return ROOT / path
    return ROOT / f"{path}.html"


def main() -> int:
    text = SITEMAP.read_text(encoding="utf-8")
    changed = 0

    def repl(m: re.Match) -> str:
        nonlocal changed
        loc, old_date = m.group("loc"), m.group("date")
        f = url_to_file(loc)
        if f is None or not f.exists():
            print(f"WARN: no local file for {loc}", file=sys.stderr)
            return m.group(0)
        new_date = git_last_modified(f)
        if not new_date:
            print(f"WARN: no git history for {f}", file=sys.stderr)
            return m.group(0)
        if new_date != old_date:
            changed += 1
            return f"<loc>{loc}</loc><lastmod>{new_date}</lastmod>"
        return m.group(0)

    new_text = re.sub(
        r"<loc>(?P<loc>[^<]+)</loc><lastmod>(?P<date>[^<]+)</lastmod>",
        repl,
        text,
    )

    if changed:
        SITEMAP.write_text(new_text, encoding="utf-8")
        print(f"Updated {changed} lastmod date(s).")
        return 0
    print("No lastmod changes needed.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
