# NewsAX: Morning Insights Agent

An agent that collects new research and blog posts, picks what matters to you, and writes a short report every morning. It learns from your feedback. It is in the planning stage; no agent code has been written yet.

- [Plan](PLAN.md)
- [Architecture diagrams](diagrams/all-phases.md)
- [Tracker](TRACKER.md)
- [Original sketch](plan.png)

## Tracker website

```
python build_tracker.py --serve
```

Opens the board at http://localhost:8765, where you can mark tickets. `tracker.html` is a read-only copy.
