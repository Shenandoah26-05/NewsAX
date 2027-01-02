"""One doorway to the models: ask a question, get JSON back from Ollama or OpenRouter."""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from .chunk import estimate_tokens

OLLAMA_URL = "http://localhost:11434/api/chat"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
# the only companies OpenRouter may send our requests to
OPENROUTER_PROVIDERS = ["deepinfra", "reka"]
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
TIMEOUT = 600  # seconds; local models can be slow on the first call


class LLMError(Exception):
    pass


def api_key(env_file=ENV_FILE):
    """OPENROUTER_API_KEY from the environment, otherwise from .env."""
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key and Path(env_file).exists():
        for line in Path(env_file).read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "OPENROUTER_API_KEY":
                key = value.strip().strip("\"'")
    if not key:
        raise LLMError("No OpenRouter key. Add OPENROUTER_API_KEY=your-key to the .env file.")
    return key


def post(url, body, headers=None):
    request = urllib.request.Request(url, json.dumps(body).encode(),
                                     {"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        raise LLMError(f"{url} returned {e.code}: {e.read().decode(errors='replace')[:300]}")
    except (OSError, ValueError) as e:
        raise LLMError(f"Could not get a reply from {url}: {e}")


def ask_json(provider, model, prompt, schema, budget):
    """Returns the model's answer as a dict that has the schema's required keys."""
    if not model:
        raise LLMError("No model set. Fill in 'model' in config.toml.")
    size = estimate_tokens(prompt) + budget["output"]
    if size > budget["context"]:
        raise LLMError(f"Call needs about {size} tokens, over the limit of {budget['context']}.")
    messages = [{"role": "user", "content": prompt}]

    if provider == "ollama":
        reply = post(OLLAMA_URL, {
            "model": model, "messages": messages, "format": schema, "stream": False,
            "options": {"num_ctx": budget["context"], "num_predict": budget["output"], "temperature": 0}})
    elif provider == "openrouter":
        reply = post(OPENROUTER_URL, {
            "model": model, "messages": messages, "max_tokens": budget["output"], "temperature": 0,
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "answer", "strict": True, "schema": schema}},
            # only these companies, and only if they honour the JSON schema
            "provider": {"only": OPENROUTER_PROVIDERS, "require_parameters": True}},
            {"Authorization": f"Bearer {api_key()}"})
    else:
        raise LLMError(f"Unknown provider: {provider}")

    try:
        message = reply["message"] if provider == "ollama" else reply["choices"][0]["message"]
        answer = json.loads(message["content"])
    except (KeyError, IndexError, TypeError, ValueError):
        raise LLMError(f"Reply was not valid JSON: {json.dumps(reply)[:300]}")

    if not isinstance(answer, dict) or any(k not in answer for k in schema.get("required", [])):
        raise LLMError(f"Reply is missing required fields: {answer}")
    return answer
