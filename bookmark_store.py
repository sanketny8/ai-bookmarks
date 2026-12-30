#!/usr/bin/env python3
"""
Shared bookmark loader for sync_bookmarks.py and track_bookmarks.py.

Reads the "AI" folder from both Chrome's local Bookmarks file and the newer
synced AccountBookmarks file, merges + deduplicates by URL, categorizes with
organize_bookmarks.RULES, and enriches bare arXiv-ID bookmark names with their
paper titles. This keeps site generation independent of Chrome's in-memory
state (Chrome can overwrite Bookmarks when it exits).
"""

import json
import os
import re
from datetime import datetime, timezone, timedelta

import organize_bookmarks as organizer
from arxiv_titles import ARXIV_TITLES

CHROME_BOOKMARKS = os.path.expanduser(
    "~/Library/Application Support/Google/Chrome/Default/Bookmarks"
)
CHROME_ACCOUNT_BOOKMARKS = os.path.expanduser(
    "~/Library/Application Support/Google/Chrome/Default/AccountBookmarks"
)
TARGET_FOLDER = "AI"
SYNC_STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".last_sync.json")

# Chrome epoch: 1601-01-01 UTC
CHROME_EPOCH = datetime(1601, 1, 1, tzinfo=timezone.utc)

# Priority mapping by category (first match wins)
PRIORITY_RULES = [
    # High priority
    (["Research Papers", "Inference & Serving", "RL & Alignment", "Interpretability"], "High"),
    # Medium priority
    (["GPU & CUDA", "Agents & MCP", "LLM Training & Fine-tuning", "Transformers & Attention",
      "Diffusion Models", "World Models", "Robotics & Embodied AI"], "Medium"),
    # Low priority (default)
    (["Blogs & People", "Courses & Learning", "Books & PDFs", "Tools & Repos",
      "1-bit & Quantization", "Information Retrieval & RAG"], "Low"),
]

# Extra folders the organizer keeps around even when empty (for the count shown on the page).
STANDARD_EMPTY_FOLDERS = [
    "Computer Vision", "MLOps & Deployment", "Math & Theory", "Multimodal Models",
    "NLP & Text", "Audio & Speech", "System Design", "Datasets & Benchmarks",
    "Security & Safety", "AI News & Newsletters", "Podcasts & Videos",
    "Open Source Models", "Prompt Engineering", "AI Startups & Products",
    "Distributed Training", "Memory & Context", "Code Generation",
    "AI Hardware", "Niche Projects",
]

ARXIV_ID_RE = re.compile(r"arxiv\.org/(?:abs|pdf|html)/(\d{4}\.\d{4,5})")
BARE_ARXIV_NAME_RE = re.compile(
    r"^\s*(?:\[?arxiv:?\s*)?(\d{4}\.\d{4,5})(?:v\d+)?(?:\.pdf)?\]?\s*$", re.I
)
ARXIV_URL_NAME_RE = re.compile(
    r"^\s*arxiv\.org/(?:abs|pdf|html)/\d{4}\.\d{4,5}(?:v\d+)?\??\s*$", re.I
)
GENERIC_ARXIV_NAMES = {"loading pdf…", "loading pdf...", "loading pdf", "untitled"}


def chrome_time_to_datetime(chrome_time_str):
    """Convert Chrome's microseconds-since-1601 to datetime."""
    try:
        micros = int(chrome_time_str)
        return CHROME_EPOCH + timedelta(microseconds=micros)
    except (ValueError, TypeError):
        return None


def find_folder(node, name):
    """Recursively find a bookmark folder by name."""
    if node.get("type") == "folder" and node.get("name") == name:
        return node
    for child in node.get("children", []):
        result = find_folder(child, name)
        if result:
            return result
    return None


def collect_links(node):
    """Recursively collect URL bookmarks under a folder."""
    links = []
    for child in node.get("children", []):
        if child.get("type") == "url":
            links.append(child)
        elif child.get("type") == "folder":
            links.extend(collect_links(child))
    return links


def arxiv_id(url):
    m = ARXIV_ID_RE.search(url or "")
    return m.group(1) if m else None


def enrich_name(name, url):
    """Replace bare arXiv IDs / generic names with the paper title."""
    aid = arxiv_id(url)
    if not aid:
        return name
    title = ARXIV_TITLES.get(aid)
    if not title:
        return name
    clean = (name or "").strip()
    if (not clean or BARE_ARXIV_NAME_RE.match(clean)
            or ARXIV_URL_NAME_RE.match(clean)
            or clean.lower() in GENERIC_ARXIV_NAMES):
        return f"{title} (arXiv:{aid})"
    return name


def get_priority(category):
    """Determine default priority for a category."""
    for categories, priority in PRIORITY_RULES:
        if category in categories:
            return priority
    return "Low"


def load_sync_state():
    if os.path.exists(SYNC_STATE_FILE):
        try:
            with open(SYNC_STATE_FILE) as f:
                return json.load(f).get("last_sync")
        except (ValueError, OSError):
            return None
    return None


def save_sync_state():
    with open(SYNC_STATE_FILE, "w") as f:
        json.dump({"last_sync": datetime.now(timezone.utc).isoformat()}, f)


def is_new_link(date_added_str, last_sync):
    if not last_sync or not date_added_str:
        return False
    link_dt = chrome_time_to_datetime(date_added_str)
    if not link_dt:
        return False
    try:
        last_sync_dt = datetime.fromisoformat(last_sync)
    except ValueError:
        return False
    if last_sync_dt.tzinfo is None:
        last_sync_dt = last_sync_dt.replace(tzinfo=timezone.utc)
    return link_dt > last_sync_dt


def _load_ai_children(path):
    """Return list of URL bookmark nodes in the AI folder of a Chrome bookmarks file."""
    if not os.path.exists(path):
        return []
    try:
        with open(path) as f:
            data = json.load(f)
    except (ValueError, OSError):
        return []
    for root in data.get("roots", {}).values():
        if isinstance(root, dict):
            folder = find_folder(root, TARGET_FOLDER)
            if folder:
                return collect_links(folder)
    return []


def load_bookmarks(last_sync=None, include_new=True):
    """Merge local + synced Chrome AI bookmarks, categorize and return structured data.

    Returns dict:
        folders: list of {"name", "links": [...]} sorted alphabetically (non-empty only)
        empty_count: number of standard folders that are still empty
        links: flat list of all links (with category/priority/is_new)
        total: number of links
    """
    if last_sync is None:
        last_sync = load_sync_state()

    raw = []
    raw.extend(_load_ai_children(CHROME_BOOKMARKS))
    raw.extend(_load_ai_children(CHROME_ACCOUNT_BOOKMARKS))

    seen = set()
    by_category = {}
    flat = []
    for node in raw:
        url = (node.get("url") or "").strip()
        if not url or url in seen:
            continue
        seen.add(url)
        original_name = (node.get("name") or url).strip()
        name = enrich_name(original_name, url)
        category = organizer.categorize(name, url)
        if not category:
            # Fall back to the original name in case enrichment changed the match
            category = organizer.categorize(original_name, url)
        if not category:
            continue
        link = {
            "name": name,
            "url": url,
            "date_added": node.get("date_added"),
            "category": category,
            "priority": get_priority(category),
            "is_new": is_new_link(node.get("date_added"), last_sync) if include_new else False,
        }
        by_category.setdefault(category, []).append(link)
        flat.append(link)

    folders = []
    for cat in sorted(by_category):
        links = by_category[cat]
        links.sort(key=lambda l: l["name"].lower())
        folders.append({"name": cat, "links": links})

    existing = set(by_category)
    empty_count = len([f for f in STANDARD_EMPTY_FOLDERS if f not in existing])

    return {
        "folders": folders,
        "empty_count": empty_count,
        "links": flat,
        "total": len(flat),
    }


if __name__ == "__main__":
    data = load_bookmarks()
    print(f"Total links: {data['total']} across {len(data['folders'])} categories")
    for f in data["folders"]:
        print(f"  {len(f['links']):3d}  {f['name']}")
    print(f"Empty standard folders: {data['empty_count']}")
