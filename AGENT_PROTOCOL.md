# Agent coupling protocol

Technical support for using this tracker as a gate in workflows
that include language models, calibrated machine learning
systems, or networks of agents. The tracker is the gate, not
the discoverer. An agent proposes, a declaration is made under
the rules below, and the tracker returns a deterministic verdict
over the declared chain before the claim becomes another
agent's premise or a name written above its rung.

Adoption asks little. Download this repository, encode the
claims after the results are in, and run one command. The
language model already in the workflow can do the encoding and
the running. No platform, no account, no install step: Python 3,
standard library only.

    python3 cli.py examples/agent_network/example-claim.json
    python3 cli.py examples/agent_network/example-claim.json --json

## The coupling contract

What the tracker does at the coupling boundary:

- Receives a declared chain from any system: a researcher, a
  language model, a machine learning pipeline, an agent network.
- Applies one deterministic criterion. Same declared chain,
  same verdict, whoever runs it, today or next year, with no
  dependence on prompt, context, or model version.
- Returns COHERENT or TRACKING GAP with the failing link named,
  plus per-link occurrence, participation, and causality
  outputs, decided separately.
- Refuses macro closure over a simulated, reported, or unknown
  base, no matter which system declared the chain.
- Keeps the chain as a stored, versioned record. When one link
  changes status, the verdict changes in a way anyone can
  recompute and diff.

What the tracker does not do:

- It does not calibrate the coupled system, verify its
  declaration, or replace audit. Precision of the coupled
  system is not governance of the chain. The precision claim is
  itself a link, and like every link it needs a status, a
  provenance, and a falsifier.
- It does not promote a link because systems agree. Agreement
  between agents is analogy between systems, not correlation
  inside one system, and analogy never closes the gate. A
  network cannot confirm itself through the tracker.
- It does not detect forged declarations. A chain declared
  without the inconvenient link can close, and forging every
  status to `measured` yields COHERENT. That is the declared
  trust boundary, stated in [LIMITS.md](LIMITS.md), not a
  hidden hole. The obligations below exist because of it.

## Claim submission format

One JSON object per claim: a `name` and seven `levels`, t0 to
t6, in the schema the README documents. Each level carries
`t`, `label`, `root`, `field`, `status`, `evidence`,
`system_id`, and `relation` (`origin` at t0, then
`correlation`, `analogy`, or `hypothesis`). Correlation counts
only inside one `system_id`. A claim built on another agent's
claim declares that premise honestly: if the premise did not
close, the link that inherits it is not `measured` by
inheritance.

Worked example, shipped as
`examples/agent_network/example-claim.json`. The base value was
produced by a model run and is declared `simulated`, however
measured the levels above it look:

```json
{
  "levels": [
    {
      "evidence": "model run log run-2026-12-16-001, seed 42, output hash recorded in the run record",
      "field": "base value produced by a model run, not measured",
      "label": "quantum",
      "relation": "origin",
      "root": "AGENT_EXAMPLE_QUANTUM",
      "status": "simulated",
      "system_id": "agent-example-system",
      "t": 0
    },
    {
      "evidence": "instrument output file atomic-001.csv, hash recorded in the run record",
      "field": "atomic value measured by the named instrument",
      "label": "atomic",
      "relation": "correlation",
      "root": "AGENT_EXAMPLE_ATOMIC",
      "status": "measured",
      "system_id": "agent-example-system",
      "t": 1
    },
    {
      "evidence": "assay output file molecular-001.csv, hash recorded in the run record",
      "field": "molecular value measured by the named assay",
      "label": "molecular",
      "relation": "correlation",
      "root": "AGENT_EXAMPLE_MOLECULAR",
      "status": "measured",
      "system_id": "agent-example-system",
      "t": 2
    },
    {
      "evidence": "rerun of the source script at the pinned commit, log in the run record",
      "field": "genomic value reproduced under the source author code",
      "label": "genomic",
      "relation": "correlation",
      "root": "AGENT_EXAMPLE_GENOMIC",
      "status": "reproduced_author_code",
      "system_id": "agent-example-system",
      "t": 3
    },
    {
      "evidence": "assay output file cellular-001.csv, hash recorded in the run record",
      "field": "cellular value measured by the named assay",
      "label": "cellular",
      "relation": "correlation",
      "root": "AGENT_EXAMPLE_CELLULAR",
      "status": "measured",
      "system_id": "agent-example-system",
      "t": 4
    },
    {
      "evidence": "assay output file tissue-001.csv, hash recorded in the run record",
      "field": "tissue value measured by the named assay",
      "label": "tissue",
      "relation": "correlation",
      "root": "AGENT_EXAMPLE_TISSUE",
      "status": "measured",
      "system_id": "agent-example-system",
      "t": 5
    },
    {
      "evidence": "named source, not verified in this run",
      "field": "organism level outcome as reported by the cited source",
      "label": "organismal",
      "relation": "correlation",
      "root": "AGENT_EXAMPLE_ORGANISMAL",
      "status": "reported",
      "system_id": "agent-example-system",
      "t": 6
    }
  ],
  "name": "Agent claim example: model output at the base, measured top"
}
```

Running it returns TRACKING GAP with the base named as the
failing level. The measured top does not close over a simulated
base. That refusal, returned to the proposing agent with the
link named, is the whole point of the coupling.

## Status attribution rules

Status is declared input, so attribution is where the protocol
carries weight. Rules for agent workflows:

1. Every status is tied to a checkable artifact, named in the
   `evidence` field: an execution log, a data hash, a tool
   output file, a pinned commit, a named source. Free text by
   the proposing agent is not an artifact.
2. Whoever proposes does not declare alone. The agent that
   generates a claim does not assign the status of its own
   links without an artifact check by a second party: a human,
   a deterministic tool, or an auditor under the directed
   protocol below.
3. Model output enters with declared status and is never
   promoted by format. A number from a calibrated model enters
   as `reported` or `simulated` until reproduced or measured
   outside the model. Calibration is a claim about a procedure
   on a distribution, not evidence for this output on this run.
   A calibrated system that fails silently, by leakage, by
   distribution shift, by a changed seed or version, returns a
   number with the same format as a measured one. Nothing in
   the output announces the break.
4. Reproduction is the promotion path. Rerunning with another
   seed, another model, or independent code is what moves a
   link from `reported` toward `reproduced_author_code` and,
   with independent measurement, to `measured`. Concordance
   between two language models moves nothing.
5. Absence fails closed. A link with no artifact is `UNKNOWN`,
   a level with no `system_id` is rejected, and an
   unregistered status has infinite severity. Declare the gap;
   do not paper over it.

Minimum provenance for a model-generated link, recorded with
the chain: model and version, prompt or configuration, seed
where one exists, input data identifier, and date. Without it
the link is born `UNKNOWN` and the gate stays closed, which is
the correct behaviour before a number that may be random
without announcing itself.

## Verdict handling

- COHERENT: the claim may propagate as a premise and the name
  may be written at the rung the chain reached. COHERENT is a
  structural verdict over declared statuses. It grants neither
  admissible occurrence on every link nor participation or
  causality; those stay separate per-link outputs, and
  participation never goes past restricted per link.
- TRACKING GAP: the claim does not propagate as a premise. The
  verdict returns to the proposing agent with the failing link
  named. Downstream agents either work without the claim or
  declare the gap in their own chain. The name is written at
  the rung the links reached, not at the rung the claim wanted.
- Verdicts and chains are stored together, versioned. A later
  change in one link is a diff, not a new opinion.

## Directed audit protocol for language model auditors

A language model is the stronger discoverer: it notices the
citation attached to the wrong concept, constructs the
degenerate counterexample, reads an abstract against its own
tables. But an auditor without directed criteria invents,
assumes what the text does not say, and drifts between rounds.
Audit under fixed criteria, the tracker discipline written as
instruction:

- Every finding cites its location: section, page, table,
  figure, equation, or link. A finding without location does
  not count.
- Demonstrable error is separated from the unverifiable, and
  from extrapolation beyond the tested domain.
- Severity is classified per finding: fatal to a central
  claim, major, or minor.
- Verdicts are separated by rung. What is publishable as a
  technical note, as an article, and in a peer-reviewed venue
  are three different questions, answered separately.
- The auditor does not simulate execution. Asked to run code,
  it runs it or declares exactly where it blocked. An invented
  verdict fails the audit.
- Findings are checked against the source before acceptance,
  and discards are recorded. The model proposes; the human
  declares; the tracker locks.

In a worked instance during this work, an external model with
no commitment to the result audited a companion manuscript
under these criteria, then executed this tracker on thirteen
encoded claims from that manuscript. It could not reach the
code host from its sandbox, declared the failure, ran the
attached instrument files instead, and returned the same
thirteen verdicts, four COHERENT and nine TRACKING GAP, with
the same failing links, deterministically across two runs. An
exogenous system executed the gate and got the gate's answer,
not its own.

## Agent networks

Between agents, nobody owns the criterion, and the natural
failure is cascade: one agent's fluent claim becomes the next
agent's premise, agreement hardens into evidence, and the
network ends confident over a base nobody measured. The gate
at each node is the shared floor: not truth, which it cannot
supply, but a deterministic reading of declared chains, with
disagreement localised to a named link instead of traded as
prose.

A synthetic dry test of that mechanics ships in
`examples/agent_network/`: scripted agents, three arms (no
gate, gate, gate plus forged statuses), verdicts from this
repository's code. Its README states the design, the numbers
with denominators, and the honest limits. Scripted agents are
not language models, and no number there is evidence about
real agent networks. What it shows is the shape of the
failure the gate exists to block, and the price of blocking
it, in counts.

A real deployment needs what the dry test cannot supply:
status tied to verifiable artifact, identity and provenance
per agent, proposer and declarer separation enforced by the
architecture rather than by discipline, and periodic directed
audit over a sample of declared chains to measure the real
rate of forged or misattributed status. That rate is the
decisive parameter. The gate blocks declared weakness. It
does not detect forgery, and this protocol does not pretend
otherwise.
