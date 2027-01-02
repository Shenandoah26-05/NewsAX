"""python -m newsax                             show the loaded settings
python -m newsax check-llm PROVIDER MODEL   send a test prompt and print the JSON
python -m newsax arxiv "QUERY"              list recent arXiv papers
python -m newsax blogs                      list recent blog posts
python -m newsax collect                    fetch everything and keep only new items
python -m newsax rank                       sort stored items by your interests
python -m newsax run                        collect, rank and write today's report
python -m newsax evaluate                   compare the ranking with labels.csv
python -m newsax facts                      pull facts from today's best articles
python -m newsax web                        show the latest report in the browser
python -m newsax learn                      turn your notes into preferences
python -m newsax search "QUERY"             find past facts by meaning
python -m newsax schedule HH:MM             write the report every day at this time (Windows)
python -m newsax unschedule                 stop the daily run"""
import sys

from .config import PROVIDERS, STEPS, ConfigError, load
from .db import connect
from .llm import LLMError, ask_json
from .sources import arxiv

CHECK_PROMPT = "Is this about AI research: 'A new method makes language models faster'? Give a short reason."
CHECK_SCHEMA = {
    "type": "object",
    "properties": {"about_ai": {"type": "boolean"}, "reason": {"type": "string"}},
    "required": ["about_ai", "reason"],
    "additionalProperties": False,
}


def main(args):
    try:
        config = load()
        if not args:
            print("Config loaded.")
            for step in STEPS:
                llm = config["llm"][step]
                print(f"  {step:<11}{llm['provider']:<12}{llm.get('model') or '(model not set)'}")
            print(f"  context    {config['budget']['context']} tokens")
        elif len(args) == 3 and args[0] == "check-llm" and args[1] in PROVIDERS:
            print(ask_json(args[1], args[2], CHECK_PROMPT, CHECK_SCHEMA, config["budget"]))
        elif len(args) == 2 and args[0] == "arxiv":
            for paper in arxiv.fetch(args[1], limit=5):
                print(f"{paper.published:%Y-%m-%d}  {paper.title}\n            {paper.url}")
        elif args == ["blogs"]:
            from .sources import blogs  # needs the libraries in requirements.txt
            errors = []
            for post in blogs.fetch("", feeds=config["sources"]["blogs"], limit=2, errors=errors):
                print(f"{post.published:%Y-%m-%d}  {post.title}  ({len(post.text)} characters)\n            {post.url}")
            for error in errors:
                print(f"Skipped {error}")
        elif args == ["collect"]:
            from .collect import collect
            connection = connect(config["paths"]["database"])
            found, added, errors = collect(config, connection)
            connection.close()
            print(f"Found {found} items, {added} new.")
            for error in errors:
                print(f"Skipped {error}")
        elif args == ["rank"]:
            from .rank import load_profile, rank
            connection = connect(config["paths"]["database"])
            best = rank(config, connection, load_profile())
            connection.close()
            for score, title, url in best[:10]:
                print(f"{score:.2f}  {title}\n      {url}")
            print(f"{len(best)} candidates kept." if best else "Nothing to rank. Run collect first.")
        elif args == ["run"]:
            from .flow import run
            print(f"Report written: {run(config)['report']}")
        elif args == ["evaluate"]:
            from .evaluate import evaluate
            from .rank import load_profile
            connection = connect(config["paths"]["database"])
            wanted, by_similarity, by_model = evaluate(config, connection, load_profile())
            connection.close()
            print(f"Of the {wanted} articles you marked 'read', found in each method's top {wanted}:")
            print(f"  similarity only  {by_similarity}")
            print(f"  model scoring    {by_model}")
        elif args == ["facts"]:
            from .facts import facts_for
            from .rank import load_profile, rank
            from .score import score
            connection = connect(config["paths"]["database"])
            profile, errors = load_profile(), []
            for _, title, url, _ in score(config, connection, profile, rank(config, connection, profile), errors):
                print(f"\n{title}\n  {url}")
                for item in facts_for(config, connection, url):
                    print(f"  - {item['fact']}\n    \"{item['quote']}\"")
            connection.close()
        elif args == ["web"]:
            import uvicorn
            from .web import create_app
            print("Report at http://localhost:8000 (Ctrl+C to stop)")
            uvicorn.run(create_app(config), host="127.0.0.1", port=8000, log_level="warning")
        elif args == ["learn"]:
            from .memory import learn
            connection = connect(config["paths"]["database"])
            errors = []
            learned = learn(config, connection, errors)
            connection.close()
            print("\n".join(f"- {p}" for p in learned) or "Nothing learned yet. Add a note on a report line.")
            for error in errors:
                print(f"Skipped {error}")
        elif len(args) == 2 and args[0] == "search":
            from .memory import search_facts
            connection = connect(config["paths"]["database"])
            found = search_facts(config, connection, args[1])
            connection.close()
            for similarity, fact, title, url in found:
                print(f"{similarity:.2f}  {fact}\n      {title}\n      {url}")
            if not found:
                print("No saved facts yet. Run the daily run first.")
        elif (len(args) == 2 and args[0] == "schedule") or args == ["unschedule"]:
            from . import schedule
            try:
                if args[0] == "schedule":
                    schedule.install(args[1])
                    print(f"The report will be written every day at {args[1]}. Log: data/daily.log")
                else:
                    schedule.remove()
                    print("The daily run is removed.")
            except schedule.ScheduleError as e:
                sys.exit(f"Schedule error: {e}")
        else:
            sys.exit(__doc__)
    except ConfigError as e:
        sys.exit(f"Config error: {e}")
    except arxiv.SourceError as e:
        sys.exit(f"Source error: {e}")
    except LLMError as e:
        sys.exit(f"Model error: {e}")


if __name__ == "__main__":
    main(sys.argv[1:])
