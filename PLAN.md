# Morning Insights Agent: Plan

A daily report on what's happening in your topics, written the way you like to read it, that learns from your feedback. Local-first (Ollama), with OpenRouter for hosted models, and built on open source.

## 1. Shape of the system

It is a **fixed pipeline with LLM steps**, not a free-roaming agent. A small model is much more reliable when code decides what happens next and the model only answers narrow questions.

```
filters -> fetch -> normalize/dedupe -> rank -> extract facts -> synthesize -> report UI
   ^                                    ^                          ^              |
   +----------------------------- memory <---------------- feedback ---------------+
```

## 2. Stack

| Need | Choice | Why |
|---|---|---|
| Orchestration | Small pipeline of our own (`newsax/flow.py`) | Explicit steps, resumes a failed run; LangGraph was dropped because Windows blocked one of its libraries |
| Model serving | Ollama + OpenRouter | Ollama for local runs, OpenRouter for hosted models |
| LLM | Any model, set in config | Swap and benchmark without code changes |
| Embeddings | `nomic-embed-text` or `bge-m3` via Ollama | Local |
| Vectors | SQLite | Enough at this size, and no extra service or library |
| Records | SQLite | Articles, facts, reports, feedback |
| Preference memory | Our own (`newsax/memory.py`) | The local model turns each note into a short preference |
| Scraping | feedparser, trafilatura, Crawl4AI (JS pages only) | Feeds first, browser last |
| Report UI | FastAPI + HTMX | Small, per-line buttons are easy |
| Scheduling | cron / Windows Task Scheduler | Enough for one run a day |

Put both providers behind one small interface, with provider and model set per step in config. The model must return reliable JSON. With OpenRouter, the text you send (including your notes and preferences) leaves your machine.

## 3. Data sources

| Source | How | Notes |
|---|---|---|
| arXiv | Official API / RSS | Keep requests slow (about one every 3 seconds) |
| Scholarly graph | OpenAlex or Semantic Scholar | Use instead of Google Scholar, which has no official API |
| Substack | `<publication>/feed` | RSS |
| Personal blogs | RSS, then trafilatura | |
| Reddit | Dropped (3 Jan 2027) | RSS feeds ended and new public API requests closed on 31 Oct 2026, so there is no permitted way in |
| X / Twitter | Skip in v1 | API is paid and scraping is fragile. Follow the authors' blogs instead |

Each source is a plugin with one method: `fetch(query, since) -> list[Document]`. One failing source must not stop the run.

## 4. Memory

| Type | Holds | Store |
|---|---|---|
| Profile (semantic) | Topics, authors, publications, style, dislikes | `profile.yaml` (yours, hand-editable) + SQLite (learned) |
| Episodic | What was reported and when, your reactions | SQLite |
| Knowledge | Facts from past reports, for linking | SQLite |
| Seen list | URL and content hash of **every** candidate | SQLite |

One change to your Step 3: keep full text and facts only for articles above the threshold, but keep a hash of **every** candidate. Otherwise rejected items come back and get re-scored each day.

There is no graph memory, so "past linkage" is done by vector search over earlier facts.

## 5. Pipeline, mapped to your steps

**Step 1: queries.** Build queries from the profile (topics, authors, publications, recent likes). Add one or two exploratory queries a day so the report doesn't narrow into a bubble.

**Step 2: ranking**, in two stages so the LLM sees few items:
1. Cheap filter: dedupe, date window, embedding similarity to your profile. Keep about 40.
2. LLM scores each on title and abstract, one call per item, returning JSON:
   `{novelty, relevance, linkage, frontier, reason}` (1 to 5 each).

`score = 0.35*relevance + 0.30*novelty + 0.20*frontier + 0.15*linkage`

These weights are a starting guess; tune them from feedback.

**Step 3: store** everything above the threshold, capped at top k = 8.

**Step 4: fact extraction.** Chunk each article, extract up to i = 4 facts, each with a **verbatim supporting quote**. Code checks that the quote exists in the source and drops the fact if not. That gives at most 32 facts.

**Step 5: synthesis.** For each fact, retrieve up to 3 related past facts. Group facts into themes, write one section per theme in separate calls, then write the opening summary. Every line keeps its fact ids, so it links to its source.

**Step 6: feedback.** See section 7.

## 6. The 64k budget

This pipeline has no long chat, so the conversation history block you circled can shrink to nearly nothing. State lives in the database and each call gets a fresh context.

| Part | Tokens |
|---|---|
| System prompt and style guide | 4k |
| Memory (preferences, related facts) | 8k |
| Injected content (article chunk or facts) | 36k |
| Output and headroom | 16k |

Set `num_ctx` explicitly in Ollama; the default can be much smaller than 64k. If 64k doesn't fit on your hardware, use 32k and halve the chunk size, or send that step to OpenRouter. For hosted models, pick one with at least 64k context.

## 7. Report and feedback

Each paragraph or bullet has a stable id and these controls: thumbs up, thumbs down, note, "more like this", "stop showing this", plus the source link.

| Signal | Effect |
|---|---|
| Thumbs up / down | Adjusts weights for that topic, author and source |
| Note | Saved as is, and turned into a preference |
| "Stop showing this" | Hard filter in `profile.yaml` |
| Style comment | Updates the style guide, after you approve it |

Down-weights should fade over a few weeks so one bad day doesn't remove a topic for good.

## 8. Safety

Fetched pages are untrusted. The model that reads them gets no tools, only returns JSON, and the report UI escapes all HTML.

## 9. Build order

| Phase | Deliverable | Done when |
|---|---|---|
| 1 | arXiv + RSS, dedupe, embedding rank, plain Markdown report | It runs end to end |
| 2 | LLM ranking and fact extraction with quote check | You agree with most of the top 8 |
| 3 | Web UI with per-line feedback | Feedback is saved |
| 4 | Preference memory, past linkage, feedback changes ranking | Reports visibly shift after a week |
| 5 | More sources, scheduling, style tuning | You read it each morning |

Before phase 2, hand-label about 30 articles as read / skip. Use them to compare models and tune the score.

## 10. Open questions

- What GPU and RAM do you have? This decides context size and run time.
- Which 5 to 10 topics, authors and blogs should seed the profile?
- How long should the morning read be: 5 minutes or 15?
