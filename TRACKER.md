# Morning Insights Agent: Tracker

References: [plan](PLAN.md) · [diagrams](diagrams/all-phases.md)

**Status:** ⬜ To do · 🟨 In progress · ✅ Done · ⛔ Blocked

## Progress

| Phase | Done | Total |
|---|---|---|
| 1. Basic flow | 8 | 8 |
| 2. Pick and read well | 8 | 8 |
| 3. Your reactions | 4 | 5 |
| 4. Learning | 5 | 5 |
| 5. Daily use | 3 | 5 |
| **All** | **28** | **31** |

**Next up:** T17, T29

## How we work

1. Take one batch: tickets on the same concept, done together.
2. Mark them 🟨, build, then check each "Done when".
3. Mark them ✅ with the date, update Progress and Next up, and add a line to the Log.
4. To mark tickets on the website, run `python build_tracker.py --serve`. After editing this file by hand, run `python build_tracker.py`.

## Phase 1: Basic flow

| ID | Batch | Ticket | Needs | Done when | Status |
|---|---|---|---|---|---|
| T01 | A. Setup | Project skeleton and config file | - | A command runs and reads the config | ✅ 2027-01-01 |
| T02 | A. Setup | LLM layer (tested with Ollama) | T01 | A test prompt returns valid JSON from Ollama | ✅ 2027-01-01 |
| T03 | A. Setup | SQLite tables and seen list | T01 | A saved item is recognised the second time | ✅ 2027-01-01 |
| T04 | B. Sources | arXiv fetcher | T01 | Returns recent papers for one query | ✅ 2027-01-01 |
| T05 | B. Sources | Blog RSS fetcher and text cleaning | T01 | Returns clean article text from 3 blogs | ✅ 2027-01-01 |
| T06 | B. Sources | Remove duplicates | T03, T04, T05 | A second run adds no repeats | ✅ 2027-01-01 |
| T07 | C. First report | `profile.yaml`, embeddings and similarity rank | T06 | On-topic items come out on top | ✅ 2027-01-01 |
| T08 | C. First report | Pipeline that writes the report | T07 | One command runs start to finish | ✅ 2027-01-01 |

## Phase 2: Pick and read well

| ID | Batch | Ticket | Needs | Done when | Status |
|---|---|---|---|---|---|
| T31 | D. Ranking | Live test of OpenRouter (later) | T02 | The same test prompt returns valid JSON from OpenRouter | ✅ 2027-01-03 |
| T09 | D. Ranking | Hand-label about 30 articles (you) | T08 | Each is marked read or skip | ✅ 2027-01-01 |
| T10 | D. Ranking | LLM scoring, threshold and top 8 | T02, T09 | You agree with most of the top 8 | ✅ 2027-01-01 |
| T11 | D. Ranking | Compare models on the labelled set | T10 | A default model is chosen | ✅ 2027-01-03 |
| T12 | E. Facts | Split articles into chunks within the budget | T02, T08 | No call goes over 64k | ✅ 2027-01-01 |
| T13 | E. Facts | Fact extraction, up to 4 per article | T10, T12 | Each fact has a quote | ✅ 2027-01-01 |
| T14 | E. Facts | Quote check | T13 | A fake quote is dropped | ✅ 2027-01-01 |
| T15 | E. Facts | Store articles and facts | T03, T14 | Each fact traces back to its source | ✅ 2027-01-01 |

## Phase 3: Your reactions

| ID | Batch | Ticket | Needs | Done when | Status |
|---|---|---|---|---|---|
| T16 | F. Writing | Synthesizer: themes, sections and summary | T15 | Every line links to a source | ✅ 2027-01-01 |
| T17 | F. Writing | Style guide from your writing preferences (needs your input) | T16 | You like how it reads | 🟨 |
| T18 | G. Web and feedback | Report web page (FastAPI + HTMX), HTML escaped | T16 | The report opens in a browser | ✅ 2027-01-02 |
| T19 | G. Web and feedback | Thumbs, notes, "more like this", "stop showing" | T18 | Buttons work on every line | ✅ 2027-01-02 |
| T20 | G. Web and feedback | Save feedback to SQLite | T19 | Feedback is still there after a restart | ✅ 2027-01-02 |

## Phase 4: Learning

| ID | Batch | Ticket | Needs | Done when | Status |
|---|---|---|---|---|---|
| T21 | H. Memory | Learn preferences from your notes | T20 | A note shows up as a preference | ✅ 2027-01-02 |
| T22 | H. Memory | Make past facts searchable | T15 | A search returns related facts | ✅ 2027-01-02 |
| T23 | H. Memory | Link today's news to past reports | T16, T22 | The report mentions a real earlier item | ✅ 2027-01-03 |
| T24 | I. Adapting | Feedback changes ranking and filters, with fade-out | T20, T21 | A thumbs down lowers similar items | ✅ 2027-01-03 |
| T25 | I. Adapting | Queries use preferences, plus 1 or 2 exploratory | T21 | Queries change after feedback | ✅ 2027-01-03 |

## Phase 5: Daily use

| ID | Batch | Ticket | Needs | Done when | Status |
|---|---|---|---|---|---|
| T26 | J. More sources | Substack and OpenAlex | T08 | Both show up in candidates | ✅ 2027-01-01 |
| T27 | J. More sources | Reddit (optional): check what is allowed first | T08 | Added, or dropped with a reason | ✅ 2027-01-03 |
| T28 | K. Reliability | Resume from checkpoint; one bad source doesn't stop the run | T08 | A forced failure recovers | ✅ 2027-01-01 |
| T29 | K. Reliability | Daily schedule | T28 | A report is there each morning | 🟨 |
| T30 | K. Reliability | One-week trial and style tuning | T24, T29 | You read it 5 days in a row | ⬜ |

## Log

| Date | Tickets | Notes |
|---|---|---|
| 2027-01-01 | T01 | doing |
| 2027-01-01 | T01 | done |
| 2027-01-01 | T02 | doing |
| 2027-01-01 | T03 | done |
| 2027-01-01 | T04 | done |
| 2027-01-01 | T05 | done |
| 2027-01-01 | T06 | done |
| 2027-01-01 | T07 | done |
| 2027-01-01 | T08 | done |
| 2027-01-01 | T09 | doing |
| 2027-01-01 | T09 | done |
| 2027-01-01 | T28 | done |
| 2027-01-01 | T02 | done |
| 2027-01-01 | T10 | doing |
| 2027-01-01 | T26 | done |
| 2027-01-01 | T12 | done |
| 2027-01-01 | T10 | done |
| 2027-01-01 | T13 | doing |
| 2027-01-01 | T13 | done |
| 2027-01-01 | T14 | done |
| 2027-01-01 | T15 | done |
| 2027-01-01 | T16 | done |
| 2027-01-01 | T17 | doing |
| 2027-01-02 | T18 | done |
| 2027-01-02 | T19 | done |
| 2027-01-02 | T20 | done |
| 2027-01-02 | T21 | done |
| 2027-01-02 | T22 | done |
| 2027-01-03 | T23 | done |
| 2027-01-03 | T24 | done |
| 2027-01-03 | T25 | done |
| 2027-01-03 | T29 | doing |
| 2027-01-03 | T27 | done |
| 2027-01-03 | T31 | done |
| 2027-01-03 | T11 | done |
