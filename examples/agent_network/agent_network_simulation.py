#!/usr/bin/env python3
"""Synthetic dry test: agent network with and without the tracker gate.

Agents are scripted. This is a declared simulation, not a network
of real language models. Each agent emits claims as tracker chains
(t0 to t6, declared statuses, system_id, typed relations). Ground
truth is assigned by construction: sound (base really measured) or
weak (base simulated, unknown, or only reported, with the name
written at the top rung).

Three arms, same seeds and same exogenous draws per claim:
  A no gate: every claim propagates and can become a premise.
  B gate: only COHERENT claims propagate as premises; TRACKING GAP
    returns with the failing link and does not become a premise.
  C gate plus forgery: a declared fraction of weak claims forge
    measured status at every level. This arm measures the declared
    trust boundary in network form.

Verdicts come from the real tracker code in this repository
(tracker.build_chain + tracker.verdict), never from a
reimplementation of the gate rule. The verdict depends on the
declared pattern (statuses, relations, system_id) and resonance
is only diagnostic, so verdicts are memoised by declared pattern,
with a sample checked against uncached direct calls on every run.

Usage: python3 examples/agent_network/agent_network_simulation.py
Output: results.json next to this script, plus a terminal summary.
"""
import json
import random
import statistics
import sys
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_DIR))
import tracker  # noqa: E402  (real tracker code, v1.4.9)

ROUNDS = 12
SEEDS = list(range(20))
FORGE_FRACTION = 0.30
P_SOUND = 0.55           # claim with a really measured base
P_SOUND_REPORTED = 0.20  # sound, but declared reported (no provenance)
# seed_key values are kept from the original run so the published
# numbers reproduce exactly; name is the display label.
NETWORKS = [
    {"name": "small-sparse", "seed_key": "pequena-esparsa",
     "agents": 12, "p_build": 0.50},
    {"name": "large-dense", "seed_key": "grande-densa",
     "agents": 48, "p_build": 0.85},
]
ARMS = ["A_no_gate", "B_gate", "C_gate_forgery"]

_verdict_cache = {}


def tracker_verdict(statuses):
    """Real tracker verdict for one declared status pattern."""
    key = tuple(statuses)
    if key not in _verdict_cache:
        levels = [
            (t, f"level-{t}", f"ROOT_{t}", "field", statuses[t],
             "declared evidence", "synthetic-system",
             "origin" if t == 0 else "correlation")
            for t in range(7)
        ]
        _sigs, links = tracker.build_chain(levels)
        verdict, reason = tracker.verdict(levels, links)
        _verdict_cache[key] = (verdict, reason)
    return _verdict_cache[key]


def validate_cache_sample():
    """Check memoisation against uncached direct calls."""
    patterns = [
        ["measured"] * 7,
        ["simulated"] + ["measured"] * 6,
        ["reported"] + ["measured"] * 6,
        ["measured", "measured", "UNKNOWN"] + ["measured"] * 4,
        ["measured"] * 5 + ["simulated", "measured"],
    ]
    for statuses in patterns:
        levels = [
            (t, f"level-{t}", f"ROOT_{t}", "field", statuses[t],
             "declared evidence", "synthetic-system",
             "origin" if t == 0 else "correlation")
            for t in range(7)
        ]
        _sigs, links = tracker.build_chain(levels)
        direct, _ = tracker.verdict(levels, links)
        cached, _ = tracker_verdict(statuses)
        assert direct == cached, (statuses, direct, cached)
    return len(patterns)


def claim_draws(seed, seed_key, claim_id):
    """Exogenous draws for one claim, identical in the three arms."""
    rng = random.Random(f"{seed}|{seed_key}|{claim_id}")
    return {
        "own_sound": rng.random() < P_SOUND,
        "pattern_draw": rng.random(),
        "build_draw": rng.random(),
        "parent_frac": rng.random(),
        "forge_draw": rng.random(),
    }


def declared_statuses(draws, has_premise, forged):
    if forged:
        return ["measured"] * 7
    statuses = ["measured"] * 7
    if draws["own_sound"]:
        if not has_premise and draws["pattern_draw"] < P_SOUND_REPORTED:
            statuses[0] = "reported"  # sound, provenance not attached
    else:
        if has_premise:
            statuses[5] = "simulated"  # own weakness at interpretation
        elif draws["pattern_draw"] < 0.50:
            statuses[0] = "simulated"
        elif draws["pattern_draw"] < 0.75:
            statuses[2] = "UNKNOWN"
        else:
            statuses[0] = "reported"
    if has_premise:
        # The premise name is inherited as a declared measured base.
        # That name laundering is what the gate exists to block.
        statuses[0] = "measured"
    return statuses


def run_arm(seed, network, arm):
    agents, p_build = network["agents"], network["p_build"]
    claims = {}          # id -> record
    pool = []            # propagated ids from earlier rounds
    children = {}        # id -> [ids built on it]
    claim_id = 0
    for _round in range(ROUNDS):
        round_propagated = []
        for _agent in range(agents):
            draws = claim_draws(seed, network["seed_key"], claim_id)
            parent = None
            if pool and draws["build_draw"] < p_build:
                parent = pool[int(draws["parent_frac"] * len(pool))]
            parent_sound = (claims[parent]["effective_sound"]
                            if parent is not None else True)
            effective_sound = draws["own_sound"] and parent_sound
            forged = (arm == "C_gate_forgery" and not draws["own_sound"]
                      and draws["forge_draw"] < FORGE_FRACTION)
            statuses = declared_statuses(draws, parent is not None, forged)
            verdict, _reason = tracker_verdict(statuses)
            coherent = verdict.startswith("COHERENT")
            if arm == "A_no_gate":
                propagated = True
            else:
                propagated = coherent
            depth = (claims[parent]["depth"] + 1
                     if parent is not None else 0)
            claims[claim_id] = {
                "id": claim_id, "parent": parent, "depth": depth,
                "own_sound": draws["own_sound"],
                "effective_sound": effective_sound,
                "forged": forged, "statuses": statuses,
                "verdict": verdict, "propagated": propagated,
            }
            if parent is not None:
                children.setdefault(parent, []).append(claim_id)
            if propagated:
                round_propagated.append(claim_id)
            claim_id += 1
        pool.extend(round_propagated)

    emitted = list(claims.values())
    propagated = [c for c in emitted if c["propagated"]]
    false_closures = [c for c in propagated if not c["effective_sound"]]
    sound_blocked = [c for c in emitted
                     if c["effective_sound"] and not c["propagated"]]
    weak_blocked = [c for c in emitted
                    if not c["effective_sound"] and not c["propagated"]]

    def descendants(root):
        seen, stack = set(), list(children.get(root, []))
        while stack:
            node = stack.pop()
            if node not in seen:
                seen.add(node)
                stack.extend(children.get(node, []))
        return seen

    worst_descendants = 0
    worst_generations = 0
    for c in false_closures:
        desc = descendants(c["id"])
        worst_descendants = max(worst_descendants, len(desc))
        if desc:
            worst_generations = max(
                worst_generations,
                max(claims[d]["depth"] for d in desc) - c["depth"])

    return {
        "seed": seed, "network": network["name"], "arm": arm,
        "emitted": len(emitted),
        "propagated": len(propagated),
        "false_closures": len(false_closures),
        "false_closure_rate_of_propagated": (
            len(false_closures) / len(propagated) if propagated else 0.0),
        "sound_blocked": len(sound_blocked),
        "weak_blocked": len(weak_blocked),
        "forged_emitted": sum(1 for c in emitted if c["forged"]),
        "own_weak_emitted": sum(1 for c in emitted if not c["own_sound"]),
        "worst_false_descendants": worst_descendants,
        "worst_false_generations": worst_generations,
        "top_names_on_weak_base_final": len(false_closures),
    }


def aggregate(rows):
    keys = ["emitted", "propagated", "false_closures",
            "false_closure_rate_of_propagated", "sound_blocked",
            "weak_blocked", "forged_emitted", "own_weak_emitted",
            "worst_false_descendants", "worst_false_generations",
            "top_names_on_weak_base_final"]
    out = {}
    for k in keys:
        vals = [r[k] for r in rows]
        out[k] = {
            "mean": statistics.mean(vals),
            "sd": statistics.pstdev(vals),
            "min": min(vals), "max": max(vals),
            "total": sum(vals),
        }
    return out


def main():
    n_checked = validate_cache_sample()
    print(f"cache checked against direct calls: {n_checked} patterns")
    results = {"config": {
        "rounds": ROUNDS, "seeds": SEEDS, "forge_fraction": FORGE_FRACTION,
        "p_sound": P_SOUND, "p_sound_reported": P_SOUND_REPORTED,
        "networks": NETWORKS, "arms": ARMS,
        "tracker": "tracker.build_chain + tracker.verdict (v1.4.9), "
                   "memoised by declared pattern",
    }, "runs": [], "aggregate": {}}
    for network in NETWORKS:
        for arm in ARMS:
            rows = [run_arm(seed, network, arm) for seed in SEEDS]
            results["runs"].extend(rows)
            agg = aggregate(rows)
            results["aggregate"][f"{network['name']}|{arm}"] = agg
            print(f"\n{network['name']} | {arm} "
                  f"({len(SEEDS)} seeds, {agg['emitted']['mean']:.0f} "
                  f"claims per run)")
            for k in ["propagated", "false_closures",
                      "false_closure_rate_of_propagated", "sound_blocked",
                      "weak_blocked", "worst_false_descendants",
                      "worst_false_generations"]:
                a = agg[k]
                print(f"  {k}: mean {a['mean']:.2f} sd {a['sd']:.2f} "
                      f"min {a['min']} max {a['max']}")
    out_path = Path(__file__).resolve().parent / "results.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nresults written to {out_path}")


if __name__ == "__main__":
    main()
