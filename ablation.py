#!/usr/bin/env python3
"""Ablation of the resonance component, tracker v1.4.4.

Four systems on the same inputs:
  full          tracker.verdict as published (integrity recompute,
                severity bands, weak base, resonance threshold)
  no_resonance  severity/status logic only; link values ignored
  no_severity   resonance only; link integrity recompute + threshold,
                statuses ignored except through signature generation
  table_gate    sigma(s0)=0 and every sigma<2; nothing else

Adversarial chains, all statuses measured:
  A1 supplied resonance value tampered down on one link
  A2 signature of one level replaced by an unrelated vector,
     links recomputed from the tampered signatures
  A3 root name of one level substituted, honest links
  A4 intermediate UNKNOWN (cut by status, redundancy check)

Embedded bottom-up cases: Case A, Case C, gate controls
(intact + five weak bases), the two JSON examples.
Top-down Case D/D2 excluded: reach semantics differ.
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import tracker as tr  # noqa: E402

TAU = tr.DECISION_THRESHOLD


def decision(text):
    return "COHERENT" if text.startswith("COHERENT") else "TRACKING GAP"


def full(levels, links):
    return decision(tr.verdict(levels, links)[0])


def no_resonance(levels, links):
    # Severity/status logic of verdict(), link values ignored.
    # Structural link presence still required.
    expected = {(i, i + 1) for i in range(6)}
    seen = {(a, b) for a, b, _r in links}
    if seen != expected or len(links) != 6:
        return "TRACKING GAP"
    if any(s not in tr.KNOWN_STATUSES or tr._reserved_zero(s)
           for (_t, _l, _r, _f, s, _e, _sys, _rel) in tr.normalize_levels(levels)):
        return "TRACKING GAP"
    if tr._severity_band(levels, "simulated"):
        return "TRACKING GAP"  # simulated, UNKNOWN, blocked bands
    base = levels[0][4]
    if base not in tr.CLOSURE_WORTHY:
        return "TRACKING GAP"
    return "COHERENT"


def no_severity(levels, links):
    problem = tr._link_integrity_problem(levels, links, +1)
    if problem:
        return "TRACKING GAP"
    if any(r < TAU for _a, _b, r in links):
        return "TRACKING GAP"
    return "COHERENT"


def threshold_only(levels, links):
    # No integrity recompute, no severity: threshold on supplied r.
    if any(r < TAU for _a, _b, r in links):
        return "TRACKING GAP"
    return "COHERENT"


def table_gate(levels, links):
    sig = [tr.status_severity(s) for (_t, _l, _r, _f, s, _e, _sys, _rel) in tr.normalize_levels(levels)]
    return "COHERENT" if sig[0] == 0 and all(x < 2 for x in sig) \
        else "TRACKING GAP"


SYSTEMS = [("full", full), ("no_resonance", no_resonance),
           ("no_severity", no_severity), ("table_gate", table_gate)]


def run(name, levels, links):
    row = {sys_name: fn(levels, links) for sys_name, fn in SYSTEMS}
    row["threshold_only"] = threshold_only(levels, links)
    print(f"{name:44s} " + "  ".join(
        f"{k}={v}" for k, v in row.items()))
    print(f"{'':44s} links=" +
          str([round(r, 3) for _a, _b, r in links]))
    return row


def main():
    results = {}

    print("== Embedded bottom-up cases ==")
    _s, links = tr.build_chain(tr.LEVELS)
    results["Case A analogy ladder"] = run(
        "Case A analogy ladder", tr.LEVELS, links)

    levels_c = [list(r) for r in tr.LEVELS]
    levels_c[0] = (0, "quantum", "QUANTUM_FIELD_UNKNOWN",
                   "no data", "UNKNOWN", "none")
    levels_c[1] = (1, "atomic", "ATOMIC_UNKNOWN",
                   "no data", "UNKNOWN", "none")
    levels_c[2] = (2, "molecular", "MOLECULAR_REGENERATION_PROGRAM",
                   "blastema, Wnt gradient, FGF, Shh", "measured",
                   "lizard tail program, conserved")
    levels_c[3] = (3, "genomic/DNA", "DNA_LIZARD_PROGRAM_GENES",
                   "Wnt genes in tail blastema, not limb", "measured",
                   "program genes present, context-dependent")
    levels_c = [tuple(r) for r in levels_c]
    _s, links = tr.build_chain(levels_c)
    results["Case C lizard insertion"] = run(
        "Case C lizard insertion", levels_c, links)

    closed = [(t, f"control t{t}", f"CONTROL_ROOT_T{t}", "control",
               "measured", "synthetic") for t in range(7)]
    _s, links = tr.build_chain(closed)
    results["Gate control intact"] = run(
        "Gate control intact (all measured)", closed, links)
    for weak in ("simulated", "reported", "reproduced_author_code",
                 "UNKNOWN", "blocked"):
        lv = [list(r) for r in closed]
        lv[0][4] = weak
        lv = [tuple(r) for r in lv]
        _s, links = tr.build_chain(lv)
        results[f"Gate control weak base {weak}"] = run(
            f"Gate control weak base {weak}", lv, links)

    for fname in ("weak-base.json", "intact-control.json"):
        data = json.loads((HERE / "examples" / fname).read_text())
        levels = [(d["t"], d["label"], d["root"], d["field"],
                   d["status"], d["evidence"])
                  for d in data["levels"]]
        _s, links = tr.build_chain(levels)
        results[f"Example {fname}"] = run(
            f"Example {fname}", levels, links)

    print("\n== Adversarial, all statuses measured ==")
    sigs, links = tr.build_chain(closed)
    print("honest links:", [round(r, 3) for _a, _b, r in links])

    # A1: supplied resonance value tampered down, t2->t3.
    tampered = [(a, b, 0.500 if (a, b) == (2, 3) else r)
                for a, b, r in links]
    results["A1 supplied r tampered"] = run(
        "A1 supplied r tampered t2->t3 = 0.500", closed, tampered)
    print("   full reason:", tr.verdict(closed, tampered)[1])

    # A1b: supplied r forged above threshold, still wrong.
    # Isolates recomputation from threshold: threshold alone
    # cannot see this, integrity recompute can.
    forged = [(a, b, 0.900 if (a, b) == (2, 3) else r)
              for a, b, r in links]
    results["A1b supplied r forged 0.900"] = run(
        "A1b supplied r forged t2->t3 = 0.900", closed, forged)
    print("   full reason:", tr.verdict(closed, forged)[1])

    # A2: signature of t3 replaced by unrelated vector; links
    # recomputed from tampered signatures, statuses untouched.
    bad_sigs = list(sigs)
    bad_sigs[3] = tr.deterministic_vector("TAMPERED_SIGNATURE_T3")
    bad_links = [(i, i + 1, tr.resonance(bad_sigs[i], bad_sigs[i + 1]))
                 for i in range(6)]
    results["A2 signature replaced"] = run(
        "A2 signature t3 replaced, links recomputed",
        closed, bad_links)
    print("   full reason:", tr.verdict(closed, bad_links)[1])

    # A3: root name substituted at t3, honest chain rebuilt.
    lv = [list(r) for r in closed]
    lv[3][2] = "COMPLETELY_UNRELATED_OBJECT"
    lv = [tuple(r) for r in lv]
    _s, links3 = tr.build_chain(lv)
    results["A3 root substituted"] = run(
        "A3 root name t3 substituted, honest links", lv, links3)

    # A4: intermediate UNKNOWN, cut generated by status itself.
    lv = [list(r) for r in closed]
    lv[3][4] = "UNKNOWN"
    lv = [tuple(r) for r in lv]
    _s, links4 = tr.build_chain(lv)
    results["A4 intermediate UNKNOWN"] = run(
        "A4 intermediate UNKNOWN t3", lv, links4)

    print("\n== Diffs against full ==")
    for name, row in results.items():
        diffs = [k for k, v in row.items()
                 if k != "full" and v != row["full"]]
        print(f"{name:44s} full={row['full']:12s} "
              f"differs: {diffs if diffs else 'none'}")


if __name__ == "__main__":
    main()
