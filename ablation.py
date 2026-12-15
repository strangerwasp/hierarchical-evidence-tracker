#!/usr/bin/env python3
"""Ablation isolating the resonance threshold, tracker v1.4.5.

Question: does the resonance threshold decide anything that
severity plus integrity recomputation do not already decide?

Four systems on the same inputs, one factor changed at a time.
Severity and typed relations are present in all four:

  full_with_threshold    severity + recomputation + threshold
  recompute_no_threshold severity + recomputation
  threshold_no_recompute severity + threshold on supplied values
  severity_only          severity and relations only

full against recompute_no_threshold isolates the threshold given
recomputation. full against threshold_no_recompute isolates
recomputation given the threshold. The earlier ablation compared
the full verdict against a system with neither recomputation nor
threshold, which cannot separate the two mechanisms (fifth
adversarial audit).

Cases: ten honest embedded cases (Case A, Case C, intact control,
five weak bases, two JSON examples loaded through the CLI reader,
system_id and relation preserved) and five adversarial chains
with every status measured. A sweep of honest all-measured chains
counts links below threshold under the production construction.
Construction is deterministic by SHA-256 of the name; no seed.
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import cli  # noqa: E402
import tracker as tr  # noqa: E402

TAU = tr.DECISION_THRESHOLD
GAP = "TRACKING GAP"
COHERENT = "COHERENT"


def severity_gate(levels):
    """Verdict logic minus link integrity and minus threshold:
    unregistered or reserved-zero status, severity bands, weak
    base, non-closing relation. This is the common base of all
    four systems."""
    rows = tr.normalize_levels(levels)
    if any(r[4] not in tr.KNOWN_STATUSES or tr._reserved_zero(r[4])
           for r in rows):
        return GAP
    if tr._severity_band(levels, "simulated"):
        return GAP  # simulated, UNKNOWN and blocked bands
    base = rows[0]
    if base[4] not in tr.CLOSURE_WORTHY:
        return GAP
    if tr._nonclosing_relation_links(levels):
        return GAP
    return COHERENT


def _structural(links):
    expected = {(i, i + 1) for i in range(6)}
    return {(a, b) for a, b, _r in links} == expected \
        and len(links) == 6


def full_with_threshold(levels, links):
    if severity_gate(levels) == GAP:
        return GAP
    if tr._link_integrity_problem(levels, links, +1):
        return GAP
    if any(r < TAU for _a, _b, r in links):
        return GAP
    return COHERENT


def recompute_no_threshold(levels, links):
    if severity_gate(levels) == GAP:
        return GAP
    if tr._link_integrity_problem(levels, links, +1):
        return GAP
    return COHERENT


def threshold_no_recompute(levels, links):
    if severity_gate(levels) == GAP:
        return GAP
    if not _structural(links):
        return GAP
    if any(r < TAU for _a, _b, r in links):
        return GAP
    return COHERENT


def severity_only(levels, links):
    if severity_gate(levels) == GAP:
        return GAP
    if not _structural(links):
        return GAP
    return COHERENT


SYSTEMS = [("full_with_threshold", full_with_threshold),
           ("recompute_no_threshold", recompute_no_threshold),
           ("threshold_no_recompute", threshold_no_recompute),
           ("severity_only", severity_only)]


def run(name, levels, links, results):
    row = {sys_name: fn(levels, links) for sys_name, fn in SYSTEMS}
    results[name] = row
    print(f"{name:44s} " + "  ".join(
        f"{k}={v}" for k, v in row.items()))
    print(f"{'':44s} links=" +
          str([round(r, 3) for _a, _b, r in links]))
    return row


def control(statuses=None, roots=None):
    statuses = statuses or ["measured"] * 7
    roots = roots or [f"CONTROL_ROOT_T{t}" for t in range(7)]
    return [(t, f"control t{t}", roots[t], "control", statuses[t],
             "synthetic", "control-system",
             "origin" if t == 0 else "correlation")
            for t in range(7)]


def main():
    results = {}

    print("== Honest embedded cases ==")
    _s, links = tr.build_chain(tr.LEVELS)
    run("Case A analogy ladder", tr.LEVELS, links, results)

    levels_c = [list(r) for r in tr.LEVELS]
    levels_c[0] = [0, "quantum", "QUANTUM_FIELD_UNKNOWN", "no data",
                   "UNKNOWN", "none", "lizard-insertion", "origin"]
    levels_c[1] = [1, "atomic", "ATOMIC_UNKNOWN", "no data",
                   "UNKNOWN", "none", "lizard-insertion",
                   "correlation"]
    levels_c[2] = [2, "molecular", "MOLECULAR_REGENERATION_PROGRAM",
                   "blastema, Wnt gradient, FGF, Shh", "measured",
                   "lizard tail program, conserved",
                   "lizard-insertion", "correlation"]
    levels_c[3] = [3, "genomic/DNA", "DNA_LIZARD_PROGRAM_GENES",
                   "Wnt genes in tail blastema, not limb", "measured",
                   "program genes present, context-dependent",
                   "lizard-insertion", "correlation"]
    levels_c = [tuple(r) for r in levels_c]
    _s, links = tr.build_chain(levels_c)
    run("Case C lizard insertion", levels_c, links, results)

    closed = control()
    _s, links = tr.build_chain(closed)
    run("Gate control intact (all measured)", closed, links, results)
    for weak in ("simulated", "reported", "reproduced_author_code",
                 "UNKNOWN", "blocked"):
        lv = control(statuses=[weak] + ["measured"] * 6)
        _s, links = tr.build_chain(lv)
        run(f"Gate control weak base {weak}", lv, links, results)

    for fname in ("weak-base.json", "intact-control.json"):
        _name, levels = cli.load_case(HERE / "examples" / fname)
        _s, links = tr.build_chain(levels)
        run(f"Example {fname}", levels, links, results)

    print("\n== Adversarial, all statuses measured ==")
    sigs, links = tr.build_chain(closed)
    print("honest links:", [round(r, 3) for _a, _b, r in links])

    tampered = [(a, b, 0.500 if (a, b) == (2, 3) else r)
                for a, b, r in links]
    run("A1 supplied r tampered t2->t3 = 0.500", closed, tampered,
        results)

    forged = [(a, b, 0.900 if (a, b) == (2, 3) else r)
              for a, b, r in links]
    run("A1b supplied r forged t2->t3 = 0.900", closed, forged,
        results)

    bad_sigs = list(sigs)
    bad_sigs[3] = tr.deterministic_vector("TAMPERED_SIGNATURE_T3")
    bad_links = [(i, i + 1, tr.resonance(bad_sigs[i], bad_sigs[i + 1]))
                 for i in range(6)]
    run("A2 signature t3 replaced, links recomputed", closed,
        bad_links, results)

    lv = control(roots=[f"CONTROL_ROOT_T{t}" if t != 3
                        else "COMPLETELY_UNRELATED_OBJECT"
                        for t in range(7)])
    _s, links3 = tr.build_chain(lv)
    run("A3 root name t3 substituted, honest links", lv, links3,
        results)

    lv = control(statuses=["measured"] * 3 + ["UNKNOWN"]
                 + ["measured"] * 3)
    _s, links4 = tr.build_chain(lv)
    run("A4 intermediate UNKNOWN t3", lv, links4, results)

    print("\n== Sweep, honest all-measured chains ==")
    n_chains = 500
    below = 0
    total = 0
    minimum = 1.0
    for i in range(n_chains):
        lv = control(roots=[f"SWEEP_{i}_ROOT_T{t}" for t in range(7)])
        _s, sweep_links = tr.build_chain(lv)
        for _a, _b, r in sweep_links:
            total += 1
            minimum = min(minimum, r)
            if r < TAU:
                below += 1
    print(f"{n_chains} chains, {total} links, minimum resonance "
          f"{minimum:.3f}, links below threshold {TAU}: {below}")

    print("\n== Diffs ==")
    names = list(results)
    for other in ("recompute_no_threshold",
                  "threshold_no_recompute", "severity_only"):
        diffs = [n for n in names
                 if results[n][other]
                 != results[n]["full_with_threshold"]]
        print(f"full_with_threshold vs {other}: "
              f"{len(diffs)} of {len(names)} cases differ"
              + (f": {diffs}" if diffs else ""))
    print("\nDecision rule, declared before the run: if the "
          "threshold changes no decision beyond severity plus "
          "recomputation, resonance leaves the gate and stays "
          "as a secondary diagnostic.")


if __name__ == "__main__":
    main()
