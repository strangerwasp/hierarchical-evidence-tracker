# Hierarchical evidence tracker

Manual epistemology that scales. The rules here are the rules a
careful researcher would apply by hand, link by link, when a claim
crosses scales: what was measured, in which system, by which
relation, and whether the next floor may close over it. A person
holds those rules in their head and loses the correlation under
volume. Data from every floor, checked by hand, produces cascading
error: a false premise on one link becomes the base of a false
conclusion on the next, and scientific data does not scream the way
a code bug does. This instrument applies the same discipline to
every record without tiring, skipping a link, or forgetting which
system was which in the third hour.

The gain claimed is consistency under volume and protection
against cascading error between floors, not superiority of the
rule. The rule is manual. The stamina is the machine's.

Version 1.4.9. Python 3, standard library only. No install step.

## What it does, and what it does not

It governs the classification of declared evidence statuses across
a ladder of levels. It returns a structural verdict over those
declarations, per-link occurrence, participation and causality
outputs, a competing-hypotheses tree and a veto per link, and a
hash-chained ledger of promotions. It can reject its own builder's
interpretation: a chain favourable to the author's theory on a
weak base returns TRACKING GAP.

It does not measure the world. Statuses are declared input. The
tracker does not produce or verify them, does not verify that two
levels really belong to the system they name, and does not
demonstrate participation or causality. Forging every status to
`measured` yields COHERENT. That is the declared trust boundary,
stated here and in [LIMITS.md](LIMITS.md), not a hidden hole.

## The ladder

Seven levels, an operational taxonomy for claims that jump from
below the cell to the organism. It is not a universal biological
hierarchy.

| Level | Name | What sits there |
|---|---|---|
| t0 | quantum | quantum-scale claims |
| t1 | atom | atomic structure and spectra |
| t2 | molecule | molecules, DNA the molecule included |
| t3 | genome | genome-level organisation of genetic information |
| t4 | cell | cellular response |
| t5 | tissue | tissue measurement |
| t6 | organism | organism-level outcome |

DNA as a molecule belongs at t2. The genome at t3 is the
organisation of genetic information, a different category.
Organelles, organs and organ systems are deliberately omitted.
An organ claim enters at t5 when the measurement is of the
constituent tissue, at t6 when the organ is treated as a
functional unit of the organism. The mapping follows the
measurement, not the name of the object. A case declares its
levels. It never reorders the ladder.

![The ladder, weak-base example](figures/ladder.svg)

*The seven levels with the statuses of `examples/weak-base.json`.
A simulated base keeps the gate open to a TRACKING GAP verdict,
however measured the top looks.*

## Status and severity

Each level carries one evidence status. Severity decides how far
a status is from closing a link. Severity 0 is reserved to
`measured`. An unregistered status has infinite severity and
fails closed.

| Status | Severity | Meaning |
|---|---:|---|
| `measured` | 0 | a value measured by an identifiable source |
| `reported` | 1 | someone else's number, not verified here |
| `reproduced_author_code` | 1 | occurrence observed under the source author's code, data and choices; independent measurement not established |
| `simulated` | 2 | a computer model, not a measurement |
| `UNKNOWN` | 3 | nothing supplied; the link breaks here |
| `blocked` | 4 | intervention on an existing signal, transmission cut |

Inference is an explicit state, not a silent promotion. A score
such as 0.90 is not 90 percent probability.

![Severity by status](figures/severity.svg)

*Severity per status, from the single table in the code. Only
severity 0, reserved to `measured`, can close. An unregistered
status has infinite severity and fails closed.*

## System identity and typed relations

Each level names a unique label, a `system_id` and a `relation`
to the previous level: `origin` for the first level, then
`correlation`, `analogy` or `hypothesis`.

Correlation counts only inside the same system. A correlation
claim across two different `system_id` values fails closed in the
verdict and in every per-link output. Resemblance between
different systems is analogy: marked, preserved, and never
closing the gate, however measured the ends look. A row without
`system_id` fails closed; absence never inherits a shared
identity. Duplicate labels and duplicate level ids are rejected.
Links are adjacent by construction: a jump from t0 to t6 is not a
link of this ladder and reads restricted, not admissible.

## Occurrence against participation

Each level has occurrence integrity: was something observed at
this floor, and under what status. Each link has participation
integrity: was the lower floor shown to take part in the upper
one. The two are decided separately and printed separately.

Occurrence can read admissible while participation stays
restricted. Participation never goes past restricted per link,
compatible with a mechanism not shown. The instrument records
that participation was not demonstrated. It does not measure
participation, and causality reads insufficient unless causal
evidence is registered. COHERENT grants none of the three. It is
a structural verdict over declared statuses: every level
supplied, chain integrity recomputed, no weak or non-closing
link.

![The gate](figures/gate.svg)

*The gate checks. Every check must pass for COHERENT. Any
failure returns TRACKING GAP with the failing link named.*

## Resonance: diagnostic, out of the gate

Each level has a symbolic root, a 1024-bit vector hashed from a
name. Resonance between neighbouring signatures is a secondary
diagnostic. It left the gate in v1.4.5, by the result of its own
ablation: four systems on the same inputs, one factor changed at
a time, full with threshold against recomputation without
threshold decided the same in 15 of 15 cases, and a sweep of 500
honest chains found 0 of 3,000 links below the diagnostic
threshold. The threshold decided nothing beyond severity plus
integrity recomputation, so it stopped deciding. See
[ABLATION.md](ABLATION.md) and run `python3 ablation.py`.

The integrity recomputation stays in the gate: a supplied link
value must match the value computed from the levels, so a forged
value above the threshold is still caught. The null is not one
number, it is three, each derived from the construction: cut
link 0.50, first transmitting link 0.8125, interior transmitting
link 0.90625. The diagnostic threshold 0.676 sits at equal
distance in standard deviations between the cut null and the
weakest transmitting link. Roots are hashes of names. Independent
roots and related roots give the same distribution, because the
root is not a measurement of the named thing. Resonance detects
neither identity substitution nor physical continuity.

## Run it

Built-in cases, gate controls, invariants and adversarial checks:

    python3 tracker.py

Audit your own case from JSON, plain or as JSON:

    python3 cli.py examples/weak-base.json
    python3 cli.py examples/weak-base.json --json
    python3 cli.py examples/intact-control.json

Tests, one command. 28 tests, including the adversarial checks,
also passing under `python3 -O -m unittest`:

    python3 -m unittest -v

Resonance ablation:

    python3 ablation.py

## Case schema

One JSON object: a `name` and seven `levels`, t0 to t6, each
with these fields.

| Field | Type | Rule |
|---|---|---|
| `t` | integer | 0 to 6, exact JSON integer; bool, float and string are rejected, never coerced |
| `label` | string | unique inside the case |
| `root` | string | symbolic root name, hashed into the signature |
| `field` | string | what the level claims, in plain words |
| `status` | string | one status from the table above |
| `evidence` | string | where the status comes from, in plain words |
| `system_id` | string | the system this level belongs to; required, never inherited |
| `relation` | string | `origin` at t0, then `correlation`, `analogy` or `hypothesis` |

## Two examples, outputs checked

`examples/weak-base.json`: measured and reported top over a
simulated base, one level `reproduced_author_code`. Every
resonance value sits above the diagnostic threshold, and the
gate still does not close. That is the gate working.

    $ python3 cli.py examples/weak-base.json
    Case: Example: measured top, simulated base
      t0 quantum: simulated
      t1 atomic: measured
      t2 molecular: measured
      t3 genomic/DNA: measured
      t4 cellular: reproduced_author_code
      t5 tissue: measured
      t6 organismal: reported
      link t0->t1: resonance 0.831 [above] (diagnostic threshold 0.676, not a gate)
      ...
      link t0->t1: occurrence insufficient (simulated end, not observed), participation restricted (hypothetical), causality insufficient
      link t3->t4: occurrence restricted (reproduced under author code, not measured), participation restricted (compatible, mechanism not demonstrated), causality insufficient
      ...
    VERDICT: TRACKING GAP — base SIMULATED, not measured

`examples/intact-control.json`: a synthetic control declaring
every level measured inside one system. It closes, and the
per-link outputs still keep participation restricted and
causality insufficient. Closing the gate is not proof of
mechanism.

    $ python3 cli.py examples/intact-control.json
    Case: Example: intact synthetic control, every level measured
      ...
      link t0->t1: occurrence admissible, participation restricted (compatible, mechanism not demonstrated per link), causality insufficient (no causal evidence registered)
      ...
    VERDICT: COHERENT (model verdict only, not biological proof)

## Coupling with agents and models

The tracker can sit as a gate in workflows that include
language models, calibrated machine learning systems, or
networks of agents: encode the claims after the results are
in, run one command, and only chains that close may propagate
as premises or carry a name at the top rung. The contract,
status attribution rules, verdict handling, and the directed
audit protocol for model auditors are in
[AGENT_PROTOCOL.md](AGENT_PROTOCOL.md). A synthetic dry test
of the gate mechanics in an agent network, scripted agents and
honest limits included, is in
[examples/agent_network/](examples/agent_network/README.md),
with a worked claim in
`examples/agent_network/example-claim.json`.

## Agent skills and artifact security

The tracker audits claims. It does not certify that a skill, plugin,
repository, template, or instruction bundle is safe to install or execute.
For that separate chain, provenance, identity, contents, permissions,
execution, consequence, and rollback, see the complementary
[Hierarchical Track Skills](https://github.com/strangerwasp/hierarchical-track-skills)
security protocol for agent skills.

Do not install first and audit later. A leaderboard, install count, star
count, familiar name, or polished README is a sign, not ballast.

## Limits

Read [LIMITS.md](LIMITS.md) before citing a verdict. The short
version: statuses and system identity are declared, the cases in
`tracker.py` are exploratory and opt-in, no blind evaluation
against independent assessors has run, and the consistency-under-
volume gain is a declared hypothesis with a designed test and a
defeat criterion, not a demonstrated result. Five open items are
counted in the code as `sorry` markers. They are named in
LIMITS.md, not hidden. [ABLATION.md](ABLATION.md) records what
the resonance component was measured to be worth, and the
decision that followed. [CHANGELOG.md](CHANGELOG.md) records
every version and what each audit round changed.

## Citation

The method paper, "Hierarchical evidence tracking across
scales", is a preprint in preparation. No DOI yet; this README
will carry it when it exists. Until then, cite the repository
and the version you ran.

## License

MIT. See [LICENSE](LICENSE).
