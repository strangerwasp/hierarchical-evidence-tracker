#!/usr/bin/env python3
"""Tests. Run: python3 -m unittest -v"""
import contextlib
import io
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
                       status if t == 0 else "measured", "evidence",
                       "sys", "origin" if t == 0 else "correlation")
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


class TestV145Adversarial(unittest.TestCase):
    """Fifth audit bypasses, written before the fix."""

    def _levels(self, systems=None, relations=None, status="measured",
                labels=None):
        systems = systems or ["sys"] * 7
        relations = relations or ["origin"] + ["correlation"] * 6
        labels = labels or [f"level{t}" for t in range(7)]
        return [(t, labels[t], f"ROOT_{t}", "field", status,
                 "evidence", systems[t], relations[t]) for t in range(7)]

    def test_legacy_six_tuple_fails_closed_no_inherited_identity(self):
        legacy = [(t, f"level{t}", f"ROOT_{t}", "field", "measured",
                   "evidence") for t in range(7)]
        with self.assertRaises(ValueError):
            tracker.build_chain(legacy)
        verdict, reason = tracker.verdict(
            legacy, [(i, i + 1, 0.9) for i in range(6)])
        self.assertTrue(verdict.startswith("TRACKING GAP"), verdict)
        self.assertIn("system_id", reason)

    def test_first_level_must_be_origin(self):
        levels = self._levels(relations=["correlation"] * 7)
        _s, links = tracker.build_chain(levels)
        verdict, reason = tracker.verdict(levels, links)
        self.assertTrue(verdict.startswith("TRACKING GAP"), verdict)
        self.assertIn("origin", reason)

    def test_duplicate_label_rejected(self):
        labels = [f"level{t}" for t in range(7)]
        labels[3] = labels[2]
        levels = self._levels(labels=labels)
        _s, links = tracker.build_chain(levels)
        verdict, reason = tracker.verdict(levels, links)
        self.assertTrue(verdict.startswith("TRACKING GAP"), verdict)
        self.assertIn("duplicate", reason.lower())
        with self.assertRaises(ValueError):
            tracker.Nucleus(tracker.Ledger(), levels)

    def test_register_level_initial_only_no_mutation(self):
        levels = self._levels(status="reported")
        nucleus = tracker.Nucleus(tracker.Ledger(), levels)
        with self.assertRaises(ValueError):
            nucleus.register_level("level4", "measured")
        self.assertEqual(nucleus.status_of("level4"), "reported")
        nucleus.register_level("new-level", "reported")
        with self.assertRaises(ValueError):
            nucleus.register_level("new-level", "measured")
        self.assertEqual(nucleus.status_of("new-level"), "reported")

    def test_promotion_hits_exactly_one_record(self):
        levels = self._levels(status="reported")
        nucleus = tracker.Nucleus(tracker.Ledger(), levels)
        ok, _ = nucleus.promote("nucleus", "level4", "reported",
                                "measured", "direct_measurement")
        self.assertTrue(ok)
        changed = [r for r in nucleus.levels_snapshot()
                   if r[4] == "measured"]
        self.assertEqual(len(changed), 1)
        self.assertEqual(changed[0][1], "level4")

    def test_resonance_below_threshold_is_diagnostic_not_gate(self):
        # Honest chain, every status measured, but force the
        # diagnostic comparison: verdict must not close on the
        # threshold. Tampered supplied values still fail by
        # recomputation, which is the integrity check that stays.
        levels = self._levels()
        _s, links = tracker.build_chain(levels)
        verdict, _reason = tracker.verdict(levels, links)
        self.assertTrue(verdict.startswith("COHERENT"), verdict)
        tampered = [(a, b, 0.500 if (a, b) == (2, 3) else r)
                    for a, b, r in links]
        verdict, reason = tracker.verdict(levels, tampered)
        self.assertTrue(verdict.startswith("TRACKING GAP"), verdict)
        self.assertIn("recomputed", reason)
        # Per-link governance: a low diagnostic value with
        # measured ends does not suspend by itself.
        adm = tracker.admissibility(levels, 2, 3, 0.500)
        self.assertEqual(adm["occurrence"], "admissible")
        veto = tracker.veto_decision(levels, 2, 3, 0.500)
        self.assertTrue(veto.startswith("NO_OBJECTION"), veto)


class TestV146Adversarial(unittest.TestCase):
    """Sixth audit defects, written before the fix."""

    def _levels(self, systems=None, relations=None, status="measured"):
        systems = systems or ["sys"] * 7
        relations = relations or ["origin"] + ["correlation"] * 6
        return [(t, f"level{t}", f"ROOT_{t}", "field", status,
                 "evidence", systems[t], relations[t]) for t in range(7)]

    def test_cross_system_correlation_never_admissible_per_link(self):
        levels = self._levels(
            systems=["tubulin"] + ["QT45"] * 6)
        _s, links = tracker.build_chain(levels)
        verdict, _r = tracker.verdict(levels, links)
        self.assertTrue(verdict.startswith("TRACKING GAP"))
        adm = tracker.admissibility(levels, 0, 1, 0.9)
        self.assertNotEqual(adm["occurrence"], "admissible")
        self.assertIn("system", adm["occurrence"].lower())
        self.assertNotIn("compatible", adm["participation"])
        veto = tracker.veto_decision(levels, 0, 1, 0.9)
        self.assertFalse(veto.startswith("NO_OBJECTION"), veto)
        # CLI JSON must not mix a closed verdict with an
        # admissible first link.
        report = cli.audit("cross", levels)
        self.assertTrue(report["verdict"].startswith("TRACKING GAP"))
        first = report["governance_links"][0]
        self.assertNotEqual(first["occurrence"], "admissible")
        self.assertIn("system", first["occurrence"].lower())

    def test_analogy_participation_never_compatible(self):
        import contextlib
        import io
        levels = self._levels(
            systems=["a", "b", "b", "b", "b", "b", "b"],
            relations=["origin", "analogy"] + ["correlation"] * 5)
        _s, links = tracker.build_chain(levels)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            tracker.precision_profile(levels, links)
        out = buf.getvalue()
        link0 = [ln for ln in out.splitlines() if "link t0->t1" in ln]
        self.assertEqual(len(link0), 1)
        self.assertNotIn("compatible", link0[0])
        self.assertIn("analogy", link0[0].lower())
        veto = tracker.veto_decision(levels, 0, 1, 0.9)
        self.assertFalse(veto.startswith("NO_OBJECTION"), veto)

    def test_ghost_promotion_rejected(self):
        nucleus = tracker.Nucleus(tracker.Ledger())
        nucleus.register_level("ghost", "reported")
        ok, msg = nucleus.promote("nucleus", "ghost", "reported",
                                  "measured", "direct_measurement")
        self.assertFalse(ok, msg)
        self.assertEqual(nucleus.status_of("ghost"), "reported")
        kinds = [e["kind"] for e in nucleus.ledger.entries()]
        self.assertNotIn("PROMOTION", kinds)


class TestV147Adversarial(unittest.TestCase):
    """Seventh audit counterexamples, written before the fix."""

    def _levels(self, relations=None):
        relations = relations or ["origin"] + ["correlation"] * 6
        return [(t, f"level{t}", f"ROOT_{t}", "field", "measured",
                 "evidence", "sys", relations[t]) for t in range(7)]

    def test_nonadjacent_link_never_admissible(self):
        levels = self._levels()
        adm = tracker.admissibility(levels, 0, 6, 0.9)
        self.assertNotEqual(adm["occurrence"], "admissible")
        self.assertIn("adjacent", adm["occurrence"].lower())
        self.assertNotIn("compatible", adm["participation"])
        veto = tracker.veto_decision(levels, 0, 6, 0.9)
        self.assertFalse(veto.startswith("NO_OBJECTION"), veto)
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            tracker.precision_profile(levels, [(0, 6, 0.9)])
        out = buf.getvalue()
        self.assertIn("adjacent", out.lower())
        self.assertNotIn("compatible, mechanism", out)

    def test_invalid_origin_never_admissible_per_link_or_cli(self):
        levels = self._levels(relations=["correlation"] * 7)
        adm = tracker.admissibility(levels, 0, 1, 0.9)
        self.assertNotEqual(adm["occurrence"], "admissible")
        self.assertIn("origin", adm["occurrence"].lower())
        veto = tracker.veto_decision(levels, 0, 1, 0.9)
        self.assertFalse(veto.startswith("NO_OBJECTION"), veto)
        report = cli.audit("bad-origin", levels)
        self.assertTrue(report["verdict"].startswith("TRACKING GAP"))
        first = report["governance_links"][0]
        self.assertNotEqual(first["occurrence"], "admissible")
        self.assertIn("origin", first["occurrence"].lower())


class TestV148Adversarial(unittest.TestCase):
    """Eighth audit defects, written before the fix."""

    def _levels(self, relation="analogy", status="measured"):
        relations = ["origin", relation] + ["correlation"] * 5
        systems = ["a", "b", "b", "b", "b", "b", "b"]
        return [(t, f"level{t}", f"ROOT_{t}", "field", status,
                 "evidence", systems[t], relations[t]) for t in range(7)]

    def test_nonclosing_never_h1_surviving_compatible(self):
        for relation in ("analogy", "hypothesis"):
            for status in ("measured", "reported",
                           "reproduced_author_code"):
                levels = self._levels(relation, status)
                hyps = dict(tracker.competing_hypotheses(
                    "Synthetic", levels, 0, 1, 0.9))
                h1 = hyps["H1 real participation"].lower()
                self.assertNotIn("surviving", h1, (relation, status, h1))
                self.assertNotIn("compatible", h1, (relation, status, h1))
                self.assertIn("not applicable", h1, (relation, status, h1))
                # Alternatives preserved, scientific hypothesis
                # neither confirmed nor falsified by the link type.
                self.assertIn("neither confirmed nor falsified", h1)
                for key in ("H2 selection/composition artefact",
                            "H3 model/simulation artefact",
                            "H4 omitted variable / field relation not captured"):
                    self.assertTrue(hyps[key].strip(), key)
                    self.assertNotIn("refuted", hyps[key].lower(), key)

    def test_duplicate_t_rejected_in_direct_queries(self):
        levels = [(t, f"level{t}", f"ROOT_{t}", "field", "measured",
                   "evidence", "sys",
                   "origin" if t == 0 else "correlation")
                  for t in range(7)]
        dup = levels[:2] + [levels[1]] + levels[2:]
        adm = tracker.admissibility(dup, 0, 1, 0.9)
        self.assertNotEqual(adm["occurrence"], "admissible")
        self.assertIn("duplicate", adm["occurrence"].lower())
        self.assertNotIn("compatible", adm["participation"])
        hyps = dict(tracker.competing_hypotheses(
            "Synthetic", dup, 0, 1, 0.9))
        h1 = hyps["H1 real participation"].lower()
        self.assertNotIn("surviving", h1)
        self.assertIn("duplicate", h1)
        veto = tracker.veto_decision(dup, 0, 1, 0.9)
        self.assertFalse(veto.startswith("NO_OBJECTION"), veto)
        self.assertIn("duplicate", veto.lower())


class TestV149Adversarial(unittest.TestCase):
    def test_non_integer_endpoints_rejected_in_direct_queries(self):
        # Ninth audit: True == 1 and 1.0 == 1 in Python, so a
        # boolean or float endpoint silently named t1 in direct
        # per-link queries, and a string endpoint crashed. Exact
        # integers only, in every consumer of the central
        # validation: admissibility, hypothesis tree, precision
        # profile and veto.
        levels = [(t, f"level{t}", f"ROOT_{t}", "field", "measured",
                   "evidence", "sys",
                   "origin" if t == 0 else "correlation")
                  for t in range(7)]
        for bad in (True, False, 1.0, "1"):
            adm = tracker.admissibility(levels, 0, bad, 0.9)
            self.assertNotEqual(adm["occurrence"], "admissible", bad)
            self.assertIn("exact integer", adm["occurrence"], bad)
            self.assertNotIn("compatible", adm["participation"], bad)
            hyps = dict(tracker.competing_hypotheses(
                "Synthetic", levels, 0, bad, 0.9))
            h1 = hyps["H1 real participation"].lower()
            self.assertNotIn("surviving", h1, bad)
            self.assertIn("exact integer", h1, bad)
            veto = tracker.veto_decision(levels, 0, bad, 0.9)
            self.assertFalse(veto.startswith("NO_OBJECTION"), (bad, veto))
            self.assertIn("exact integer", veto, bad)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                tracker.precision_profile(levels, [(0, bad, 0.9)])
            profile = out.getvalue()
            self.assertIn("exact integer", profile, bad)
            self.assertNotIn("participation=compatible", profile, bad)
        # The happy case still reads admissible with exact ints.
        adm = tracker.admissibility(levels, 0, 1, 0.9)
        self.assertEqual(adm["occurrence"], "admissible")
