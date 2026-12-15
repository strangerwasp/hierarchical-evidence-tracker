# Hierarchical evidence tracker

A minimal scalar tracker. A ladder of levels, t0 to t6. An evidence
status per level. A gate that blocks closure on a simulated,
reported, or unknown base.

Occurrence is separated from participation. A link score is not a
probability. Inference is an explicit state. The instrument can
reject its own builder's interpretation: a chain favourable to the
author's theory on a weak base returns TRACKING GAP.

Version 1.4.6. Python 3, standard library only. No install step.

## Run it

Built-in cases, gate controls, invariants and adversarial checks:

    python3 tracker.py

Audit your own case from JSON:

    python3 cli.py examples/weak-base.json
    python3 cli.py examples/weak-base.json --json

Tests, one command:

    python3 -m unittest -v

Resonance ablation, four systems on the same inputs, one
factor changed at a time:

    python3 ablation.py

See ABLATION.md for what it shows and what it does not.

## One complete example

Input, `examples/weak-base.json`: seven levels. The base t0 is
`simulated`. The top is measured or reported. One level is
`reproduced_author_code`, occurrence observed in the source
author's code run, independent measurement not established.

Expected output, abridged:

    Case: Example: measured top, simulated base
      t0 quantum: simulated
      t1 atomic: measured
      ...
      link t0->t1: resonance 0.831 [above] (diagnostic
        threshold 0.676, not a gate)
      ...
      link t0->t1: occurrence insufficient (simulated end, not
        observed), participation restricted (hypothetical),
        causality insufficient
      ...
    VERDICT: TRACKING GAP — base SIMULATED, not measured

The links hold and the gate still does not close. That is the
gate: a measured top does not close a chain over a simulated base.

The control, `examples/intact-control.json`, declares every level
measured and returns COHERENT. COHERENT is a structural verdict
over declared statuses. It grants neither admissible occurrence on
every link nor participation or causality. Those are separate
per-link outputs, printed by the CLI.

## System identity and relations

Each level names a unique label, a `system_id` and a `relation`
to the previous level: `origin` for the first level, then
`correlation`, `analogy` or `hypothesis`. Correlation counts
only inside the same system; a correlation claim across systems
fails closed. Analogy and hypothesis links are marked and never
close the gate, however measured the ends look. A row without
`system_id` fails closed; absence never inherits a shared
identity. Duplicate labels are rejected. The built-in ladder
mixes branches, so its links are marked analogy, not sold as one
system.

## Status vocabulary

- `measured`: a value measured by an identifiable source.
- `reproduced_author_code`: reproduced under the source author's
  code, data and choices. Not measured.
- `reported`: someone else's number, not verified here.
- `simulated`: a computer model, not a measurement.
- `UNKNOWN`: nothing supplied. The link breaks here.
- `blocked`: intervention on an existing signal, transmission cut.

An unregistered status has infinite severity and fails closed.

## Trust boundary

Statuses are declared input. The tracker governs their
classification. It does not produce or verify them. Forging every
status to `measured` yields COHERENT. That is the declared
boundary of the instrument, not a hidden hole. Closing it requires
status production from verified records. That is data work, not
code maintenance.

## Resonance, stated plainly

Each level has a symbolic root, a 1024-bit vector hashed from a
name. Resonance between neighbouring signatures is a secondary
diagnostic, not part of the gate since v1.4.5. The isolated
ablation in ABLATION.md showed the threshold changes no decision
beyond severity plus integrity recomputation, 0 of 15 cases, with
0 of 3,000 honest transmitting links below it. The recomputation
stays in the gate: a supplied link value must match the value
computed from the levels. The null is not one number, it is
three, each derived from the construction: cut link 0.50, first
transmitting link 0.8125, interior transmitting link 0.90625.
The diagnostic threshold 0.676 sits at equal distance in standard
deviations between the cut null and the weakest transmitting
link. Independent roots and related roots give the same
distribution, because the root is a hash of a name, not a
measurement of the named thing. A link score of 0.90 is not 90
percent probability.

## Limits

See LIMITS.md. Five open items are counted in the code as `sorry`
markers. They are named, not hidden.

## License

MIT. See LICENSE.
