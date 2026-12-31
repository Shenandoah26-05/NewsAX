"""python -m newsax: reads the config and shows what the agent will use."""
import sys

from .config import STEPS, ConfigError, load


def main():
    try:
        config = load()
    except ConfigError as e:
        sys.exit(f"Config error: {e}")
    print("Config loaded.")
    for step in STEPS:
        llm = config["llm"][step]
        print(f"  {step:<11}{llm['provider']:<12}{llm.get('model') or '(model not set)'}")
    print(f"  context    {config['budget']['context']} tokens")


if __name__ == "__main__":
    main()
