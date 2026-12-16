# Changelog

## v1.4.9, 2026-12-15

Ninth adversarial audit defect closed. Direct per-link queries
now require exact-integer endpoints in the central relation
validation: True, False, 1.0 and "1" fail closed in
admissibility, the hypothesis tree, the precision profile and
the veto, instead of a boolean or float silently naming t1
(True == 1 and 1.0 == 1 in Python) or a string endpoint
crashing the comparison. The adversarial test was written
before the fix and failed on v1.4.8 with admissible on True.
Verdict diff against v1.4.8: every built-in verdict outcome
identical, examples included; the ablation is unchanged, 0 of
15 cases differ between full and recompute without threshold.
Named output change: a non-integer endpoint query now reads
restricted, inconclusive or suspension naming the exact-integer
rule, where it read admissible, surviving or no objection, and
a string endpoint no longer raises. 28 unit tests pass, normal
and under python -O; 71 adversarial checks and 7 invariants
pass.

## v1.4.8, 2026-12-15

Eighth adversarial audit defects closed. The hypothesis tree
now treats a non-closing link as what it is: analogy and
hypothesis links never return H1 as a surviving compatible
participation hypothesis, with measured, reported or
reproduced ends alike. H1 reads not applicable as
participation, the scientific hypothesis is neither confirmed
nor falsified by the link type, and the alternatives stay
preserved. A duplicated level identifier t is rejected in
the central relation validation before any dictionary keyed
by t is built, so direct admissibility, hypothesis tree and
veto queries on a duplicated record fail closed instead of
silently keeping the last record. The two adversarial tests
were written before the fix and failed on v1.4.7. Verdict diff
against v1.4.7: every built-in verdict outcome identical,
examples included; the ablation is unchanged, 0 of 15 cases
differ between full and recompute without threshold. Named
output changes: non-closing links in the hypothesis tree now
read not applicable as participation where they read
surviving restricted compatible, and duplicated t queries
read restricted or inconclusive naming the duplicate where
they read admissible or surviving. 27 unit tests pass, normal
and under python -O; 71 adversarial checks and 7 invariants
pass.

## v1.4.7, 2026-12-15

Seventh adversarial audit counterexamples closed. Adjacency and a
valid chain origin are part of the central relation validation:
a direct query across rungs, t0 to t6, is not a ladder link and
never reads admissible, and a chain whose first level does not
declare origin gives no admissible per-link output and no
admissible first link in the CLI JSON report while the global
verdict rejects it. The hypothesis tree names an invalid link
claim instead of returning a surviving hypothesis on it. The two
adversarial tests were written before the fix and failed on
v1.4.6. Verdict diff against v1.4.6: every built-in verdict
outcome identical, examples and gate controls included; the
ablation is unchanged. Named output changes: non-adjacent and
invalid-origin link queries now read restricted with the reason
named, where they read admissible. 25 unit tests pass, normal
and under python -O; 71 adversarial checks and 7 invariants pass.

## v1.4.6, 2026-12-15

Sixth adversarial audit defects closed. Relation validation is
centralised in one function consumed by the global verdict,
admissibility, the precision profile and the veto, so a
correlation claimed across systems is never admissible per link
and analogy never prints compatible participation. The CLI JSON
report no longer mixes a closed verdict with an admissible first
link. Promotion requires exactly one materialised record; zero
records is a ghost promotion and is rejected, and a state entry
from register_level without a record is not promotable. The three
adversarial tests were written before the fix and failed on
v1.4.5. Verdict diff against v1.4.5: every built-in verdict
outcome identical. Named output changes: analogy links in the
built-in cases now print participation none in the precision
profile, objection in the veto where they printed no objection,
and insufficient participation in admissibility where they
printed restricted compatible. 23 unit tests pass, normal and
under python -O; 71 adversarial checks and 7 invariants pass.

## v1.4.5, 2026-12-15

Fifth adversarial audit bypasses closed, resonance decided by
isolated ablation. Legacy six-field rows are out of production:
a row without system_id fails closed, absence never inherits a
shared identity or a correlation relation. The first level must
declare relation origin. Level labels are unique identifiers;
duplicate labels are rejected in the verdict and in the nucleus.
register_level is initial registration only and raises on an
existing label instead of mutating its status; promotion hits
exactly one record. The ablation was redone with one factor
changed at a time, severity and relations in all four systems,
examples loaded through the CLI reader with system_id and
relation preserved. Result: full with threshold and
recomputation without threshold decide the same in 15 of 15
cases; the threshold changes no decision beyond severity plus
recomputation. Threshold without recomputation misses the value
forged to 0.900. A sweep of 500 honest all-measured chains found
0 of 3,000 links below 0.676, minimum 0.840. By the rule declared
before the run, resonance leaves the gate and stays as a
secondary diagnostic in the verdict, top-down reach,
admissibility, hypotheses and veto. Integrity recomputation
stays in the gate. Verdict diff against v1.4.4: every built-in
verdict outcome identical, top-down reach text identical. Named
text changes: link marks read above or below diagnostic
threshold, the simulated-base reason names link diagnostics, and
the veto suspension names the unknown or blocked-severity end.

## v1.4.4, 2026-12-15

Rule and implementation correspondence, from the fourth
adversarial audit. System identity and typed relations are in
the data model: correlation only inside the same system_id,
analogy and hypothesis marked and never closing. The built-in
ladder is a ladder of branches with analogy links, not one
system. Promotion updates effective state and checks the level
exists and the origin is its current status. The CLI rejects
bool, float and string level ids instead of coercing them.
Adversarial checks are active checks, not assert statements, so
they still fail under python -O. The documented competing
explanation is case data supplied to the hypothesis tree, not a
name branch in the rule. Expectation and placebo indicators are
named as indicators; will itself is not measured. The resonance
ablation ships in the repository as ablation.py and ABLATION.md.
Verdict diff against v1.4.3: every built-in verdict keeps its
outcome. Two named text changes: top-down reach now reads
PLACEBO INDICATOR REACHES, and the measured-to-measured analogy
link t2->t3 in Case A is restricted occurrence, no longer
admissible, because analogy is not correlation in one system.

## v1.4.3, 2026-12-15

Resonance threshold recalibrated. The null is three numbers, each
derived from the construction: cut link 0.50, first transmitting
link 0.8125, interior transmitting link 0.90625. The empirical
0.906 recorded since v1.3.2 is the interior null, now derived
instead of quoted. Threshold 0.676, equal distance in standard
deviations between the cut null and the weakest transmitting
link, declared before verdicts were tested. A candidate threshold
of 0.818 was rejected first: it breaks 66.1 percent of first links
in new independent transmitting chains. Verdicts unchanged:
invariants pass, 71 adversarial checks pass, synthetic control
COHERENT, five weak bases TRACKING GAP. Resonance discriminates
cut from transmitting and nothing beyond that. No continuity
signal is claimed.

## v1.4.2, 2026-12-14

Semantics closure. Trust boundary declared: levels are trusted
input, statuses are supplied by the author, the code governs
classification and does not verify statuses. Measured definition
aligned to its uses. Causal predicate typed. Provenance labelled
declared. Verdicts unchanged.

## v1.4, 2026-12-14

Verdict integrity. verdict and verdict_topdown validate the link
set themselves. Missing, duplicate, invented or out-of-domain
links fail closed instead of inheriting COHERENT from an
incomplete chain. Real verdicts unchanged.

## v1.3.9 to v1.3.4, 2026-12-13 and 2026-12-14

Adversarial audit rounds. One severity table as the single named
place a status must be registered, unregistered status at
infinite severity, canonical vocabulary separated from
registration, closure-worthy base restricted to measured,
transmission and promotion rules per severity band, chain and
link integrity checks. Each round kept real verdicts identical or
named the change.

## v1.3.3, 2026-12-13

New status reproduced_author_code, between reported and measured.
Blocked distinct from UNKNOWN. Gate controls added: synthetic
all-measured chain COHERENT, synthetic favourable chain on a weak
base rejected. Ledger guarantee stated honestly as an integrity
structure, append-only by interface.

## v1.3, 2026-12-13

Governance layer. Admissibility per claim and per link, with
occurrence, participation and causality judged separately.
Competing-hypotheses tree and four-level veto per link, computed
before the verdict. Blind-audit intake checklist. Discard
registry. Executable invariants for inferential centrality.
Constitutive, hypothesis, implementation and open labels.

## v1.2 and v1.1, 2026-12-13 and earlier

Precision profile in place of a single score. Ladder reopened
with branch-split levels and documented observables. Symbolic
roots in 1024D binary hyperdimensional geometry, majority
bundling, window of two. No raw exhaustive data by design: the
chain, not the layer, decides.
