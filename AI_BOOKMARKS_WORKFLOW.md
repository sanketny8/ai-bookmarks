# AI Bookmarks Workflow

## Purpose
Maintain the `ai-bookmarks` GitHub repo (https://github.com/sanketny8/ai-bookmarks) as an updated index of Chrome "AI" folder bookmarks with:
- Weekly cron automation
- **AI Learning Roadmap** (roadmap.sh-style graph + topic drawer), **Projects** portfolio tracker (GitHub/HF build-in-public projects) and **Checklist** in `index-with-checkboxes.html`, sharing progress in `localStorage`
- Plain bookmark list in `index.html`
- Clean category organization via `organize_bookmarks.py` rules

---

## Required Commands

### Git & Python (must use working versions)
```bash
# Git (system /usr/bin/git is broken - Xcode issue)
GIT_PATH="/Library/Developer/CommandLineTools/usr/bin/git"

# Python (system /usr/bin/python3 is broken - Xcode issue)
PYTHON="/Library/Developer/CommandLineTools/usr/bin/python3"
```

---

## How It Works

1. **Bookmark sources** — `bookmark_store.py` reads the "AI" folder from **both**
   `~/Library/Application Support/Google/Chrome/Default/Bookmarks` and the newer
   `.../Default/AccountBookmarks`, merges them and de-duplicates by URL.
   Chrome periodically overwrites `Bookmarks` with its in-memory state, so
   relying on the union keeps the site complete even when `Bookmarks` is stale.
2. **Enrichment** — bare arXiv bookmark names (e.g. `2501.09248`, `1904.10509v1.pdf`)
   are replaced with the real paper title from `arxiv_titles.py` (`<title> (arXiv:<id>)`).
3. **Categorization** — `organize_bookmarks.categorize()` applies `RULES` (first
   match wins) and drops non-AI links.
4. **Roadmap mapping** — `roadmap_data.py` defines 13 tracks and 84 topics with
   prerequisites (`deps` same track, `needs` cross track), regex matchers and
   curated starter resources. `roadmap.py` maps every bookmark to one or more
   topics (category hints + regex; category fallback if no regex matches).
5. **Projects tracker** — `projects_data.py` defines 22 build-in-public portfolio
   projects across 11 categories (models & derivatives, datasets & evals, agents/MCP
   & RL, serving & infra, multimodal & media, robotics & world models, speech &
   audio, AI for science & geospatial, safety & interpretability, multilingual &
   sovereign, demos & content) plus a release ritual. 7 extend existing GitHub
   repos (`llm-finetuning-platform`, `enterprise-rag-system`,
   `autonomous-llm-agents`, `ai-gateway-microservices`, `mini-inference-engine`,
   `llm-engineering-fundamentals`); 15 start brand-new repos (`repo.new = True`,
   linking to GitHub's new-repo page with the name pre-filled). Each project has
   phased checkable steps (8 or 10), roadmap topic links, starter links (including
   relevant aman.ai primers on 21 of 22 projects) and embedded JSON.
6. **Site generation** — `track_bookmarks.py` embeds the roadmap JSON, projects
   JSON + checklist into a single self-contained `index-with-checkboxes.html`.
   Progress is stored under the existing keys `bookmark_<url>` and
   `priority_<url>` (shared by Roadmap + Checklist) and `project_<project-id>_<step-index>`
   / `project_ritual_<index>` for Projects.
7. **NEW badges** — `bookmark_store.is_new_link()` compares Chrome's `date_added`
   against `.last_sync.json`. `track_bookmarks.py` updates `.last_sync.json`
   after a successful generation, so "NEW" shows until the next run.

---

## Workflow: Adding New Bookmarks

### 1. Add bookmarks to Chrome "AI" folder
- Add new AI-related bookmarks to the "AI" folder in Chrome (under "Other bookmarks")
- Do NOT create subfolders manually - the organizer will categorize

### 2. Run organizer to categorize & clean (optional if the Chrome AI folder is already sorted)
```bash
# Dry run first to preview
$PYTHON /Users/sanketny8/Desktop/MyGithub/ai-bookmarks-main/organize_bookmarks.py

# Apply changes to Chrome bookmarks (creates backup)
$PYTHON /Users/sanketny8/Desktop/MyGithub/ai-bookmarks-main/organize_bookmarks.py --apply
```
**What this does:**
- Collects ALL links from the AI folder (top-level + subfolders)
- Deduplicates by URL
- Categorizes using keyword rules in `RULES`
- Removes non-AI links (prints "X links removed — not categorized as AI")
- Rebuilds the clean category structure + empty placeholder folders
- Saves backup: `Bookmarks.backup.YYYYMMDD_HHMMSS`

> Note: Chrome can overwrite external edits to `Bookmarks` while it is running.
> Site generation does not depend on that write: it reads the union of
> `Bookmarks` + `AccountBookmarks`, so new bookmarks show up as long as they
> exist in either file (synced account bookmarks in `AccountBookmarks` are enough).

### 3. Check roadmap coverage (when topics/rules change)
```bash
# Per-topic bookmark counts, gaps, unmatched links
$PYTHON /Users/sanketny8/Desktop/MyGithub/ai-bookmarks-main/roadmap.py --report

# List links mapped to one topic
$PYTHON /Users/sanketny8/Desktop/MyGithub/ai-bookmarks-main/roadmap.py --report --topic serving-engines
```

### 4. Generate & push both HTML pages
```bash
# Main index.html (plain list)
$PYTHON /Users/sanketny8/Desktop/MyGithub/ai-bookmarks-main/sync_bookmarks.py --push

# Roadmap + tracker index-with-checkboxes.html
$PYTHON /Users/sanketny8/Desktop/MyGithub/ai-bookmarks-main/track_bookmarks.py --push
```
Run `track_bookmarks.py` **after** `sync_bookmarks.py`: the tracker updates
`.last_sync.json` (NEW badges), so running sync first is harmless, but running
the tracker first would clear the NEW badges before the index is regenerated
(which is fine too — the badges are just "new since previous tracker run").

---

## Cron Job (Weekly - Sunday 2AM)

```bash
0 2 * * 0 /Library/Developer/CommandLineTools/usr/bin/python3 /Users/sanketny8/Desktop/MyGithub/ai-bookmarks-main/sync_bookmarks.py --push >> /Users/sanketny8/Desktop/MyGithub/ai-bookmarks-cron.log 2>&1
0 10 2 * * 0 /Library/Developer/CommandLineTools/usr/bin/python3 /Users/sanketny8/Desktop/MyGithub/ai-bookmarks-main/track_bookmarks.py --push >> /Users/sanketny8/Desktop/MyGithub/ai-bookmarks-cron.log 2>&1
```

**To update cron:**
```bash
# Write to temp file, then load
cat > /tmp/cron_new.txt <<'EOF'
0 2 * * 0 /Library/Developer/CommandLineTools/usr/bin/python3 /Users/sanketny8/Desktop/MyGithub/ai-bookmarks-main/sync_bookmarks.py --push >> /Users/sanketny8/Desktop/MyGithub/ai-bookmarks-cron.log 2>&1
0 10 2 * * 0 /Library/Developer/CommandLineTools/usr/bin/python3 /Users/sanketny8/Desktop/MyGithub/ai-bookmarks-main/track_bookmarks.py --push >> /Users/sanketny8/Desktop/MyGithub/ai-bookmarks-cron.log 2>&1
EOF
crontab /tmp/cron_new.txt
```

---

## Deployed URLs
- **Main**: https://sanketny8.github.io/ai-bookmarks/
- **Roadmap & Tracker**: https://sanketny8.github.io/ai-bookmarks/index-with-checkboxes.html

---

## Key Files
| File | Purpose |
|------|---------|
| `organize_bookmarks.py` | Categorization rules (`RULES`, `categorize()`), `--apply` rewrites Chrome bookmarks |
| `bookmark_store.py` | Shared loader: union of `Bookmarks` + `AccountBookmarks`, dedupe, arXiv title enrichment, priority / NEW helpers |
| `arxiv_titles.py` | arXiv ID -> canonical paper title map |
| `roadmap_data.py` | Curriculum: `TRACKS` (13), `TOPICS` (84) with `deps`/`needs`/`match`/`starters`, category hints & fallbacks |
| `roadmap.py` | Matches bookmarks to topics; builds JSON model; `--report` coverage CLI |
| `projects_data.py` | Portfolio projects tracker: 22 projects, 11 categories, 190 checkable steps, release ritual |
| `track_bookmarks.py` | Generates `index-with-checkboxes.html` (Roadmap + Projects + Checklist tabs) |
| `sync_bookmarks.py` | Generates plain `index.html` |
| `index.html` | Deployed plain bookmark list |
| `index-with-checkboxes.html` | Deployed interactive roadmap + checklist |
| `.last_sync.json` | Timestamp used to compute "NEW" badges (updated by `track_bookmarks.py`) |

---

## Roadmap Structure
13 tracks, 84 topics, 495 curated starter links. 11 topics currently have zero
matched bookmarks (shown as gaps with curated starter resources): Simulation &
Sim-to-Real, Data Curation/Synthetic Data & Tokenizers, Compilers/Runtimes &
Numerics, Video Generation Architectures, AI Control/Oversight & Agent Security,
Audio LLMs & Real-Time Voice Agents, all 3 AI for Science topics, Research
Methods, and Open-Source Contribution.
1. **AI & ML Foundations** (5) — Math, Python/PyTorch/JAX, ML Fundamentals, Deep Learning, Blogs/People/Tools
2. **Models & Architecture** (9) — Tokenization, Transformers, Modern LLM Architectures, Open Models, Scaling Laws, Mixture of Experts (MoE), Attention Variants & Long-Context Efficiency, State-Space Models/RNNs & Hybrids, Looped & Recursive Transformers
3. **Training AI Models** (12) — Build an LLM from Scratch, Pretraining & Data, Fine-tuning/PEFT, RL, Post-training/RL for LLMs, Distributed Training, Optimization & Training Dynamics, Data Curation/Synthetic Data & Tokenizers, Deep RL Algorithms, Reasoning Models & Test-Time Compute, Agentic RL & Verifiable Environments, Distillation & Model Compression
4. **LLM Engineering & Agents** (10) — Prompting, Memory/Long Context, RAG, LLM Apps, Agents, MCP, Self-Improving AI, Coding Agents & Repo-Scale AI, Agent Evaluation & Reliability, Computer-Use & Browser Agents
5. **Inference & GPU Systems** (10) — GPU Architecture, CUDA/Triton Kernels, TPUs, Quantization, KV Cache, Serving Engines, Distributed Serving, Speculative Decoding, Compilers/Runtimes & Numerics, On-Device & Edge Inference
6. **Computer Vision** (6) — CV/CNN Basics, ViT, Detection/Segmentation/Tracking, VLMs, Video/3D & Gaussian Splatting, Video Understanding & Video LLMs
7. **Generative AI & World Models** (7) — Diffusion/Flow Matching, Diffusion LMs, Image/Video/Audio Generation, World Models, Video Generation Architectures, 3D & Spatial Generative Models, Unified & Autoregressive Image Generation
8. **Robotics & Embodied AI** (6) — Robotics Fundamentals, Imitation Learning, VLA Models, Embodied AI, Simulation & Sim-to-Real, Manipulation/Locomotion & Dexterity
9. **Interpretability, Alignment & Safety** (6) — Mech Interp, Alignment, Evals/Red-teaming, AI Control/Oversight & Agent Security, Eval Science & Measurement, AI Governance/Privacy & Responsible AI
10. **MLOps & AI Infrastructure** (4) — ML/AI System Design, Deployment/MLOps, Observability, GPU Cloud/Cost
11. **Speech, Audio & Music** (3) — Speech Recognition & Synthesis (ASR/TTS), Audio LLMs & Real-Time Voice Agents, Music & Audio Generation
12. **AI for Science** (3) — AI for Science Foundations, AI for Biology & Drug Discovery, AI for Weather/Climate & Geospatial
13. **Research & Open Source** (3) — Research Methods: Read, Reproduce & Write, Open-Source Contribution & Maintainership, Technical Writing/Talks & Research Career

Curriculum refresh: expanded from 10 tracks / 52 topics to 13 / 84 to close gaps
in RL training (Deep RL, reasoning/test-time compute, agentic RL, distillation),
optimization/data engineering, video model architectures, 3D/unified generation,
coding & computer-use agents, compilers/runtimes, edge inference, AI control,
eval science, governance, speech/audio/music, AI for science, and research/OSS
craft — informed by Sebastian Raschka's LLMs-from-scratch, reasoning-from-scratch
and magazine curriculum plus aman.ai primers.

### Editing the roadmap
- Edit `roadmap_data.py` (`TRACKS`, `TOPICS`) to add/change topics, regex matchers or starter links.
- Curated starters also include Aman Chadha's [aman.ai](https://aman.ai/) "Distilled AI" primers
  (61 of 84 topics; 99 starter links) for deeper dives on architecture, agents/MCP, RL,
  kernels, diffusion, robotics, speech, interpretability, privacy and evals.
- Run `roadmap.py --report` to check per-topic coverage and see unmatched / fallback links.
- Regexes are matched case-insensitively against `(bookmark name + " " + url)`.
- Every organizer category can add base topics via `CATEGORY_TOPICS`; links
  matching nothing get `CATEGORY_FALLBACK[category]` (report shows these).

### UI behaviour (index-with-checkboxes.html)
- **Top bar**: Roadmap | Projects | Checklist tabs + bookmark reading progress bar.
- **Roadmap overview**: track cards with live progress; click to open a track.
- **Track view**: left sidebar (track list with progress); graph view (SVG edges
  from `deps`, clickable node cards, hover highlights connected edges) and list
  view (auto-default on screens < 760px; toggle persists in `localStorage`).
- **Topic drawer**: description, prerequisite chips (same-track + cross-track),
  "Unlocks" chips, your matched bookmarks (checkbox, priority select, category,
  NEW), gap callout when 0 bookmarks, curated starter resources, "Mark all read"
  / "Reset", prev/next topic, Esc or backdrop click to close.
- **Projects tab**: compact overview (hero stats, category filter chips with
  counts, "Hide shipped" toggle, responsive grid of clickable project cards with
  category/difficulty/effort pills, repo tag, progress bar and status). Clicking
  a card opens a detail view (`#projects/<project-id>`): back link, "Why it
  matters" / "Deliverable", repo link (existing repo or "+ New repo" pre-filled
  GitHub create link), roadmap topic chips (open the matching topic drawer),
  phased step checkboxes in a 2-column grid (`project_<id>_<index>`), per-project
  progress and status (Not started / In progress / Shipped), starter links, prev /
  next project, Mark all done / Reset, and a shared 8-point release ritual
  (`project_ritual_<index>`). Deep links: `#projects`, `#projects/<project-id>`.
- **Routing**: `#roadmap`, `#roadmap/<track-id>`, `#roadmap/<track-id>/<topic-id>`,
  `#projects`, `#projects/<project-id>`, `#checklist`, and legacy checklist anchors
  like `#research-papers` all work.
- **Checklist tab**: search box, category chips, per-category progress, the
  classic checkbox list, priority dropdowns, NEW badges, Niche AI Projects.

---

## Category Rules
First match wins. Categories currently in use: 1-bit & Quantization, Agents & MCP,
Blogs & People, Books & PDFs, Courses & Learning, Diffusion Models, GPU & CUDA,
Inference & Serving, Information Retrieval & RAG, Interpretability,
LLM Training & Fine-tuning, Podcasts & Videos, RL & Alignment, Research Papers,
Robotics & Embodied AI, Tools & Repos, Transformers & Attention, World Models,
X & Twitter Threads.

Empty folders (kept by the organizer for future bookmarks): Computer Vision,
MLOps & Deployment, Math & Theory, Multimodal Models, NLP & Text, Audio & Speech,
System Design, Datasets & Benchmarks, Security & Safety, AI News & Newsletters,
Open Source Models, Prompt Engineering, AI Startups & Products,
Distributed Training, Memory & Context, Code Generation, AI Hardware, Niche Projects.

---

## Troubleshooting

### Git fails with "xcodebuild" error
→ Use `/Library/Developer/CommandLineTools/usr/bin/git`

### Python fails with "libxcodebuildLoader" / "_XPCTypeBool"
→ Use `/Library/Developer/CommandLineTools/usr/bin/python3`

### Tracker shows wrong count (e.g. far fewer links than expected)
→ Chrome's `Bookmarks` file may have been overwritten. Do NOT rely on it alone:
the loader merges `AccountBookmarks` too. Check counts with:
```bash
$PYTHON /Users/sanketny8/Desktop/MyGithub/ai-bookmarks-main/bookmark_store.py
```
Run `organize_bookmarks.py --apply` only while Chrome is closed (or accept that
Chrome may revert the file), then re-run sync + tracker.

### Some bookmarks appear unfiled in the roadmap
→ They fall back to the category's `CATEGORY_FALLBACK` topic. Run
`roadmap.py --report --fallback` to list them and tune regexes in `roadmap_data.py`.

### Topic has no bookmarks (gap)
→ Expected for a few niche topics. The drawer shows a gap callout and curated
starter resources; save new Chrome bookmarks to fill the gap.

### Pages out of sync
→ Always run BOTH `sync_bookmarks.py --push` AND `track_bookmarks.py --push` after organizing.

### Live page looks stale after push
→ GitHub Pages caches for ~10 minutes; check the commit landed and hard-refresh.

### Cron not running
→ Check `/Users/sanketny8/Desktop/MyGithub/ai-bookmarks-cron.log`
→ Verify crontab: `crontab -l`
→ Cron must use full paths to working git/python

---

## Important Notes
- **NEVER** manually edit `index.html` or `index-with-checkboxes.html` - they are generated
- **ALWAYS** push both HTML files
- Chrome bookmarks locations:
  - `~/Library/Application Support/Google/Chrome/Default/Bookmarks`
  - `~/Library/Application Support/Google/Chrome/Default/AccountBookmarks`
- AI folder is under "Other bookmarks" root
- Progress keys in browser `localStorage`: `bookmark_<url>` = `"true"`/`"false"`,
  `priority_<url>` = `High`/`Medium`/`Low`, `project_<project-id>_<step-index>` and
  `project_ritual_<index>` = `"true"`/`"false"` (plus `roadmap_view_mode` for the toggle).
