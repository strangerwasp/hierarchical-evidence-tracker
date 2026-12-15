# Resonance ablation, tracker v1.4.4

Question: does resonance decide anything that status and severity do not already decide?

Run it from the repository root:

    python3 ablation.py

Four systems run on the same inputs: the full verdict, no resonance, no severity, and table plus gate alone. A fifth diagnostic, threshold only on the supplied value, separates the threshold effect from the recomputation effect. Construction is deterministic by SHA-256 of the name, so there is no seed.

On the ten honest embedded cases, no resonance and table plus gate decide the same as the full system in every case. No severity differs in five cases and opens wrongly in all five. Severity carries the epistemic decision.

On adversarial chains with every status `measured`, a supplied value tampered to 0.500, a value forged to 0.900, and a signature replaced by an unrelated vector (neighbour links 0.521) all return TRACKING GAP in the full system and COHERENT without resonance. The forged value above threshold is caught by recomputation, not by the threshold. Substituting the root name of one level and rebuilding honestly returns COHERENT in every system.

Verdict: resonance is record integrity. It detects a forged link value and an interrupted signature with no status change. It decides no honest case that severity does not already decide, and it detects neither identity substitution nor physical continuity.
