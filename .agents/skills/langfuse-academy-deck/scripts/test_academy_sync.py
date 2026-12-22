"""Offline regressions: python3 -m unittest discover -s <scripts> -p 'test_*.py'."""
import argparse
import contextlib
import copy
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.error


spec = importlib.util.spec_from_file_location("academy_sync", Path(__file__).with_name("academy_sync.py"))
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


class HistoryTests(unittest.TestCase):
    def test_transient_history_errors_retry_without_hiding_drift(self):
        for error in (TimeoutError("socket timed out"), urllib.error.URLError("unreachable"),
                      urllib.error.HTTPError("https://api.github.com", 422, "timeout", {}, None)):
            with self.subTest(error=type(error).__name__), patch.object(sync, "api", side_effect=error) as api, \
                    patch.object(sync.time, "sleep"):
                self.assertIsNone(sync.commit_history("content/academy", "2026-11-03"))
                self.assertEqual(api.call_count, 2)

    def test_history_can_recover_on_retry(self):
        commits = [{"sha": "new"}]
        with patch.object(sync, "api", side_effect=[TimeoutError(), commits]), patch.object(sync.time, "sleep"):
            self.assertEqual(sync.commit_history("content/academy", "2026-11-03"), commits)

    def test_auth_and_rate_limit_errors_are_not_suppressed(self):
        for code in (401, 403, 429):
            error = urllib.error.HTTPError("https://api.github.com", code, "denied", {}, None)
            with self.subTest(code=code), patch.object(sync, "api", side_effect=error) as api:
                with self.assertRaises(urllib.error.HTTPError):
                    sync.commit_history("content/academy", "2026-11-03")
                self.assertEqual(api.call_count, 1)

    def test_socket_timeout_preserves_complete_check_report(self):
        path = "content/academy/tracing.mdx"
        lock = {"commit": "old", "commitDate": "2026-11-03", "lockedAt": "2026-11-03", "files": {path: "old-blob"}}
        output = io.StringIO()
        with patch.object(sync, "load_lock", return_value=lock), \
                patch.object(sync, "upstream", return_value=("new", "2026-11-19", {path: "new-blob"})), \
                patch.object(sync, "citations", return_value={}), \
                patch.object(sync, "api", side_effect=TimeoutError()), patch.object(sync.time, "sleep"), \
                contextlib.redirect_stdout(output):
            result = sync.cmd_check(argparse.Namespace(dir="unused", json=True))
        report = json.loads(output.getvalue())
        self.assertEqual(result, 1)
        self.assertEqual([item["path"] for item in report["changed"]], [path])
        self.assertEqual(report["commitsUnavailable"], ["content/academy", "components/academy"])


class SpanishCoverageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.deck = {"meta": {"date": "2026-11-03", "title": "Deck"},
                     "slides": [{"id": "one", "title": "A slide", "cards": [{"head": "One", "text": "Details"}]}]}
        self.sources = {"deck": {"own": {"meta.title": "Deck name"}},
                        "slides": {"one": {"pins": [{"fields": ["title", "cards[0]"],
                                                    "file": "content/academy/tracing.mdx", "quote": "Source"}]}}}
        (self.folder / "deck.json").write_text(json.dumps(self.deck))
        (self.folder / "deck.sources.json").write_text(json.dumps(self.sources))

    def check_spanish(self, spanish):
        (self.folder / "deck.es.json").write_text(json.dumps(spanish))
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = sync.cmd_pins(argparse.Namespace(dir=self.folder, offline=True, upstream=False, json=False))
        return result, output.getvalue()

    def test_same_date_translation_is_covered(self):
        spanish = copy.deepcopy(self.deck)
        spanish["slides"][0]["title"] = "Una diapositiva"
        self.assertEqual(self.check_spanish(spanish)[0], 0)

    def test_extra_spanish_card_needs_source(self):
        spanish = copy.deepcopy(self.deck)
        spanish["slides"][0]["cards"].append({"head": "Nuevo", "text": "Sin fuente"})
        result, output = self.check_spanish(spanish)
        self.assertEqual(result, 1)
        self.assertIn("deck.es.json: slide 1 (one): cards[1].head has no source pin", output)

    def test_extra_spanish_slide_needs_source(self):
        spanish = copy.deepcopy(self.deck)
        spanish["slides"].append({"id": "extra", "title": "Sin fuente"})
        result, output = self.check_spanish(spanish)
        self.assertEqual(result, 1)
        self.assertIn("deck.es.json: slide 2 (extra): title has no source pin", output)

    def test_older_spanish_edition_is_still_skipped(self):
        spanish = copy.deepcopy(self.deck)
        spanish["meta"]["date"] = "2026-10-01"
        spanish["slides"][0]["bottom"] = "Older content"
        result, output = self.check_spanish(spanish)
        self.assertEqual(result, 0)
        self.assertIn("its fields are not checked", output)


if __name__ == "__main__":
    unittest.main()
