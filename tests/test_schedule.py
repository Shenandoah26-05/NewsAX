import tempfile
import unittest
from pathlib import Path
from unittest import mock

from newsax import daily, schedule


class ScheduleTest(unittest.TestCase):
    def test_script_runs_daily_at_the_time_and_catches_up(self):
        script = schedule.install_script("07:00", python="C:/a b/pythonw.exe", folder="C:/it's here")
        self.assertIn("-Daily -At '07:00'", script)
        self.assertIn("-StartWhenAvailable", script)
        self.assertIn("'C:/it''s here'", script)
        self.assertNotIn("-WakeToRun", script)

    def test_anything_but_a_time_is_refused(self):
        for bad in ("7am", "25:00", "07:00'; calc; '", ""):
            with self.subTest(bad), self.assertRaises(schedule.ScheduleError):
                schedule.install_script(bad)


class DailyTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.log = Path(folder.name) / "daily.log"
        for target, value in (("LOG", self.log), ("start_ollama", lambda: True), ("load", lambda: {})):
            patcher = mock.patch.object(daily, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_success_and_failure_are_logged(self):
        with mock.patch.object(daily, "run", return_value={"report": "r.md", "errors": ["one feed down"]}):
            self.assertEqual(daily.main(), 0)
        with mock.patch.object(daily, "run", side_effect=RuntimeError("model stopped")):
            self.assertEqual(daily.main(), 1)
        text = self.log.read_text(encoding="utf-8")
        for expected in ("Report written: r.md", "Problem: one feed down", "RuntimeError: model stopped"):
            self.assertIn(expected, text)


if __name__ == "__main__":
    unittest.main()
