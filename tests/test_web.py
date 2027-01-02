import json
import tempfile
import unittest

from fastapi.testclient import TestClient

from newsax.db import connect
from newsax.web import create_app

BAD = "<script>alert(1)</script>"
REPORT = {"facts": [{"id": 1, "fact": "f", "quote": BAD, "url": "https://e.com/1"},
                    {"id": 2, "fact": "f", "quote": "q", "url": "javascript:alert(1)"}],
          "articles": [[4.0, BAD, "https://e.com/1", ""], [3.0, "Odd link", "javascript:alert(1)", ""]],
          "summary": [{"id": "L1", "text": BAD, "ids": [1]}],
          "sections": [{"theme": BAD, "lines": [{"id": "L2", "text": "Agents remember.", "ids": [1, 2]}]}]}


class WebTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.config = {"paths": {"database": f"{folder.name}/t.db"}}
        self.client = TestClient(create_app(self.config), base_url="http://localhost")

    def save(self, report):
        db = connect(self.config["paths"]["database"])
        with db:
            db.execute("INSERT INTO reports (body) VALUES (?)", (json.dumps(report),))
        db.close()

    def test_says_so_when_there_is_no_report(self):
        self.assertIn("No report yet", self.client.get("/").text)

    def test_latest_report_is_shown_with_links_and_line_ids(self):
        self.save(REPORT)
        page = self.client.get("/").text
        self.assertIn('<li id="L2">Agents remember.', page)
        self.assertIn('href="https://e.com/1"', page)

    def test_web_text_cannot_run_as_code(self):
        self.save(REPORT)
        response = self.client.get("/")
        self.assertNotIn(BAD, response.text)
        self.assertNotIn('href="javascript:', response.text)
        self.assertIn("default-src 'none'", response.headers["content-security-policy"])

    def test_other_host_names_are_refused(self):
        self.assertEqual(self.client.get("/", headers={"Host": "evil.example"}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
