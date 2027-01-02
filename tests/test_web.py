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

    def react(self, kind, note="", line="L2", client=None):
        body = {"report_id": 1, "line_id": line, "kind": kind, "note": note}
        return (client or self.client).post("/feedback", json=body)

    def test_buttons_switch_and_up_replaces_down(self):
        self.save(REPORT)
        self.assertEqual(self.react("down").json(), {"down": ""})
        self.assertEqual(self.react("up").json(), {"up": ""})
        self.assertEqual(self.react("more").json(), {"up": "", "more": ""})
        self.assertEqual(self.react("up").json(), {"more": ""})

    def test_feedback_is_still_there_after_a_restart(self):
        self.save(REPORT)
        self.react("stop")
        self.react("note", "first")
        self.react("note", BAD)
        restarted = TestClient(create_app(self.config), base_url="http://localhost")
        page = restarted.get("/").text
        self.assertIn('data-kind="stop" aria-pressed="true"', page)
        self.assertNotIn(BAD, page)
        self.assertNotIn("first", page)
        self.assertEqual(self.react("note", "  ", client=restarted).json(), {"stop": ""})

    def test_bad_requests_are_refused(self):
        self.save(REPORT)
        self.assertEqual(self.react("up", line="L99").status_code, 400)
        self.assertEqual(self.react("love").status_code, 400)
        form = self.client.post("/feedback", data={"report_id": 1, "line_id": "L2", "kind": "up"})
        self.assertEqual(form.status_code, 422)

    def test_other_host_names_are_refused(self):
        self.assertEqual(self.client.get("/", headers={"Host": "evil.example"}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
