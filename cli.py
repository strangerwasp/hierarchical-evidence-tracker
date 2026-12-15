#!/usr/bin/env python3
"""Audit one case from a JSON file. Thin shell over tracker.py.

Input format: see examples/weak-base.json. Seven levels, t0 to t6,
each with label, root, field, status, evidence, system_id and
relation ("origin" for t0, then "correlation", "analogy" or
"hypothesis"). Correlation counts only inside the same system_id.
Status is one of
measured, reported, reproduced_author_code, simulated, UNKNOWN,
blocked. An unregistered status fails closed.

Usage:
    python3 cli.py examples/weak-base.json
    python3 cli.py examples/weak-base.json --json
"""
import argparse
import json
import sys

import tracker


def load_case(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    levels = []
    for row in data["levels"]:
        t = row["t"]
        if type(t) is not int:
            raise ValueError(
                f"t must be a JSON integer, got {t!r}; bool, float "
                f"and string ids are rejected, never coerced")
        system_id = row.get("system_id")
        relation = row.get("relation")
        if not isinstance(system_id, str) or not system_id.strip():
            raise ValueError("each level must name a system_id")
        if relation not in tracker.RELATION_TYPES:
            raise ValueError(
                f"relation {relation!r} is not in "
                f"{sorted(tracker.RELATION_TYPES)}")
        levels.append((t, row["label"], row["root"], row["field"],
                       row["status"], row["evidence"],
                       system_id, relation))
    return data.get("name", path), levels


def audit(name, levels):
    _sigs, links = tracker.build_chain(levels)
    gov = tracker.governance_data(name, levels, links)
    verdict, reason = tracker.verdict(levels, links)
    return {
        "case": name,
        "verdict": verdict,
        "reason": reason,
        "diagnostic_threshold": tracker.DECISION_THRESHOLD,
        "resonance_role": "secondary diagnostic, not a gate",
        "levels": [
            {"t": t, "label": label, "status": status,
             "system_id": system_id, "relation": relation}
            for t, label, _root, _field, status, _ev,
            system_id, relation in levels
        ],
        "links": [
            {"from": a, "to": b, "resonance": round(r, 3),
             "above_threshold": r >= tracker.DECISION_THRESHOLD}
            for a, b, r in links
        ],
        "governance_links": [
            {"from": a, "to": b,
             "occurrence": adm["occurrence"],
             "participation": adm["participation"],
             "causality": adm["causal"],
             "veto": veto}
            for a, b, adm, _hyps, veto in gov
        ],
        "trust_boundary": (
            "Statuses are declared input. The tracker governs their "
            "classification. It does not verify them."
        ),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", help="JSON case file")
    parser.add_argument("--json", action="store_true",
                        help="print the report as JSON")
    args = parser.parse_args(argv)
    name, levels = load_case(args.case)
    report = audit(name, levels)
    if args.json:
        print(json.dumps(report, indent=2))
        return 0
    print(f"Case: {report['case']}")
    for row in report["levels"]:
        print(f"  t{row['t']} {row['label']}: {row['status']}")
    for link in report["links"]:
        mark = "above" if link["above_threshold"] else "below"
        print(f"  link t{link['from']}->t{link['to']}: "
              f"resonance {link['resonance']:.3f} [{mark}] "
              f"(diagnostic threshold "
              f"{report['diagnostic_threshold']}, not a gate)")
    for g in report["governance_links"]:
        print(f"  link t{g['from']}->t{g['to']}: "
              f"occurrence {g['occurrence']}, "
              f"participation {g['participation']}, "
              f"causality {g['causality']}")
    print(f"VERDICT: {report['verdict']}")
    print(f"Reason: {report['reason']}")
    print(report["trust_boundary"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
