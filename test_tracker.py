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


class TestV144Adversarial(unittest.TestCase):
    def _levels(self, systems=None, relations=None, status="measured"):
        systems = systems or ["sys"] * 7
        relations = relations or ["origin"] + ["correlation"] * 6
        return [(t, f"level{t}", f"ROOT_{t}", "field", status,
                 "evidence", systems[t], relations[t]) for t in range(7)]

    def test_correlation_across_systems_fails_closed(self):
        levels = self._levels(systems=["a"] * 3 + ["b"] * 4)
        _s, links = tracker.build_chain(levels)
        verdict, reason = tracker.verdict(levels, links)
        self.assertTrue(verdict.startswith("TRACKING GAP"), verdict)
        self.assertIn("system", reason.lower())

    def test_analogy_never_closes(self):
        levels = self._levels(
            systems=["a", "b", "b", "b", "b", "b", "b"],
            relations=["origin", "analogy"] + ["correlation"] * 5)
        _s, links = tracker.build_chain(levels)
        verdict, reason = tracker.verdict(levels, links)
        self.assertTrue(verdict.startswith("TRACKING GAP"), verdict)
        self.assertIn("analogy", reason.lower())
        adm = tracker.admissibility(levels, 0, 1, 0.9)
        self.assertNotEqual(adm["occurrence"], "admissible")

    def test_promotion_updates_state_and_checks_current(self):
        levels = self._levels(status="reported")
        ledger = tracker.Ledger()
        nucleus = tracker.Nucleus(ledger, levels)
        ok, _ = nucleus.promote("nucleus", "level4", "reported",
                                "measured", "direct_measurement")
        self.assertTrue(ok)
        self.assertEqual(nucleus.status_of("level4"), "measured")
        ok, _ = nucleus.promote("nucleus", "level4", "reported",
                                "measured", "direct_measurement")
        self.assertFalse(ok)  # stale origin
        ok, _ = nucleus.promote("nucleus", "no-such-level", "reported",
                                "measured", "direct_measurement")
        self.assertFalse(ok)

    def test_cli_rejects_coerced_t(self):
        import tempfile
        for bad in (True, 1.9, "1"):
            data = {"name": "bad", "levels": [
                {"t": bad if i == 0 else i, "label": f"l{i}",
                 "root": f"R{i}", "field": "f", "status": "measured",
                 "evidence": "e", "system_id": "sys",
                 "relation": "origin" if i == 0 else "correlation"}
                for i in range(7)]}
            with tempfile.NamedTemporaryFile(
                    "w", suffix=".json", delete=False) as fh:
                json.dump(data, fh)
                path = fh.name
            with self.assertRaises((ValueError, TypeError)):
                cli.load_case(path)

    def test_no_hardcoded_case_hypothesis(self):
        levels = self._levels()
        hyps = dict(tracker.competing_hypotheses(
            "Case A renamed", levels, 3, 4, 0.9))
        self.assertNotIn("neutrophils",
                         hyps["H2 selection/composition artefact"])
