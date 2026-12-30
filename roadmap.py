#!/usr/bin/env python3
"""
Builds the roadmap model (tracks -> topics -> matched bookmarks) and renders
the roadmap view (CSS / JS / data) embedded in index-with-checkboxes.html.

Usage:
    python3 roadmap.py --report            # coverage report (no files written)
    python3 roadmap.py --report --topic ID # list links mapped to one topic
"""

import json
import re
import sys
from datetime import datetime

import roadmap_data as rd
import bookmark_store


def _compile():
    compiled = {}
    for topic in rd.TOPICS:
        compiled[topic["id"]] = [re.compile(p, re.I) for p in topic.get("match", [])]
    return compiled


def _dedupe(seq):
    seen = set()
    out = []
    for x in seq:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def build_roadmap(bookmarks_data, timestamp=None):
    """Match bookmarks to topics and return the roadmap data structure."""
    compiled = _compile()
    topic_order = [t["id"] for t in rd.TOPICS]
    topic_links = {tid: [] for tid in topic_order}
    topic_set = {tid: set() for tid in topic_order}
    bookmarks = {}
    per_link_topics = {}

    links = bookmarks_data["links"]
    unmatched = []
    fallback_links = []

    for link in links:
        url = link["url"]
        text = (link["name"] + " " + url).lower()
        hits = list(rd.CATEGORY_TOPICS.get(link["category"], []))
        for tid in topic_order:
            if any(p.search(text) for p in compiled[tid]):
                hits.append(tid)
        hits = [h for h in _dedupe(hits) if h in topic_links]
        if not hits:
            fb = rd.CATEGORY_FALLBACK.get(link["category"])
            if fb and fb in topic_links:
                hits = [fb]
                fallback_links.append((link["category"], link["name"], url, fb))
            else:
                unmatched.append(link)
        hits = _dedupe(hits)
        per_link_topics[url] = hits
        for tid in hits:
            if url not in topic_set[tid]:
                topic_set[tid].add(url)
                topic_links[tid].append(link)
        bookmarks[url] = {
            "name": link["name"],
            "cat": link["category"],
            "prio": link["priority"],
            "new": bool(link["is_new"]),
            "topics": hits,
        }

    topics_out = []
    for t in rd.TOPICS:
        tid = t["id"]
        matched = topic_links[tid]
        # order topic bookmarks: High priority first, then original order
        prio_rank = {"High": 0, "Medium": 1, "Low": 2}
        matched_sorted = sorted(matched, key=lambda l: (prio_rank.get(l["priority"], 3), l["name"].lower()))
        topics_out.append({
            "id": tid,
            "track": t["track"],
            "title": t["title"],
            "desc": t["desc"],
            "deps": list(t.get("deps", [])),
            "needs": list(t.get("needs", [])),
            "links": [l["url"] for l in matched_sorted],
            "starters": [[s[0], s[1]] for s in t.get("starters", [])],
        })

    tracks_out = [dict(tr) for tr in rd.TRACKS]

    assigned = sum(1 for u in per_link_topics if per_link_topics[u])
    data = {
        "generated": timestamp or datetime.now().strftime("%Y-%m-%d %H:%M"),
        "totalBookmarks": len(links),
        "totalTopics": len(topics_out),
        "tracks": tracks_out,
        "topics": topics_out,
        "bookmarks": bookmarks,
        "unmatched": [
            {"name": l["name"], "url": l["url"], "category": l["category"]}
            for l in unmatched
        ],
        "fallback": [
            {"name": n, "url": u, "category": c, "topic": t}
            for c, n, u, t in fallback_links
        ],
        "assignedCount": assigned,
    }
    return data


def report(data, verbose_topic=None, show_unmatched=True, show_fallback=False):
    topics = {t["id"]: t for t in data["topics"]}
    tracks = {t["id"]: t for t in data["tracks"]}
    total = data["totalBookmarks"]
    print(f"Bookmarks: {total} | Topics: {data['totalTopics']} | Tracks: {len(data['tracks'])}")
    print(f"Links matched to >=1 topic: {data['assignedCount']} / {total}")
    fallback = data.get("fallback", [])
    strict = data.get("unmatched", [])
    print(f"Links needing category fallback: {len(fallback)} | Unmatched: {len(strict)}")
    print()
    for tr in data["tracks"]:
        tlist = [t for t in data["topics"] if t["track"] == tr["id"]]
        print(f"== {tr['name']} ({len(tlist)} topics)")
        for t in tlist:
            n = len(t["links"])
            flag = "  <-- GAP (0 bookmarks)" if n == 0 else ""
            print(f"   {n:3d}  {t['title']}{flag}")
    print()
    if verbose_topic:
        t = topics.get(verbose_topic)
        if not t:
            print("Unknown topic", verbose_topic)
            return
        print(f"--- {t['title']} ({len(t['links'])}) ---")
        for u in t["links"]:
            b = data["bookmarks"][u]
            print(f"  [{b['cat']}] {b['name'][:95]}")
    if show_fallback and fallback:
        print("--- Fallback-mapped (no rule matched) ---")
        for f in fallback:
            print(f"  [{f['category']} -> {f['topic']}] {f['name'][:80]} | {f['url'][:70]}")
    if show_unmatched and strict:
        print("--- Unmatched ---")
        for l in strict:
            print(f"  [{l['category']}] {l['name'][:80]} | {l['url'][:70]}")


if __name__ == "__main__":
    args = sys.argv[1:]
    show_fb = "--fallback" in args
    topic = None
    if "--topic" in args:
        topic = args[args.index("--topic") + 1]
    bm = bookmark_store.load_bookmarks(include_new=False)
    data = build_roadmap(bm)
    report(data, verbose_topic=topic, show_fallback=show_fb)
