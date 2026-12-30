#!/usr/bin/env python3
"""
Generates index-with-checkboxes.html: an AI learning roadmap (roadmap.sh-style
graph + topic drawer), a GitHub/HF project portfolio tracker and the classic
bookmark checklist, sharing progress state in localStorage (bookmark_<url>,
priority_<url>, project_<project-id>_<step-index> and project_ritual_<index>).

Data comes from bookmark_store.load_bookmarks() (union of Chrome's Bookmarks
and AccountBookmarks AI folders) and roadmap.build_roadmap().

Usage:
    python track_bookmarks.py              # generate page
    python track_bookmarks.py --push       # generate + git commit & push
"""

import html
import json
import os
import re
import subprocess
import sys
from datetime import datetime

import bookmark_store
import projects_data
import roadmap as roadmap_mod

OUTPUT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index-with-checkboxes.html")
GIT_AUTHOR = "sanketny8 <2016eeb1087@iitrpr.ac.in>"
GIT_PATH = "/Library/Developer/CommandLineTools/usr/bin/git"


def esc(text):
    return html.escape(str(text), quote=True)


def slug(name):
    s = name.lower().replace("&", "and")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "section"


def build_embedded_data(roadmap):
    """Trim the roadmap model to what the browser needs."""
    return {
        "generated": roadmap["generated"],
        "totalBookmarks": roadmap["totalBookmarks"],
        "totalTopics": roadmap["totalTopics"],
        "tracks": roadmap["tracks"],
        "topics": roadmap["topics"],
        "bookmarks": {
            u: {
                "name": b["name"],
                "cat": b["cat"],
                "prio": b["prio"],
                "new": b["new"],
            }
            for u, b in roadmap["bookmarks"].items()
        },
        "projects": projects_data.PROJECTS,
        "projectCategories": projects_data.PROJECT_CATEGORIES,
        "releaseRitual": projects_data.RELEASE_RITUAL,
    }


def build_checklist(folders, timestamp, total, empty_count):
    anchors = [(f["name"], slug(f["name"]), len(f["links"])) for f in folders]
    out = []
    out.append('<section id="view-checklist" class="view">')
    out.append('<div class="checklist-wrap">')
    out.append('<div class="chk-head">')
    out.append(
        '<div><h1>Bookmark Checklist</h1>'
        f'<p class="chk-meta">Last updated: {esc(timestamp)} &middot; {total} links across {len(folders)} categories</p></div>'
    )
    out.append(
        '<div class="chk-summary">'
        '<span class="chk-summary-text" id="chk-done-text">0 / 0 completed</span>'
        '<span class="progress-bar"><span class="progress-fill" data-progress="overall"></span></span>'
        '</div>'
    )
    out.append('</div>')

    out.append('<div class="chk-search-row">')
    out.append('<input id="chk-search" type="search" placeholder="Search bookmarks by title, URL or category&hellip;" aria-label="Search bookmarks">')
    out.append('</div>')

    # TOC chips
    out.append('<div class="toc" aria-label="Categories">')
    for name, anchor, count in anchors:
        out.append(
            f'<a class="toc-chip" href="#{esc(anchor)}">{esc(name)} '
            f'<span class="toc-count">{count}</span></a>'
        )
    if empty_count:
        out.append(f'<span class="toc-empty">{empty_count} empty categories hidden</span>')
    out.append('</div>')

    for folder in folders:
        name = folder["name"]
        anchor = slug(name)
        links = folder["links"]
        n = len(links)
        out.append(f'<section class="category" id="{esc(anchor)}" data-category-section="{esc(name)}">')
        out.append(
            '<h2 class="cat-head">'
            f'<span>{esc(name)}</span>'
            '<span class="cat-progress">'
            '<span class="progress-bar"><span class="progress-fill" data-progress-cat="' + esc(name) + '"></span></span>'
            f'<span class="cat-count" data-cat-count="{esc(name)}">0 / {n}</span>'
            '</span></h2>'
        )
        out.append('<ul class="link-list">')
        for link in links:
            lname = esc(link["name"])
            url = esc(link["url"])
            cat = esc(link["category"])
            priority = link["priority"]
            pclass = f"priority-{priority.lower()}"
            search = esc((link["name"] + " " + link["url"] + " " + link["category"]).lower())
            new_badge = '<span class="badge-new">NEW</span>' if link["is_new"] else ""
            out.append(
                f'<li class="link-item" data-url="{url}" data-category="{cat}" data-search="{search}">'
            )
            out.append(
                f'<input type="checkbox" class="link-check" id="cb-{url}" data-url="{url}" '
                f'aria-label="Mark {lname} as read">'
            )
            out.append(
                f'<a href="{url}" target="_blank" rel="noopener">{lname}</a>'
            )
            out.append('<div class="link-meta">')
            out.append(
                f'<select class="priority-select {pclass}" data-url="{url}" data-default="{priority}" '
                f'aria-label="Priority for {lname}">'
            )
            for p in ["High", "Medium", "Low"]:
                selected = " selected" if p == priority else ""
                out.append(f'<option value="{p}"{selected}>{p}</option>')
            out.append('</select>')
            if new_badge:
                out.append(new_badge)
            out.append('</div>')
            out.append('</li>')
        out.append('</ul>')
        out.append('</section>')

    out.append(
        '<div class="status">'
        '<span>Completed: <strong id="completed-count">0</strong> / ' + str(total) + '</span>'
        '<div class="progress-bar"><span class="progress-fill" data-progress="overall"></span></div>'
        '</div>'
    )
    out.append(
        '<div class="niche">'
        '<h3>Niche AI Projects</h3>'
        '<p>Selected interesting AI infrastructure &amp; LLM projects from the internet:</p>'
        '<ul>'
        '<li><a href="https://ollama.ai" target="_blank" rel="noopener">Ollama &mdash; Run LLMs locally</a></li>'
        '<li><a href="https://www.pinecone.io" target="_blank" rel="noopener">Pinecone &mdash; Vector database hosting</a></li>'
        '<li><a href="https://supabase.com" target="_blank" rel="noopener">Supabase &mdash; Fullstack alternative to Firebase</a></li>'
        '<li><a href="https://www.anthropic.com" target="_blank" rel="noopener">Anthropic &mdash; AI safety-focused LLM company</a></li>'
        '<li><a href="https://huggingface.co/spaces" target="_blank" rel="noopener">Hugging Face Spaces &mdash; ML model sharing</a></li>'
        '<li><a href="https://www.runpod.io" target="_blank" rel="noopener">Runpod &mdash; GPU on-demand computing</a></li>'
        '<li><a href="https://www.replicate.com" target="_blank" rel="noopener">Replicate &mdash; Run ML models in cloud</a></li>'
        '<li><a href="https://www.lambdalabs.com" target="_blank" rel="noopener">Lambda Labs &mdash; GPU cloud for deep learning</a></li>'
        '</ul>'
        '</div>'
    )
    out.append('</div>')
    out.append('</section>')
    return "\n".join(out)


CSS = r"""
:root{
  --bg:#f6f8fb; --panel:#ffffff; --text:#0f172a; --muted:#64748b; --border:#e2e8f0;
  --accent:#6366f1; --green:#16a34a;
  --shadow:0 1px 2px rgba(15,23,42,.05), 0 4px 14px rgba(15,23,42,.05);
  --font:'Inter',-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;
}
*{box-sizing:border-box}
body{margin:0;font-family:var(--font);color:var(--text);background:var(--bg);line-height:1.5;-webkit-font-smoothing:antialiased;}
button{font-family:inherit}
a{color:inherit}
h1,h2,h3{font-weight:800}

/* ---------- top bar ---------- */
.topbar{position:sticky;top:0;z-index:50;background:rgba(255,255,255,.94);backdrop-filter:blur(10px);border-bottom:1px solid var(--border);display:flex;align-items:center;gap:16px;padding:10px 22px;}
.brand{display:flex;align-items:center;gap:10px;min-width:0;}
.brand-logo{width:38px;height:38px;border-radius:11px;background:linear-gradient(135deg,#6366f1,#8b5cf6);display:flex;align-items:center;justify-content:center;font-size:20px;flex:0 0 auto;}
.brand-title{font-size:15px;font-weight:800;line-height:1.2;white-space:nowrap;letter-spacing:-.01em;}
.brand-sub{font-size:11.5px;color:var(--muted);white-space:nowrap;}
.tabs{display:flex;gap:4px;background:#f1f5f9;padding:4px;border-radius:12px;margin-left:6px;}
.tab{border:0;background:transparent;padding:8px 16px;border-radius:9px;font-size:13.5px;font-weight:700;color:#475569;cursor:pointer;white-space:nowrap;transition:background .15s,color .15s;}
.tab:hover{color:#0f172a;}
.tab.active{background:#fff;color:#0f172a;box-shadow:0 1px 4px rgba(15,23,42,.12);}
.global-progress{margin-left:auto;display:flex;flex-direction:column;gap:4px;min-width:170px;}
.gp-text{font-size:12px;color:var(--muted);text-align:right;font-weight:700;}
.gp-bar{height:8px;background:#e2e8f0;border-radius:99px;overflow:hidden;}
.gp-fill{display:block;height:100%;width:0;background:linear-gradient(90deg,#6366f1,#10b981);border-radius:99px;transition:width .3s;}

/* ---------- views / generic ---------- */
.view{display:none;padding:26px 22px 60px;}
.view.active{display:block;}
.progress-bar{display:block;height:8px;background:#e2e8f0;border-radius:99px;overflow:hidden;flex:1;min-width:60px;}
.progress-fill{display:block;height:100%;width:0;border-radius:99px;background:var(--green);transition:width .3s;}

/* ---------- overview ---------- */
#roadmap-overview{max-width:1180px;margin:0 auto;}
.overview-hero{background:linear-gradient(135deg,#eef2ff 0%,#f5f3ff 45%,#ecfeff 100%);border:1px solid #e0e7ff;border-radius:22px;padding:34px 36px;margin-bottom:26px;}
.oh-eyebrow{display:inline-block;font-size:11.5px;font-weight:800;letter-spacing:.09em;text-transform:uppercase;color:#4f46e5;background:#fff;border:1px solid #e0e7ff;padding:4px 11px;border-radius:99px;margin-bottom:12px;}
.overview-hero h1{font-size:clamp(26px,4vw,40px);line-height:1.12;letter-spacing:-.025em;margin:0 0 10px;max-width:780px;}
.oh-sub{font-size:15.5px;color:#475569;max-width:780px;margin:0 0 22px;}
.oh-stats{display:flex;flex-wrap:wrap;gap:10px;}
.oh-stat{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:10px 16px;display:flex;flex-direction:column;min-width:112px;}
.oh-stat strong{font-size:22px;line-height:1.15;}
.oh-stat span{font-size:12px;color:var(--muted);font-weight:600;}
.overview-head{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;margin:0 4px 14px;}
.overview-head h2{margin:0;font-size:19px;letter-spacing:-.01em;}
.overview-head span{font-size:13px;color:var(--muted);}
.track-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px;}
.track-card{display:flex;flex-direction:column;gap:12px;text-align:left;background:#fff;border:1px solid var(--border);border-radius:16px;padding:18px 18px 16px 20px;cursor:pointer;font:inherit;color:inherit;box-shadow:var(--shadow);transition:transform .15s,box-shadow .15s,border-color .15s;position:relative;overflow:hidden;}
.track-card::before{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:var(--accent);}
.track-card:hover{transform:translateY(-3px);box-shadow:0 10px 26px rgba(15,23,42,.10);border-color:#cbd5e1;}
.tc-top{display:flex;align-items:center;gap:12px;}
.tc-icon{width:44px;height:44px;border-radius:12px;background:#f1f5f9;background:color-mix(in srgb,var(--accent) 14%,white);display:flex;align-items:center;justify-content:center;font-size:23px;flex:0 0 auto;}
.tc-title-wrap{display:flex;flex-direction:column;min-width:0;}
.tc-title{font-size:15.5px;font-weight:800;line-height:1.25;letter-spacing:-.01em;}
.tc-counts{font-size:12px;color:var(--muted);font-weight:600;}
.tc-desc{margin:0;font-size:13px;color:#475569;line-height:1.5;flex:1;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;}
.tc-progress{display:flex;align-items:center;gap:10px;}
.tc-progress .progress-fill{background:var(--accent);}
.tc-progress-text{font-size:11.5px;color:var(--muted);font-weight:700;white-space:nowrap;}
.tc-open{font-size:12.5px;font-weight:800;color:var(--accent);display:flex;align-items:center;gap:4px;}
.tc-open .arrow{transition:transform .15s;display:inline-block;}
.track-card:hover .tc-open .arrow{transform:translateX(3px);}
.overview-foot{margin-top:24px;font-size:13px;color:var(--muted);text-align:center;}
.link-btn{border:0;background:none;color:#4f46e5;font-weight:800;cursor:pointer;text-decoration:underline;padding:0;font-size:inherit;}

/* ---------- track view ---------- */
#roadmap-track{max-width:1400px;margin:0 auto;display:flex;gap:22px;align-items:flex-start;}
#roadmap-sidebar{width:246px;flex:0 0 246px;position:sticky;top:82px;max-height:calc(100vh - 100px);overflow-y:auto;background:#fff;border:1px solid var(--border);border-radius:16px;padding:12px;box-shadow:var(--shadow);display:flex;flex-direction:column;gap:3px;}
.side-title{font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);font-weight:800;padding:4px 8px 6px;}
.side-item{display:flex;align-items:center;gap:10px;width:100%;text-align:left;border:1px solid transparent;background:transparent;padding:8px 9px;border-radius:10px;cursor:pointer;font:inherit;color:inherit;}
.side-item:hover{background:#f8fafc;}
.side-item.active{background:#f1f5f9;border-color:#e2e8f0;}
.side-icon{font-size:17px;flex:0 0 auto;width:24px;text-align:center;}
.side-main{display:flex;flex-direction:column;gap:5px;min-width:0;flex:1;}
.side-name{font-size:12.5px;font-weight:700;color:#475569;line-height:1.25;}
.side-item.active .side-name{color:#0f172a;}
.side-bar{display:block;height:4px;background:#e2e8f0;border-radius:99px;overflow:hidden;}
.side-fill{display:block;height:100%;width:0;background:var(--accent);border-radius:99px;transition:width .3s;}
.track-main{flex:1;min-width:0;}
.back-link{border:0;background:none;color:var(--muted);font-size:13px;font-weight:700;cursor:pointer;padding:2px 4px 10px;display:inline-flex;align-items:center;gap:4px;}
.back-link:hover{color:#0f172a;}
.track-hero{display:flex;gap:16px;background:#fff;border:1px solid var(--border);border-radius:18px;padding:20px 22px 18px 24px;box-shadow:var(--shadow);position:relative;overflow:hidden;margin-bottom:16px;}
.track-hero::before{content:"";position:absolute;left:0;top:0;bottom:0;width:5px;background:var(--accent);}
.th-icon{width:56px;height:56px;border-radius:14px;background:#f1f5f9;background:color-mix(in srgb,var(--accent) 14%,white);display:flex;align-items:center;justify-content:center;font-size:28px;flex:0 0 auto;}
.th-main{flex:1;min-width:0;}
.th-main h1{margin:0 0 5px;font-size:clamp(20px,2.4vw,26px);letter-spacing:-.015em;line-height:1.2;}
.th-main p{margin:0 0 12px;font-size:13.5px;color:#475569;max-width:820px;}
.th-stats{display:flex;flex-wrap:wrap;gap:14px;font-size:12.5px;font-weight:700;color:var(--muted);margin-bottom:10px;}
.track-hero .progress-fill{background:var(--accent);}
.track-toolbar{display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin-bottom:14px;}
.segmented{display:inline-flex;background:#e2e8f0;padding:3px;border-radius:10px;gap:2px;}
.segmented button{border:0;background:transparent;padding:6px 14px;border-radius:8px;font-size:12.5px;font-weight:800;color:#475569;cursor:pointer;}
.segmented button.active{background:#fff;color:#0f172a;box-shadow:0 1px 3px rgba(15,23,42,.14);}
.toolbar-hint{font-size:12.5px;color:var(--muted);}

/* ---------- graph ---------- */
.graph-scroll{overflow-x:auto;background-color:#f8fafc;background-image:radial-gradient(#e2e8f0 1.1px,transparent 1.1px);background-size:22px 22px;border:1px solid var(--border);border-radius:16px;padding:16px;}
.graph-canvas{position:relative;margin:0 auto;}
.graph-svg{position:absolute;left:0;top:0;pointer-events:none;overflow:visible;}
.edge{fill:none;stroke-width:1.8;opacity:.45;transition:opacity .15s,stroke-width .15s;}
.edge.hi{opacity:1;stroke-width:2.8;}
.graph-canvas.has-hover .edge:not(.hi){opacity:.14;}
.node{position:absolute;display:flex;flex-direction:column;justify-content:space-between;text-align:left;padding:11px 13px;border-radius:12px;border:1.5px solid #e2e8f0;border-left:5px solid var(--accent);background:#fff;box-shadow:0 1px 2px rgba(15,23,42,.06),0 3px 10px rgba(15,23,42,.04);cursor:pointer;font:inherit;color:inherit;transition:transform .14s,box-shadow .14s,border-color .14s,background .14s;}
.node:hover{transform:translateY(-2px);box-shadow:0 8px 22px rgba(15,23,42,.12);border-color:#cbd5e1;border-left-color:var(--accent);z-index:2;}
.node.selected{box-shadow:0 0 0 3px color-mix(in srgb,var(--accent) 28%,transparent),0 8px 22px rgba(15,23,42,.14);border-color:var(--accent);z-index:3;}
.node-title{font-size:13px;font-weight:800;line-height:1.28;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;}
.node-meta{display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:11px;font-weight:700;color:var(--muted);}
.node-check{display:none;width:17px;height:17px;border-radius:50%;background:#16a34a;color:#fff;font-size:10.5px;align-items:center;justify-content:center;flex:0 0 auto;line-height:1;}
.node.is-complete{background:#f0fdf4;border-color:#86efac;border-left-color:#16a34a;}
.node.is-complete .node-check{display:inline-flex;}
.node.is-complete .node-count{color:#15803d;}

/* ---------- list view ---------- */
.topic-list{display:flex;flex-direction:column;gap:18px;}
.tl-step{display:flex;gap:14px;align-items:flex-start;}
.tl-step-label{flex:0 0 64px;font-size:11px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);padding-top:13px;}
.tl-rows{flex:1;display:flex;flex-direction:column;gap:8px;min-width:0;}
.topic-row{display:flex;align-items:center;gap:16px;width:100%;text-align:left;background:#fff;border:1px solid var(--border);border-left:4px solid var(--accent);border-radius:12px;padding:12px 15px;cursor:pointer;font:inherit;color:inherit;box-shadow:0 1px 2px rgba(15,23,42,.04);transition:transform .12s,box-shadow .12s;}
.topic-row:hover{transform:translateY(-1px);box-shadow:0 6px 18px rgba(15,23,42,.08);}
.topic-row.selected{border-color:var(--accent);box-shadow:0 0 0 2px color-mix(in srgb,var(--accent) 25%,transparent);}
.topic-row.is-complete{background:#f0fdf4;border-color:#86efac;border-left-color:#16a34a;}
.tr-main{flex:1;min-width:0;display:flex;flex-direction:column;gap:3px;}
.tr-title{font-size:14px;font-weight:800;letter-spacing:-.01em;}
.tr-desc{font-size:12.5px;color:#64748b;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;line-height:1.45;}
.tr-deps{font-size:11px;color:#94a3b8;font-weight:700;}
.tr-side{flex:0 0 118px;display:flex;flex-direction:column;align-items:flex-end;gap:6px;}
.tr-count{font-size:11.5px;font-weight:800;color:#475569;white-space:nowrap;}
.tr-bar{width:100%;height:5px;background:#e2e8f0;border-radius:99px;overflow:hidden;}
.tr-fill{display:block;height:100%;width:0;background:var(--accent);border-radius:99px;transition:width .3s;}

/* ---------- drawer ---------- */
.drawer-backdrop{position:fixed;inset:0;background:rgba(15,23,42,.42);backdrop-filter:blur(2px);opacity:0;pointer-events:none;transition:opacity .2s;z-index:60;}
.drawer-backdrop.open{opacity:1;pointer-events:auto;}
.drawer{position:fixed;top:0;right:0;height:100vh;width:min(520px,100vw);background:#fff;box-shadow:-12px 0 40px rgba(15,23,42,.22);transform:translateX(104%);transition:transform .22s ease;z-index:65;display:flex;flex-direction:column;}
.drawer.open{transform:none;}
.drawer-head{padding:16px 20px 14px;border-bottom:1px solid var(--border);border-top:5px solid var(--accent);flex:0 0 auto;background:linear-gradient(180deg,color-mix(in srgb,var(--accent) 6%,white),#fff);}
.drawer-head-top{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:8px;}
.drawer-track-chip{display:inline-flex;align-items:center;gap:6px;font-size:11.5px;font-weight:800;color:#475569;background:#fff;border:1px solid var(--border);padding:4px 10px;border-radius:99px;}
.icon-btn{border:0;background:#f1f5f9;width:30px;height:30px;border-radius:9px;font-size:13px;cursor:pointer;color:#475569;display:flex;align-items:center;justify-content:center;flex:0 0 auto;}
.icon-btn:hover{background:#e2e8f0;color:#0f172a;}
.drawer-head h2{margin:0 0 10px;font-size:21px;line-height:1.22;letter-spacing:-.015em;}
.drawer-progress{display:flex;align-items:center;gap:10px;}
.drawer-progress .progress-fill{background:var(--accent);}
#drawer-progress-text{font-size:12px;font-weight:800;color:var(--muted);white-space:nowrap;}
.drawer-body{flex:1;overflow-y:auto;padding:16px 20px 20px;overscroll-behavior:contain;}
.drawer-desc{margin:0 0 16px;font-size:13.5px;color:#475569;line-height:1.55;}
.drawer-section{margin-bottom:18px;}
.drawer-section-title{font-size:11.5px;font-weight:800;letter-spacing:.07em;text-transform:uppercase;color:#94a3b8;margin-bottom:8px;display:flex;align-items:center;gap:8px;}
.count-pill{background:#f1f5f9;color:#475569;border-radius:99px;padding:1px 8px;font-size:11px;letter-spacing:0;}
.chip-wrap{display:flex;flex-wrap:wrap;gap:6px;}
.chip{display:inline-flex;align-items:center;gap:5px;border:1px solid #e2e8f0;background:#fff;border-left:3px solid var(--chip);border-radius:9px;padding:5px 9px;font-size:12px;font-weight:700;color:#334155;cursor:pointer;font-family:inherit;text-align:left;line-height:1.3;}
.chip:hover{background:#f8fafc;border-color:#cbd5e1;}
.chip.cross{background:#f8fafc;}
.chip-cross{font-size:10px;color:#94a3b8;}
.gap-callout{background:#fffbeb;border:1px solid #fde68a;border-radius:11px;padding:11px 13px;font-size:12.5px;color:#78350f;margin-bottom:10px;line-height:1.5;}
.dl-list{display:flex;flex-direction:column;gap:6px;}
.dl-item{display:flex;align-items:flex-start;gap:9px;padding:9px 10px;border:1px solid var(--border);border-radius:10px;background:#fff;}
.dl-item.completed{background:#f0fdf4;border-color:#bbf7d0;}
.dl-item input[type=checkbox]{margin:3px 0 0;width:15px;height:15px;accent-color:#16a34a;flex:0 0 auto;cursor:pointer;}
.dl-main{min-width:0;flex:1;display:flex;flex-direction:column;gap:5px;}
.dl-main a{font-size:13px;font-weight:600;color:#1e293b;text-decoration:none;line-height:1.35;overflow-wrap:anywhere;}
.dl-main a:hover{color:#4f46e5;text-decoration:underline;}
.dl-item.completed .dl-main a{color:#15803d;text-decoration:line-through;text-decoration-color:#86efac;}
.dl-meta{display:flex;align-items:center;flex-wrap:wrap;gap:6px;}
.cat-chip{font-size:10.5px;font-weight:700;color:#64748b;background:#f1f5f9;border-radius:6px;padding:2px 6px;white-space:nowrap;}
.starter-list{display:flex;flex-direction:column;gap:6px;}
.starter{display:flex;align-items:center;gap:9px;padding:9px 11px;border:1px solid var(--border);border-radius:10px;text-decoration:none;background:#f8fafc;font-size:13px;font-weight:700;color:#1e293b;transition:background .12s,border-color .12s;}
.starter:hover{background:#eef2ff;border-color:#c7d2fe;color:#3730a3;}
.starter-ico{flex:0 0 auto;font-size:14px;}
.starter-title{flex:1;min-width:0;line-height:1.35;}
.starter-ext{color:#94a3b8;font-size:12px;}
.drawer-foot{flex:0 0 auto;border-top:1px solid var(--border);padding:12px 20px 14px;display:flex;flex-direction:column;gap:10px;background:#fff;}
.drawer-actions{display:flex;gap:8px;}
.btn{border:1px solid transparent;border-radius:10px;padding:9px 14px;font-size:13px;font-weight:800;cursor:pointer;font-family:inherit;transition:background .12s,box-shadow .12s,opacity .12s;}
.btn:disabled{opacity:.45;cursor:default;}
.btn-primary{background:#4f46e5;color:#fff;flex:1;}
.btn-primary:hover:not(:disabled){background:#4338ca;}
.btn-ghost{background:#fff;border-color:var(--border);color:#475569;}
.btn-ghost:hover:not(:disabled){background:#f8fafc;}
.drawer-nav{display:flex;gap:8px;}
.nav-btn{flex:1;min-width:0;border:1px solid var(--border);background:#fff;border-radius:10px;padding:8px 10px;font-size:12px;font-weight:700;color:#475569;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-family:inherit;}
.nav-btn:hover:not(:disabled){background:#f8fafc;color:#0f172a;border-color:#cbd5e1;}
.nav-btn:disabled{opacity:.4;cursor:default;}

/* ---------- shared controls ---------- */
.priority-select{padding:2px 5px;font-size:11px;font-weight:800;border-radius:6px;border:1px solid #cbd5e1;background:#fff;cursor:pointer;font-family:inherit;}
.priority-high{background:#fef2f2;border-color:#fca5a5;color:#b91c1c;}
.priority-medium{background:#fffbeb;border-color:#fcd34d;color:#b45309;}
.priority-low{background:#eff6ff;border-color:#bfdbfe;color:#1d4ed8;}
.badge-new{background:#ef4444;color:#fff;font-size:10px;padding:1px 6px;border-radius:5px;font-weight:800;letter-spacing:.04em;}

/* ---------- checklist ---------- */
#view-checklist{padding-top:22px;}
.checklist-wrap{max-width:980px;margin:0 auto;}
.chk-head{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;flex-wrap:wrap;margin-bottom:14px;}
.chk-head h1{margin:0 0 4px;font-size:26px;letter-spacing:-.015em;}
.chk-meta{font-size:13px;color:var(--muted);margin:0;}
.chk-summary{min-width:230px;flex:0 0 auto;text-align:right;}
.chk-summary-text{font-size:12.5px;font-weight:800;color:#475569;display:block;margin-bottom:5px;}
.chk-search-row{margin:0 0 16px;}
#chk-search{width:100%;padding:10px 14px;border:1px solid var(--border);border-radius:11px;font-size:13.5px;font-family:inherit;background:#fff;outline:none;box-shadow:var(--shadow);}
#chk-search:focus{border-color:#a5b4fc;box-shadow:0 0 0 3px rgba(99,102,241,.18);}
.toc{display:flex;flex-wrap:wrap;gap:7px;margin-bottom:22px;}
.toc-chip{display:inline-flex;align-items:center;gap:6px;background:#fff;border:1px solid var(--border);border-radius:99px;padding:5px 11px;font-size:12px;font-weight:700;color:#334155;text-decoration:none;}
.toc-chip:hover{border-color:#a5b4fc;color:#3730a3;background:#eef2ff;}
.toc-count{font-size:10.5px;font-weight:800;color:#64748b;background:#f1f5f9;border-radius:99px;padding:1px 6px;}
.toc-chip:hover .toc-count{background:#e0e7ff;color:#4338ca;}
.toc-empty{font-size:12px;color:#94a3b8;align-self:center;font-style:italic;}
.category{margin-bottom:26px;background:#fff;border:1px solid var(--border);border-radius:16px;padding:16px 18px 12px;box-shadow:var(--shadow);scroll-margin-top:82px;}
.cat-head{display:flex;align-items:center;justify-content:space-between;gap:14px;margin:0 0 10px;font-size:16px;letter-spacing:-.01em;}
.cat-progress{display:flex;align-items:center;gap:9px;flex:0 0 190px;}
.cat-count{font-size:11.5px;font-weight:800;color:var(--muted);white-space:nowrap;min-width:46px;text-align:right;}
.link-list{list-style:none;padding:0;margin:0;display:flex;flex-direction:column;gap:1px;}
.link-item{display:flex;align-items:center;gap:9px;padding:7px 8px;border-radius:9px;flex-wrap:wrap;}
.link-item:hover{background:#f8fafc;}
.link-item input[type=checkbox]{width:15px;height:15px;accent-color:#16a34a;flex:0 0 auto;cursor:pointer;margin:0;order:1;}
.link-item a{text-decoration:none;color:#334155;flex:1;min-width:200px;font-size:13.5px;font-weight:500;overflow-wrap:anywhere;line-height:1.4;order:2;}
.link-item a:hover{color:#4f46e5;text-decoration:underline;}
.link-item a.visited{color:#475569;}
.link-item.completed a{color:#16a34a;text-decoration:line-through;text-decoration-color:#86efac;}
.link-meta{display:flex;gap:6px;align-items:center;flex-shrink:0;order:3;margin-left:auto;}
.status{text-align:center;margin-top:24px;padding:14px;background:#fff;border:1px solid var(--border);border-radius:14px;box-shadow:var(--shadow);font-size:13px;font-weight:700;color:#475569;}
.status .progress-bar{height:10px;margin-top:8px;}
.niche{margin-top:26px;background:#fff;border:1px solid var(--border);border-radius:16px;padding:16px 18px;box-shadow:var(--shadow);}
.niche h3{margin:0 0 4px;font-size:15px;}
.niche p{margin:0 0 10px;font-size:12.5px;color:var(--muted);}
.niche ul{list-style:none;padding:0;margin:0;display:flex;flex-wrap:wrap;gap:7px;}
.niche a{display:inline-block;font-size:12px;font-weight:700;color:#475569;text-decoration:none;background:#f8fafc;border:1px solid var(--border);border-radius:99px;padding:5px 11px;}
.niche a:hover{border-color:#a5b4fc;color:#3730a3;background:#eef2ff;}

/* ---------- projects tab ---------- */
#view-projects{padding-top:26px;}
#projects-wrap{max-width:1180px;margin:0 auto;}
.projects-hero{background:linear-gradient(135deg,#faf5ff 0%,#fdf2f8 48%,#fff7ed 100%);border:1px solid #f3e8ff;border-radius:22px;padding:30px 34px;margin-bottom:24px;}
.ph-eyebrow{display:inline-block;font-size:11.5px;font-weight:800;letter-spacing:.09em;text-transform:uppercase;color:#7e22ce;background:#fff;border:1px solid #e9d5ff;padding:4px 11px;border-radius:99px;margin-bottom:12px;}
.projects-hero h1{font-size:clamp(26px,4vw,40px);line-height:1.12;letter-spacing:-.025em;margin:0 0 10px;max-width:820px;}
.ph-sub{font-size:15px;color:#475569;max-width:830px;margin:0 0 20px;line-height:1.55;}
.ph-stats{display:flex;flex-wrap:wrap;gap:10px;}
.ph-stat{background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:10px 16px;display:flex;flex-direction:column;min-width:104px;}
.ph-stat strong{font-size:22px;line-height:1.15;}
.ph-stat span{font-size:12px;color:var(--muted);font-weight:600;}
.projects-toolbar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:16px;}
.proj-filters{display:flex;flex-wrap:wrap;gap:6px;flex:1;min-width:0;}
.pf-chip{display:inline-flex;align-items:center;gap:5px;border:1px solid var(--border);background:#fff;border-radius:99px;padding:5px 10px;font-size:12px;font-weight:700;color:#475569;cursor:pointer;font-family:inherit;line-height:1.3;transition:border-color .12s,background .12s,color .12s;}
.pf-chip:hover{border-color:#c4b5fd;color:#1e293b;}
.pf-chip.active{background:#0f172a;border-color:#0f172a;color:#fff;}
.pf-count{font-size:10.5px;background:#f1f5f9;color:#64748b;border-radius:99px;padding:1px 6px;font-weight:800;}
.pf-chip.active .pf-count{background:rgba(255,255,255,.18);color:#fff;}
.proj-toggle{display:flex;align-items:center;gap:6px;font-size:12.5px;font-weight:700;color:#475569;cursor:pointer;white-space:nowrap;background:#fff;border:1px solid var(--border);border-radius:99px;padding:5px 11px;}
.proj-toggle input{width:14px;height:14px;accent-color:#4f46e5;cursor:pointer;margin:0;}
.proj-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:14px;}
.proj-hidden{display:none !important;}
.proj-empty{margin:6px 0 4px;padding:28px 18px;text-align:center;background:#fff;border:1px dashed #cbd5e1;border-radius:16px;color:#64748b;font-size:13.5px;font-weight:600;}
.project-card{display:flex;flex-direction:column;gap:9px;text-align:left;background:#fff;border:1px solid var(--border);border-radius:16px;padding:15px 15px 13px 17px;cursor:pointer;font:inherit;color:inherit;box-shadow:var(--shadow);transition:transform .15s,box-shadow .15s,border-color .15s;position:relative;overflow:hidden;scroll-margin-top:86px;}
.project-card::before{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:var(--accent);}
.project-card:hover{transform:translateY(-3px);box-shadow:0 10px 26px rgba(15,23,42,.10);border-color:#cbd5e1;}
.project-card:focus-visible{outline:2px solid var(--accent);outline-offset:2px;}
.project-card.is-shipped{background:#f8fffb;border-color:#bbf7d0;}
.project-card.is-shipped::before{background:#16a34a;}
.proj-card-top{display:flex;align-items:flex-start;gap:11px;}
.pc-icon{width:40px;height:40px;border-radius:11px;background:color-mix(in srgb,var(--accent) 13%,white);display:flex;align-items:center;justify-content:center;font-size:21px;flex:0 0 auto;}
.pc-title-wrap{flex:1;min-width:0;display:flex;flex-direction:column;gap:4px;}
.pc-pills{display:flex;flex-wrap:wrap;gap:5px;}
.pc-pill{font-size:10px;font-weight:800;letter-spacing:.04em;text-transform:uppercase;padding:2px 7px;border-radius:99px;background:#f1f5f9;color:#64748b;line-height:1.4;white-space:nowrap;}
.pc-pill.pc-cat{background:color-mix(in srgb,var(--accent) 12%,white);color:var(--accent);}
.pc-pill.pc-new{background:#fef3c7;color:#92400e;}
.pc-pill.diff-Starter{background:#ecfdf5;color:#047857;}
.pc-pill.diff-Intermediate{background:#fffbeb;color:#b45309;}
.pc-pill.diff-Advanced{background:#fef2f2;color:#b91c1c;}
.pc-title{margin:0;font-size:15px;line-height:1.28;letter-spacing:-.01em;font-weight:800;color:#0f172a;}
.pc-tagline{margin:0;font-size:12.5px;color:#475569;line-height:1.5;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;flex:1;}
.pc-repo-row{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:1px;}
.pc-repo-tag{font-size:11.5px;font-weight:700;color:#64748b;display:inline-flex;align-items:center;gap:4px;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}
.pc-repo-tag.pc-repo-new-tag{color:#92400e;}
.pc-steps-tag{font-size:11px;font-weight:800;color:#94a3b8;white-space:nowrap;}
.pc-progress{display:flex;align-items:center;gap:9px;}
.pc-progress .progress-bar{height:6px;}
.pc-progress .progress-fill{background:var(--accent);}
.project-card.is-shipped .pc-progress .progress-fill{background:#16a34a;}
.pc-count{font-size:11px;font-weight:800;color:var(--muted);white-space:nowrap;}
.pc-card-foot{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-top:1px;}
.pc-status{font-size:10.5px;font-weight:800;padding:3px 8px;border-radius:99px;background:#f1f5f9;color:#64748b;white-space:nowrap;}
.project-card[data-status="progress"] .pc-status{background:#eff6ff;color:#1d4ed8;}
.project-card[data-status="shipped"] .pc-status{background:#dcfce7;color:#15803d;}
.pc-open{font-size:12px;font-weight:800;color:var(--accent);display:inline-flex;align-items:center;gap:4px;}
.pc-open .arrow{transition:transform .15s;display:inline-block;}
.project-card:hover .pc-open .arrow{transform:translateX(3px);}

/* project detail */
#project-detail{max-width:1040px;margin:0 auto;}
.project-hero{display:flex;gap:16px;background:#fff;border:1px solid var(--border);border-radius:18px;padding:20px 22px 18px 24px;box-shadow:var(--shadow);position:relative;overflow:hidden;margin-bottom:14px;}
.project-hero::before{content:"";position:absolute;left:0;top:0;bottom:0;width:5px;background:var(--accent);}
.pd-icon{width:54px;height:54px;border-radius:14px;background:color-mix(in srgb,var(--accent) 14%,white);display:flex;align-items:center;justify-content:center;font-size:27px;flex:0 0 auto;}
.pd-main{flex:1;min-width:0;}
.pd-main h1{margin:5px 0 6px;font-size:clamp(20px,2.4vw,26px);letter-spacing:-.015em;line-height:1.2;}
.pd-tagline{margin:0 0 12px;font-size:13.5px;color:#475569;max-width:800px;line-height:1.5;}
.pd-brief{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:0 0 13px;}
.pd-brief-box{background:#f8fafc;border:1px solid #eef2f7;border-radius:11px;padding:9px 12px;font-size:12.5px;color:#475569;line-height:1.52;}
.pd-brief-box strong{color:#334155;}
.pd-progress-row{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:11px;}
.pd-progress-row .progress-bar{flex:1;min-width:160px;height:8px;}
.pd-progress-row .progress-fill{background:var(--accent);}
.pd-progress-row .pc-status{font-size:11px;padding:3px 9px;}
.pd-progress-row .pc-count{font-size:12px;}
.pd-actions{display:flex;gap:8px;flex-wrap:wrap;align-items:center;}
.pd-actions .btn{padding:7px 13px;font-size:12.5px;flex:0 0 auto;}
.pd-foot-hint{font-size:11.5px;color:#94a3b8;font-weight:600;margin-left:auto;}
.pd-meta{display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding:12px 0 0;margin-top:12px;border-top:1px solid #f1f5f9;}
.pc-repo{display:inline-flex;align-items:center;gap:5px;font-size:12px;font-weight:800;color:#1e293b;text-decoration:none;background:#f1f5f9;border:1px solid #e2e8f0;border-radius:8px;padding:5px 9px;}
.pc-repo:hover{border-color:#c4b5fd;color:#4f46e5;background:#faf5ff;}
.pc-repo.pc-repo-new{background:#fffbeb;border-color:#fde68a;color:#92400e;}
.pc-repo.pc-repo-new:hover{border-color:#f59e0b;background:#fef3c7;color:#78350f;}
.pc-meta-label{font-size:11px;font-weight:800;color:#94a3b8;text-transform:uppercase;letter-spacing:.05em;margin-left:2px;}
.pd-meta .chip{font-size:11.5px;padding:4px 8px;border-left-width:3px;}
.pd-steps{background:#fff;border:1px solid var(--border);border-radius:16px;padding:16px 18px 14px;box-shadow:var(--shadow);}
.pd-phase{margin-bottom:14px;}
.pd-phase:last-child{margin-bottom:0;}
.pd-phase-title{display:flex;align-items:center;gap:7px;font-size:11px;font-weight:800;letter-spacing:.08em;text-transform:uppercase;color:#64748b;margin-bottom:7px;}
.pd-phase-title::before{content:"";width:7px;height:7px;border-radius:50%;background:var(--accent);display:inline-block;}
.pd-steps-grid{display:grid;grid-template-columns:1fr 1fr;gap:6px;}
.proj-step{display:flex;align-items:flex-start;gap:9px;padding:8px 10px;border:1px solid #eef2f7;border-radius:10px;background:#fff;cursor:pointer;transition:background .12s,border-color .12s;min-width:0;}
.proj-step:hover{background:#f8fafc;border-color:#e2e8f0;}
.proj-step input[type=checkbox]{margin:2px 0 0;width:15px;height:15px;accent-color:var(--accent);flex:0 0 auto;cursor:pointer;}
.ps-body{display:flex;flex-direction:column;gap:2px;min-width:0;}
.ps-text{font-size:12.5px;font-weight:600;color:#1e293b;line-height:1.45;}
.ps-detail{font-size:11.5px;color:#94a3b8;line-height:1.45;}
.proj-step.is-done{background:#f6fef9;border-color:#c8f0d8;}
.proj-step.is-done .ps-text{color:#15803d;text-decoration:line-through;text-decoration-color:#86efac;}
.proj-step.is-done .ps-detail{color:#4ade80;text-decoration:line-through;text-decoration-color:#bbf7d0;}
.pd-links{display:flex;align-items:center;flex-wrap:wrap;gap:6px;margin-top:14px;padding-top:12px;border-top:1px solid #f1f5f9;}
.pc-link{font-size:11.5px;font-weight:700;color:#475569;text-decoration:none;background:#f8fafc;border:1px solid var(--border);border-radius:99px;padding:4px 10px;}
.pc-link:hover{border-color:#a5b4fc;color:#3730a3;background:#eef2ff;}
.pd-nav{display:flex;gap:10px;margin-top:14px;}
.pd-nav-btn{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px;border:1px solid var(--border);background:#fff;border-radius:12px;padding:9px 13px;text-align:left;cursor:pointer;font:inherit;color:#475569;box-shadow:var(--shadow);}
.pd-nav-btn:hover{border-color:#c7d2fe;background:#f8fafc;color:#0f172a;}
.pd-nav-btn.next{text-align:right;}
.pd-nav-label{font-size:10.5px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:#94a3b8;}
.pd-nav-title{font-size:12.5px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}

/* release ritual */
.ritual-card{margin-top:22px;background:#fff;border:1px solid var(--border);border-radius:16px;padding:16px 18px 14px;box-shadow:var(--shadow);scroll-margin-top:86px;}
.ritual-head{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;flex-wrap:wrap;margin-bottom:12px;}
.ritual-head h2{margin:0 0 3px;font-size:16px;letter-spacing:-.015em;}
.ritual-head p{margin:0;font-size:12px;color:#64748b;max-width:660px;line-height:1.45;}
.ritual-progress{flex:0 0 190px;display:flex;flex-direction:column;gap:5px;align-items:flex-end;}
.ritual-progress .progress-bar{width:100%;height:6px;}
.ritual-progress .progress-fill{background:#16a34a;}
.ritual-count{font-size:11.5px;font-weight:800;color:var(--muted);}
.ritual-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:5px 10px;}
.ritual-item{display:flex;align-items:flex-start;gap:8px;padding:6px 9px;border:1px solid #eef2f7;border-radius:9px;cursor:pointer;font-size:12px;font-weight:600;color:#1e293b;line-height:1.42;}
.ritual-item:hover{background:#f8fafc;}
.ritual-item input{width:14px;height:14px;margin:2px 0 0;accent-color:#16a34a;flex:0 0 auto;cursor:pointer;}
.ritual-item.is-done{background:#f0fdf4;border-color:#bbf7d0;}
.ritual-item.is-done span{color:#15803d;text-decoration:line-through;text-decoration-color:#86efac;}
.ritual-foot{display:flex;gap:8px;margin-top:10px;flex-wrap:wrap;}
.ritual-foot .btn{padding:6px 12px;font-size:12px;flex:0 0 auto;}

/* ---------- responsive ---------- */
@media (max-width:900px){
  #roadmap-track{flex-direction:column;}
  #roadmap-sidebar{width:100%;flex:0 0 auto;position:static;max-height:none;flex-direction:row;overflow-x:auto;padding:8px;gap:6px;align-items:stretch;}
  .side-title{display:none;}
  .side-item{flex:0 0 auto;width:auto;padding:7px 10px;background:#f8fafc;border:1px solid var(--border);border-radius:10px;gap:7px;}
  .side-item.active{background:#eef2ff;border-color:#c7d2fe;}
  .side-main{flex-direction:row;align-items:center;gap:7px;}
  .side-name{white-space:nowrap;font-size:12px;}
  .side-bar{display:none;}
  .tl-step{flex-direction:column;gap:6px;}
  .tl-step-label{padding-top:0;flex:0 0 auto;}
  .pd-brief{grid-template-columns:1fr;}
  .ritual-progress{flex:1 1 100%;align-items:flex-start;}
}
@media (max-width:700px){
  .topbar{padding:9px 12px;gap:10px;flex-wrap:wrap;}
  .brand-sub{display:none;}
  .global-progress{min-width:120px;margin-left:auto;}
  .tabs{margin-left:0;order:3;width:100%;justify-content:center;}
  .view{padding:16px 12px 50px;}
  .overview-hero{padding:22px 18px;border-radius:16px;}
  .graph-scroll{padding:10px;}
  .topic-row{flex-direction:column;align-items:stretch;gap:8px;}
  .tr-side{flex:none;flex-direction:row;align-items:center;justify-content:space-between;}
  .tr-bar{width:120px;}
  .cat-head{flex-direction:column;align-items:stretch;gap:8px;}
  .cat-progress{flex:none;}
  .drawer-head h2{font-size:18px;}
  .projects-hero{padding:22px 18px;border-radius:16px;}
  .proj-grid{grid-template-columns:1fr;}
  .proj-filters{flex-wrap:nowrap;overflow-x:auto;padding-bottom:3px;width:100%;}
  .pf-chip{flex:0 0 auto;}
  .project-card{padding:14px 13px 12px 15px;}
  .project-hero{padding:16px 15px 14px;flex-wrap:wrap;gap:12px;}
  .pd-icon{width:44px;height:44px;font-size:22px;}
  .pd-brief{grid-template-columns:1fr;}
  .pd-steps-grid{grid-template-columns:1fr;}
  .pd-steps{padding:13px 12px 12px;}
  .pd-foot-hint{margin-left:0;width:100%;}
  .pd-nav{flex-direction:column;}
  .ritual-grid{grid-template-columns:1fr;}
}
"""

JS = r"""
(function () {
  'use strict';

  var DATA = JSON.parse(document.getElementById('roadmap-data').textContent);
  var TOPICS = {};
  var TRACKS = {};
  var TRACK_TOPICS = {};
  DATA.topics.forEach(function (t) { TOPICS[t.id] = t; });
  DATA.tracks.forEach(function (tr) { TRACKS[tr.id] = tr; });
  DATA.tracks.forEach(function (tr) {
    TRACK_TOPICS[tr.id] = DATA.topics.filter(function (t) { return t.track === tr.id; });
  });

  var PROJECTS = {};
  var PROJECT_CATS = {};
  (DATA.projects || []).forEach(function (p) { PROJECTS[p.id] = p; });
  (DATA.projectCategories || []).forEach(function (c) { PROJECT_CATS[c.id] = c; });

  var DONE_PREFIX = 'bookmark_';
  var PRIO_PREFIX = 'priority_';
  var DEFAULT_VIEW = window.innerWidth < 760 ? 'list' : 'graph';
  var viewMode = DEFAULT_VIEW;
  try {
    var savedMode = localStorage.getItem('roadmap_view_mode');
    if (savedMode === 'graph' || savedMode === 'list') viewMode = savedMode;
  } catch (e) {}

  var state = { tab: 'roadmap', trackId: null, topicId: null, drawerOpen: false, projectId: null, projectCat: 'all', hideShipped: false };
  var CAT_URLS = {};

  // ---------------------------------------------------------------- helpers
  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function isDone(url) {
    try { return localStorage.getItem(DONE_PREFIX + url) === 'true'; } catch (e) { return false; }
  }
  function getPrio(url, fallback) {
    try { return localStorage.getItem(PRIO_PREFIX + url) || fallback || 'Low'; } catch (e) { return fallback || 'Low'; }
  }
  function writeDone(url, val) {
    try { localStorage.setItem(DONE_PREFIX + url, val ? 'true' : 'false'); } catch (e) {}
  }
  function writePrio(url, val) {
    try { localStorage.setItem(PRIO_PREFIX + url, val); } catch (e) {}
  }
  function projectStepDone(key) {
    try { return localStorage.getItem(key) === 'true'; } catch (e) { return false; }
  }
  function writeProjectStep(key, val) {
    try { localStorage.setItem(key, val ? 'true' : 'false'); } catch (e) {}
  }
  function projectStats(p) {
    var d = 0;
    p.steps.forEach(function (_, i) { if (projectStepDone('project_' + p.id + '_' + i)) d++; });
    return { done: d, total: p.steps.length, pct: p.steps.length ? Math.round(d * 100 / p.steps.length) : 0 };
  }
  function projectStatusFor(st) {
    if (!st.total || st.done === 0) return 'idle';
    if (st.done === st.total) return 'shipped';
    return 'progress';
  }
  function uniqueUrls(topics) {
    var s = new Set();
    topics.forEach(function (t) { (t.links || []).forEach(function (u) { s.add(u); }); });
    return Array.from(s);
  }
  function statsForUrls(urls) {
    var d = 0;
    urls.forEach(function (u) { if (isDone(u)) d++; });
    return { done: d, total: urls.length, pct: urls.length ? Math.round(d * 100 / urls.length) : 0 };
  }
  function topicStats(t) { return statsForUrls(t ? t.links : []); }
  function trackStats(trackId) { return statsForUrls(uniqueUrls(TRACK_TOPICS[trackId] || [])); }
  function overallStats() { return statsForUrls(Object.keys(DATA.bookmarks)); }
  function setText(id, text) { var el = document.getElementById(id); if (el) el.textContent = text; }
  function byAttr(attr, val) {
    return document.querySelectorAll('[' + attr + '="' + val + '"]');
  }

  // ---------------------------------------------------------------- progress
  function updateAllProgress() {
    var ov = overallStats();
    setText('gp-done', ov.done);
    setText('gp-total', ov.total);
    var gpFill = document.getElementById('gp-fill');
    if (gpFill) gpFill.style.width = ov.pct + '%';
    setText('chk-done-text', ov.done + ' / ' + ov.total + ' completed');
    setText('completed-count', ov.done);
    document.querySelectorAll('[data-progress="overall"]').forEach(function (el) { el.style.width = ov.pct + '%'; });
    document.querySelectorAll('[data-overall-done]').forEach(function (el) { el.textContent = ov.done; });

    Object.keys(CAT_URLS).forEach(function (cat) {
      var st = statsForUrls(CAT_URLS[cat]);
      document.querySelectorAll('[data-progress-cat]').forEach(function (el) {
        if (el.dataset.progressCat === cat) el.style.width = st.pct + '%';
      });
      document.querySelectorAll('[data-cat-count]').forEach(function (el) {
        if (el.dataset.catCount === cat) el.textContent = st.done + ' / ' + st.total;
      });
    });

    DATA.tracks.forEach(function (tr) {
      var st = trackStats(tr.id);
      byAttr('data-track-fill', tr.id).forEach(function (el) { el.style.width = st.pct + '%'; });
      byAttr('data-track-text', tr.id).forEach(function (el) { el.textContent = st.done + ' / ' + st.total + ' done'; });
    });

    DATA.topics.forEach(function (t) {
      var st = topicStats(t);
      var total = st.total;
      byAttr('data-topic-fill', t.id).forEach(function (el) { el.style.width = st.pct + '%'; });
      byAttr('data-topic-count', t.id).forEach(function (el) {
        el.textContent = total ? (st.done + '/' + total + ' done') : 'Curated starters';
      });
      byAttr('data-node-topic', t.id).forEach(function (el) {
        el.classList.toggle('is-complete', total > 0 && st.done === total);
        el.classList.toggle('is-progress', st.done > 0 && st.done < total);
      });
      byAttr('data-topic-text', t.id).forEach(function (el) {
        el.textContent = total ? (st.done + ' / ' + total + ' read') : 'No bookmarks yet';
      });
    });

    if (state.drawerOpen && state.topicId) updateDrawerProgress();
    updateProjectProgress();
  }

  function updateProjectProgress() {
    if (!DATA.projects) return;
    var totalTasks = 0, doneTasks = 0, shipped = 0;
    DATA.projects.forEach(function (p) {
      var st = projectStats(p);
      totalTasks += st.total;
      doneTasks += st.done;
      var status = projectStatusFor(st);
      if (status === 'shipped') shipped++;
      byAttr('data-project-fill', p.id).forEach(function (el) { el.style.width = st.pct + '%'; });
      byAttr('data-project-count', p.id).forEach(function (el) { el.textContent = st.done + ' / ' + st.total + ' steps'; });
      byAttr('data-project-status', p.id).forEach(function (el) {
        el.textContent = status === 'shipped' ? 'Shipped \u2713' : status === 'progress' ? 'In progress' : 'Not started';
      });
      var card = document.getElementById('project-' + p.id);
      if (card) {
        card.classList.toggle('is-shipped', status === 'shipped');
        card.dataset.status = status;
      }
      var detail = document.getElementById('project-detail');
      if (detail && !detail.hidden && state.projectId === p.id) {
        var doneBtn = detail.querySelector('[data-project-action="complete"]');
        if (doneBtn) doneBtn.disabled = (st.done === st.total);
        var resetBtn = detail.querySelector('[data-project-action="reset"]');
        if (resetBtn) resetBtn.disabled = (st.done === 0);
      }
    });
    byAttr('data-proj-stat', 'done').forEach(function (el) { el.textContent = doneTasks; });
    byAttr('data-proj-stat', 'total').forEach(function (el) { el.textContent = totalTasks; });
    byAttr('data-proj-stat', 'shipped').forEach(function (el) { el.textContent = shipped; });
    byAttr('data-proj-stat', 'projects').forEach(function (el) { el.textContent = DATA.projects.length; });

    document.querySelectorAll('.proj-step, .ritual-item').forEach(function (el) {
      var key = el.dataset.key;
      var done = projectStepDone(key);
      el.classList.toggle('is-done', done);
      var cb = el.querySelector('input.project-check');
      if (cb) cb.checked = done;
    });

    var ritual = DATA.releaseRitual || [];
    var rDone = 0;
    ritual.forEach(function (_, i) { if (projectStepDone('project_ritual_' + i)) rDone++; });
    document.querySelectorAll('[data-ritual-fill]').forEach(function (el) {
      el.style.width = (ritual.length ? Math.round(rDone * 100 / ritual.length) : 0) + '%';
    });
    document.querySelectorAll('[data-ritual-count]').forEach(function (el) {
      el.textContent = rDone + ' / ' + ritual.length + ' checks';
    });
    var rComplete = document.querySelector('[data-project-action="ritual-complete"]');
    if (rComplete) rComplete.disabled = rDone === ritual.length;
    var rReset = document.querySelector('[data-project-action="ritual-reset"]');
    if (rReset) rReset.disabled = rDone === 0;

    applyProjectFilters();
  }

  function updateDrawerProgress() {
    var t = TOPICS[state.topicId];
    if (!t) return;
    var st = topicStats(t);
    document.querySelectorAll('[data-drawer-topic-fill]').forEach(function (el) { el.style.width = st.pct + '%'; });
    setText('drawer-progress-text', st.total ? (st.done + ' / ' + st.total + ' read') : 'No bookmarks yet');
    var btn = document.getElementById('drawer-complete-btn');
    if (btn) {
      if (!st.total) { btn.disabled = true; btn.textContent = 'No bookmarks to mark'; }
      else if (st.done === st.total) { btn.disabled = true; btn.textContent = 'All read \u2713'; }
      else { btn.disabled = false; btn.textContent = 'Mark all read (' + st.total + ')'; }
    }
    var resetBtn = document.getElementById('drawer-reset-btn');
    if (resetBtn) resetBtn.disabled = !(st.done > 0);
  }

  function applyChecklistEl(el) {
    var url = el.dataset.url;
    var done = isDone(url);
    el.classList.toggle('completed', done);
    var cb = el.querySelector('input[type="checkbox"]');
    if (cb) cb.checked = done;
    var sel = el.querySelector('select.priority-select');
    if (sel) {
      var p = getPrio(url, sel.dataset.default);
      sel.value = p;
      sel.className = 'priority-select priority-' + p.toLowerCase();
    }
  }
  function syncChecklistItems() {
    document.querySelectorAll('.link-item').forEach(applyChecklistEl);
  }
  function syncDrawerItems() {
    document.querySelectorAll('#drawer .dl-item').forEach(applyChecklistEl);
  }
  function afterStateChange() {
    syncChecklistItems();
    syncDrawerItems();
    updateAllProgress();
  }

  // ---------------------------------------------------------------- overview
  function trackCardHtml(tr) {
    var topics = TRACK_TOPICS[tr.id];
    var urls = uniqueUrls(topics);
    return '<button class="track-card" data-goto-track="' + tr.id + '" style="--accent:' + tr.color + '">' +
      '<div class="tc-top"><span class="tc-icon">' + esc(tr.icon) + '</span>' +
      '<div class="tc-title-wrap"><span class="tc-title">' + esc(tr.name) + '</span>' +
      '<span class="tc-counts">' + topics.length + ' topics \u00b7 ' + urls.length + ' bookmarks</span></div></div>' +
      '<p class="tc-desc">' + esc(tr.desc) + '</p>' +
      '<div class="tc-progress"><div class="progress-bar"><span class="progress-fill" data-track-fill="' + tr.id + '"></span></div>' +
      '<span class="tc-progress-text" data-track-text="' + tr.id + '"></span></div>' +
      '<span class="tc-open">Open track <span class="arrow">\u2192</span></span>' +
      '</button>';
  }

  function renderOverview() {
    var wrap = document.getElementById('roadmap-overview');
    var topicCount = DATA.topics.length;
    var trackCount = DATA.tracks.length;
    var total = DATA.totalBookmarks;
    wrap.innerHTML =
      '<div class="overview-hero">' +
        '<div class="oh-eyebrow">AI Learning Roadmap</div>' +
        '<h1>From ML foundations to frontier AI systems</h1>' +
        '<p class="oh-sub">A guided, dependency-ordered map of ' + topicCount + ' topics across ' + trackCount +
        ' tracks \u2014 wired to your own ' + total + ' bookmarks. Click any topic to see matched reading, fill gaps with curated starters, and track what you\u2019ve finished.</p>' +
        '<div class="oh-stats">' +
          '<div class="oh-stat"><strong>' + total + '</strong><span>bookmarks mapped</span></div>' +
          '<div class="oh-stat"><strong>' + topicCount + '</strong><span>topics</span></div>' +
          '<div class="oh-stat"><strong>' + trackCount + '</strong><span>tracks</span></div>' +
          '<div class="oh-stat"><strong data-overall-done>0</strong><span>completed</span></div>' +
        '</div>' +
      '</div>' +
      '<div class="overview-head"><h2>Choose a track</h2><span>Follow the graph left to right \u2014 arrows show prerequisites. Switch to list view anytime.</span></div>' +
      '<div class="track-grid">' + DATA.tracks.map(trackCardHtml).join('') + '</div>' +
      '<div class="overview-foot">Tip: your progress, priorities and checks are shared with the ' +
      '<button class="link-btn" data-tab="checklist">Checklist</button> tab; the ' +
      '<button class="link-btn" data-tab="projects">Projects</button> tab tracks your build-in-public portfolio. Everything is saved in this browser.</div>';
  }

  // ---------------------------------------------------------------- projects
  function projectRepoLinkHtml(p) {
    var r = p.repo || {};
    if (r.new) {
      var href = 'https://github.com/new?name=' + encodeURIComponent(r.name);
      return '<a class="pc-repo pc-repo-new" href="' + esc(href) + '" target="_blank" rel="noopener" title="Create this as a new GitHub repo with the name pre-filled">\uff0b New repo \u00b7 ' + esc(r.name) + ' \u2197</a>';
    }
    return '<a class="pc-repo" href="' + esc(r.url) + '" target="_blank" rel="noopener">\u2325 Repo \u00b7 ' + esc(r.name) + ' \u2197</a>';
  }

  function projectCardHtml(p) {
    var cat = PROJECT_CATS[p.cat] || { name: p.cat, icon: '\ud83d\udcc1', color: p.color || '#6366f1' };
    var color = p.color || cat.color || '#6366f1';
    var isNew = !!(p.repo && p.repo.new);
    return '<button class="project-card" id="project-' + p.id + '" data-open-project="' + p.id + '" data-project-cat="' + p.cat + '" data-status="idle" style="--accent:' + color + '">' +
      '<div class="proj-card-top">' +
        '<span class="pc-icon">' + esc(p.icon) + '</span>' +
        '<div class="pc-title-wrap">' +
          '<div class="pc-pills">' +
            '<span class="pc-pill pc-cat">' + esc(cat.icon) + ' ' + esc(cat.name) + '</span>' +
            (isNew ? '<span class="pc-pill pc-new">New repo</span>' : '') +
            '<span class="pc-pill diff-' + esc(p.difficulty) + '">' + esc(p.difficulty) + '</span>' +
            '<span class="pc-pill">' + esc(p.effort) + '</span>' +
          '</div>' +
          '<span class="pc-title">' + esc(p.title) + '</span>' +
        '</div>' +
      '</div>' +
      '<p class="pc-tagline">' + esc(p.tagline) + '</p>' +
      '<div class="pc-repo-row">' +
        '<span class="pc-repo-tag' + (isNew ? ' pc-repo-new-tag' : '') + '">' + (isNew ? '\uff0b new repo \u00b7 ' : '\u2325 ') + esc(p.repo.name) + '</span>' +
        '<span class="pc-steps-tag">' + p.steps.length + ' steps</span>' +
      '</div>' +
      '<div class="pc-progress"><div class="progress-bar"><span class="progress-fill" data-project-fill="' + p.id + '"></span></div>' +
        '<span class="pc-count" data-project-count="' + p.id + '">0 / ' + p.steps.length + '</span></div>' +
      '<div class="pc-card-foot"><span class="pc-status" data-project-status="' + p.id + '">Not started</span>' +
        '<span class="pc-open">Open project <span class="arrow">\u2192</span></span></div>' +
      '</button>';
  }

  function projectDetailHtml(p) {
    var cat = PROJECT_CATS[p.cat] || { name: p.cat, icon: '\ud83d\udcc1', color: p.color || '#6366f1' };
    var color = p.color || cat.color || '#6366f1';
    var isNew = !!(p.repo && p.repo.new);
    var groups = [];
    p.steps.forEach(function (step, idx) {
      var phase = step.phase || 'Steps';
      var g = null;
      groups.forEach(function (x) { if (x.phase === phase) g = x; });
      if (!g) { g = { phase: phase, items: [] }; groups.push(g); }
      g.items.push({ step: step, idx: idx });
    });
    var stepsHtml = groups.map(function (g) {
      return '<div class="pd-phase"><div class="pd-phase-title">' + esc(g.phase) + '</div><div class="pd-steps-grid">' +
        g.items.map(function (it) {
          var key = 'project_' + p.id + '_' + it.idx;
          return '<label class="proj-step" data-key="' + key + '">' +
            '<input type="checkbox" class="project-check" data-key="' + key + '">' +
            '<span class="ps-body"><span class="ps-text">' + esc(it.step.text) + '</span>' +
            (it.step.detail ? '<span class="ps-detail">' + esc(it.step.detail) + '</span>' : '') +
            '</span></label>';
        }).join('') +
      '</div></div>';
    }).join('');
    var topicsHtml = (p.topics || []).map(function (tid) { return chipHtml(tid, false); }).join('');
    var linksHtml = (p.links || []).map(function (l) {
      return '<a class="pc-link" href="' + esc(l[1]) + '" target="_blank" rel="noopener">' + esc(l[0]) + ' \u2197</a>';
    }).join('');
    var idx = DATA.projects.findIndex(function (x) { return x.id === p.id; });
    var prev = idx > 0 ? DATA.projects[idx - 1] : null;
    var next = idx >= 0 && idx < DATA.projects.length - 1 ? DATA.projects[idx + 1] : null;
    var navHtml = '<div class="pd-nav">' +
      (prev
        ? '<button class="pd-nav-btn prev" data-open-project="' + prev.id + '"><span class="pd-nav-label">\u2190 Previous project</span><span class="pd-nav-title">' + esc(prev.title) + '</span></button>'
        : '<span style="flex:1"></span>') +
      (next
        ? '<button class="pd-nav-btn next" data-open-project="' + next.id + '"><span class="pd-nav-label">Next project \u2192</span><span class="pd-nav-title">' + esc(next.title) + '</span></button>'
        : '<span style="flex:1"></span>') +
      '</div>';
    return '<button class="back-link" data-action="projects-overview">\u2190 All projects</button>' +
      '<div class="project-hero" style="--accent:' + color + '">' +
        '<div class="pd-icon">' + esc(p.icon) + '</div>' +
        '<div class="pd-main">' +
          '<div class="pc-pills">' +
            '<span class="pc-pill pc-cat">' + esc(cat.icon) + ' ' + esc(cat.name) + '</span>' +
            (isNew ? '<span class="pc-pill pc-new">New repo</span>' : '<span class="pc-pill">Extends existing repo</span>') +
            '<span class="pc-pill diff-' + esc(p.difficulty) + '">' + esc(p.difficulty) + '</span>' +
            '<span class="pc-pill">' + esc(p.effort) + '</span>' +
          '</div>' +
          '<h1>' + esc(p.title) + '</h1>' +
          '<p class="pd-tagline">' + esc(p.tagline) + '</p>' +
          '<div class="pd-brief">' +
            '<div class="pd-brief-box"><strong>Why it matters:</strong> ' + esc(p.why) + '</div>' +
            '<div class="pd-brief-box"><strong>Deliverable:</strong> ' + esc(p.deliverable) + '</div>' +
          '</div>' +
          '<div class="pd-progress-row">' +
            '<span class="pc-status" data-project-status="' + p.id + '">Not started</span>' +
            '<div class="progress-bar"><span class="progress-fill" data-project-fill="' + p.id + '"></span></div>' +
            '<span class="pc-count" data-project-count="' + p.id + '">0 / ' + p.steps.length + ' steps</span>' +
          '</div>' +
          '<div class="pd-actions">' +
            '<button class="btn btn-primary" data-project-action="complete" data-project-id="' + p.id + '">Mark all done</button>' +
            '<button class="btn btn-soft" data-project-action="reset" data-project-id="' + p.id + '">Reset</button>' +
            '<span class="pd-foot-hint">Saves automatically in this browser</span>' +
          '</div>' +
          '<div class="pd-meta">' + projectRepoLinkHtml(p) +
            (topicsHtml ? '<span class="pc-meta-label">Roadmap</span>' + topicsHtml : '') +
          '</div>' +
        '</div>' +
      '</div>' +
      '<div class="pd-steps" style="--accent:' + color + '">' + stepsHtml +
        (linksHtml ? '<div class="pd-links"><span class="pc-meta-label">Starter links</span>' + linksHtml + '</div>' : '') +
      '</div>' +
      navHtml;
  }

  function applyProjectFilters() {
    if (!DATA.projects) return;
    var cat = state.projectCat || 'all';
    var hide = !!state.hideShipped;
    var visible = 0;
    DATA.projects.forEach(function (p) {
      var card = document.getElementById('project-' + p.id);
      if (!card) return;
      var st = projectStats(p);
      var shipped = st.total > 0 && st.done === st.total;
      var show = (cat === 'all' || p.cat === cat) && !(hide && shipped);
      card.classList.toggle('proj-hidden', !show);
      if (show) visible++;
    });
    document.querySelectorAll('.pf-chip').forEach(function (b) {
      b.classList.toggle('active', b.dataset.projCat === cat);
    });
    var empty = document.getElementById('proj-empty');
    if (empty) empty.hidden = visible !== 0;
  }

  function showProject(pid) {
    var ov = document.getElementById('projects-overview');
    var det = document.getElementById('project-detail');
    if (!ov || !det) return;
    var p = pid ? PROJECTS[pid] : null;
    if (p) {
      state.projectId = p.id;
      det.innerHTML = projectDetailHtml(p);
      ov.hidden = true;
      det.hidden = false;
      updateAllProgress();
    } else {
      state.projectId = null;
      det.hidden = true;
      det.innerHTML = '';
      ov.hidden = false;
      updateProjectProgress();
    }
  }

  function renderProjects() {
    var wrap = document.getElementById('projects-wrap');
    if (!wrap) return;
    var totalSteps = 0, newRepos = 0;
    DATA.projects.forEach(function (p) {
      totalSteps += p.steps.length;
      if (p.repo && p.repo.new) newRepos++;
    });
    var catCounts = { all: DATA.projects.length };
    DATA.projects.forEach(function (p) { catCounts[p.cat] = (catCounts[p.cat] || 0) + 1; });
    var filterBtns = '<button class="pf-chip active" data-proj-cat="all">All <span class="pf-count">' + DATA.projects.length + '</span></button>' +
      DATA.projectCategories.map(function (c) {
        if (!catCounts[c.id]) return '';
        return '<button class="pf-chip" data-proj-cat="' + c.id + '"><span>' + esc(c.icon) + '</span> ' + esc(c.name) +
          ' <span class="pf-count">' + catCounts[c.id] + '</span></button>';
      }).join('');
    var cardsHtml = DATA.projects.map(projectCardHtml).join('');
    var ritual = DATA.releaseRitual || [];
    var ritualHtml = '';
    if (ritual.length) {
      ritualHtml = '<article class="ritual-card" id="release-ritual">' +
        '<div class="ritual-head">' +
          '<div><h2>Release ritual \u2014 every project ships with these</h2>' +
          '<p>The difference between a repo and a portfolio piece. Use this checklist for every model, dataset, kernel or Space you publish.</p></div>' +
          '<div class="ritual-progress"><span class="ritual-count" data-ritual-count>0 / ' + ritual.length + ' checks</span>' +
          '<div class="progress-bar"><span class="progress-fill" data-ritual-fill></span></div></div>' +
        '</div>' +
        '<div class="ritual-grid">' +
          ritual.map(function (text, i) {
            var key = 'project_ritual_' + i;
            return '<label class="ritual-item" data-key="' + key + '"><input type="checkbox" class="project-check" data-key="' + key + '"><span>' + esc(text) + '</span></label>';
          }).join('') +
        '</div>' +
        '<div class="ritual-foot">' +
          '<button class="btn btn-primary" data-project-action="ritual-complete">Mark all checks done</button>' +
          '<button class="btn btn-ghost" data-project-action="ritual-reset">Reset checks</button>' +
        '</div>' +
      '</article>';
    }
    wrap.innerHTML =
      '<div id="projects-overview">' +
        '<div class="projects-hero">' +
          '<div class="ph-eyebrow">Portfolio Tracker \u00b7 Open-Source AI 2026</div>' +
          '<h1>Ship a proper AI engineer portfolio</h1>' +
          '<p class="ph-sub">' + DATA.projects.length + ' build-in-public projects across the 2026 frontier \u2014 LLM derivatives and diffusion LMs, evals and memory, agents/MCP/harnesses, kernels, generative media, robotics/VLA, world models, speech, AI for science, geospatial, interpretability, safety and sovereign models. ' +
          newRepos + ' start brand-new repos; ' + (DATA.projects.length - newRepos) + ' extend your existing GitHub repos. Pick a card to open its steps \u2014 progress is saved in this browser.</p>' +
          '<div class="ph-stats">' +
            '<div class="ph-stat"><strong data-proj-stat="projects">0</strong><span>projects</span></div>' +
            '<div class="ph-stat"><strong data-proj-stat="new">' + newRepos + '</strong><span>new repos</span></div>' +
            '<div class="ph-stat"><strong data-proj-stat="shipped">0</strong><span>shipped</span></div>' +
            '<div class="ph-stat"><strong><span data-proj-stat="done">0</span> / <span data-proj-stat="total">' + totalSteps + '</span></strong><span>build steps done</span></div>' +
            '<div class="ph-stat"><strong>' + ritual.length + '</strong><span>release checks</span></div>' +
          '</div>' +
        '</div>' +
        '<div class="overview-head"><h2>Pick a project to ship</h2><span>New repo means start fresh; otherwise you extend an existing Sanket repo. Click any card for phases, repo, roadmap topics and starter links.</span></div>' +
        '<div class="projects-toolbar">' +
          '<div class="proj-filters" role="group" aria-label="Filter projects by category">' + filterBtns + '</div>' +
          '<label class="proj-toggle"><input type="checkbox" id="proj-hide-shipped"> Hide shipped</label>' +
        '</div>' +
        '<div class="proj-grid">' + cardsHtml + '</div>' +
        '<div class="proj-empty" id="proj-empty" hidden>No projects match this filter \u2014 nice work shipping everything here.</div>' +
        ritualHtml +
        '<div class="overview-foot">Tip: project progress is separate from bookmark reading progress; related topic chips open the matching topic in the ' +
        '<button class="link-btn" data-tab="roadmap">Roadmap</button>.</div>' +
      '</div>' +
      '<div id="project-detail" hidden></div>';
    var hideCb = document.getElementById('proj-hide-shipped');
    if (hideCb) hideCb.checked = state.hideShipped;
  }

  // ---------------------------------------------------------------- sidebar
  function renderSidebar() {
    var el = document.getElementById('roadmap-sidebar');
    el.innerHTML = '<div class="side-title">Tracks</div>' + DATA.tracks.map(function (tr) {
      return '<button class="side-item" data-goto-track="' + tr.id + '" style="--accent:' + tr.color + '">' +
        '<span class="side-icon">' + esc(tr.icon) + '</span>' +
        '<span class="side-main"><span class="side-name">' + esc(tr.name) + '</span>' +
        '<span class="side-bar"><span class="side-fill" data-track-fill="' + tr.id + '"></span></span></span>' +
        '</button>';
    }).join('');
  }
  function markSidebarActive(trackId) {
    document.querySelectorAll('#roadmap-sidebar .side-item').forEach(function (el) {
      el.classList.toggle('active', el.dataset.gotoTrack === trackId);
    });
  }

  // ---------------------------------------------------------------- layout
  function computeLayers(trackId) {
    var topics = TRACK_TOPICS[trackId] || [];
    var ids = new Set(topics.map(function (t) { return t.id; }));
    var byId = {};
    topics.forEach(function (t) { byId[t.id] = t; });
    var layer = {};
    var visiting = new Set();
    function getLayer(id) {
      if (layer[id] != null) return layer[id];
      if (visiting.has(id)) return 0;
      visiting.add(id);
      var deps = (byId[id].deps || []).filter(function (d) { return ids.has(d); });
      var l = 0;
      deps.forEach(function (d) { l = Math.max(l, getLayer(d) + 1); });
      visiting.delete(id);
      layer[id] = l;
      return l;
    }
    topics.forEach(function (t) { getLayer(t.id); });
    return { topics: topics, layer: layer };
  }

  function renderGraph(trackId) {
    var tr = TRACKS[trackId];
    var color = tr.color;
    var res = computeLayers(trackId);
    var topics = res.topics;
    var layer = res.layer;
    var NODE_W = 222, NODE_H = 88, GAP_X = 56, GAP_Y = 18, PAD = 20;
    var cols = {};
    topics.forEach(function (t) { (cols[layer[t.id]] = cols[layer[t.id]] || []).push(t); });
    var maxCol = Math.max.apply(null, Object.keys(cols).map(function (k) { return cols[k].length; }));
    var totalH = PAD * 2 + maxCol * NODE_H + Math.max(0, maxCol - 1) * GAP_Y;
    var pos = {};
    Object.keys(cols).forEach(function (l) {
      var col = cols[l];
      var h = col.length * NODE_H + Math.max(0, col.length - 1) * GAP_Y;
      var y = PAD + (totalH - PAD * 2 - h) / 2;
      col.forEach(function (t) {
        pos[t.id] = { x: PAD + Number(l) * (NODE_W + GAP_X), y: y };
        y += NODE_H + GAP_Y;
      });
    });
    var maxLayer = Math.max.apply(null, Object.keys(cols).map(Number));
    var W = PAD * 2 + (maxLayer + 1) * NODE_W + maxLayer * GAP_X;

    var edges = '';
    topics.forEach(function (t) {
      (t.deps || []).forEach(function (d) {
        if (!pos[d]) return;
        var a = pos[d], b = pos[t.id];
        var x1 = a.x + NODE_W, y1 = a.y + NODE_H / 2;
        var x2 = b.x, y2 = b.y + NODE_H / 2;
        var dx = Math.max(36, (x2 - x1) * 0.5);
        var path = 'M' + x1 + ',' + y1 + ' C' + (x1 + dx) + ',' + y1 + ' ' + (x2 - dx) + ',' + y2 + ' ' + x2 + ',' + y2;
        edges += '<path class="edge" data-from="' + d + '" data-to="' + t.id + '" d="' + path +
          '" stroke="' + color + '" marker-end="url(#arrow-' + trackId + ')"/>';
      });
    });

    var nodes = topics.map(function (t) {
      var p = pos[t.id];
      var st = topicStats(t);
      var cls = 'node';
      if (st.total > 0 && st.done === st.total) cls += ' is-complete';
      else if (st.done > 0) cls += ' is-progress';
      return '<button class="' + cls + '" data-node-topic="' + t.id + '" data-open-topic="' + t.id + '"' +
        ' style="left:' + p.x + 'px;top:' + p.y + 'px;width:' + NODE_W + 'px;height:' + NODE_H + 'px;--accent:' + color + '"' +
        ' title="' + esc(t.title) + '">' +
        '<span class="node-title">' + esc(t.title) + '</span>' +
        '<span class="node-meta"><span class="node-count" data-topic-count="' + t.id + '"></span>' +
        '<span class="node-check">\u2713</span></span>' +
        '</button>';
    }).join('');

    return '<div class="graph-scroll"><div class="graph-canvas" style="width:' + W + 'px;height:' + totalH + 'px">' +
      '<svg class="graph-svg" width="' + W + '" height="' + totalH + '" viewBox="0 0 ' + W + ' ' + totalH + '">' +
      '<defs><marker id="arrow-' + trackId + '" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">' +
      '<path d="M 0 0 L 10 5 L 0 10 z" fill="' + color + '"/></marker></defs>' +
      edges + '</svg>' + nodes + '</div></div>';
  }

  function renderTopicList(trackId) {
    var color = TRACKS[trackId].color;
    var res = computeLayers(trackId);
    var topics = res.topics;
    var layer = res.layer;
    var byLayer = {};
    topics.forEach(function (t) { (byLayer[layer[t.id]] = byLayer[layer[t.id]] || []).push(t); });
    var html = '<div class="topic-list">';
    Object.keys(byLayer).sort(function (a, b) { return Number(a) - Number(b); }).forEach(function (l) {
      var step = Number(l) + 1;
      html += '<div class="tl-step"><span class="tl-step-label">Step ' + step + '</span><div class="tl-rows">';
      byLayer[l].forEach(function (t) {
        var st = topicStats(t);
        var deps = (t.deps || []).map(function (id) { return TOPICS[id] ? TOPICS[id].title : id; });
        var cls = 'topic-row';
        if (st.total > 0 && st.done === st.total) cls += ' is-complete';
        else if (st.done > 0) cls += ' is-progress';
        html += '<button class="' + cls + '" data-node-topic="' + t.id + '" data-open-topic="' + t.id + '" style="--accent:' + color + '">' +
          '<span class="tr-main">' +
            '<span class="tr-title">' + esc(t.title) + '</span>' +
            '<span class="tr-desc">' + esc(t.desc) + '</span>' +
            (deps.length ? '<span class="tr-deps">After: ' + esc(deps.join(' \u00b7 ')) + '</span>' : '') +
          '</span>' +
          '<span class="tr-side">' +
            '<span class="tr-count" data-topic-count="' + t.id + '"></span>' +
            '<span class="tr-bar"><span class="tr-fill" data-topic-fill="' + t.id + '"></span></span>' +
          '</span>' +
          '</button>';
      });
      html += '</div></div>';
    });
    html += '</div>';
    return html;
  }

  function renderTrack(trackId) {
    var tr = TRACKS[trackId];
    if (!tr) return;
    state.trackId = trackId;
    document.getElementById('roadmap-overview').hidden = true;
    document.getElementById('roadmap-track').hidden = false;
    markSidebarActive(trackId);
    var topics = TRACK_TOPICS[trackId];
    var urls = uniqueUrls(topics);
    var header = document.getElementById('track-header');
    header.innerHTML =
      '<button class="back-link" data-action="overview">\u2190 All tracks</button>' +
      '<div class="track-hero" style="--accent:' + tr.color + '">' +
        '<div class="th-icon">' + esc(tr.icon) + '</div>' +
        '<div class="th-main">' +
          '<h1>' + esc(tr.name) + '</h1>' +
          '<p>' + esc(tr.desc) + '</p>' +
          '<div class="th-stats"><span>' + topics.length + ' topics</span><span>' + urls.length +
          ' bookmarks</span><span data-track-text="' + tr.id + '"></span></div>' +
          '<div class="progress-bar"><span class="progress-fill" data-track-fill="' + tr.id + '"></span></div>' +
        '</div>' +
      '</div>' +
      '<div class="track-toolbar">' +
        '<div class="segmented" role="group" aria-label="View mode">' +
          '<button data-viewmode="graph" class="' + (viewMode === 'graph' ? 'active' : '') + '">Graph</button>' +
          '<button data-viewmode="list" class="' + (viewMode === 'list' ? 'active' : '') + '">List</button>' +
        '</div>' +
        '<span class="toolbar-hint">' + (viewMode === 'graph'
          ? 'Click a topic node to open its bookmarks. Arrows point from prerequisite \u2192 next topic.'
          : 'Topics are grouped in dependency order. Click any topic to open it.') + '</span>' +
      '</div>';
    document.getElementById('track-body').innerHTML =
      viewMode === 'list' ? renderTopicList(trackId) : renderGraph(trackId);
    updateAllProgress();
    if (state.drawerOpen && state.topicId) {
      document.querySelectorAll('.node, .topic-row').forEach(function (el) {
        el.classList.toggle('selected', el.dataset.nodeTopic === state.topicId);
      });
    }
  }

  // ---------------------------------------------------------------- drawer
  function chipHtml(id, cross) {
    var p = TOPICS[id];
    if (!p) return '';
    var pt = TRACKS[p.track];
    return '<button class="chip' + (cross ? ' cross' : '') + '" data-open-topic="' + p.id + '" style="--chip:' + pt.color + '"' +
      (cross ? ' title="From ' + esc(pt.name) + '"' : '') + '>' +
      '<span>' + esc(pt.icon) + '</span> ' + esc(p.title) +
      (cross ? ' <span class="chip-cross">\u2197</span>' : '') + '</button>';
  }

  function openDrawer(topicId) {
    var t = TOPICS[topicId];
    if (!t) return;
    state.topicId = topicId;
    state.drawerOpen = true;
    var tr = TRACKS[t.track];
    var topics = TRACK_TOPICS[t.track];
    var idx = topics.findIndex(function (x) { return x.id === topicId; });
    var prev = idx > 0 ? topics[idx - 1] : null;
    var next = idx >= 0 && idx < topics.length - 1 ? topics[idx + 1] : null;
    var deps = (t.deps || []).filter(function (id) { return TOPICS[id]; });
    var needs = (t.needs || []).filter(function (id) { return TOPICS[id]; });
    var unlocks = DATA.topics.filter(function (x) {
      return (x.deps || []).indexOf(topicId) !== -1 || (x.needs || []).indexOf(topicId) !== -1;
    });

    var linksHtml = t.links.map(function (url) {
      var b = DATA.bookmarks[url] || { name: url, cat: '', prio: 'Low', new: false };
      var p = getPrio(url, b.prio);
      return '<div class="dl-item" data-url="' + esc(url) + '">' +
        '<input type="checkbox" class="link-check" data-url="' + esc(url) + '" aria-label="Mark read"' + (isDone(url) ? ' checked' : '') + '>' +
        '<div class="dl-main">' +
          '<a href="' + esc(url) + '" target="_blank" rel="noopener">' + esc(b.name) + '</a>' +
          '<div class="dl-meta">' +
            '<span class="cat-chip">' + esc(b.cat) + '</span>' +
            (b.new ? '<span class="badge-new">NEW</span>' : '') +
            '<select class="priority-select priority-' + p.toLowerCase() + '" data-url="' + esc(url) + '" data-default="' + esc(b.prio) + '" aria-label="Priority">' +
              ['High', 'Medium', 'Low'].map(function (x) {
                return '<option value="' + x + '"' + (x === p ? ' selected' : '') + '>' + x + '</option>';
              }).join('') +
            '</select>' +
          '</div>' +
        '</div>' +
      '</div>';
    }).join('');

    var starterHtml = (t.starters || []).map(function (s) {
      return '<a class="starter" href="' + esc(s[1]) + '" target="_blank" rel="noopener">' +
        '<span class="starter-ico">' + (t.links.length === 0 ? '\ud83d\ude80' : '\ud83d\udcd8') + '</span>' +
        '<span class="starter-title">' + esc(s[0]) + '</span><span class="starter-ext">\u2197</span></a>';
    }).join('');

    var drawer = document.getElementById('drawer');
    drawer.style.setProperty('--accent', tr.color);
    drawer.innerHTML =
      '<div class="drawer-head">' +
        '<div class="drawer-head-top">' +
          '<span class="drawer-track-chip"><span>' + esc(tr.icon) + '</span> ' + esc(tr.name) + '</span>' +
          '<button class="icon-btn" id="drawer-close" aria-label="Close panel">\u2715</button>' +
        '</div>' +
        '<h2>' + esc(t.title) + '</h2>' +
        '<div class="drawer-progress"><div class="progress-bar"><span class="progress-fill" data-drawer-topic-fill></span></div>' +
        '<span id="drawer-progress-text"></span></div>' +
      '</div>' +
      '<div class="drawer-body">' +
        '<p class="drawer-desc">' + esc(t.desc) + '</p>' +
        ((deps.length || needs.length) ?
          '<div class="drawer-section"><div class="drawer-section-title">Prerequisites</div><div class="chip-wrap">' +
          deps.map(function (id) { return chipHtml(id, false); }).join('') +
          needs.map(function (id) { return chipHtml(id, true); }).join('') +
          '</div></div>' : '') +
        (unlocks.length ?
          '<div class="drawer-section"><div class="drawer-section-title">Unlocks</div><div class="chip-wrap">' +
          unlocks.map(function (p) { return chipHtml(p.id, p.track !== t.track); }).join('') +
          '</div></div>' : '') +
        '<div class="drawer-section">' +
          '<div class="drawer-section-title">Your bookmarks <span class="count-pill">' + t.links.length + '</span></div>' +
          (t.links.length === 0 ?
            '<div class="gap-callout"><strong>No bookmarks saved for this topic yet.</strong><br>' +
            'Start with the curated resources below, then save the best ones to your AI bookmarks folder.</div>' : '') +
          '<div class="dl-list">' + linksHtml + '</div>' +
        '</div>' +
        '<div class="drawer-section">' +
          '<div class="drawer-section-title">Curated starter resources</div>' +
          '<div class="starter-list">' + starterHtml + '</div>' +
        '</div>' +
      '</div>' +
      '<div class="drawer-foot">' +
        '<div class="drawer-actions">' +
          '<button class="btn btn-primary" id="drawer-complete-btn" data-topic-action="complete">Mark all read</button>' +
          '<button class="btn btn-ghost" id="drawer-reset-btn" data-topic-action="reset">Reset</button>' +
        '</div>' +
        '<div class="drawer-nav">' +
          '<button class="nav-btn"' + (prev ? ' data-open-topic="' + prev.id + '"' : ' disabled') + '>\u2190 ' + (prev ? esc(prev.title) : 'Prev') + '</button>' +
          '<button class="nav-btn"' + (next ? ' data-open-topic="' + next.id + '"' : ' disabled') + '>' + (next ? esc(next.title) : 'Next') + ' \u2192</button>' +
        '</div>' +
      '</div>';

    updateDrawerProgress();
    drawer.classList.add('open');
    drawer.setAttribute('aria-hidden', 'false');
    document.getElementById('drawer-backdrop').classList.add('open');
    document.querySelectorAll('.node, .topic-row').forEach(function (el) {
      el.classList.toggle('selected', el.dataset.nodeTopic === topicId);
    });
    var body = drawer.querySelector('.drawer-body');
    if (body) body.scrollTop = 0;
  }

  function closeDrawerDom() {
    var drawer = document.getElementById('drawer');
    drawer.classList.remove('open');
    drawer.setAttribute('aria-hidden', 'true');
    document.getElementById('drawer-backdrop').classList.remove('open');
    document.querySelectorAll('.node.selected, .topic-row.selected').forEach(function (el) { el.classList.remove('selected'); });
    state.drawerOpen = false;
    state.topicId = null;
  }
  function closeDrawerFromUi() {
    if (state.tab === 'roadmap' && state.trackId) go('#roadmap/' + state.trackId);
    else closeDrawerDom();
  }

  // ---------------------------------------------------------------- routing
  function go(hash) {
    if (location.hash === hash) applyRoute();
    else location.hash = hash;
  }
  function parseHash() {
    var h = location.hash.replace(/^#/, '');
    try { h = decodeURIComponent(h); } catch (e) {}
    if (!h || h === 'roadmap' || h === 'roadmap/overview') return { tab: 'roadmap' };
    if (h.indexOf('roadmap/') === 0) {
      var parts = h.split('/');
      return {
        tab: 'roadmap',
        trackId: parts[1] && TRACKS[parts[1]] ? parts[1] : null,
        topicId: parts[2] && TOPICS[parts[2]] ? parts[2] : null
      };
    }
    if (h === 'projects') return { tab: 'projects' };
    if (h.indexOf('projects/') === 0) {
      var pid = h.slice('projects/'.length).split('/')[0];
      return { tab: 'projects', projectId: PROJECTS[pid] ? pid : null };
    }
    if (h === 'checklist') return { tab: 'checklist' };
    return { tab: 'checklist', anchor: h };
  }
  function applyRoute() {
    var r = parseHash();
    var prevTab = state.tab;
    state.tab = r.tab;
    document.querySelectorAll('.view').forEach(function (v) {
      v.classList.toggle('active', v.id === 'view-' + r.tab);
    });
    document.querySelectorAll('.tab').forEach(function (b) {
      b.classList.toggle('active', b.dataset.tab === r.tab);
    });
    if (r.tab === 'roadmap') {
      if (!r.trackId) {
        closeDrawerDom();
        state.trackId = null;
        document.getElementById('roadmap-overview').hidden = false;
        document.getElementById('roadmap-track').hidden = true;
        window.scrollTo(0, 0);
      } else {
        if (state.trackId !== r.trackId) {
          renderTrack(r.trackId);
        } else {
          markSidebarActive(r.trackId);
          document.getElementById('roadmap-overview').hidden = true;
          document.getElementById('roadmap-track').hidden = false;
        }
        if (r.topicId) {
          if (state.topicId !== r.topicId || !state.drawerOpen) openDrawer(r.topicId);
        } else {
          closeDrawerDom();
          window.scrollTo(0, 0);
        }
      }
    } else if (r.tab === 'projects') {
      closeDrawerDom();
      var wantPid = r.projectId || null;
      if (wantPid !== state.projectId) showProject(wantPid);
      window.scrollTo(0, 0);
    } else {
      closeDrawerDom();
      if (r.anchor) {
        var el = document.getElementById(r.anchor);
        if (el) {
          setTimeout(function () {
            el.scrollIntoView({ behavior: prevTab === 'checklist' ? 'smooth' : 'auto', block: 'start' });
          }, 0);
        }
      } else {
        window.scrollTo(0, 0);
      }
    }
  }

  // ---------------------------------------------------------------- checklist filter
  function initChecklistFilter() {
    var input = document.getElementById('chk-search');
    if (!input) return;
    input.addEventListener('input', function () {
      var q = input.value.trim().toLowerCase();
      document.querySelectorAll('.link-item').forEach(function (el) {
        var hay = el.dataset.search || '';
        el.style.display = (!q || hay.indexOf(q) !== -1) ? '' : 'none';
      });
      document.querySelectorAll('.category').forEach(function (sec) {
        var any = Array.prototype.some.call(sec.querySelectorAll('.link-item'), function (el) {
          return el.style.display !== 'none';
        });
        sec.style.display = any ? '' : 'none';
      });
    });
  }

  // ---------------------------------------------------------------- events
  document.addEventListener('click', function (e) {
    var t = e.target;
    if (!t || !t.closest) return;

    var tabBtn = t.closest('[data-tab]');
    if (tabBtn) { e.preventDefault(); go('#' + tabBtn.dataset.tab); return; }

    if (t.closest('[data-action="overview"]')) { go('#roadmap'); return; }

    var trackBtn = t.closest('[data-goto-track]');
    if (trackBtn) { go('#roadmap/' + trackBtn.dataset.gotoTrack); return; }

    var modeBtn = t.closest('[data-viewmode]');
    if (modeBtn) {
      var mode = modeBtn.dataset.viewmode;
      if (mode !== viewMode) {
        viewMode = mode;
        try { localStorage.setItem('roadmap_view_mode', mode); } catch (err) {}
        if (state.trackId) renderTrack(state.trackId);
      }
      return;
    }

    if (t.closest('[data-action="projects-overview"]')) { go('#projects'); return; }

    var projBtn = t.closest('[data-open-project]');
    if (projBtn) { go('#projects/' + projBtn.dataset.openProject); return; }

    var topicBtn = t.closest('[data-open-topic]');
    if (topicBtn && !topicBtn.disabled) {
      var tid = topicBtn.dataset.openTopic;
      var topic = TOPICS[tid];
      if (topic) go('#roadmap/' + topic.track + '/' + tid);
      return;
    }

    if (t.closest('#drawer-close')) { closeDrawerFromUi(); return; }

    var catBtn = t.closest('[data-proj-cat]');
    if (catBtn) {
      state.projectCat = catBtn.dataset.projCat;
      applyProjectFilters();
      return;
    }

    var projAction = t.closest('[data-project-action]');
    if (projAction && !projAction.disabled) {
      var pa = projAction.dataset.projectAction;
      if (pa === 'complete' || pa === 'reset') {
        var pid = projAction.dataset.projectId;
        var proj = PROJECTS[pid];
        if (proj) {
          proj.steps.forEach(function (_, i) { writeProjectStep('project_' + pid + '_' + i, pa === 'complete'); });
          afterStateChange();
        }
      } else if (pa === 'ritual-complete' || pa === 'ritual-reset') {
        (DATA.releaseRitual || []).forEach(function (_, i) {
          writeProjectStep('project_ritual_' + i, pa === 'ritual-complete');
        });
        afterStateChange();
      }
      return;
    }

    var actionBtn = t.closest('[data-topic-action]');
    if (actionBtn && state.topicId) {
      var cur = TOPICS[state.topicId];
      var action = actionBtn.dataset.topicAction;
      if (action === 'complete') {
        cur.links.forEach(function (u) { writeDone(u, true); });
        afterStateChange();
      } else if (action === 'reset') {
        cur.links.forEach(function (u) { writeDone(u, false); });
        afterStateChange();
      }
      return;
    }
  });

  document.getElementById('drawer-backdrop').addEventListener('click', closeDrawerFromUi);

  document.addEventListener('change', function (e) {
    var t = e.target;
    if (!t || !t.closest) return;
    if (t.matches('input.link-check')) {
      writeDone(t.dataset.url, t.checked);
      afterStateChange();
    } else if (t.matches('input.project-check')) {
      writeProjectStep(t.dataset.key, t.checked);
      afterStateChange();
    } else if (t.matches('select.priority-select')) {
      writePrio(t.dataset.url, t.value);
      afterStateChange();
    } else if (t.id === 'proj-hide-shipped') {
      state.hideShipped = t.checked;
      applyProjectFilters();
    }
  });

  document.addEventListener('mouseover', function (e) {
    var node = e.target && e.target.closest ? e.target.closest('.node') : null;
    if (!node) return;
    var canvas = node.closest('.graph-canvas');
    if (!canvas) return;
    var tid = node.dataset.nodeTopic;
    canvas.classList.add('has-hover');
    canvas.querySelectorAll('.edge').forEach(function (edge) {
      edge.classList.toggle('hi', edge.dataset.from === tid || edge.dataset.to === tid);
    });
  });
  document.addEventListener('mouseout', function (e) {
    var node = e.target && e.target.closest ? e.target.closest('.node') : null;
    if (!node) return;
    var canvas = node.closest('.graph-canvas');
    if (!canvas) return;
    if (e.relatedTarget && node.contains(e.relatedTarget)) return;
    canvas.classList.remove('has-hover');
    canvas.querySelectorAll('.edge.hi').forEach(function (edge) { edge.classList.remove('hi'); });
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && state.drawerOpen) closeDrawerFromUi();
  });

  // ---------------------------------------------------------------- init
  function init() {
    document.querySelectorAll('.link-item').forEach(function (el) {
      var c = el.dataset.category;
      (CAT_URLS[c] = CAT_URLS[c] || []).push(el.dataset.url);
    });
    renderSidebar();
    renderOverview();
    renderProjects();
    initChecklistFilter();
    syncChecklistItems();
    window.addEventListener('hashchange', applyRoute);
    applyRoute();
    updateAllProgress();
  }
  init();
})();
"""


def generate_html(bookmarks_data, roadmap, timestamp):
    folders = bookmarks_data["folders"]
    total = bookmarks_data["total"]
    empty_count = bookmarks_data["empty_count"]
    embedded = build_embedded_data(roadmap)
    data_json = json.dumps(embedded, ensure_ascii=False, separators=(",", ":"))
    # Make the JSON safe to inline inside a <script> element
    data_json = data_json.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")

    topic_count = len(embedded["topics"])
    track_count = len(embedded["tracks"])
    project_count = len(embedded["projects"])

    parts = []
    parts.append('<!DOCTYPE html>')
    parts.append('<html lang="en">')
    parts.append('<head>')
    parts.append('<meta charset="utf-8">')
    parts.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    parts.append('<title>AI Learning Roadmap, Projects &amp; Bookmarks</title>')
    parts.append('<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns=\'http://www.w3.org/2000/svg\' viewBox=\'0 0 100 100\'%3E%3Ctext y=\'.9em\' font-size=\'90\'%3E%F0%9F%A7%AD%3C/text%3E%3C/svg%3E">')
    parts.append('<style>' + CSS + '</style>')
    parts.append('</head>')
    parts.append('<body>')
    parts.append(
        '<header class="topbar">'
        '<div class="brand"><span class="brand-logo">\U0001f9ed</span>'
        '<div><div class="brand-title">AI Learning Roadmap</div>'
        f'<div class="brand-sub">{total} bookmarks &middot; {topic_count} topics &middot; {track_count} tracks &middot; {project_count} projects</div></div></div>'
        '<nav class="tabs" role="tablist" aria-label="Views">'
        '<button class="tab active" data-tab="roadmap" role="tab">Roadmap</button>'
        '<button class="tab" data-tab="projects" role="tab">Projects</button>'
        '<button class="tab" data-tab="checklist" role="tab">Checklist</button>'
        '</nav>'
        '<div class="global-progress" title="Bookmark reading progress">'
        '<div class="gp-text"><span id="gp-done">0</span> / <span id="gp-total">' + str(total) + '</span> done</div>'
        '<div class="gp-bar"><span class="gp-fill" id="gp-fill"></span></div>'
        '</div>'
        '</header>'
    )
    parts.append('<main>')
    parts.append('<section id="view-roadmap" class="view active">')
    parts.append('<div id="roadmap-overview"></div>')
    parts.append(
        '<div id="roadmap-track" hidden>'
        '<aside id="roadmap-sidebar" aria-label="Tracks"></aside>'
        '<div class="track-main">'
        '<div id="track-header"></div>'
        '<div id="track-body"></div>'
        '</div>'
        '</div>'
    )
    parts.append('</section>')
    parts.append('<section id="view-projects" class="view">')
    parts.append('<div id="projects-wrap"></div>')
    parts.append('</section>')
    parts.append(build_checklist(folders, timestamp, total, empty_count))
    parts.append('</main>')
    parts.append('<div id="drawer-backdrop" class="drawer-backdrop"></div>')
    parts.append('<aside id="drawer" class="drawer" aria-hidden="true" aria-label="Topic details"></aside>')
    parts.append('<script id="roadmap-data" type="application/json">' + data_json + '</script>')
    parts.append('<script>' + JS + '</script>')
    parts.append('</body>')
    parts.append('</html>')
    return "\n".join(parts)


def git_push(repo_dir):
    """Commit and push changes."""
    def run(cmd):
        subprocess.run([GIT_PATH] + cmd, cwd=repo_dir, check=True)

    run(["add", "index-with-checkboxes.html"])
    result = subprocess.run(
        [GIT_PATH, "diff", "--cached", "--quiet"],
        cwd=repo_dir
    )
    if result.returncode == 0:
        print("No changes to commit.")
        return
    run(["commit", "--author", GIT_AUTHOR, "-m", "Update AI bookmarks roadmap & tracker"])
    run(["push", "origin", "main"])
    print("Pushed to GitHub.")


def main():
    last_sync = bookmark_store.load_sync_state()
    if last_sync:
        print(f"Last sync: {last_sync}")
    else:
        print("First run - no previous sync state")

    bookmarks = bookmark_store.load_bookmarks(last_sync=last_sync)
    if not bookmarks["total"]:
        print("No bookmarks found in Chrome Bookmarks or AccountBookmarks.")
        sys.exit(1)

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    roadmap = roadmap_mod.build_roadmap(bookmarks, timestamp=timestamp)
    page = generate_html(bookmarks, roadmap, timestamp)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(page)

    new_count = sum(1 for l in bookmarks["links"] if l["is_new"])
    gap_topics = sum(1 for t in roadmap["topics"] if not t["links"])
    print(
        f"Generated {OUTPUT_FILE}: {bookmarks['total']} links, {len(bookmarks['folders'])} categories, "
        f"{roadmap['totalTopics']} topics, {len(roadmap['tracks'])} tracks, "
        f"{roadmap['assignedCount']} links mapped, {gap_topics} gap topics, {new_count} new"
    )

    # Update sync state after successful generation
    bookmark_store.save_sync_state()

    if "--push" in sys.argv:
        git_push(os.path.dirname(os.path.abspath(__file__)))


if __name__ == "__main__":
    main()
