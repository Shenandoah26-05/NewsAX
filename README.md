# NewsAX: Morning Insights Agent

An agent that collects new research and blog posts, picks what matters to you, and writes a short report every morning. It learns from your feedback. It is in early development.

- [Plan](PLAN.md)
- [Architecture diagrams](diagrams/all-phases.md)
- [Tracker](TRACKER.md)
- [Original sketch](plan.png)

## Run

`python -m newsax run` does everything and writes `reports/report-DATE.md`. Ollama must be running with the `all-minilm`, `llama3.2` and `qwen2.5:3b` models.
`python -m newsax web` opens the latest report at http://localhost:8000, where you can react to each line.
`python -m newsax schedule 07:00` writes the report every morning; `unschedule` stops it.
It runs while you are signed in, catches up if the PC was off, and logs to `data/daily.log`.
`python -m newsax facts` shows the key facts of the best articles, with quotes.
`python -m newsax evaluate` checks the ranking against your marks in `labels.csv`.

Needs Python 3.11 or newer. Sources: arXiv, OpenAlex, blogs, Substacks and news feeds (listed in `config.toml`). Settings are in `config.toml`.

```
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m newsax               # show the loaded settings
python -m unittest             # run the tests
python -m newsax arxiv "language models"   # recent papers
python -m newsax blogs                     # recent blog posts
python -m newsax collect                   # fetch all sources, store only new items
python -m newsax rank                      # sort them by the topics in profile.yaml
```

To check a model connection:

```
python -m newsax check-llm ollama llama3.2
python -m newsax check-llm openrouter <model-id>
```

OpenRouter needs a key: copy `.env.example` to `.env` and add it there.

## Tracker website

```
python build_tracker.py --serve
```

Opens the board at http://localhost:8765, where you can mark tickets. `tracker.html` is a read-only copy.
