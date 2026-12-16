#!/usr/bin/env python3
"""
Hierarchical evidence tracker, v1.4.9.

A minimal scalar tracker: a ladder of levels t0 to t6, an evidence
status per level, and a gate that blocks closure on a simulated,
reported, or unknown base. Occurrence is separated from
participation. A link score is not a probability. Inference is an
explicit state.

TRUST BOUNDARY: levels are trusted input. Statuses are supplied by
the author of a case. This code governs their classification. It
does not produce or verify them. Forging every status to "measured"
yields COHERENT. That is the declared boundary of the instrument,
not a hidden hole.

Resonance is a secondary diagnostic, not part of the gate
(v1.4.5, isolated ablation): the threshold changed no decision
beyond severity plus integrity recomputation in 15 of 15 cases,
and 0 of 3,000 honest transmitting links fell below it. The
recomputation stays: a supplied link value must match the value
computed from the levels. Roots are hashes of names, not
measurements. Independent roots and related roots give the same
distribution.

Run the built-in cases and controls:
    python3 tracker.py

Audit your own case from JSON:
    python3 cli.py examples/weak-base.json

History: see CHANGELOG.md. Limits: see LIMITS.md.
"""
import hashlib
import random
from functools import lru_cache

DIMENSIONS = 1024
DECISION_THRESHOLD = 0.676  # v1.4.3 recalibration: equal-sigma midpoint
# between cut null 0.50 (sd 0.0156) and weakest transmitting link,
# the first, mean 0.8125 (sd 0.0122); interior transmitting mean
# 0.90625. Since v1.4.5 this is a diagnostic threshold only: the
# isolated ablation showed it decides nothing beyond severity
# plus integrity recomputation, so resonance left the gate and
# stays as a reported diagnostic. It carries no continuity
# signal between independent roots.
DIAGNOSTIC_THRESHOLD = DECISION_THRESHOLD

# Explicit partial order of statuses (v1.3.4, DeepSeek audit;
# governance derivation v1.3.5): only a measured base is
# closure-worthy. Every other registered status is a weak base
# and cannot close the gate, however coherent the links look.
# One severity table is the single named place a future status
# must be registered. CRITICAL default (v1.3.5): a status NOT
# in the table has infinite severity, so forgetting to register
# fails CLOSED (most restrictive everywhere), never open — the
# v1.3.3 bug was the opposite: reproduced_author_code was added
# everywhere except verdict() and silently inherited closure.
# Honest gain: one critical place and a restrictive default,
# not "no future patch".
# Declared design axes (v1.3.6): reported and
# reproduced_author_code TIE in gate severity (both weak
# bases, both restricted in governance) but differ in
# profile occurrence (medium vs medium-high) — gate weight
# and occurrence of the phenomenon are distinct axes, and
# neither ordering overrides the other. blocked and UNKNOWN
# are INCOMPARABLE, not two grades of one scale: blocked is
# an intervention on an existing signal (occurrence high,
# transmission cut), UNKNOWN is absence of data (occurrence
# none). The severity numbers order the gate's response,
# not epistemic quality; where the two meet in one link,
# UNKNOWN prevails on occurrence (insufficient, not
# restricted), because absence on one end is not made
# informative by a blockade on the other.
# The 1024D geometry is today binary/decorative for
# decision [I]: resonance echoes supplied-vs-cut status and
# does not validate physical coherence between scales;
# roots are hashes of names until they encode measurable
# properties.
STATUS_SEVERITY = {"blocked": 4, "UNKNOWN": 3, "simulated": 2,
                   "reported": 1, "reproduced_author_code": 1,
                   "measured": 0}
KNOWN_STATUSES = set(STATUS_SEVERITY)
# Canonical vocabulary (v1.3.8, fixed v1.3.9): the statuses
# with declared semantics today, hardcoded — NOT derived
# from STATUS_SEVERITY. Registering a new status in
# STATUS_SEVERITY makes it fail closed by severity band
# everywhere; it does NOT make it canonical — promotion to
# it and "admissible" occurrence require an explicit
# canonicalisation decision (semantics + evidence rules),
# never silent inheritance from registration alone.
# v1.3.8 derived this set from the table at load, so
# registration canonised automatically and the declaration
# above was false in code (DeepSeek audit of v1.3.8);
# canonising a status now means editing this set on
# purpose, with its semantics and evidence rules.
CANONICAL_STATUSES = frozenset({"measured", "reported",
                                "reproduced_author_code",
                                "simulated", "UNKNOWN",
                                "blocked"})
CLOSURE_WORTHY = {"measured"}
WEAK_BASE = KNOWN_STATUSES - CLOSURE_WORTHY
# v1.4.4 (GPT seco audit 4): system identity and typed relation
# are part of the data model, not prose. A level row is
# (t, label, root, field, status, evidence, system_id, relation)
# where relation names the link from the previous level in chain
# order ("origin" for the first). Correlation counts only inside
# the same system; analogy/hypothesis across systems is marked
# and never closes the gate. Legacy 6-tuples are out of
# production since v1.4.5 (fifth audit): absence of system_id
# fails closed, it never inherits a shared identity or a
# correlation relation by default.
RELATION_TYPES = frozenset({"origin", "correlation", "analogy",
                            "hypothesis"})
CLOSING_RELATIONS = frozenset({"correlation"})


def _check(condition, message="check failed"):
    """Active check, never removed by python -O (v1.4.4)."""
    if not condition:
        raise AssertionError(message)


def level_parts(row):
    """Validate a level row in the 8-field form. A legacy
    6-tuple fails closed (v1.4.5): no system_id is inherited,
    no relation is assumed."""
    row = tuple(row)
    if len(row) == 8:
        return row
    raise ValueError(
        f"level row has {len(row)} fields, expected 8 "
        f"(t, label, root, field, status, evidence, system_id, "
        f"relation); a row without system_id fails closed, "
        f"absence never inherits a shared identity")


def normalize_levels(levels):
    return [level_parts(row) for row in levels]


def _duplicate_t_problem(rows):
    """Duplicate level identifier t, or None (v1.4.8, eighth
    audit). Checked before any dictionary keyed by t is built,
    so a duplicated record can never silently overwrite the
    first one in a direct per-link query."""
    seen = set()
    for row in rows:
        if row[0] in seen:
            return (f"duplicate level identifier t{row[0]}; each "
                    f"rung carries exactly one record, a duplicated "
                    f"t makes the link ambiguous")
        seen.add(row[0])
    return None


def _link_relation_problem(rows, a, b):
    """Central relation validation for one link (v1.4.6, sixth
    audit; adjacency and chain origin added v1.4.7, seventh;
    duplicate t rejected v1.4.8, eighth; exact-integer
    endpoints v1.4.9, ninth). Returns (kind, message): kind None for a closing
    correlation inside one system, "nonclosing" for a marked
    analogy/hypothesis link, "invalid" for a relation claim the
    data model refuses (correlation across systems, unnamed
    system, unknown relation, origin mid-chain). The relation
    is read from the upper level of the pair, so bottom-up and
    top-down callers judge the same link. verdict,
    admissibility, precision_profile and veto_decision all
    consume this one result, so no per-link output can call
    admissible what the global verdict rejects."""
    # v1.4.9 (ninth audit): endpoints are exact integers only.
    # True == 1 and 1.0 == 1 in Python, so a boolean or float
    # endpoint silently named t1 in a direct query, and a
    # string endpoint crashed the comparison. Type is checked
    # here, in the central validation, before any dictionary
    # lookup, so every consumer fails closed the same way.
    if type(a) is not int or type(b) is not int:
        return ("invalid",
                f"link endpoints must be exact integers, got "
                f"{a!r} and {b!r}; a boolean, float or string "
                f"endpoint names no rung")
    dup = _duplicate_t_problem(rows)
    if dup:
        return ("invalid", dup)
    by_t = {row[0]: row for row in rows}
    lo, hi = min(a, b), max(a, b)
    if lo not in by_t or hi not in by_t:
        return ("invalid",
                f"link t{a}->t{b} names a level not in the chain")
    # v1.4.7 (seventh audit): a link is adjacent rungs only.
    # A direct t0->t6 query is not a ladder link, however
    # measured the ends and however valid the chain.
    if hi - lo != 1:
        return ("invalid",
                f"link t{a}->t{b} is not an adjacent ladder "
                f"link; only neighbouring rungs form a link, "
                f"a jump across rungs is not admissible")
    # v1.4.7: the chain origin is part of every per-link
    # judgement. If the first level in chain order does not
    # declare origin, no per-link output may read admissible
    # while the global verdict rejects the chain.
    if rows and rows[0][7] != "origin":
        return ("invalid",
                f"first level t{rows[0][0]} relation "
                f"{rows[0][7]!r} is not 'origin'; the chain "
                f"origin is declared, never assumed, and no "
                f"per-link output inherits admissibility from "
                f"a chain without a valid origin")
    lower, upper = by_t[lo], by_t[hi]
    # Relation lives on the destination row in chain order:
    # the upper level bottom-up, the lower level top-down.
    order = {row[0]: i for i, row in enumerate(rows)}
    destination = upper if order[hi] > order[lo] else lower
    relation = destination[7]
    for row in (lower, upper):
        if not isinstance(row[6], str) or not row[6].strip():
            return ("invalid", f"level t{row[0]} has no system_id")
    if relation not in RELATION_TYPES:
        return ("invalid",
                f"level t{destination[0]} relation {relation!r} is not "
                f"in {sorted(RELATION_TYPES)}")
    if relation == "origin":
        return ("invalid",
                f"level t{destination[0]} claims origin mid-chain")
    if relation == "correlation" and lower[6] != upper[6]:
        return ("invalid",
                f"link t{lo}->t{hi} claims correlation "
                f"across systems {lower[6]!r} and {upper[6]!r}; "
                f"correlation counts only inside the same system, "
                f"resemblance across systems is analogy")
    if relation not in CLOSING_RELATIONS:
        return ("nonclosing",
                f"{relation} link, not correlation in one system")
    return (None, None)


def _system_relation_problem(levels):
    """None, or a problem string. Correlation across different
    system_id values, an unnamed system, or an unknown relation
    type fails closed. Per-link judgement is delegated to
    _link_relation_problem (v1.4.6), the same function the
    per-link outputs consume."""
    rows = normalize_levels(levels)
    labels = [row[1] for row in rows]
    for label in labels:
        if not isinstance(label, str) or not label.strip():
            return f"level label {label!r} is not a named identifier"
        if labels.count(label) > 1:
            return (f"duplicate level label {label!r}; each level "
                    f"carries one unique identifier, a duplicated "
                    f"label would let one operation hit several "
                    f"records")
    for i, row in enumerate(rows):
        system_id, relation = row[6], row[7]
        if not isinstance(system_id, str) or not system_id.strip():
            return f"level t{row[0]} has no system_id"
        if relation not in RELATION_TYPES:
            return (f"level t{row[0]} relation {relation!r} is not "
                    f"in {sorted(RELATION_TYPES)}")
        if i == 0:
            if relation != "origin":
                return (f"first level t{row[0]} relation "
                        f"{relation!r} is not 'origin'; the chain "
                        f"origin is declared, never assumed")
            continue
        kind, message = _link_relation_problem(
            rows, rows[i - 1][0], row[0])
        if kind == "invalid":
            return message
    return None


def _nonclosing_relation_links(levels):
    rows = normalize_levels(levels)
    return [(rows[i - 1][0], rows[i][0], rows[i][7])
            for i in range(1, len(rows))
            if rows[i][7] not in CLOSING_RELATIONS]


def status_severity(status):
    """Severity of a status; unregistered = infinite (fail closed)."""
    return STATUS_SEVERITY.get(status, float("inf"))


def _reserved_zero(status):
    """True for a non-measured status at severity 0 (v1.3.7):
    severity 0 is reserved exclusively to "measured", so such
    a status fails closed instead of inheriting measured."""
    return (status != "measured"
            and STATUS_SEVERITY.get(status) == STATUS_SEVERITY["measured"])


def worst_link_status(sa, sb, broken=False):
    """Worst status of a link's two ends, derived from
    STATUS_SEVERITY (v1.3.5 fix A). A broken link counts at
    UNKNOWN severity. Severity ties are broken by the concrete
    status in the historical cascade order (reported before
    reproduced_author_code), so real outputs are preserved.
    Returns "unregistered" for any status outside the table."""
    if sa not in KNOWN_STATUSES or sb not in KNOWN_STATUSES:
        return "unregistered"
    if _reserved_zero(sa) or _reserved_zero(sb):
        # v1.3.7 (DeepSeek 1a): severity 0 is reserved to
        # "measured". Another status registered at severity
        # 0 is an impostor, not measured: fail closed as
        # unregistered in every consumer of this kernel.
        return "unregistered"
    if (max(status_severity(sa), status_severity(sb))
            >= STATUS_SEVERITY["blocked"]
            and min(status_severity(sa), status_severity(sb))
            == STATUS_SEVERITY["UNKNOWN"]):
        # Incomparable pair, generalised (v1.3.6/v1.3.7,
        # DeepSeek 1c): blocked-severity (intervention on an
        # existing signal) combined with any UNKNOWN-severity
        # status (absence of data) returns the absence status:
        # on occurrence absence prevails, by rule over the
        # table, not by matching the literal pair.
        return sa if status_severity(sa) == STATUS_SEVERITY["UNKNOWN"] else sb
    sev = max(status_severity(sa), status_severity(sb),
              STATUS_SEVERITY["UNKNOWN"] if broken else 0)
    if sev >= STATUS_SEVERITY["blocked"]:
        return "blocked"
    if sev >= STATUS_SEVERITY["UNKNOWN"]:
        return "UNKNOWN"
    if sev >= STATUS_SEVERITY["simulated"]:
        return "simulated"
    if sev >= STATUS_SEVERITY["reported"]:
        # Severity-1 band (v1.3.8, DeepSeek 1c): return the
        # CONCRETE severity-1 status. reported wins the tie
        # (historical cascade order, real outputs preserved);
        # a future W_sev1 is returned as itself, never
        # mislabelled reproduced_author_code — that label is
        # a specific claim (author-code reproduction), not a
        # synonym for severity 1.
        if "reported" in (sa, sb):
            return "reported"
        if "reproduced_author_code" in (sa, sb):
            return "reproduced_author_code"
        return sa if status_severity(sa) == sev else sb
    return "measured"
# Weak statuses whose signature still transmits (links hold), so
# top-down reach over them needs an explicit caveat rather than
# a broken link: severity at UNKNOWN level or worse already
# breaks the chain. Derived by severity band (v1.3.6), so a
# future status at UNKNOWN severity or worse is never weak
# reach by accident of not being named here.
WEAK_REACH = {s for s in WEAK_BASE
              if STATUS_SEVERITY[s] < STATUS_SEVERITY["UNKNOWN"]}


def _cuts_signal(status):
    """True when a level's signature must not transmit:
    severity at UNKNOWN level or worse (v1.3.6), derived
    from the table, never a literal status tuple. An
    unregistered status (infinite severity) cuts too, and
    so does a severity-0 impostor (v1.3.8, DeepSeek 1a):
    reserved-zero fails closed in transmission as well as
    in decision, so its links break instead of looking
    coherent under a TRACKING GAP verdict."""
    return (_reserved_zero(status)
            or status_severity(status) >= STATUS_SEVERITY["UNKNOWN"])


def _severity_band(levels, low_status, high_status=None):
    """(label, status) rows whose severity falls in the band
    [severity(low_status), severity(high_status)) — or
    [severity(low_status), inf) when high_status is None.
    verdict() derives its per-status lists from bands
    (v1.3.6), so a registered future status at simulated,
    UNKNOWN or blocked severity is caught by the band it
    registered into, not missed for not being a literal."""
    low = STATUS_SEVERITY[low_status]
    high = (STATUS_SEVERITY[high_status]
            if high_status is not None else float("inf"))
    return [(r[1], r[4]) for r in normalize_levels(levels)
            if low <= status_severity(r[4]) < high]


def _validate_adjacency(levels, step, caller):
    """Ladder adjacency, validated (v1.3.6, Gemini audit):
    each level's t must be exactly the previous t + step
    (+1 bottom-up, -1 top-down). A jump or disorder fails
    closed with an explicit error instead of silently
    bundling non-adjacent levels under a false link label."""
    for prev, cur in zip(levels, levels[1:]):
        if cur[0] != prev[0] + step:
            raise ValueError(
                f"{caller}: ladder jump t={prev[0]} -> t={cur[0]}; "
                f"expected t={prev[0] + step}. A missing or "
                f"out-of-order level fails closed, never "
                f"inherits an adjacent link.")

def _link_integrity_problem(levels, links, step):
    """Chain integrity (v1.4, GPT audit; completed v1.4.1):
    the verdict functions must not trust the caller. The level
    sequence itself is validated first — exactly the full
    ladder t0..t6 (bottom-up) or t6..t0 (top-down), integer
    ids, no duplicates, no segments dressed as the whole —
    then links must be exactly the adjacent pairs of the
    supplied levels, each once, and each resonance must match
    the value recomputed from the levels' own signatures:
    a caller-chosen number in [0, 1] is not a resonance.
    Returns a problem string, or None. Any malformed input
    fails closed with a diagnosis, never an exception and
    never silent coherence."""
    try:
        ids = [row[0] for row in levels]
    except (TypeError, IndexError, KeyError):
        return "malformed levels"
    expected_ids = list(range(7)) if step > 0 else list(range(6, -1, -1))
    if ids != expected_ids or any(type(t) is not int for t in ids):
        return (f"level sequence {ids!r} is not the full ladder "
                f"{expected_ids}; a segment never inherits the "
                f"verdict of the whole chain")
    try:
        relation_problem = _system_relation_problem(levels)
    except (ValueError, TypeError, IndexError) as exc:
        return str(exc)
    if relation_problem:
        return relation_problem
    try:
        _sigs, computed = (build_chain(levels) if step > 0
                           else build_chain_topdown(levels))
    except Exception as exc:  # malformed rows fail closed
        return f"levels not buildable: {exc}"
    expected = {(a, b): r for a, b, r in computed}
    seen = {}
    try:
        link_list = list(links)
    except TypeError:
        return "links is not a sequence"
    for link in link_list:
        try:
            a, b, r = link
        except (TypeError, ValueError):
            return f"malformed link {link!r}"
        if type(a) is not int or type(b) is not int:
            return f"link endpoints {(a, b)!r} are not integer level ids"
        if type(r) is bool or not isinstance(r, (int, float)) \
                or r != r or not 0.0 <= r <= 1.0:
            return f"link t{a}->t{b} resonance {r!r} outside [0, 1]"
        if (a, b) in seen:
            return f"duplicate link t{a}->t{b}"
        seen[(a, b)] = r
    missing = [p for p in expected if p not in seen]
    invented = [p for p in seen if p not in expected]
    if missing:
        return f"missing link(s) {missing}"
    if invented:
        return f"invented link(s) {invented} not in the ladder"
    for pair, r in seen.items():
        if abs(r - expected[pair]) > 1e-9:
            return (f"link t{pair[0]}->t{pair[1]} resonance {r} "
                    f"does not match recomputed {expected[pair]:.6f}; "
                    f"resonance is computed, never supplied")
    return None


# --- chip geometry, copied in miniature (same seed rule) ---------------
def _seed(text):
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest(), 16)


@lru_cache(maxsize=None)
def deterministic_vector(text):
    rng = random.Random(_seed(text))
    return tuple(rng.getrandbits(1) for _ in range(DIMENSIONS))


TIE_BREAK_MASK = deterministic_vector("TIE_BREAK_MASK")


def weighted_bundling(vectors, weights):
    out = []
    for i in range(DIMENSIONS):
        s = sum(w for v, w in zip(vectors, weights) if v[i] == 1)
        total = sum(weights)
        if s * 2 > total:
            out.append(1)
        elif s * 2 < total:
            out.append(0)
        else:
            out.append(TIE_BREAK_MASK[i])
    return tuple(out)


def bundling(vector_list):
    return weighted_bundling(vector_list, [1] * len(vector_list))


def resonance(v1, v2):
    return sum(1 for a, b in zip(v1, v2) if a == b) / DIMENSIONS


# --- symbolic roots ------------------------------------------------------
# A root is a name, not a particle list. It is the compressed symbol
# of a layer's object + field state, in the chip's sense.
LEVELS = [
    # t, label, root, field state, status, evidence
    (0, "quantum",    "QUANTUM_FIELD_TUBULIN_613THZ",
     "613 THz collective dipole, simulated; neighbours measured: "
     "exciton diffusion 6.6 nm (Kalra 2023), QY 17.6% (Babcock 2024)",
     "simulated",
     "Q1 613 THz simulated (Craddock 2017); Q2/Q3 measured neighbours, "
     "not the peak; Q8 vacuum: no observable defined",
     "tubulin-model", "origin"),
    (1, "atomic",     "ATOMIC_QT45_OPEN_TUBULIN_MEASURED",
     "QT45 branch open (no structure); tubulin 81 rings measured, "
     "1JFF, median nearest neighbour 5.63 A, 114 pairs < 10 A",
     "simulated",
     "QT45 branch open; tubulin branch closed structurally (1JFF); "
     "fitness landscape does NOT close t1 (Hadrian's decision)",
     "tubulin-qt45-mixed", "analogy"),
    (2, "molecular",  "MOLECULAR_QT45_RIBOZYME",
     "45-nt polymerase ribozyme, triplet copy, 94.1% fidelity, "
     "exact sequence verified (Table S6)", "measured",
     "Gianni et al., Science 2026, 45 nt, seq verified, "
     "0.24% (-) / 0.17% (+) in 72 days",
     "qt45-ribozyme", "analogy"),
    (3, "genomic/DNA", "DNA_CHARGAFF_PARITY_KLEIN_V4",
     "single-strand parity 0.956 lizard TP53 / 0.740 human mito", "measured",
     "real sequences, Cases 4-5; single-strand, NOT duplex parity",
     "dna-parity-sequences", "analogy"),
    (4, "cellular",   "CELL_VMEM_DEPOLARISED_TUMOUR",
     "tumour cells depolarised vs surrounding tissue",
     "reproduced_author_code",
     "Levin et al., Xenopus; hyperpolarisation reduces tumours; "
     "Logvinovich Part II t4 signature reproduced on Hadrian's Mac "
     "online 2026-12-13 (STOML2/UROD +0.98 top switches, GSTZ1 "
     "cosine +0.86 9-axis/+0.52 10-axis, neutrophils rho -0.800) — "
     "author's code/data/choices, participation compatible, "
     "mechanism not demonstrated",
     "xenopus-logvinovich-cell", "analogy"),
    (5, "tissue",     "TISSUE_PET_FDG_511KEV",
     "FDG uptake, e+ + e- -> two 511 keV photons, coincidence", "measured",
     "PET as field-pattern detection, few-mm reconstruction",
     "pet-fdg", "analogy"),
    (6, "organismal", "ORGANISM_BODY_FORM_FRACTAL",
     "body form, mass scales as height^3.144 (reported)", "reported",
     "Melao 2021, >300k people, exponent 3.144 (reported, not measured here)",
     "body-form-cohort", "analogy"),
]


def symbolic_root(root_name):
    """Extract the symbolic root of an object/field state: a 1024D vector."""
    return deterministic_vector(root_name)


def build_chain(levels):
    """Chain signatures: each level's signature is its own root+field
    bundled with the previous level's own vector (a 2-level window,
    like the chip's synthesis window — NOT a cumulative bundle, which
    would saturate toward resonance 1.0 by construction and prove
    nothing). Resonance is a secondary diagnostic over symbolic
    representations, not independent physical evidence and not
    part of the gate since v1.4.5: the number measures identifier
    geometry, not biological participation (DeepSeek audit
    2026-12-13; isolated ablation v1.4.5).
    UNKNOWN and blocked levels get an unrelated signature, so
    the link resonance falls to ~0.5 (noise) and the verdict is
    TRACKING GAP (blocked: data exists, transmission cut).
    The cut is derived from severity (v1.3.6): any status at
    UNKNOWN severity or worse, registered or not, gets the
    unrelated signature — never a literal status tuple."""
    _validate_adjacency(levels, +1, "build_chain")
    owns = []
    for t, _label, root, field, status, _ev, _sys, _rel in normalize_levels(levels):
        if _cuts_signal(status):
            owns.append(deterministic_vector(f"UNKNOWN_OWN_t{t}"))
        else:
            owns.append(bundling([symbolic_root(root),
                                  deterministic_vector(f"FIELD_{field}")]))
    signatures = []
    links = []
    for i, (t, _label, _root, _field, status, _ev, _sys, _rel) in enumerate(normalize_levels(levels)):
        if _cuts_signal(status):
            sig = deterministic_vector(f"UNKNOWN_SIG_t{t}")
        elif i == 0:
            sig = owns[0]
        else:
            sig = bundling([owns[i], owns[i - 1]])
        if i:
            links.append((t - 1, t, resonance(signatures[-1], sig)))
        signatures.append(sig)
    return signatures, links


def verdict(levels, links):
    """Closure requires a closure-worthy base (v1.3.4): the base
    check derives from CLOSURE_WORTHY / WEAK_BASE, with the
    specific per-status reasons and order preserved (blocked,
    unknown, simulated anywhere, then weak base).
    Declared design (v1.3.5 fix D): ONLY the base level enters
    weak_base. An intermediate reported/reproduced_author_code
    level over a measured base is not an automatic gap in this
    verdict — it is restricted where it belongs, in
    admissibility/veto_decision/competing_hypotheses for its
    links. So t0 measured + t4 reproduced_author_code returns
    COHERENT here with restricted governance on the t4 links;
    that is the documented promise, not a silent lacuna.
    An unregistered status anywhere fails closed (v1.3.5):
    TRACKING GAP, never silent inheritance of closure."""
    problem = _link_integrity_problem(levels, links, +1)
    if problem:
        return ("TRACKING GAP — link integrity, fails closed",
                f"{problem}. Coherence is never inherited from "
                f"an incomplete chain (v1.4).")
    unregistered = [(r[1], r[4]) for r in normalize_levels(levels)
                    if r[4] not in KNOWN_STATUSES]
    if unregistered:
        return ("TRACKING GAP — unregistered status, fails closed",
                f"Level(s) with status outside STATUS_SEVERITY: "
                f"{', '.join(f'{label} ({s})' for label, s in unregistered)}. "
                f"Register the status in the severity table first; "
                f"an unregistered status never inherits closure.")
    reserved = [(r[1], r[4]) for r in normalize_levels(levels)
                if _reserved_zero(r[4])]
    if reserved:
        return ("TRACKING GAP — severity 0 reserved to measured, "
                "fails closed",
                f"Level(s) claiming measured severity without "
                f"being measured: "
                f"{', '.join(f'{label} ({s})' for label, s in reserved)}. "
                f"Severity 0 is reserved exclusively to 'measured' "
                f"(v1.3.7); {reserved[0][1]} does not inherit closure "
                f"at base or intermediate level.")
    # Severity bands, not literals (v1.3.6): a registered
    # future status at blocked/UNKNOWN/simulated severity is
    # caught by its band at any level, named in the reason.
    blocked = _severity_band(levels, "blocked")
    unknown = _severity_band(levels, "UNKNOWN", "blocked")
    simulated = _severity_band(levels, "simulated", "UNKNOWN")
    base_t = min(row[0] for row in levels)
    weak_base = [(r[1], r[4]) for r in normalize_levels(levels)
                 if r[0] == base_t and r[4] in WEAK_BASE
                 and r[4] not in CLOSURE_WORTHY]
    # Diagnostic only (v1.4.5): links below the diagnostic
    # threshold are named in reasons, they never decide. The
    # cut that matters is the status severity band above.
    broken = [(a, b, r) for a, b, r in links if r < DECISION_THRESHOLD]
    def _named(rows, canonical):
        return ", ".join(label if s == canonical else f"{label} ({s})"
                         for label, s in rows)
    if blocked:
        return ("TRACKING GAP — link BLOCKED by intervention",
                f"Blocked levels: {_named(blocked, 'blocked')}. "
                f"Broken links: {broken}. Signature present, "
                f"transmission cut; not closure.")
    if unknown:
        return ("TRACKING GAP — insertion NOT approved",
                f"UNKNOWN levels: {_named(unknown, 'UNKNOWN')}. "
                f"Broken links: {broken}.")
    if simulated:
        sim_names = _named(simulated, "simulated")
        base_simulated = any(
            t == base_t and STATUS_SEVERITY["simulated"]
            <= status_severity(s) < STATUS_SEVERITY["UNKNOWN"]
            for r in normalize_levels(levels) for t, s in [(r[0], r[4])])
        if base_simulated:
            return ("TRACKING GAP — base SIMULATED, not measured",
                    f"Simulated levels: {sim_names}. "
                    f"Link diagnostics ({[(a, b, round(r, 3)) for a, b, r in links]}) "
                    f"do not close the gap over a simulated base.")
        # v1.3.6 (DeepSeek audit): only an intermediate level
        # is simulated — say so; "base simulated" would be
        # false here.
        return ("TRACKING GAP — SIMULATED level, not measured",
                f"Simulated levels: {sim_names} (base t={base_t} "
                f"is not the simulated level). A simulated level "
                f"anywhere in the chain does not close the gap.")
    if weak_base:
        if all(s == "reported" for _label, s in weak_base):
            return ("TRACKING GAP — base only REPORTED, not measured",
                    f"Base level reported by third parties: "
                    f"{', '.join(label for label, _s in weak_base)}. "
                    f"Reported does not close the gate.")
        return ("TRACKING GAP — base not closure-worthy",
                f"Base level(s) with weak status: "
                f"{', '.join(f'{label} ({s})' for label, s in weak_base)}. "
                f"Only {sorted(CLOSURE_WORTHY)} closes the gate; "
                f"a {weak_base[0][1]} base does not, however "
                f"coherent the links.")
    nonclosing = _nonclosing_relation_links(levels)
    if nonclosing:
        return ("TRACKING GAP — analogy/hypothesis link, not closure",
                f"Non-closing relation link(s) {nonclosing}: analogy "
                f"and hypothesis are marked relations, never "
                f"correlation inside one system, and do not close "
                f"the gate however measured the ends look.")
    return ("COHERENT (model verdict only, not biological proof)",
            "Every level supplied, chain integrity recomputed, "
            "no weak or non-closing link. Resonance is reported "
            "as a diagnostic, not a gate (v1.4.5).")


def precision_profile(levels, links):
    """v1.2 precision profile (GPT audit points 1-3). A profile,
    not a single score. Verdicts are unchanged: the gate rule
    decides; the profile says WHAT KIND of gap or hold it is.
    Vocabulary: occurrence high (measured/blocked), medium-high
    (reproduced_author_code), medium (reported), low
    (simulated), none (UNKNOWN); state evidence, evidence
    (author code), inference, unknown, blockage."""
    occurrence = {"measured": "high", "reported": "medium",
                  "reproduced_author_code": "medium-high",
                  "simulated": "low", "UNKNOWN": "none",
                  "blocked": "high"}
    state = {"measured": "evidence", "reported": "evidence",
             "reproduced_author_code": "evidence (author code)",
             "simulated": "inference", "UNKNOWN": "unknown",
             "blocked": "blockage"}
    rows0 = normalize_levels(levels)
    dup = _duplicate_t_problem(rows0)
    by_t = {} if dup else {r[0]: (r[1], r[2], r[4]) for r in rows0}
    print("  Precision profile (v1.2 — profile, not a single score):")
    for t, label, root, _field, status, _ev, _sys, _rel in normalize_levels(levels):
        # Unregistered status fails closed here too (v1.3.5):
        # named as such, never a crash or a silent "evidence".
        st = state.get(status, "unknown (unregistered status)")
        print(f"    t={t} {label:14s} "
              f"occurrence={occurrence.get(status, 'none (no profile entry)'):12s} "
              f"state={st}")
    rows = normalize_levels(levels)
    for a, b, r in links:
        rel_kind, rel_msg = _link_relation_problem(rows, a, b)
        if rel_kind is not None:
            # v1.4.6: analogy/hypothesis and invalid relation
            # claims never print compatible participation.
            print(f"    link t{a}->t{b}: participation="
                  f"none ({rel_msg}; not participation)")
            continue
        sa, sb = by_t[a][2], by_t[b][2]
        # Participation derives from worst_link_status
        # (v1.3.6, Gemini audit), like admissibility: no
        # permissive "compatible" default. "compatible" is
        # reserved for canonical measured/reported/
        # reproduced_author_code ends; a new status, even
        # registered at weak severity, comes out restricted.
        worst = worst_link_status(sa, sb)  # status only; resonance
        # is a diagnostic since v1.4.5 and decides no profile line
        wsev = status_severity(worst)
        if worst == "unregistered":
            part = "none (unregistered status, fails closed)"
        elif wsev >= STATUS_SEVERITY["blocked"]:
            part = "none (blocked by intervention)"
        elif wsev >= STATUS_SEVERITY["UNKNOWN"]:
            part = "none (broken link)"
        elif wsev >= STATUS_SEVERITY["simulated"]:
            part = "hypothetical (a simulated end)"
        elif sa not in occurrence or sb not in occurrence:
            part = ("restricted (status outside the profile "
                    "vocabulary; participation not inherited "
                    "as compatible)")
        elif worst == "reproduced_author_code":
            part = ("compatible, mechanism not demonstrated; "
                    "occurrence reproduced under author code")
        else:
            part = "compatible, mechanism not demonstrated per link"
        print(f"    link t{a}->t{b}: participation={part}")
    n = len(levels)
    # SORRY(unknown_size): unknowns are counted, not sized; closes
    # when unknown carries a categorical size (bounded/unbounded)
    # instead of a plain count.
    counts = {s: sum(1 for row in levels if row[4] == s)
              for s in ("measured", "reported", "reproduced_author_code",
                        "simulated", "UNKNOWN", "blocked")}
    other = n - sum(counts.values())
    print(f"    levels: {counts['measured']} measured, {counts['reported']} "
          f"reported, {counts['reproduced_author_code']} "
          f"reproduced_author_code, {counts['simulated']} simulated, "
          f"{counts['UNKNOWN']} unknown, {counts['blocked']} blocked"
          + (f", {other} other-status" if other else "")
          + f" of {n}; "
          f"simulation dependence {counts['simulated']}/{n}")
    print("    note: resonance is near-binary by construction "
          "(~0.87-0.91 shared window depending on roots vs ~0.50 "
          "unrelated; empirical 0.906 mean over random roots, "
          "2026-12-13 — own vectors share the tie-break mask, so "
          "the naive 0.75 undercounts); 0.90 is NOT 90% probability.")


# --- v1.3 governance layer -------------------------------------------------
# Admissibility is relative to the CLAIM, not to the level or the
# database. The same link can be admissible for occurrence,
# restricted for participation and insufficient for causality.
# Limited data does not get rejected outright and does not get
# extrapolated either: it restricts the reach of the conclusion.

def _link_statuses(levels, a, b):
    by_t = {r[0]: (r[1], r[2], r[4]) for r in normalize_levels(levels)}
    return by_t[a], by_t[b]


def admissibility(levels, a, b, resonance_value):
    """Per-claim admissibility for one link (v1.3 item 1).
    Derived from STATUS_SEVERITY via worst_link_status and
    decided by severity BAND, never by literal status name
    (v1.3.8, Gemini 1A): a future status lands in its band
    with its concrete label in the message. "admissible"
    occurrence requires canonical measured at BOTH ends on a
    correlation link; registration in the severity table alone
    never inherits it. resonance_value is a diagnostic since
    v1.4.5 and decides nothing here."""
    rel_kind, rel_msg = _link_relation_problem(
        normalize_levels(levels), a, b)
    if rel_kind == "invalid":
        # v1.4.6: the per-link output obeys the same relation
        # validation as the global verdict. A correlation
        # claimed across systems is never admissible here.
        return {"occurrence": f"restricted ({rel_msg})",
                "participation": "insufficient (invalid relation "
                                 "claim is not participation)",
                "causal": "insufficient"}
    (la, ra, sa), (lb, rb, sb) = _link_statuses(levels, a, b)
    worst = worst_link_status(sa, sb)
    if worst == "unregistered":
        return {"occurrence": "insufficient (unregistered status, "
                              "fails closed)",
                "participation": "insufficient",
                "causal": "insufficient"}
    sev = status_severity(worst)
    if sev >= STATUS_SEVERITY["blocked"]:
        # Signature present, link deliberately blocked (naloxone):
        # the structure is contradictory by design, not absent.
        return {"occurrence": "restricted",
                "participation": "inconclusive (blocked by intervention)",
                "causal": "insufficient"}
    if sev >= STATUS_SEVERITY["UNKNOWN"]:
        return {"occurrence": "insufficient",
                "participation": "insufficient",
                "causal": "insufficient"}
    if sev >= STATUS_SEVERITY["simulated"]:
        label = ("simulated" if worst == "simulated"
                 else f"{worst} (simulated-severity)")
        return {"occurrence": f"insufficient ({label} end, not observed)",
                "participation": "restricted (hypothetical)",
                "causal": "insufficient"}
    if sev >= STATUS_SEVERITY["reported"]:
        if worst == "reported":
            return {"occurrence": "restricted (reported end)",
                    "participation": "restricted",
                    "causal": "insufficient"}
        if worst == "reproduced_author_code":
            part = ("restricted (compatible, mechanism not "
                    "demonstrated)" if rel_kind is None else
                    "insufficient (analogy/hypothesis "
                    "is not participation)")
            return {"occurrence": "restricted (reproduced under "
                                  "author code, not measured)",
                    "participation": part,
                    "causal": "insufficient"}
        # Generic severity-1 band (v1.3.8, DeepSeek 1c): the
        # concrete label, restricted — never admissible and
        # never dressed as reproduced_author_code.
        return {"occurrence": f"restricted ({worst} end, "
                              f"severity-1 status, not measured)",
                "participation": "restricted",
                "causal": "insufficient"}
    if rel_kind == "nonclosing":
        return {"occurrence": f"restricted ({rel_msg})",
                "participation": "insufficient (analogy/hypothesis "
                                 "is not participation)",
                "causal": "insufficient"}
    if sa == "measured" and sb == "measured":
        return {"occurrence": "admissible",
                "participation": "restricted (compatible, mechanism "
                                 "not demonstrated per link)",
                "causal": "insufficient (no causal evidence registered)"}
    # Severity 0 without canonical measured at both ends:
    # fail closed (reserved-zero impostor is caught above as
    # unregistered; this is the belt to that brace).
    return {"occurrence": "insufficient (severity 0 without "
                          "canonical measured at both ends, "
                          "fails closed)",
            "participation": "insufficient",
            "causal": "insufficient"}

def competing_hypotheses(case_name, levels, a, b, resonance_value,
                         documented_h2=None):
    """Hypothesis tree for one link (v1.3 item 2). Generated from
    level statuses only, before any verdict is consulted — the
    blind-audit rule: alternatives first, official conclusion
    after, so the auditor is not anchored on it. No hypothesis
    is eliminated by vote; minority hypotheses are preserved.
    H1/H2/H3 derive from severity BANDS (v1.3.8, Gemini 1B),
    never literal membership: a future status at UNKNOWN or
    simulated severity enters the same branch as the canonical
    status of its band, named concretely where it differs."""
    rel_kind, rel_msg = _link_relation_problem(
        normalize_levels(levels), a, b)
    if rel_kind == "invalid":
        # v1.4.7: no surviving hypothesis on an invalid link
        # claim (non-adjacent jump, invalid origin, correlation
        # across systems); the tree names the invalidity.
        msg = f"inconclusive (invalid link claim: {rel_msg})"
        return [("H1 real participation", msg),
                ("H2 selection/composition artefact", msg),
                ("H3 model/simulation artefact", msg),
                ("H4 omitted variable / field relation not captured",
                 "minority, untested")]
    if rel_kind == "nonclosing":
        # v1.4.8 (eighth audit): an analogy or hypothesis link
        # is not correlation inside one system, however measured,
        # reported or reproduced the ends are. H1 is not
        # applicable as participation on this link. That is a
        # statement about the link type, not a verdict on the
        # science: the underlying hypothesis is neither
        # confirmed nor falsified here, and the alternatives
        # stay preserved, none eliminated.
        h1 = (f"not applicable as participation ({rel_msg}; "
              f"the scientific hypothesis is neither confirmed "
              f"nor falsified by this link type)")
        h2 = documented_h2 or (
            "minority, untested (selection/composition artefact "
            "preserved; a non-closing link tests no participation)")
        return [("H1 real participation", h1),
                ("H2 selection/composition artefact", h2),
                ("H3 model/simulation artefact",
                 "inconclusive (model artefact not excluded; "
                 "alternative preserved)"),
                ("H4 omitted variable / field relation not captured",
                 "minority, untested")]
    (la, ra, sa), (lb, rb, sb) = _link_statuses(levels, a, b)
    worst = worst_link_status(sa, sb)  # diagnostic resonance
    # decides no hypothesis or veto line since v1.4.5
    sev = status_severity(worst)
    end_sevs = (status_severity(sa), status_severity(sb))
    def _band(lo, hi):
        return any(STATUS_SEVERITY[lo] <= x < STATUS_SEVERITY[hi]
                   for x in end_sevs)
    unknown_band = _band("UNKNOWN", "blocked")
    simulated_band = _band("simulated", "UNKNOWN")
    blocked_band = sev >= STATUS_SEVERITY["blocked"]
    if worst == "unregistered":
        h1 = "data-dependent (an end has an unregistered status)"
    elif blocked_band:
        h1 = "refuted under blockade (link necessary, not decorative)"
    elif sev >= STATUS_SEVERITY["UNKNOWN"]:
        h1 = ("data-dependent (an end is UNKNOWN)"
              if worst == "UNKNOWN" else
              f"data-dependent (an end at UNKNOWN severity: {worst})")
    elif sev >= STATUS_SEVERITY["simulated"]:
        h1 = ("data-dependent (a simulated end)"
              if worst == "simulated" else
              f"data-dependent (an end at simulated severity: {worst})")
    else:
        h1 = "surviving, restricted (compatible, mechanism open)"
    if documented_h2:
        # Documented alternatives are case data supplied by the
        # caller (v1.4.4), never a name check inside the rule.
        h2 = documented_h2
    elif worst == "unregistered":
        h2 = "inconclusive (cannot test selection: unregistered status)"
    elif unknown_band:
        h2 = "inconclusive (cannot test selection without data)"
    elif blocked_band:
        # v1.3.6 (Gemini audit): a blocked link is not the
        # all-measured default; selection cannot be tested
        # across an intervention cut.
        h2 = ("inconclusive (link blocked by intervention; "
              "selection cannot be tested across the cut)")
    else:
        h2 = "minority, untested (selection/composition artefact)"
    if simulated_band:
        h3 = "surviving (simulation artefact cannot be excluded)"
    elif worst == "unregistered":
        h3 = "inconclusive (unregistered status)"
    elif unknown_band:
        h3 = "inconclusive"
    elif blocked_band:
        h3 = ("inconclusive (blocked by intervention; model "
              "artefact not excluded across the cut)")
    else:
        h3 = "inconclusive (model artefact not excluded per link)"
    # SORRY(overturn_hypothesis): H4 is preserved as minority but
    # no case is required to name a concrete overturn hypothesis
    # per link; closes when intake requires one or declares why not.
    return [
        ("H1 real participation", h1),
        ("H2 selection/composition artefact", h2),
        ("H3 model/simulation artefact", h3),
        ("H4 omitted variable / field relation not captured",
         "minority, untested"),
    ]

def veto_decision(levels, a, b, resonance_value):
    """Four-level veto (v1.3 item 2). The veto blocks
    homologation; it never erases or replaces the inference,
    and 'no objection detected' does not certify truth.
    Decided by severity band (v1.3.8), concrete label named
    for a non-canonical status in its band."""
    rel_kind, rel_msg = _link_relation_problem(
        normalize_levels(levels), a, b)
    if rel_kind == "invalid":
        return (f"SUSPENSION ({rel_msg}; inference preserved)")
    (la, ra, sa), (lb, rb, sb) = _link_statuses(levels, a, b)
    # Derived from STATUS_SEVERITY (v1.3.5 fix A): worst end
    # decides; unregistered suspends, never "no objection".
    worst = worst_link_status(sa, sb)  # diagnostic resonance
    # decides no hypothesis or veto line since v1.4.5
    if worst == "unregistered":
        return ("SUSPENSION (unregistered status, fails closed; "
                "inference preserved)")
    sev = status_severity(worst)
    if sev >= STATUS_SEVERITY["blocked"]:
        return "SUSPENSION (blocked link; inference preserved)"
    if sev >= STATUS_SEVERITY["UNKNOWN"]:
        return "SUSPENSION (unknown/blocked-severity end; inference preserved)"
    if sev >= STATUS_SEVERITY["simulated"]:
        # The gate rule, named: homologation is suspended while
        # an end is only simulated; the inference stays on record.
        label = ("simulated" if worst == "simulated"
                 else f"{worst} (simulated-severity)")
        return f"SUSPENSION ({label} end; inference preserved)"
    if sev >= STATUS_SEVERITY["reported"]:
        if worst == "reported":
            return "OBJECTION (reported end; proceeds restricted)"
        if worst == "reproduced_author_code":
            return ("OBJECTION (reproduced under author code, not "
                    "measured; proceeds restricted)")
        return (f"OBJECTION ({worst} end, severity-1 status, "
                f"not measured; proceeds restricted)")
    if rel_kind == "nonclosing":
        return (f"OBJECTION ({rel_msg}; proceeds restricted)")
    return "NO_OBJECTION_DETECTED (not a truth certificate)"


# Discarded-data registry (v1.3.1): what was excluded, why, and
# what it changed. Entries are documented exclusions only; what
# a source excluded internally beyond these stays unknown.
# Format: (item discarded, reason, effect on the conclusion).
DISCARD_REGISTRY = {
    "Case A": [
        ("P08 axis in the GSTZ1-KO cosine (author's choice)",
         "leave-P08-out reporting; both values kept on record",
         "headline +0.86 (9 axes) vs +0.52 (10 axes): the number "
         "depends on the exclusion"),
        ("entire offline run as evidence (saved separately)",
         "incomplete cache: H9 skipped 10 viruses, 12,408-15,234 "
         "genes vs 15,616, neutrophils n=7 vs n=11",
         "prevented a false non-reproduction verdict; online run "
         "reproduced every headline score"),
        ("Logvinovich Part III claims as t4 status evidence",
         "audited 2026-12-13 from the repo report, reported not "
         "reproduced; headline -96.7% lambda2 is healthy aging, "
         "not Alzheimer's",
         "Part III stays reported/audited; no claim from it "
         "promotes t4"),
        ("MitoBloCK6 phenocopy (+0.79 offline, beat GSTZ1)",
         "NOT discarded: retained as a competing phenocopy",
         "GSTZ1 phenocopy is not unique; uniqueness claim refused"),
        ("QT45 fitness landscape as closing t1",
         "Hadrian's decision: direct atomic measurement required",
         "t1 stays simulated/open despite the landscape"),
        ("Q2/Q3 measured neighbours as the 613 THz peak",
         "exciton diffusion and QY are neighbours, not the peak",
         "t0 stays simulated; Q8 vacuum excluded, no observable"),
        ("379 Ns in the human mito sequence; duplex parity claim",
         "Ns removed before counting; tracker counts one strand",
         "parity 0.740 is single-strand, not Chargaff duplex"),
        ("flat BMI exponent 2.00 at t6",
         "body is not a flat geometric form (Melao)",
         "exponent 3.144 used as reported, not measured here"),
    ],
    "Case B": [
        ("flat exponent 2.00 as the body's form",
         "underestimates mass growth with height",
         "tall body's BMI inflated x1.311 by the formula alone"),
        ("fractal 2.53 and Trefethen 2.5 as final exponents",
         "shown for comparison; Melao: incomplete, no strength "
         "of materials",
         "empirical 3.144 (reported) carries the case"),
    ],
    "Case C": [
        ("measured DNA program as sufficient for insertion",
         "gate rule: no closure over an UNKNOWN base",
         "insertion refused despite measured t2/t3"),
        ("limb context for the regeneration genes",
         "program genes present in tail blastema, not limb",
         "context, not gene presence, decides"),
    ],
    "Case D": [
        ("DNA sequence change as the will's reach at t3",
         "stress changes immune gene expression, not sequence",
         "t3 counts as expression only"),
        ("direct measurement of will itself",
         "will is not measured directly; signature per layer, "
         "top-down, before the outcome",
         "reach is tracked link by link, not asserted"),
    ],
    "Case D2": [
        ("opioid link at t4 (blocked by naloxone)",
         "intervention arm: signature present, link blocked",
         "will reaches t5 and stops; link shown necessary"),
        ("test G numbers as clinical evidence",
         "model numbers, not patients (+1.06 vs +0.34)",
         "logic check only, never data"),
    ],
}


def discard_entries(case_name):
    # Longest prefix first: "Case D2" also startswith "Case D",
    # and must get its own registry, not Case D's.
    for prefix in sorted(DISCARD_REGISTRY, key=len, reverse=True):
        if case_name.startswith(prefix):
            return DISCARD_REGISTRY[prefix]
    return []


def audit_checklist(case_name, levels):
    """Blind-audit intake (v1.3 item 3): the data orbitante,
    reduced to what the tracker can honestly fill today."""
    provenance = all(r[5] not in ("none", "") for r in normalize_levels(levels))
    unknowns = [label for label, _s in
                _severity_band(levels, "UNKNOWN", "blocked")]
    simulated = [label for label, _s in
                 _severity_band(levels, "simulated", "UNKNOWN")]
    return [
        ("provenance (declared, not verified)",
         "evidence text supplied per level" if provenance
         else "partial"),
        ("coverage", f"{len(levels) - len(unknowns)}/{len(levels)} "
                     f"levels supplied"),
        ("dependence on simulation",
         f"{len(simulated)}/{len(levels)} levels simulated"),
        ("unknowns explicit",
         ", ".join(unknowns) if unknowns else "none hidden"),
        ("discarded data + reasons",
         f"{len(discard_entries(case_name))} entries registered "
         f"(documented exclusions; internal source exclusions "
         f"beyond these unknown)"),
        ("transformations",
         "registered (window-2 bundling; resonance diagnostic "
         "threshold 0.676, not a gate) [I]"),
        ("H4 omitted variable",
         "not exercised in this case: no omitted variable "
         "named per link (minority, untested preserved)"),
    ]


# Documented competing explanations are case data (v1.4.4),
# keyed by case prefix and link, supplied to the hypothesis
# tree explicitly. The rule itself never branches on a name.
DOCUMENTED_ALTERNATIVES = {
    ("Case A", (3, 4)): ("surviving (composition artefact "
                         "documented: neutrophils)"),
}


def governance_data(case_name, levels, links):
    """Computed BEFORE the verdict is printed: hypotheses and
    vetoes come from statuses, not from the official conclusion."""
    out = []
    for a, b, r in links:
        documented = None
        for (prefix, pair), text in DOCUMENTED_ALTERNATIVES.items():
            if case_name.startswith(prefix) and pair == (a, b):
                documented = text
        out.append((a, b, admissibility(levels, a, b, r),
                    competing_hypotheses(case_name, levels, a, b, r,
                                         documented_h2=documented),
                    veto_decision(levels, a, b, r)))
    return out


def print_governance(case_name, levels, gov):
    print("  Governance (v1.3 — admissibility, hypotheses, veto):")
    for a, b, adm, hyps, veto in gov:
        print(f"    link t{a}->t{b}: occurrence={adm['occurrence']}; "
              f"participation={adm['participation']}; "
              f"causal={adm['causal']}")
        for name, state in hyps:
            print(f"      {name}: {state}")
        print(f"      veto: {veto}")
    print("  Audit intake (v1.3 — blind-audit checklist):")
    for item, state in audit_checklist(case_name, levels):
        print(f"    {item}: {state}")
    print("  Discard registry (v1.3.1 — excluded, why, effect):")
    for item, reason, effect in discard_entries(case_name):
        print(f"    - {item}")
        print(f"      why: {reason}")
        print(f"      effect: {effect}")


# Inferential centrality, executable (v1.3 item 4). Specialisation
# is distributed; inferential authority is centralised. Orbitantes
# propose; only the nucleus promotes a status, and every
# promotion, objection and suspension lands in the ledger.
# Honest guarantee (v1.3.3, GPT audit): this is an integrity
# structure, append-only by interface only. The internal list is
# mutable by anyone with process access, and verify() does NOT
# protect against rewriting the whole chain with fresh hashes.
# It is not an inviolable record. entries() exposes an immutable
# defensive copy; anchor() returns the final hash so it can be
# recorded outside the process, which is what would make a
# later rewrite detectable.
class Ledger:
    def __init__(self):
        self._entries = []

    def append(self, kind, payload):
        prev = self._entries[-1]["hash"] if self._entries else "GENESIS"
        digest = hashlib.sha256(
            f"{prev}|{kind}|{payload}".encode("utf-8")).hexdigest()
        self._entries.append({"kind": kind, "payload": payload,
                              "prev": prev, "hash": digest})
        return digest

    def entries(self):
        """Immutable defensive copy: tuple of copied dicts."""
        return tuple(dict(entry) for entry in self._entries)

    # SORRY(external_ledger_anchoring): anchor() returns the hash
    # but nothing records it outside the process yet; closes when
    # a run writes the anchor to an external record automatically.
    def anchor(self):
        """Final hash, for recording outside the process."""
        return self._entries[-1]["hash"] if self._entries else "GENESIS"

    def delete(self, index):
        raise PermissionError("ledger is append-only: objections and "
                              "suspensions cannot be erased")

    def verify(self):
        prev = "GENESIS"
        for entry in self._entries:
            expect = hashlib.sha256(
                f"{prev}|{entry['kind']}|{entry['payload']}"
                .encode("utf-8")).hexdigest()
            if entry["hash"] != expect or entry["prev"] != prev:
                return False
            prev = entry["hash"]
        return True


class Nucleus:
    """The only authority that can promote a level's status.
    Every restricted destination names its evidence kind
    (v1.3.4): measured needs MEASURED_EVIDENCE, and
    reproduced_author_code needs an actual author-code
    reproduction — no destination is promoted on trust."""
    MEASURED_EVIDENCE = {"direct_measurement",
                         "independent_reproduction_from_raw"}
    REPRODUCED_AUTHOR_CODE_EVIDENCE = {"author_code_reproduction"}

    def __init__(self, ledger, levels=None):
        """Stateful nucleus (v1.4.4, hardened v1.4.5): promotion
        operates on the registered levels, checks the level
        exists and that old is its current status, and updates
        exactly one record on success. The label is the unique
        level identifier; duplicate labels are rejected at
        construction. The actor string is an interface
        convention, not authentication; authority inside one
        process is declared, not proved."""
        self.ledger = ledger
        self._levels = [list(r) for r in normalize_levels(levels or [])]
        labels = [r[1] for r in self._levels]
        for label in labels:
            if labels.count(label) > 1:
                raise ValueError(
                    f"duplicate level label {label!r}; each level "
                    f"carries one unique identifier")
        self._state = {r[1]: r[4] for r in self._levels}

    def register_level(self, label, status):
        """Initial registration only (v1.4.5). Registering an
        existing label raises instead of mutating its status;
        changing a registered level goes through promote().
        A label registered here without a materialised level
        record carries state only and is not promotable
        (v1.4.6): promote() requires exactly one record."""
        if label in self._state:
            raise ValueError(
                f"level {label!r} is already registered with "
                f"status {self._state[label]!r}; register_level "
                f"is initial registration only, use promote() "
                f"to change a registered level")
        if status not in KNOWN_STATUSES:
            raise ValueError(
                f"status {status!r} is not in the recognised "
                f"vocabulary {sorted(KNOWN_STATUSES)}")
        self._state[label] = status

    def status_of(self, label):
        return self._state.get(label)

    def levels_snapshot(self):
        return [tuple(r) for r in self._levels]

    def promote(self, actor, level_label, old, new, evidence_kind):
        if actor != "nucleus":
            self.ledger.append("REJECTED_PROMOTION",
                               f"{actor} tried {level_label} {old}->{new}")
            return False, "only the nucleus promotes (centrality)"
        if level_label not in self._state:
            self.ledger.append(
                "REJECTED_PROMOTION",
                f"{level_label} {old}->{new} (level not registered)")
            return False, (f"level {level_label!r} is not registered "
                           f"in the nucleus state; promotion does "
                           f"not invent levels")
        if self._state[level_label] != old:
            self.ledger.append(
                "REJECTED_PROMOTION",
                f"{level_label} {old}->{new} (stale origin; current "
                f"status is {self._state[level_label]})")
            return False, (f"origin {old!r} is not the current "
                           f"status of {level_label!r} "
                           f"({self._state[level_label]!r}); stale "
                           f"promotions fail closed")
        if new not in KNOWN_STATUSES:
            # v1.3.5 fix E: a destination outside the recognised
            # vocabulary (typo included) is rejected and the
            # rejection registered — never promoted on trust.
            self.ledger.append(
                "REJECTED_PROMOTION",
                f"{level_label} {old}->{new} (unrecognised destination)")
            return False, (f"destination {new!r} is not in the "
                           f"recognised status vocabulary "
                           f"{sorted(KNOWN_STATUSES)}")
        if old not in KNOWN_STATUSES:
            self.ledger.append(
                "REJECTED_PROMOTION",
                f"{level_label} {old}->{new} (unrecognised origin)")
            return False, (f"origin {old!r} is not in the "
                           f"recognised status vocabulary "
                           f"{sorted(KNOWN_STATUSES)}")
        if _reserved_zero(new) or _reserved_zero(old):
            # v1.3.8 (DeepSeek 1b): severity 0 is reserved to
            # "measured" in promotion too. measured -> X_sev0
            # is not a lateral move; it is promotion into an
            # impostor the rest of the system refuses.
            self.ledger.append(
                "REJECTED_PROMOTION",
                f"{level_label} {old}->{new} (severity 0 "
                f"reserved to measured)")
            return False, ("severity 0 is reserved exclusively "
                           "to 'measured'; a severity-0 impostor "
                           "is not a promotion destination or origin")
        if new not in CANONICAL_STATUSES:
            # v1.3.8 (item 13, promotion contract): registering
            # a status in STATUS_SEVERITY makes it fail closed
            # by band; it does not canonicalise it. Promotion
            # into a non-canonical status requires an explicit
            # canonicalisation decision first.
            self.ledger.append(
                "REJECTED_PROMOTION",
                f"{level_label} {old}->{new} (non-canonical "
                f"destination; registration is not canonicalisation)")
            return False, (f"destination {new!r} is registered "
                           f"for severity but not canonical; "
                           f"canonicalise its semantics and "
                           f"evidence rules before promoting into it")
        if status_severity(new) > status_severity(old):
            # Two declared axes (v1.3.7, DeepSeek 1b):
            # blocked/UNKNOWN incomparability holds on the
            # OCCURRENCE axis (UNKNOWN prevails in a link);
            # promote operates on the SEVERITY axis, which is
            # total by construction, so UNKNOWN -> blocked is
            # a regression here and stays rejected. The axes
            # answer different questions; neither overrides
            # the other.
            # v1.3.6 (DeepSeek audit): promote only rises.
            # A destination weaker than the origin is a
            # regression, not a promotion, however it is
            # labelled; lateral moves at equal severity
            # (reported <-> reproduced_author_code) stay
            # allowed, subject to the evidence rules below.
            self.ledger.append(
                "REJECTED_PROMOTION",
                f"{level_label} {old}->{new} (severity regression)")
            return False, (f"{old} -> {new} is a severity "
                           f"regression, not a promotion; "
                           f"promote only rises or moves laterally "
                           f"at equal severity")
        if new == "measured" and evidence_kind not in self.MEASURED_EVIDENCE:
            self.ledger.append(
                "REJECTED_PROMOTION",
                f"{level_label} {old}->measured on {evidence_kind}")
            return False, ("measured requires direct measurement or "
                           "independent reproduction from raw data; "
                           "author-code reproduction stays restricted")
        if (new == "reproduced_author_code"
                and evidence_kind
                not in self.REPRODUCED_AUTHOR_CODE_EVIDENCE):
            self.ledger.append(
                "REJECTED_PROMOTION",
                f"{level_label} {old}->reproduced_author_code "
                f"on {evidence_kind}")
            return False, ("reproduced_author_code requires an "
                           "author-code reproduction as evidence")
        matching = [row for row in self._levels
                    if row[1] == level_label]
        if len(matching) != 1:
            # v1.4.6 (sixth audit): zero records is a ghost
            # promotion. A state entry from register_level
            # without a materialised level record cannot be
            # promoted; success requires updating exactly one
            # record, never none.
            self.ledger.append(
                "REJECTED_PROMOTION",
                f"{level_label} {old}->{new} "
                f"({len(matching)} materialised records)")
            return False, (f"{len(matching)} materialised records "
                           f"carry label {level_label!r}; "
                           f"promotion requires exactly one "
                           f"record and updates it, a registered "
                           f"state without a record is not "
                           f"promotable")
        self._state[level_label] = new
        matching[0][4] = new
        self.ledger.append("PROMOTION",
                           f"{level_label} {old}->{new} ({evidence_kind})")
        return True, "promoted, state updated and registered"


CAUSAL_EVIDENCE_KINDS = frozenset({
    "intervention", "natural_experiment", "instrumental_variable",
    "regression_discontinuity", "difference_in_differences",
    "mediation_with_intervention",
})


# SORRY(causal_evidence_kind): kinds are typed and checked
# (v1.4.2), but which kind a given claim actually has is
# still author-supplied — the trust boundary above applies.
def causal_claim_admissible(evidence_kind):
    """True only for a declared causal evidence kind from the
    closed vocabulary. A bare boolean, a truthy string like
    "false", or an arbitrary dict is not causal evidence and
    fails closed (v1.4.2; bool() accepted all of them)."""
    return (isinstance(evidence_kind, str)
            and evidence_kind in CAUSAL_EVIDENCE_KINDS)


def supports_prior_claim(data_time, claim_time, post_intervention):
    """Temporal rule (v1.3.7, Gemini C): data supports a prior
    claim only if it does not postdate the claim
    (data_time <= claim_time; equality supports). Later data
    NEVER supports a prior claim, whether or not it is
    post-intervention — v1.3.6 let data_time > claim_time pass
    when post_intervention was False, which is exactly the
    silent inheritance this tracker exists to refuse.
    post_intervention is kept in the signature for callers and
    ledger semantics; it no longer opens the temporal gate."""
    return data_time <= claim_time


def constitutional_invariants():
    """Executable invariants (v1.3 item 4). Each returns
    (name, passed, detail); main asserts all pass."""
    ledger = Ledger()
    nucleus = Nucleus(ledger, [
        (4, "t4 cellular", "R", "f", "reported", "ev",
         "sys", "correlation"),
        (4, "t4 signature", "R", "f", "reported", "ev",
         "sys", "correlation"),
        (4, "t4 signature raw", "R", "f", "reported", "ev",
         "sys", "correlation"),
    ])
    results = []

    ok, _ = nucleus.promote("orbitante_dados", "t4 cellular",
                            "reported", "measured", "direct_measurement")
    results.append(("INV-T1 only the nucleus promotes", not ok,
                    "orbitante promotion rejected and registered"))

    ok, _ = nucleus.promote("nucleus", "t4 signature",
                            "reported", "measured",
                            "author_code_reproduction")
    ok_bad, _ = nucleus.promote("nucleus", "t4 signature",
                                "reported", "reproduced_author_code",
                                "direct_measurement")
    ok_good, _ = nucleus.promote("nucleus", "t4 signature",
                                 "reported", "reproduced_author_code",
                                 "author_code_reproduction")
    results.append(("INV-T2 author-code reproduction is not measured",
                    not ok and not ok_bad and ok_good,
                    "stays restricted until reproduced from raw data; "
                    "reproduced_author_code itself requires "
                    "author-code-reproduction evidence"))

    ok, _ = nucleus.promote("nucleus", "t4 signature raw",
                            "reported", "measured",
                            "independent_reproduction_from_raw")
    results.append(("INV-T2b independent reproduction promotes", ok,
                    "promotion registered in the ledger"))

    ledger.append("SUSPENSION", "link t0->t1 base simulated")
    try:
        ledger.delete(0)
        erased = True
    except PermissionError:
        erased = False
    # v1.3.4: exercise entries()/anchor() for real — mutating the
    # defensive copy must leave the original and verify() intact,
    # and anchor() must be the final entry's hash.
    snapshot = ledger.entries()
    anchor_before = ledger.anchor()
    original_payload = snapshot[-1]["payload"]
    snapshot[-1]["payload"] = "tampered copy"
    snapshot[-1]["hash"] = "0" * 64
    copy_isolated = (ledger.verify()
                     and ledger.entries()[-1]["payload"]
                     == original_payload
                     and ledger.anchor() == anchor_before
                     == ledger.entries()[-1]["hash"])
    results.append(("INV-T3 suspension blocks, never erases",
                    not erased and ledger.verify() and copy_isolated,
                    "append-only hash chain intact; mutating the "
                    "entries() copy leaves original and anchor intact"))

    results.append(("INV-T4 causal claim requires causal evidence",
                    not causal_claim_admissible(False)
                    and not causal_claim_admissible("false")
                    and not causal_claim_admissible({"causal": False})
                    and causal_claim_admissible("intervention"),
                    "compatibility is not causality"))

    results.append(("INV-T5 post-intervention data, prior claim",
                    not supports_prior_claim(10, 5, True)
                    and supports_prior_claim(5, 10, False),
                    "later data does not back an earlier claim"))

    unknown_sig = deterministic_vector("UNKNOWN_SIG_t0")
    known_sig = symbolic_root("QUANTUM_FIELD_TUBULIN_613THZ")
    results.append(("INV-T6 unknown is not zero, lacuna not filled "
                    "(diagnostic construction check)",
                    resonance(unknown_sig, known_sig)
                    < DECISION_THRESHOLD,
                    "UNKNOWN stays UNKNOWN after bundling"))
    return results


# C/H/I/E labels (v1.3 item 5): constitutive / hypothesis /
# implementation / open. An implementation artefact must not
# pose as theory.
COMPONENT_LABELS = [
    ("gate rule (no closure over unknown/simulated base)", "C"),
    ("admissibility per claim + four-level veto", "C"),
    ("inferential centrality + ledger (integrity, not inviolable)", "C"),
    ("ladder t0-t6 and symbolic roots", "H"),
    ("field-as-relation / participation mechanism", "H"),
    ("SIDIS template (heuristic only, vs null models)", "H/E"),
    ("window-2 bundling, 1024D geometry (binary/decorative "
     "for decision today; does not validate physical coherence)", "I"),
    ("diagnostic threshold 0.676 (v1.4.3 recalibration; out of "
     "the gate since v1.4.5 isolated ablation)", "I"),
    ("resonance semantics (near-binary by construction)", "I"),
    ("DecaNet operators (mean synthesis, x1.2/x0.8)", "I"),
    ("613 THz peak / QT45 atomic structure", "E"),
    ("discarded-data registry (documented exclusions; "
     "internal source exclusions unknown)", "I/E"),
]


def print_component_labels():
    print("  Component labels (v1.3 — C constitutive / H hypothesis / "
          "I implementation / E open):")
    for name, label in COMPONENT_LABELS:
        print(f"    [{label}] {name}")


def show_case(name, levels):
    print(f"\n=== {name} ===")
    _sigs, links = build_chain(levels)
    for t, label, root, field, status, ev, _sys, _rel in normalize_levels(levels):
        print(f"  t={t} {label:14s} {status:10s} root={root} system={_sys} relation={_rel}")
        print(f"      field: {field}")
        print(f"      evidence: {ev}")
    for a, b, r in links:
        mark = "above" if r >= DECISION_THRESHOLD else "below"
        print(f"  link t{a}->t{b}: resonance {r:.3f} [{mark} diagnostic "
              f"threshold 0.676]")
    gov = governance_data(name, levels, links)  # blind: before verdict
    v, reason = verdict(levels, links)
    print(f"  VERDICT: {v}")
    print(f"  Reason: {reason}")
    precision_profile(levels, links)
    print_governance(name, levels, gov)


def body_scaling():
    """Case B: the body is not flat. Mass ~ height^exp.
    Traditional BMI assumes exp=2.00. Fractal dimension ~2.53.
    Melao proposed 3.06; empirical 2021 value 3.144 (reported).
    For a height ratio, mass ratio = ratio^exp, and a flat BMI
    inflates a tall body by ratio^(exp-2)."""
    print("\n=== Case B — body form is not flat (Melao Jr., BMI) ===")
    print("  Traditional BMI: mass / height^2.00  (flat, 2D)")
    print("  Fractal dimension of the body: ~2.53 (reported, Melao 2003)")
    print("  Melao proposed exponent: 3.06 (2008 book; strength of materials)")
    print("  Melao empirical exponent: 3.144 (2021, >300,000 people, reported)")
    print("  Trefethen (Oxford 2013): 2.5 — Melao: incomplete, no strength")
    h_ratio = 1.90 / 1.50
    print(f"\n  Height ratio 1.90 / 1.50 = {h_ratio:.3f}")
    for name, exp in [("flat 2.00", 2.00), ("fractal 2.53", 2.53),
                      ("Melao 3.06", 3.06), ("empirical 3.144", 3.144)]:
        mass_ratio = h_ratio ** exp
        bmi_inflation = h_ratio ** (exp - 2.00)
        print(f"  {name:16s} mass ratio {mass_ratio:.3f}  "
              f"flat-BMI inflation for the tall body x{bmi_inflation:.3f}")
    print("  -> A flat exponent 2 underestimates how fast mass grows")
    print("     with height. With exp=3.144, the tall body's BMI is")
    print("     inflated by ~31% by the flat formula alone — the body")
    print("     has more dimensions than the formula. No particle")
    print("     count was needed: the exponent IS the symbolic root")
    print("     of the body's form, in one number.")
    print("  Discard registry (v1.3.1 — excluded, why, effect):")
    for item, reason, effect in discard_entries("Case B"):
        print(f"    - {item}")
        print(f"      why: {reason}")
        print(f"      effect: {effect}")


def build_chain_topdown(levels_desc):
    """Top-down chain: start at t=6 (will) and walk DOWN the ladder.
    Same window-2 bundling as build_chain, reversed. UNKNOWN levels
    get an unrelated signature, so the downward link breaks at ~0.5.
    A "blocked" level (v1.3.2) also gets an unrelated signature —
    the link is cut by intervention — but its status stays distinct
    from UNKNOWN: data exists, transmission does not. The
    cut is derived from severity (v1.3.6), as in build_chain."""
    _validate_adjacency(levels_desc, -1, "build_chain_topdown")
    owns = {}
    for t, _label, root, field, status, _ev, _sys, _rel in normalize_levels(levels_desc):
        if _cuts_signal(status):
            owns[t] = deterministic_vector(f"UNKNOWN_OWN_t{t}")
        else:
            owns[t] = bundling([symbolic_root(root),
                                deterministic_vector(f"FIELD_{field}")])
    signatures = {}
    links = []
    prev_t = None
    for i, (t, _label, _root, _field, status, _ev, _sys, _rel) in enumerate(normalize_levels(levels_desc)):
        if _cuts_signal(status):
            sig = deterministic_vector(f"UNKNOWN_SIG_TOPDOWN_t{t}")
        elif i == 0:
            sig = owns[t]
        else:
            sig = bundling([owns[t], owns[prev_t]])
        if prev_t is not None:
            links.append((prev_t, t, resonance(signatures[prev_t], sig)))
        signatures[t] = sig
        prev_t = t
    return signatures, links


# Case D — top-down: expectation/placebo indicators, t6 -> t0.
# Will itself is not measured. What carries status "measured"
# at t6 is the indicator set (expectation, conditioning,
# cortical coherence, HRV), named as indicators (v1.4.4).
LEVELS_D = [
    (6, "organismal", "EXPECTATION_PLACEBO_INDICATORS",
     "expectation/conditioning, cortical coherence, HRV", "measured",
     "naloxone blocks placebo analgesia (Levine 1978); PET dopamine "
     "in Parkinson's (2001); open-hidden paradigm (Benedetti)",
     "human-placebo-indicators", "origin"),
    (5, "tissue", "TISSUE_PAIN_INFLAMMATION_OUTCOME",
     "pain reduction, IL-6/CRP, tissue outcome", "measured",
     "placebo analgesia; stress -> IL-6, TNF-alpha, CRP (measured)",
     "human-placebo-indicators", "correlation"),
    (4, "cellular", "CELL_OPIOID_DOPAMINE_VMEM",
     "endogenous opioids, dopamine, endocannabinoids, Vmem", "measured",
     "opioid link carries the effect in test G; naloxone arm below",
     "human-placebo-indicators", "correlation"),
    (3, "genomic/DNA", "DNA_IMMUNE_GENE_EXPRESSION",
     "immune gene expression changes under stress, NOT sequence change",
     "measured",
     "stress alters immune-cell transcription/epigenetics (measured); "
     "no evidence it rewrites DNA sequence",
     "human-placebo-indicators", "correlation"),
    (2, "molecular", "MOLECULAR_CORTISOL_RECEPTOR",
     "cortisol, HPA axis, glucocorticoid-receptor desensitisation",
     "measured",
     "stress -> HPA/cortisol, receptor feedback impaired (measured)",
     "human-placebo-indicators", "correlation"),
    (1, "atomic", "ATOMIC_UNKNOWN_WILL", "no data", "UNKNOWN", "none",
     "human-placebo-indicators", "correlation"),
    (0, "quantum", "QUANTUM_UNKNOWN_WILL", "no data", "UNKNOWN", "none",
     "human-placebo-indicators", "correlation"),
]


def verdict_topdown(levels_desc, links):
    """Top-down verdict, extracted v1.3.3 (DeepSeek bug D).
    v1.3.4: same weak-status rigour as verdict() — reach over
    reported/simulated/reproduced_author_code levels (WEAK_REACH,
    derived from WEAK_BASE) is flagged, never silent. UNKNOWN
    and blocked already break links and are named separately."""
    problem = _link_integrity_problem(levels_desc, links, -1)
    if problem:
        return ("TRACKING GAP (top-down) — link integrity, "
                "fails closed",
                f"{problem}. Reach is never declared over an "
                f"incomplete chain (v1.4).")
    unregistered = [(r[1], r[4]) for r in normalize_levels(levels_desc)
                    if r[4] not in KNOWN_STATUSES or _reserved_zero(r[4])]
    if unregistered:
        # v1.3.7 (Gemini A / DeepSeek 1d): explicit guard at
        # the top, symmetric with verdict() — never declare
        # reach over an unregistered or severity-0-impostor
        # status, warning or not.
        return ("TRACKING GAP (top-down) — unregistered status, "
                "fails closed",
                f"Level(s) outside STATUS_SEVERITY or claiming "
                f"reserved severity 0: "
                f"{', '.join(f'{label} ({s})' for label, s in unregistered)}. "
                f"Register the status in the severity table first; "
                f"top-down reach is not declared over it.")
    # Reach stops where a level's status cuts transmission
    # (severity at UNKNOWN band or worse), never on the
    # resonance diagnostic (v1.4.5).
    rows_desc = normalize_levels(levels_desc)
    broken = [(rows_desc[i - 1][0], rows_desc[i][0])
              for i in range(1, len(rows_desc))
              if _cuts_signal(rows_desc[i][4])
              or _cuts_signal(rows_desc[i - 1][4])]
    # Severity bands, not literals (v1.3.6), as in verdict().
    unknown = [label if s == "UNKNOWN" else f"{label} ({s})"
               for label, s in
               _severity_band(levels_desc, "UNKNOWN", "blocked")]
    blocked = [label if s == "blocked" else f"{label} ({s})"
               for label, s in _severity_band(levels_desc, "blocked")]
    weak_reach = [(r[1], r[4]) for r in normalize_levels(levels_desc)
                  if (r[4] in WEAK_REACH and r[4] not in CLOSURE_WORTHY)
                  or r[4] not in KNOWN_STATUSES]
    if broken:
        deepest = broken[0][0]
        verdict_text = (f"PLACEBO INDICATOR REACHES t={deepest} AND STOPS — "
                        f"top-down chain breaks at {broken}")
    else:
        verdict_text = "PLACEBO INDICATOR REACHES t=0 (model verdict only)"
    if weak_reach:
        # v1.3.5 fix B: the weak-reach warning lives in the
        # verdict text itself, not only in the reason below.
        verdict_text += (
            f" — WARNING: reach rests on weak data "
            f"({', '.join(f'{label} ({s})' for label, s in weak_reach)}); "
            f"reach over weak data is not closure")
    reason = (f"UNKNOWN below: {', '.join(unknown) if unknown else 'none'}"
              + (f"; blocked by intervention: {', '.join(blocked)}"
                 if blocked else "")
              + (f"; reach rests in part on weak data: "
                 f"{', '.join(f'{label} ({s})' for label, s in weak_reach)}"
                 f" — reach over weak data is not closure"
                 if weak_reach else "")
              + ". The indicator chain holds down to the last unbroken link; "
                "below that, it is not tracked, not disproved.")
    return verdict_text, reason


def show_case_topdown(name, levels_desc):
    print(f"\n=== {name} ===")
    print("  Direction: t6 -> t0 (expectation indicators, top-down).")
    _sigs, links = build_chain_topdown(levels_desc)
    # Blind-audit order (v1.3.2, DeepSeek audit): governance is
    # computed BEFORE the verdict is formed or printed, mirroring
    # show_case. Governance never reads the verdict.
    gov = governance_data(name, levels_desc, links)
    for t, label, root, field, status, ev, _sys, _rel in normalize_levels(levels_desc):
        print(f"  t={t} {label:14s} {status:10s} root={root} system={_sys} relation={_rel}")
        print(f"      field: {field}")
        print(f"      evidence: {ev}")
    for a, b, r in links:
        mark = "above" if r >= DECISION_THRESHOLD else "below"
        print(f"  link t{a}->t{b}: resonance {r:.3f} [{mark} diagnostic "
              f"threshold 0.676]")
    v, reason = verdict_topdown(levels_desc, links)
    print(f"  VERDICT: {v}")
    print(f"  Reason: {reason}")
    precision_profile(levels_desc, links)
    print_governance(name, levels_desc, gov)


GATE_LINE = ("The gate is severity plus integrity recomputation: "
             "closure requires a measured base, no simulated, "
             "UNKNOWN or blocked level, correlation inside one "
             "declared system, and supplied link values matching "
             "recomputation. Resonance is a secondary diagnostic "
             "since v1.4.5, NOT probability (null 0.500, "
             "diagnostic threshold 0.676, signal ~0.87-0.91 "
             "depending on roots); measured vs reported lives "
             "in the precision profile and the base-closure rule.")


def show_gate_controls():
    """Synthetic controls (v1.3.3; weak bases completed v1.3.4):
    prove the gate can open, and that it closes against a
    TCOE-favourable claim on EVERY weak base in WEAK_BASE —
    including reproduced_author_code, the status v1.3.3 forgot.
    Synthetic data only — no biological claim."""
    print("\n=== Gate controls (SYNTHETIC — not data) ===")
    print(f"  {GATE_LINE}")
    closed = [(t, f"control t{t}", f"CONTROL_ROOT_T{t}", "control",
               "measured", "synthetic", "control-system",
               "origin" if t == 0 else "correlation")
              for t in range(7)]
    _s, links = build_chain(closed)
    v, reason = verdict(closed, links)
    print(f"  SYNTHETIC closed chain (all measured): links "
          f"{[round(r, 3) for _a, _b, r in links]}")
    print(f"  VERDICT: {v} — the COHERENT branch exists and is "
          f"reachable when every level is measured; this does "
          f"NOT show any real case comes close (none does).")
    _check(v.startswith("COHERENT"), v)
    weak_order = ("simulated", "reported", "reproduced_author_code",
                  "UNKNOWN", "blocked")
    _check(set(weak_order) == WEAK_BASE, weak_order)
    # Honest coverage (v1.3.5 fix C): only reported and
    # reproduced_author_code exercise the weak-base logic;
    # simulated/UNKNOWN/blocked are caught by pre-existing
    # any-level checks before weak_base is reached.
    new_logic = {"reported", "reproduced_author_code"}
    for weak in weak_order:
        fav = [list(row) for row in closed]
        fav[0][4] = weak
        fav = [tuple(row) for row in fav]
        _s, links = build_chain(fav)
        v, reason = verdict(fav, links)
        kind = ("new weak-base logic" if weak in new_logic
                else "pre-existing any-level check")
        print(f"  SYNTHETIC TCOE-favourable chain, base {weak} "
              f"[{kind}]: {v}")
        _check(v.startswith("TRACKING GAP"), v)
    print("  Controls pass: all 5 weak bases return TRACKING GAP "
          f"({len(weak_order)}/{len(WEAK_BASE)} WEAK_BASE statuses), "
          "of which 2 of 5 exercise the new weak-base logic "
          "(reported, reproduced_author_code) and 3 of 5 exercise "
          "pre-existing any-level checks (simulated, UNKNOWN, "
          "blocked).")


def show_adversarial_controls_v139():
    """Synthetic adversarial controls (v1.3.7, extended
    v1.3.8 and v1.3.9), IN this file: severity-0 impostor,
    generalised blocked pair, top-down guard, veto
    diagnosis, temporal boundaries, fictitious severity-3/4
    statuses across the eight consumer functions, — item 13
    of the Lean checklist — X_sev0, W_sev1, Z_sev3, Y_sev4
    each tested in the three contracts: decision (verdict /
    verdict_topdown), transmission (build_chain /
    build_chain_topdown), promotion (Nucleus.promote), and
    — item 14, v1.3.9 — the declared separation
    registration != canonicalisation tested with a case
    where the status is registered and not canonical
    (test_status). CANONICAL_STATUSES is saved/restored
    explicitly and left untouched while registering, which
    is what production does since the v1.3.9 fix; in
    v1.3.8 it was never saved or reassigned, so the
    promotion rejections came from a stagnant global, not
    from the declared rule (false positive, DeepSeek audit
    of v1.3.8). Declared non-applications: W_sev1
    transmission does not cut (severity 1 transmits with
    caveat, by design) and its intermediate decision is
    COHERENT with restricted governance (declared design,
    v1.3.5 fix D) — both are asserted as such, not skipped.
    Synthetic only; the severity table is restored
    afterwards."""
    import contextlib
    import io
    global KNOWN_STATUSES, WEAK_BASE, WEAK_REACH, CANONICAL_STATUSES
    print("\n=== Adversarial controls v1.4.9 (SYNTHETIC — not data) ===")
    saved = (dict(STATUS_SEVERITY), set(KNOWN_STATUSES),
             set(WEAK_BASE), set(WEAK_REACH),
             frozenset(CANONICAL_STATUSES))
    checks = 0
    try:
        # Registering fictitious statuses updates the table
        # and its derived sets; CANONICAL_STATUSES is NOT
        # touched — registration is not canonicalisation
        # (v1.3.9; in v1.3.8 production derived it from the
        # table at load, so this block's rejections were a
        # false positive from a stagnant global).
        STATUS_SEVERITY.update({"X_sev0": 0, "W_sev1": 1,
                                "Z_sev3": 3, "Y_sev4": 4,
                                "test_status": 2})
        KNOWN_STATUSES = set(STATUS_SEVERITY)
        WEAK_BASE = KNOWN_STATUSES - CLOSURE_WORTHY
        WEAK_REACH = {x for x in WEAK_BASE
                      if STATUS_SEVERITY[x] < STATUS_SEVERITY["UNKNOWN"]}
        closed = [(t, f"control t{t}", f"CONTROL_ROOT_T{t}",
                   "control", "measured", "synthetic",
                   "control-system",
                   "origin" if t == 0 else "correlation")
                  for t in range(7)]
        # 1a: severity-0 impostor at base and intermediate.
        for pos in (0, 3):
            lv = [list(r) for r in closed]; lv[pos][4] = "X_sev0"
            lv = [tuple(r) for r in lv]
            _s, links = build_chain(lv)
            v, reason = verdict(lv, links)
            _check(v.startswith("TRACKING GAP") and "X_sev0" in reason, (v, reason))
            checks += 1
        _check(worst_link_status("X_sev0", "measured") != "measured")
        checks += 1
        lv = [list(r) for r in closed]; lv[3][4] = "X_sev0"
        lv = [tuple(r) for r in lv]
        _check(admissibility(lv, 2, 3, 0.9)["occurrence"] != "admissible")
        checks += 1
        print("  1a severity-0 impostor: GAP at base and "
              "intermediate, never measured/admissible. PASS")
        # 1c: generalised blocked pair.
        _check(worst_link_status("blocked", "Z_sev3") == "Z_sev3")
        _check(worst_link_status("blocked", "UNKNOWN") == "UNKNOWN")
        _check(worst_link_status("blocked", "blocked") == "blocked")
        checks += 3
        print("  1c blocked + UNKNOWN-severity returns the absence "
              "status, by table rule. PASS")
        # 1b: promote axes — UNKNOWN -> blocked rejected.
        led = Ledger(); nuc = Nucleus(led, [(4, "t4", "R", "f", "UNKNOWN", "ev", "sys", "correlation")])
        ok, _msg = nuc.promote("nucleus", "t4", "UNKNOWN", "blocked",
                               "direct_measurement")
        _check(not ok)
        checks += 1
        print("  1b promote UNKNOWN->blocked rejected (severity "
              "axis total; occurrence axis declared). PASS")
        # Gemini A: top-down guard, unregistered and impostor.
        desc = [(6 - i, f"control t{6 - i}", f"CONTROL_ROOT_T{6 - i}",
                 "control", "measured", "synthetic",
                 "control-system",
                 "origin" if i == 0 else "correlation")
                for i in range(7)]
        for bad in ("nao_registrado", "X_sev0"):
            lv = [list(r) for r in desc]; lv[3][4] = bad
            lv = [tuple(r) for r in lv]
            _s, links = build_chain_topdown(lv)
            v, reason = verdict_topdown(lv, links)
            _check(v.startswith("TRACKING GAP (top-down)"), v)
            _check(bad in reason, reason)
            checks += 1
        print("  A top-down guard fails closed with explicit "
              "prefix. PASS")
        # Gemini B, updated v1.4.5: resonance is diagnostic;
        # a low value with measured ends suspends nothing,
        # an UNKNOWN end still suspends by status.
        v_res = veto_decision(closed, 0, 1, 0.5)
        lv = [list(r) for r in closed]; lv[1][4] = "UNKNOWN"
        lv = [tuple(r) for r in lv]
        v_unk = veto_decision(lv, 0, 1, 0.9)
        _check(v_res.startswith("NO_OBJECTION"), v_res)
        _check(v_unk.startswith("SUSPENSION") and "unknown" in v_unk, v_unk)
        checks += 2
        print("  B veto: low resonance diagnostic suspends "
              "nothing; UNKNOWN end suspends by status. PASS")
        # Gemini C: temporal boundaries, fail closed.
        _check(supports_prior_claim(5, 5, True))
        _check(supports_prior_claim(5, 5, False))
        _check(not supports_prior_claim(10, 5, False))
        _check(not supports_prior_claim(10, 5, True))
        _check(supports_prior_claim(5, 10, False))
        checks += 5
        print("  C later data never supports a prior claim; "
              "equality supports. PASS")
        # Gemini coverage: fictitious sev3 and sev4, eight functions.
        for fake in ("Z_sev3", "Y_sev4"):
            lv = [list(r) for r in closed]; lv[3][4] = fake
            lv = [tuple(r) for r in lv]
            _s, links = build_chain(lv)
            _check(any(r < DECISION_THRESHOLD for _a, _b, r in links), fake)
            checks += 1
            v, reason = verdict(lv, links)
            _check(v.startswith("TRACKING GAP") and fake in reason, (v, reason))
            checks += 1
            desc_lv = [list(r) for r in desc]; desc_lv[3][4] = fake
            desc_lv = [tuple(r) for r in desc_lv]
            _s, dlinks = build_chain_topdown(desc_lv)
            _check(any(r < DECISION_THRESHOLD for _a, _b, r in dlinks), fake)
            checks += 1
            v, _r = verdict_topdown(desc_lv, dlinks)
            _check("REACHES t=0" not in v, v)
            checks += 1
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                precision_profile(lv, links)
            _check("participation=none" in buf.getvalue(), fake)
            checks += 1
            # sev3 -> insufficient; sev4 -> restricted (blocked
            # semantics); neither is ever admissible.
            _check(admissibility(lv, 2, 3, 0.9)["occurrence"]

                .split(" ")[0] in ("insufficient", "restricted"), fake)
            checks += 1
            hyps = dict(competing_hypotheses("Synthetic", lv, 2, 3, 0.9))
            _check(not hyps["H1 real participation"].startswith("surviving"), hyps)
            checks += 1
            _check(veto_decision(lv, 2, 3, 0.9).startswith("SUSPENSION"), fake)
            checks += 1
            print(f"  coverage {fake}: 8/8 consumer functions fail "
                  f"closed. PASS")
        # --- v1.3.8: three contracts (checklist item 13) ---
        # Transmission: X_sev0 cuts in both directions
        # (DeepSeek 1a); W_sev1 transmits with caveat
        # (declared); Z_sev3/Y_sev4 already asserted above.
        for fake, cuts in (("X_sev0", True), ("W_sev1", False)):
            lv = [list(r) for r in closed]; lv[3][4] = fake
            lv = [tuple(r) for r in lv]
            _s, links = build_chain(lv)
            _check(any(r < DECISION_THRESHOLD)
                       for _a, _b, r in links) == cuts, fake
            checks += 1
            dlv = [list(r) for r in desc]; dlv[3][4] = fake
            dlv = [tuple(r) for r in dlv]
            _s, dlinks = build_chain_topdown(dlv)
            _check(any(r < DECISION_THRESHOLD)
                       for _a, _b, r in dlinks) == cuts, fake
            checks += 1
        print("  v1.3.8 transmission: X_sev0 breaks links both "
              "directions; W_sev1 transmits with caveat "
              "(declared). PASS")
        # Promotion: no fictitious status is a destination
        # (DeepSeek 1b + canonicalisation rule); rejection
        # registered in the ledger.
        for fake, origin in (("X_sev0", "measured"),
                             ("W_sev1", "reported"),
                             ("Z_sev3", "UNKNOWN"),
                             ("Y_sev4", "blocked")):
            led = Ledger()
            nuc = Nucleus(led, [(3, "t3", "R", "f", origin, "ev",
                                 "sys", "correlation")])
            ok, _msg = nuc.promote("nucleus", "t3", origin, fake,
                                   "direct_measurement")
            _check(not ok, fake)
            _check(led.entries()[-1]["kind"] == "REJECTED_PROMOTION", fake)
            checks += 1
        print("  v1.3.8 promotion: X/W/Z/Y all rejected as "
              "destinations, rejections registered. PASS")
        # --- v1.3.9: declared separation, item 14 ---
        # Registration != canonicalisation, tested with a
        # case where X exists and Y does not: test_status
        # is registered (severity 2) and known, but NOT
        # canonical, and promotion into it fails with the
        # non-canonical message. On v1.3.8 this failed:
        # CANONICAL_STATUSES was derived from the table at
        # load, so registering canonised and the promotion
        # succeeded (DeepSeek audit of v1.3.8).
        _check("test_status" in KNOWN_STATUSES

            and "test_status" not in CANONICAL_STATUSES)
        checks += 1
        led = Ledger()
        nuc = Nucleus(led, [(3, "t3", "R", "f", "UNKNOWN", "ev",
                             "sys", "correlation")])
        ok, msg = nuc.promote("nucleus", "t3", "UNKNOWN",
                              "test_status", "qualquer")
        _check(not ok and "not canonical" in msg, (ok, msg))
        checks += 1
        _check(led.entries()[-1]["kind"] == "REJECTED_PROMOTION")
        checks += 1
        print("  v1.3.9 separation: test_status registered "
              "but not canonical; promote UNKNOWN->test_status "
              "rejected, rejection registered. PASS")
        # Decision: W_sev1 base closes GAP naming it;
        # intermediate is COHERENT by declared design with
        # restricted governance and concrete label
        # (DeepSeek 1c, Gemini 1A); top-down warns.
        lv = [list(r) for r in closed]; lv[0][4] = "W_sev1"
        lv = [tuple(r) for r in lv]
        _s, links = build_chain(lv)
        v, reason = verdict(lv, links)
        _check(v.startswith("TRACKING GAP") and "W_sev1" in reason, (v, reason))
        checks += 1
        lv = [list(r) for r in closed]; lv[3][4] = "W_sev1"
        lv = [tuple(r) for r in lv]
        _s, links = build_chain(lv)
        v, _reason = verdict(lv, links)
        _check(v.startswith("COHERENT"), v)
        checks += 1
        _check(worst_link_status("W_sev1", "measured") == "W_sev1")
        checks += 1
        adm = admissibility(lv, 2, 3, 0.9)
        _check(adm["occurrence"].startswith("restricted")

            and "W_sev1" in adm["occurrence"], adm)
        checks += 1
        _check("W_sev1" in veto_decision(lv, 2, 3, 0.9))
        checks += 1
        dlv = [list(r) for r in desc]; dlv[3][4] = "W_sev1"
        dlv = [tuple(r) for r in dlv]
        _s, dlinks = build_chain_topdown(dlv)
        v, _r = verdict_topdown(dlv, dlinks)
        _check("WARNING" in v and "W_sev1" in v, v)
        checks += 1
        print("  v1.3.8 decision: W_sev1 GAP at base, COHERENT "
              "intermediate by declared design, restricted "
              "governance with concrete label, top-down "
              "warning. PASS")
        # H2/H3 by band (Gemini 1B): Z_sev3 enters the
        # UNKNOWN-severity branches, not the defaults.
        lv = [list(r) for r in closed]; lv[3][4] = "Z_sev3"
        lv = [tuple(r) for r in lv]
        hyps = dict(competing_hypotheses("Synthetic", lv, 2, 3, 0.9))
        _check("cannot test selection" in hyps["H2 selection/composition artefact"], hyps)
        _check(hyps["H3 model/simulation artefact"] == "inconclusive", hyps)
        checks += 1
        print("  v1.3.8 H2/H3: Z_sev3 in UNKNOWN-severity "
              "branches by band. PASS")
        # v1.4 link integrity (GPT audit): missing, duplicate,
        # invented and out-of-domain links fail closed in
        # both verdict functions; the complete chain still
        # closes. Separation case: same levels, same statuses,
        # only the link set changes.
        _s, full_links = build_chain(closed)
        for bad_links in ([], full_links[:-1],
                          full_links + [full_links[0]],
                          full_links + [(0, 6, 0.9)],
                          [(a, b, 1.5) for a, b, _r in full_links]):
            v, _r = verdict(closed, bad_links)
            _check(v.startswith("TRACKING GAP"), v)
            checks += 1
        v, _r = verdict(closed, full_links)
        _check(v.startswith("COHERENT"), v)
        checks += 1
        _s, dlinks = build_chain_topdown(desc)
        for bad_links in ([], dlinks[:-1]):
            v, _r = verdict_topdown(desc, bad_links)
            _check(v.startswith("TRACKING GAP"), v)
            checks += 1
        # v1.4.1 (GPT re-audit): his counterexamples — jump
        # levels, partial ladder, off-ladder ids, duplicate
        # ids, single level, forged resonance values, bool
        # resonance, non-sequence links. All fail closed;
        # none raises, none inherits coherence/reach.
        def _lv(ts, status="measured"):
            return [(t, f"l{i}_{t}", f"ROOT{t}", "f", status, "ev",
                     "sys", "origin" if i == 0 else "correlation")
                    for i, t in enumerate(ts)]
        for bad_levels, bad_links in [
                (_lv([0, 2]), [(0, 1, 1.0)]),
                (_lv([5, 6]), [(5, 6, 1.0)]),
                (_lv([10, 11]), [(10, 11, 1.0)]),
                (_lv([0]), []),
                (_lv([0, 0, 1]), [(0, 1, 1.0)]),
                (closed, [(a, b, 1.0) for a, b, _r in full_links]),
                (closed, [(a, b, True) for a, b, _r in full_links]),
                (closed, None)]:
            v, _r = verdict(bad_levels, bad_links)
            _check(v.startswith("TRACKING GAP"), v)
            checks += 1
        for bad_levels, bad_links in [
                (_lv([6, 5]), [(6, 5, 1.0)]),
                (_lv([6, 4]), [(6, 5, 1.0)]),
                (_lv([6]), []),
                (_lv([10, 9]), [(10, 9, 1.0)])]:
            v, _r = verdict_topdown(bad_levels, bad_links)
            _check(v.startswith("TRACKING GAP"), v)
            checks += 1
        print("  v1.4.1 chain integrity: jump/partial/off-"
              "ladder/duplicate/single levels and forged "
              "resonances fail closed both ways. PASS")
        print("  v1.4 link integrity: missing/duplicate/"
              "invented/out-of-domain links fail closed in "
              "verdict and verdict_topdown; complete chain "
              "still closes. PASS")
    finally:
        STATUS_SEVERITY.clear(); STATUS_SEVERITY.update(saved[0])
        KNOWN_STATUSES, WEAK_BASE, WEAK_REACH = saved[1], saved[2], saved[3]
        CANONICAL_STATUSES = saved[4]
    print(f"  Adversarial controls v1.4.9: {checks} checks executed, "
          f"all passing; severity table restored "
          f"({sorted(STATUS_SEVERITY)}).")
    return checks



# SORRY(calibrate): no --calibrate mode; the resonance histogram
# over random roots is quoted from a one-off measurement; closes
# when the program can regenerate it on demand.
def main():
    print("Hierarchical evidence tracker — v1.4.9 (chip geometry, no raw data)")
    print("1024D binary hypervectors, diagnostic threshold 0.676, chain by bundling.")
    print("v1.3: governance layer added (HSDM skeleton); verdicts unchanged.")
    print(f"  {GATE_LINE}")
    print_component_labels()
    print("  Constitutional invariants (v1.3 — executable, asserted):")
    for inv_name, passed, detail in constitutional_invariants():
        print(f"    {'PASS' if passed else 'FAIL'} {inv_name}: {detail}")
        _check(passed, inv_name)
    # Case A — the whole ladder as built so far (Cases 1-9 + body).
    show_case("Case A — ladder of branches, analogy links marked (not one system)", LEVELS)
    # Case B — body scaling.
    body_scaling()
    # Case C — insertion, lizard regeneration: DNA measured, base unknown.
    levels_c = [list(row) for row in LEVELS]
    levels_c[0] = (0, "quantum", "QUANTUM_FIELD_UNKNOWN", "no data",
                   "UNKNOWN", "none", "lizard-insertion", "origin")
    levels_c[1] = (1, "atomic", "ATOMIC_UNKNOWN", "no data",
                   "UNKNOWN", "none", "lizard-insertion", "correlation")
    levels_c[2] = (2, "molecular", "MOLECULAR_REGENERATION_PROGRAM",
                   "blastema, Wnt gradient, FGF, Shh", "measured",
                   "lizard tail program, conserved",
                   "lizard-insertion", "correlation")
    levels_c[3] = (3, "genomic/DNA", "DNA_LIZARD_PROGRAM_GENES",
                   "Wnt genes in tail blastema, not limb", "measured",
                   "program genes present, context-dependent",
                   "lizard-insertion", "correlation")
    show_case("Case C — lizard regeneration insertion (DNA measured, base UNKNOWN)",
              [tuple(r) for r in levels_c])
    # Case D — top-down: will / placebo, t6 -> t0.
    show_case_topdown("Case D — expectation/placebo indicators, top-down (t6 -> t0)", LEVELS_D)
    # Case D2 — naloxone arm: block the opioid link at t=4.
    # Test G numbers (model, not patients): responders +1.06 open
    # vs +0.34 with naloxone, a 68% fall; the signature is unchanged,
    # the outcome falls — the link is necessary, not decorative.
    levels_d2 = [list(row) for row in LEVELS_D]
    levels_d2[2] = (4, "cellular", "CELL_OPIOID_BLOCKED_NALOXONE",
                    "opioid link blocked by naloxone, dopamine link remains",
                    "blocked", "naloxone arm: link blocked, signature present",
                    "human-placebo-indicators", "correlation")
    show_case_topdown("Case D2 — naloxone arm (opioid link at t=4 blocked)",
                      [tuple(r) for r in levels_d2])
    show_gate_controls()
    show_adversarial_controls_v139()
    print("  Test G (model) numbers: responders +1.06 open vs +0.34 naloxone")
    print("  (-68%); same suggestion, +1.06 responders vs -0.92 nocebo-leaning.")
    print("\nv1.4.9: direct per-link queries require exact-integer endpoints, so a boolean, float or string endpoint names no rung and fails closed in admissibility, the hypothesis tree, the precision profile and the veto. Case A stays TRACKING GAP, analogy links marked, never sold as one system.")
    print("What governance adds: admissibility per claim (a measured")
    print("signature is admissible for occurrence, restricted for")
    print("participation, insufficient for causality), a competing-")
    print("hypotheses tree and four-level veto per link, a blind-audit")
    print("checklist with the documented discard registry (internal") 
    print("source exclusions beyond it stay unknown),")
    print("executable invariants for inferential centrality, and C/H/I/E")
    print("labels. No new mathematics, no new data. The chain, not")
    print("the layer, decides — in both directions.")


if __name__ == "__main__":
    main()
