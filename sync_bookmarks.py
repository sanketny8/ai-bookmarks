#!/usr/bin/env python3
"""
Generates the plain HTML index (index.html) from the merged AI bookmark set.

Uses bookmark_store.load_bookmarks(), which merges Chrome's local Bookmarks
file with the newer synced AccountBookmarks file (deduped by URL), enriches
bare arXiv-ID names with paper titles and categorizes links using
organize_bookmarks.RULES. That makes generation independent of Chrome's
in-memory bookmark state (Chrome can overwrite Bookmarks when it exits).

Usage:
    python sync_bookmarks.py              # generate index.html
    python sync_bookmarks.py --push       # generate + git commit & push
"""

import os
import subprocess
import sys
from datetime import datetime

import bookmark_store

OUTPUT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")
GIT_AUTHOR = "sanketny8 <2016eeb1087@iitrpr.ac.in>"
GIT_PATH = "/Library/Developer/CommandLineTools/usr/bin/git"


def esc(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def slug(name):
    return name.lower().replace(" ", "-").replace("&", "and").replace("/", "-")


def generate_html(folders, timestamp, total, empty_count):
    """Generate a plain HTML page, no CSS, old-school style."""
    lines = [
        "<!DOCTYPE html>",
        "<html>",
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>AI Bookmarks</title>",
        "</head>",
        "<body>",
        "<h1>AI Bookmarks</h1>",
        f"<p>Last updated: {timestamp} | {total} links | {len(folders)} categories</p>",
        '<p><a href="index-with-checkboxes.html">Open the interactive roadmap &amp; checklist &rarr;</a></p>',
        "<hr>",
        "",
        "<!-- Table of Contents -->",
        "<h2>Categories</h2>",
        "<ul>",
    ]

    for folder in folders:
        name = esc(folder["name"])
        anchor = slug(folder["name"])
        lines.append(f'  <li><a href="#{anchor}">{name}</a> ({len(folder["links"])})</li>')

    if empty_count:
        lines.append(f"  <li><i>{empty_count} empty categories ready for future bookmarks</i></li>")

    lines.append("</ul>")
    lines.append("<hr>")

    for folder in folders:
        name = esc(folder["name"])
        anchor = slug(folder["name"])
        lines.append(f'<h2 id="{anchor}">{name} ({len(folder["links"])})</h2>')
        lines.append("<ul>")
        for link in folder["links"]:
            lname = esc(link["name"])
            url = esc(link["url"])
            lines.append(f'  <li><a href="{url}" target="_blank" rel="noopener">{lname}</a></li>')
        lines.append("</ul>")
        lines.append('<p><a href="#top">[back to top]</a></p>')

    lines.extend([
        "<hr>",
        f"<p><i>{total} links across {len(folders)} categories</i></p>",
        '<p><a href="https://github.com/sanketny8/ai-bookmarks">source</a></p>',
        "</body>",
        "</html>",
    ])

    return "\n".join(lines)


def git_push(repo_dir):
    """Commit and push changes."""
    def run(cmd):
        subprocess.run([GIT_PATH] + cmd, cwd=repo_dir, check=True)

    run(["add", "index.html"])
    result = subprocess.run(
        [GIT_PATH, "diff", "--cached", "--quiet"],
        cwd=repo_dir
    )
    if result.returncode == 0:
        print("No changes to commit.")
        return
    run(["commit", "--author", GIT_AUTHOR, "-m", "Update AI bookmarks"])
    run(["push", "origin", "main"])
    print("Pushed to GitHub.")


def main():
    data = bookmark_store.load_bookmarks(include_new=False)
    if not data["total"]:
        print("Chrome bookmarks not found (neither Bookmarks nor AccountBookmarks has AI links).")
        sys.exit(1)

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    page = generate_html(data["folders"], timestamp, data["total"], data["empty_count"])

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(page)

    print(f"Generated {OUTPUT_FILE} ({data['total']} links, {len(data['folders'])} categories)")

    if "--push" in sys.argv:
        git_push(os.path.dirname(os.path.abspath(__file__)))


if __name__ == "__main__":
    main()
