#!/usr/bin/env python3
"""Regression checks for the loop diagram's field-level source pins (offline)."""
import copy
import importlib.util
import json
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
DECK_DIR = ROOT / "langfuse-assets/customer-enablement/academy-foundations"
SPEC = importlib.util.spec_from_file_location("academy_sync", HERE / "academy_sync.py")
SYNC = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SYNC)


class LoopSourcePinsTest(unittest.TestCase):
    def setUp(self):
        self.deck = json.loads((DECK_DIR / "deck.json").read_text())
        self.sources = json.loads((DECK_DIR / "deck.sources.json").read_text())

    def test_separator_source_flags_only_tag_strings(self):
        pins, _, problems = SYNC.read_pins(self.deck, self.sources)
        self.assertEqual(problems, [])
        separator = [p for p in pins if p["quote"] == '{station.meta.join(", ")}']
        self.assertEqual(len(separator), 1)
        # A punctuation change must not authorize rewriting tile halves or stage names.
        self.assertEqual(
            separator[0]["fields"],
            [("stageTiles", stage, "tags") for stage in self.deck["stages"]],
        )

    def test_separator_source_does_not_cover_new_tile_fields(self):
        deck = copy.deepcopy(self.deck)
        deck["stageTiles"]["new-stage"] = {"half": "Offline", "tags": "new concept"}
        pins, own, problems = SYNC.read_pins(deck, self.sources)
        self.assertEqual(problems, [])
        _, missing = SYNC.coverage(deck, pins, own)
        self.assertEqual(
            missing,
            ["deck: stageTiles.new-stage.half", "deck: stageTiles.new-stage.tags"],
        )

    def test_return_lines_have_coverage(self):
        pins, own, problems = SYNC.read_pins(self.deck, self.sources)
        self.assertEqual(problems, [])
        _, missing = SYNC.coverage(self.deck, pins, own)
        self.assertEqual(missing, [])
        # A fourth path must get its own supporting passage.
        deck = copy.deepcopy(self.deck)
        deck["loopReturns"].append({"from": "datasets", "to": "trace", "label": "Iterate"})
        _, missing = SYNC.coverage(deck, pins, own)
        self.assertEqual(
            missing,
            [f"deck: loopReturns[3].{field}" for field in ("from", "to", "label")],
        )


if __name__ == "__main__":
    unittest.main()
