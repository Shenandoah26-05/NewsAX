import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from newsax import llm

BUDGET = {"context": 64000, "output": 16000}
SCHEMA = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}


def reply(provider, content):
    message = {"content": content}
    return {"message": message} if provider == "ollama" else {"choices": [{"message": message}]}


class LLMTest(unittest.TestCase):
    def ask(self, provider, content):
        with mock.patch.object(llm, "post", return_value=reply(provider, content)) as post, \
             mock.patch.object(llm, "api_key", return_value="test-key"):
            return llm.ask_json(provider, "some-model", "hi", SCHEMA, BUDGET), post.call_args

    def test_ollama_request_and_answer(self):
        answer, call = self.ask("ollama", '{"ok": true}')
        self.assertEqual(answer, {"ok": True})
        self.assertEqual(call.args[1]["options"]["num_ctx"], 64000)
        self.assertEqual(call.args[1]["format"], SCHEMA)

    def test_openrouter_request_and_answer(self):
        answer, call = self.ask("openrouter", '{"ok": false}')
        self.assertEqual(answer, {"ok": False})
        self.assertEqual(call.args[1]["response_format"]["json_schema"]["schema"], SCHEMA)
        self.assertEqual(call.args[2], {"Authorization": "Bearer test-key"})
        self.assertEqual(call.args[1]["provider"]["only"], ["deepinfra", "reka"])

    def test_bad_answers_are_rejected(self):
        for content in ("not json", json.dumps({"other": 1}), "[1]"):
            with self.subTest(content), self.assertRaises(llm.LLMError):
                self.ask("ollama", content)

    def test_missing_model_is_rejected(self):
        with self.assertRaises(llm.LLMError):
            llm.ask_json("ollama", "", "hi", SCHEMA, BUDGET)

    def test_key_is_read_from_env_file(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(os.environ, clear=True):
            path = Path(folder) / ".env"
            with self.assertRaises(llm.LLMError):
                llm.api_key(path)
            path.write_text('OPENROUTER_API_KEY="abc"\n', encoding="utf-8")
            self.assertEqual(llm.api_key(path), "abc")


if __name__ == "__main__":
    unittest.main()
