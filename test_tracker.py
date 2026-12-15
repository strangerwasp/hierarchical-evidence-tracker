#!/usr/bin/env python3
"""Tests. Run: python3 -m unittest -v"""
import json
import pathlib
import subprocess
import sys
import unittest

import cli
import tracker

HERE = pathlib.Path(__file__).parent


class TestGate(unittest.TestCase):
    def test_weak_base_example(self):
        name, levels = cli.load_case(HERE / "examples/weak-base.json")
        report = cli.audit(name, levels)
        self.assertTrue(report["verdict"].startswith("TRACKING GAP"))

    def test_intact_control_opens(self):
        name, levels = cli.load_case(HERE / "examples/intact-control.json")
        report = cli.audit(name, levels)
        self.assertTrue(report["verdict"].startswith("COHERENT"))

    def test_every_weak_base_closes(self):
        for status in sorted(tracker.WEAK_BASE):
            levels = [(t, f"level{t}", f"ROOT_{t}", "field",
                       status if t == 0 else "measured", "evidence")
                      for t in range(7)]
            _sigs, links = tracker.build_chain(levels)
            verdict, _reason = tracker.verdict(levels, links)
            self.assertTrue(verdict.startswith("TRACKING GAP"), status)

    def test_unregistered_status_fails_closed(self):
        self.assertEqual(tracker.status_severity("invented"), float("inf"))

    def test_threshold_is_recalibrated_value(self):
        self.assertEqual(tracker.DECISION_THRESHOLD, 0.676)


class TestInvariants(unittest.TestCase):
    def test_constitutional_invariants_pass(self):
        for name, passed, detail in tracker.constitutional_invariants():
            self.assertTrue(passed, f"{name}: {detail}")

    def test_adversarial_controls_pass(self):
        checks = tracker.show_adversarial_controls_v139()
        self.assertEqual(checks, 71)

    def test_builtin_cases_keep_verdicts(self):
        _sigs, links = tracker.build_chain(tracker.LEVELS)
        verdict, _reason = tracker.verdict(tracker.LEVELS, links)
        self.assertTrue(verdict.startswith("TRACKING GAP"))


class TestCli(unittest.TestCase):
    def test_cli_json_output(self):
        out = subprocess.run(
            [sys.executable, "cli.py", "examples/weak-base.json", "--json"],
            cwd=HERE, capture_output=True, text=True, check=True)
        report = json.loads(out.stdout)
        self.assertTrue(report["verdict"].startswith("TRACKING GAP"))
        self.assertEqual(len(report["links"]), 6)


if __name__ == "__main__":
    unittest.main()
