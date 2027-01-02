import json
import unittest
from datetime import datetime, timezone
from unittest import mock

from newsax import db, memory
from newsax.feedback import react
from newsax.llm import LLMError
from newsax.sources import Document

CONFIG = {"llm": {"extraction": {"provider": "ollama", "model": "m"}}, "embeddings": {"model": "e"}}
REPORT = {"summary": [{"id": "L1", "text": "A new benchmark.", "ids": []}], "sections": []}


def fake_embed(model, texts):
    return [[1.0, 0.0] if "memory" in t.lower() else [0.0, 1.0] for t in texts]


class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.db = db.connect(":memory:")
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute("INSERT INTO reports (body) VALUES (?)", (json.dumps(REPORT),))

    def test_a_note_becomes_a_preference_once_and_follows_changes(self):
        react(self.db, 1, "L1", "note", "fewer benchmarks please")
        with mock.patch.object(memory, "ask_json", return_value={"preference": "Wants fewer benchmarks."}) as ask:
            self.assertEqual(memory.learn(CONFIG, self.db), ["Wants fewer benchmarks."])
            self.assertEqual(memory.learn(CONFIG, self.db), ["Wants fewer benchmarks."])
        self.assertEqual(ask.call_count, 1)
        self.assertIn("A new benchmark.", ask.call_args.args[2])
        react(self.db, 1, "L1", "note", "")
        self.assertEqual(memory.learn(CONFIG, self.db), [])

    def test_a_failed_note_is_tried_again(self):
        react(self.db, 1, "L1", "note", "more tools")
        errors = []
        with mock.patch.object(memory, "ask_json", side_effect=LLMError("off")):
            self.assertEqual(memory.learn(CONFIG, self.db, errors), [])
        with mock.patch.object(memory, "ask_json", return_value={"preference": "Likes tools."}):
            self.assertEqual(memory.learn(CONFIG, self.db), ["Likes tools."])
        self.assertEqual(len(errors), 1)

    def test_search_returns_related_facts_and_drops_replaced_ones(self):
        db.save_if_new(self.db, Document("https://e.com/1", "A post", "t", "blog", datetime.now(timezone.utc)))
        add = "INSERT INTO facts (article_id, text, quote) VALUES (1, ?, 'q')"
        with self.db:
            self.db.execute(add, ("Robots walk.",))
            self.db.execute(add, ("Agent memory improves.",))
        with mock.patch.object(memory.rank, "embed", side_effect=fake_embed):
            self.assertEqual(memory.search_facts(CONFIG, self.db, "memory", 1)[0][1], "Agent memory improves.")
            with self.db:
                self.db.execute("DELETE FROM facts")
                self.db.execute(add, ("Memory was rebuilt.",))  # may reuse an old id
            found = memory.search_facts(CONFIG, self.db, "memory")
        self.assertEqual([f[1] for f in found], ["Memory was rebuilt."])


if __name__ == "__main__":
    unittest.main()
