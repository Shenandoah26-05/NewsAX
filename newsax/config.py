"""Loads and checks config.toml."""
import tomllib
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "config.toml"
STEPS = ("scoring", "extraction", "synthesis")
PROVIDERS = ("ollama", "openrouter")


class ConfigError(Exception):
    pass


def load(path=DEFAULT_PATH):
    try:
        with open(path, "rb") as f:
            config = tomllib.load(f)
    except FileNotFoundError:
        raise ConfigError(f"Config file not found: {path}")
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{path} is not valid TOML: {e}")

    for step in STEPS:
        provider = config.get("llm", {}).get(step, {}).get("provider")
        if provider not in PROVIDERS:
            raise ConfigError(f"[llm.{step}] provider must be one of: {', '.join(PROVIDERS)}")

    budget = config.get("budget", {})
    parts = ("system", "memory", "content", "output")
    if not all(isinstance(budget.get(k), int) for k in parts + ("context",)):
        raise ConfigError("[budget] needs whole numbers for context, " + ", ".join(parts))
    if sum(budget[k] for k in parts) > budget["context"]:
        raise ConfigError("[budget] parts add up to more than context")
    return config
