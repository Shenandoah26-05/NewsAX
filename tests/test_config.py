import tempfile
import unittest
from pathlib import Path

from newsax.config import DEFAULT_PATH, ConfigError, load


class ConfigTest(unittest.TestCase):
    def load_changed(self, old, new):
        text = DEFAULT_PATH.read_text(encoding="utf-8").replace(old, new, 1)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.toml"
            path.write_text(text, encoding="utf-8")
            return load(path)

    def test_project_config_loads(self):
        self.assertEqual(load()["budget"]["context"], 64000)

    def test_unknown_provider_is_rejected(self):
        with self.assertRaises(ConfigError):
            self.load_changed('provider = "ollama"', 'provider = "other"')

    def test_budget_over_context_is_rejected(self):
        with self.assertRaises(ConfigError):
            self.load_changed("content = 36000", "content = 90000")

    def test_missing_file_is_rejected(self):
        with self.assertRaises(ConfigError):
            load("no-such-file.toml")


if __name__ == "__main__":
    unittest.main()
