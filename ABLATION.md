# Resonance ablation, tracker v1.4.5

Question: does the resonance threshold decide anything that
severity plus integrity recomputation do not already decide?

Run it from the repository root:

    python3 ablation.py

Four systems run on the same inputs, one factor changed at a
time, severity and typed relations present in all four:
full with threshold, recomputation without threshold, threshold
without recomputation, and severity only. Full against
recomputation without threshold isolates the threshold given
recomputation. Full against threshold without recomputation
isolates recomputation given the threshold. The earlier ablation
compared the full verdict against a system with neither
mechanism, which cannot separate them. Examples load through the
CLI reader, so system_id and relation are preserved.
Construction is deterministic by SHA-256 of the name; no seed.

Result on 15 cases, ten honest and five adversarial with every
status measured: full with threshold and recomputation without
threshold decide the same in 15 of 15 cases. The threshold
changes no decision beyond severity plus recomputation. Full
against threshold without recomputation differs in 1 case, the
supplied value forged to 0.900 above threshold, caught by
recomputation and invisible to the threshold. Severity only
differs in 3 cases, the tampered value, the forged value and the
replaced signature, all caught by recomputation. Substituting
the root name of one level and rebuilding honestly returns
COHERENT in every system. A sweep of 500 honest all-measured
chains, 3,000 links, found minimum resonance 0.840 and 0 links
below the 0.676 threshold.

Decision, by the rule declared before the run: resonance leaves
the gate in v1.4.5 and stays as a secondary diagnostic. The
integrity recomputation stays in the gate: a supplied link value
must match the value computed from the levels. Resonance
detects neither identity substitution nor physical continuity,
and it now decides nothing either. That is the measured size of
the component.
