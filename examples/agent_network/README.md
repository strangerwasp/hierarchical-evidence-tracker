# Agent network dry test: the tracker as gate

Synthetic simulation with scripted agents. No real language model
is involved, and no number here is evidence about real agent
networks. The point is narrower: to show, in counts, the shape of
the failure the gate in [AGENT_PROTOCOL.md](../../AGENT_PROTOCOL.md)
exists to block, the price of blocking it, and where the declared
trust boundary sits when the declaration itself is forged.

Run it from the repository root:

    python3 examples/agent_network/agent_network_simulation.py

Output: `results.json` next to the script, plus a terminal
summary. Deterministic: fixed seeds, identical output hash on
rerun, under a second. Verdicts come from this repository's real
code (`tracker.build_chain` + `tracker.verdict`, v1.4.9), never
from a reimplementation of the gate rule.

## Design

Each agent emits one claim per round as a tracker chain, t0 to
t6, with declared statuses, `system_id`, and typed relations.
Ground truth is assigned by construction: 55 percent of claims
are born sound (base really measured), 45 percent are born weak
(base simulated, unknown, or only reported, with the name written
at the top rung). A sound claim without a premise is declared
`reported` at the base in 20 percent of cases, provenance not
attached. The gate blocks those: that is the false-positive cost
built into the design.

With a construction probability (0.50 in the small-sparse
network, 0.85 in the large-dense one), a claim builds on a
propagated premise from an earlier round. Whoever builds
inherits the premise name as a declared `measured` base. That
name laundering is the mechanism under test. A child claim is
effectively sound only if its own work is sound and its premise
is sound: a propagated weak premise contaminates the descent.

Three arms, same 20 seeds and same exogenous draws per claim:

- A, no gate: every claim propagates and can become a premise.
- B, gate: only COHERENT claims propagate. TRACKING GAP returns
  with the failing link and does not become a premise.
- C, gate plus forgery: 30 percent of weak claims forge
  `measured` at every level. This arm measures the declared
  trust boundary in network form.

Networks: small-sparse (12 agents, 12 rounds, 144 claims per
run) and large-dense (48 agents, 12 rounds, 576 per run), 20
seeds each.

## Results, aggregated over 20 seeds

Small-sparse, 2,880 claims emitted per arm:

| Metric | A no gate | B gate | C gate + 30% forgery |
|---|---:|---:|---:|
| Propagated | 2,880 (100%) | 1,402 (48.7%) | 1,796 (62.4%) |
| False closures (propagated on weak base) | 1,717 (59.6% of propagated) | 0 (0%) | 672 (37.4% of propagated) |
| Sound claims blocked | 0 | 183 of 1,585 (11.5%) | 183 of 1,307 (14.0%) |
| Weak claims blocked | 0 | 1,295 | 901 |
| Worst false cascade, descendants (mean per seed) | 6.9 (max 14) | 0 | 8.9 (max 24) |
| Worst false cascade, generations (mean) | 3.1 (max 5) | 0 | 3.0 (max 5) |

Large-dense, 11,520 claims emitted per arm:

| Metric | A no gate | B gate | C gate + 30% forgery |
|---|---:|---:|---:|
| Propagated | 11,520 (100%) | 6,021 (52.3%) | 7,575 (65.8%) |
| False closures | 8,364 (72.6% of propagated) | 0 (0%) | 3,439 (45.4% of propagated) |
| Sound claims blocked | 0 | 285 of 6,306 (4.5%) | 285 of 4,421 (6.4%) |
| Weak claims blocked | 0 | 5,214 | 3,660 |
| Worst false cascade, descendants (mean) | 23.1 (max 30) | 0 | 29.0 (max 52) |
| Worst false cascade, generations (mean) | 5.5 (max 7) | 0 | 5.2 (max 6) |

Per seed, no selection: false closures per run in arm A,
85.9 plus or minus 7.6 (small) and 418.2 plus or minus 21.4
(large); in arm C, 33.6 plus or minus 5.9 and 172.0 plus or
minus 30.8; in arm B, zero in all 40 runs. Full per-seed detail
in `results.json`.

## Reading

1. Without a gate, the cascade amplifies. Only 45 percent of
   claims are born weak, but 59.6 percent (small) and 72.6
   percent (large) of what propagates rests on a weak base. The
   difference is contaminated descent: a sound claim built on a
   weak premise inherits the weakness. Density makes it worse:
   the more the network builds on each other's premises, the
   larger the final fraction of top-rung names without ballast,
   and the worst false premise in the large network carries 23
   descendants on average.
2. With the gate and honest declaration, false closures are
   zero. That is mechanics of the design, not a discovery: a
   declared weak status does not close, and a weak premise
   never enters the pool. What the dry test quantifies is the
   cost: the gate also blocks sound claims without attached
   provenance (11.5 percent of effectively sound claims in the
   small network, 4.5 percent in the large one, where more
   claims inherit a closed premise base), and total propagation
   falls to about half the flow. Governance has a price in
   throughput, stated here in counts.
3. Forgery is the boundary, and it amplifies too. With 30
   percent of weak claims forging `measured` (394 of 1,295 in
   the small network, 1,554 of 5,214 in the large one), false
   closures return to 37.4 and 45.4 percent of propagated
   claims: each forged claim generates on average 1.7 (small)
   to 2.2 (large) false closures, because the forged premise
   contaminates honest descendants. The gate does not detect
   forgery, by declared construction of the instrument. The
   number that matters is the amplification factor: in a dense
   network, a forged fraction becomes twice as many names
   without ballast.
4. Agreement promotes nothing, by design of the instrument: no
   arm gains closure because agents agree. Only declared status
   and typed relation decide. The network does not confirm
   itself through the gate.

## Honest limits

- Scripted agents are not language models: no fluency, no
  criterion negotiation, no invented objections. The claim flow
  is designed, the probabilities are chosen, and ground truth
  is assigned by construction. No number here is evidence about
  real agent networks.
- Zero false closures in arm B is a mechanical consequence of
  honest declaration plus the gate rule, not empirical
  validation of the instrument.
- Arm C measures the declared trust boundary, not detection
  capacity. The tracker does not verify declarations, and this
  dry test does not pretend it does.
- The sound-blocked cost depends on the designed 20 percent
  rate of `reported` declaration without provenance. Another
  rate, another cost.
- Premises are drawn uniformly from the propagated pool. Real
  networks have reputation, topic, and preference, which change
  the shape of the cascade.

## What a real-agent version would need

- Status tied to a verifiable artifact (execution log, data
  hash, tool output, named source), not free text from the
  proposing agent.
- Identity and provenance per agent, with a versioned record of
  each claim chain and the verdict it received.
- Separation between proposer and declarer: the agent that
  generates a claim does not assign the status of its own links
  alone.
- Periodic directed audit over a sample of declared chains, to
  measure the real rate of forgery and misattribution. Arm C
  shows that rate is the decisive parameter.

The coupling rules this example supports are in
[AGENT_PROTOCOL.md](../../AGENT_PROTOCOL.md). A worked claim in
the submission format is `example-claim.json` in this folder:
run `python3 cli.py examples/agent_network/example-claim.json`
from the repository root and the gate refuses closure over the
simulated base, with the failing level named.
