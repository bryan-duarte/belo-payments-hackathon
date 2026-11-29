"""L4: resolve the signals against the stored memory.

Facts: new, confirm (no write), update, promotion after 2 confirmations, drift (1 miss: -0.1,
2 misses: weakening, 3 misses: retired) and the brand-switch retirement. Events: dedup by
evidence, with an overlap merge for cluster events. Identity always comes from bank data.
"""

import hashlib
from dataclasses import dataclass, field
from datetime import date

from contracts.financial_memory import (
    Cadence,
    Certainty,
    EventDraft,
    FactDraft,
    FactStatus,
    FinancialEvent,
    FinancialFact,
    GenerationMode,
)
from modules.financial_memory.signals.recurrence import next_occurrence
from modules.financial_memory.types import (
    DIM_CARD_BEHAVIOR,
    DIM_COMMITMENT,
    DIM_MERCHANT_AFFINITY,
    DIM_SERVICE_USAGE,
    MEASURED_TRAIT_TYPES,
    SIG_ACQUISITION,
    SIG_COMMITMENT_DRIFT,
    SIG_DAY_OF_MONTH_ANCHOR,
    SIG_INCOME_EVENT,
    SIG_LIFE_FINANCIAL_STRESS,
    SIG_LIFE_GIFT_SPIKE,
    SIG_LIFE_HOUSING_COST_CHANGE,
    SIG_LIFE_INCOME_CHANGE,
    SIG_LIFE_INVESTMENT_START,
    SIG_LIFE_MEDICAL_CLUSTER,
    SIG_LIFE_NEW_COMMITMENT,
    SIG_LIFE_NEW_DEBT,
    SIG_LIFE_RELOCATION,
    SIG_LIFE_TRAVEL_CLUSTER,
    SIG_LIFE_WEDDING_PLANNING,
    SIG_LIFE_WELLNESS_START,
    SIG_LIFE_WINDFALL,
    SIG_RECURRENCE,
    SIG_SPEND_ANOMALY,
    SIG_TRAIT_BRAND_SWITCH,
    SINGLE_OBSERVATION_TRAIT_TYPES,
    TRAIT_SIGNAL_TYPES,
    Signal,
    Txn,
    cadence_label,
)

EVT_ACQUISITION = "acquisition"
EVT_LIFE_STAGE = "life_stage"
EVT_HEALTH = "health"
EVT_TRAVEL = "travel"
EVT_INCOME_EVENT = "income_event"
EVT_COMMITMENT_CHANGE = "commitment_change"
EVT_MILESTONE = "milestone"
EVT_ANOMALY = "anomaly"
EVT_CELEBRATION = "celebration"
CLUSTER_EVENT_TYPES = frozenset(
    {EVT_LIFE_STAGE, EVT_HEALTH, EVT_TRAVEL, EVT_CELEBRATION, EVT_MILESTONE}
)
EVENT_TYPE_BY_SIGNAL = {
    SIG_INCOME_EVENT: EVT_INCOME_EVENT,
    SIG_ACQUISITION: EVT_ACQUISITION,
    SIG_SPEND_ANOMALY: EVT_ANOMALY,
    SIG_LIFE_MEDICAL_CLUSTER: EVT_HEALTH,
    SIG_LIFE_RELOCATION: EVT_LIFE_STAGE,
    SIG_LIFE_WEDDING_PLANNING: EVT_CELEBRATION,
    SIG_LIFE_TRAVEL_CLUSTER: EVT_TRAVEL,
    SIG_LIFE_GIFT_SPIKE: EVT_CELEBRATION,
    SIG_LIFE_NEW_COMMITMENT: EVT_LIFE_STAGE,
    SIG_LIFE_WELLNESS_START: EVT_HEALTH,
    SIG_LIFE_NEW_DEBT: EVT_MILESTONE,
    SIG_LIFE_INVESTMENT_START: EVT_MILESTONE,
    SIG_LIFE_HOUSING_COST_CHANGE: EVT_LIFE_STAGE,
    SIG_LIFE_INCOME_CHANGE: EVT_MILESTONE,
    SIG_LIFE_WINDFALL: EVT_INCOME_EVENT,
    SIG_LIFE_FINANCIAL_STRESS: EVT_ANOMALY,
}
DEFAULT_TITLES = {
    SIG_LIFE_MEDICAL_CLUSTER: "Posible evento de salud",
    SIG_LIFE_RELOCATION: "Posible cambio de casa",
    SIG_LIFE_WEDDING_PLANNING: "Posible organización de un matrimonio",
    SIG_LIFE_TRAVEL_CLUSTER: "Posible viaje",
    SIG_LIFE_GIFT_SPIKE: "Posible ocasión de regalos",
    SIG_LIFE_NEW_COMMITMENT: "Apareció un nuevo compromiso recurrente",
    SIG_LIFE_WELLNESS_START: "Posible nueva rutina de deporte o bienestar",
    SIG_LIFE_NEW_DEBT: "Posible nuevo préstamo o crédito",
    SIG_LIFE_INVESTMENT_START: "Posible inicio de inversiones",
    SIG_LIFE_HOUSING_COST_CHANGE: "Cambió el costo de la vivienda",
    SIG_LIFE_INCOME_CHANGE: "Cambió el monto del ingreso",
    SIG_LIFE_WINDFALL: "Llegó un depósito inusualmente grande",
    SIG_LIFE_FINANCIAL_STRESS: "El gasto discrecional bajó mucho",
}

TRANSITION_NARRATIVES = {
    "stopped": "El cargo recurrente de {subject} se detuvo.",
    "may_have_stopped": "Puede que el cargo recurrente de {subject} se haya detenido.",
}

MISSES_BEFORE_WEAKENING = 2
MISSES_BEFORE_RETIRED = 3
CONFIDENCE_DECAY_PER_MISS = 0.1
PROMOTION_MIN_CONFIDENCE = 0.70
PROMOTION_MIN_RUNS = 2
TRAIT_PROMOTION_MIN_OBSERVATIONS = 3
TRAIT_PROMOTION_MIN_CONFIDENCE = 0.55
CADENCE_MIN_OCCURRENCES = {"weekly": 6, "biweekly": 4, "monthly": 3, "quarterly": 3, "annual": 2}
CADENCE_MIN_SPAN_DAYS = {
    "weekly": 35,
    "biweekly": 42,
    "monthly": 60,
    "quarterly": 170,
    "annual": 350,
}
CLUSTER_MERGE_JACCARD = 0.5
MAX_EVIDENCE = 20
MAX_EVIDENCE_DESCRIPTION = 50
IMPORTANCE_STOPPED = 0.8
IMPORTANCE_STARTED = 0.7
IMPORTANCE_CHANGED = 0.6

MEASURED_DIMENSIONS = frozenset({DIM_MERCHANT_AFFINITY, DIM_SERVICE_USAGE, DIM_CARD_BEHAVIOR})
RECOMPUTED_EVERY_RUN = frozenset({"first_seen", "last_seen", "expected_next"})
TRAIT_VOLATILE = frozenset(
    {
        "share",
        "observations",
        "amount_total",
        "amount_median",
        "relative_dispersion",
        "alternatives",
    }
    | {"runner_up", "first_seen", "last_seen", "switched_to", "switched_to_key"}
)
"""Fields that drift every run while the trait stays the same. A share moving 0.61 to 0.63
is not news, and treating it as news rewrites every trait on every run."""


@dataclass
class FactWrite:
    draft: FactDraft
    signal: Signal | None
    is_new: bool
    needs_prose: bool


@dataclass
class EventWrite:
    draft: EventDraft
    signal: Signal | None
    """The source signal when the prose and the importance still need a model."""


@dataclass
class Reconciliation:
    facts: list[FactWrite] = field(default_factory=list)
    events: list[EventWrite] = field(default_factory=list)


def reconcile(
    signals: list[Signal],
    facts: list[FinancialFact],
    events: list[FinancialEvent],
    mode: GenerationMode,
    today: date,
) -> Reconciliation:
    stored = {fact.fact_key: fact for fact in facts}
    candidates = _candidates(signals)
    result = Reconciliation(facts=_reconcile_facts(candidates, stored, mode))
    written = {write.draft.fact_key for write in result.facts}
    drift_writes, drift_events = _drift(signals, facts, written, today)
    result.facts += drift_writes
    written |= {write.draft.fact_key for write in drift_writes}
    result.facts += _superseded_by_switch(candidates, stored, written)
    written |= {write.draft.fact_key for write in result.facts}
    result.facts += _retired_measured_traits(candidates, stored, written)
    started = _started_events(result.facts) if mode is GenerationMode.DAILY else []
    result.events = _dedup_events([*_signal_events(signals), *started, *drift_events], events)
    _link_evidence(result)
    return result


# Facts ----------------------------------------------------------------------------------


@dataclass
class Candidate:
    signal: Signal
    draft: FactDraft

    @property
    def is_trait(self) -> bool:
        return self.signal.type in TRAIT_SIGNAL_TYPES

    @property
    def is_measured(self) -> bool:
        return self.signal.type in MEASURED_TRAIT_TYPES


def _candidates(signals: list[Signal]) -> list[Candidate]:
    anchors = {
        (signal.subject_key, signal.measurement["direction"]): signal.measurement["day_of_month"]
        for signal in signals
        if signal.type == SIG_DAY_OF_MONTH_ANCHOR
    }
    candidates = []
    for signal in signals:
        if signal.type in TRAIT_SIGNAL_TYPES:
            structured = {
                key: value for key, value in signal.measurement.items() if key != "predicate"
            }
        elif signal.type == SIG_RECURRENCE:
            structured = dict(signal.measurement)
            day = anchors.get((signal.subject_key, signal.measurement["direction"]))
            if day is not None:
                structured["day_of_month"] = day
        else:
            continue
        structured = {key: value for key, value in structured.items() if value is not None}
        candidates.append(
            Candidate(
                signal,
                FactDraft(
                    fact_key=f"{signal.dimension}#{signal.subject_key}",
                    dimension=str(signal.dimension),
                    subject_key=signal.subject_key,
                    subject_display=signal.subject_display,
                    statement="",
                    structured=structured,
                    support=_support(signal),
                    confidence=signal.confidence,
                    status=FactStatus.PROVISIONAL,
                ),
            )
        )
    return candidates


def _support(signal: Signal) -> dict[str, object]:
    measurement = signal.measurement
    first = measurement.get("first_seen") or (
        signal.evidence[0].posted_at.isoformat() if signal.evidence else None
    )
    last = measurement.get("last_seen") or (
        signal.evidence[-1].posted_at.isoformat() if signal.evidence else None
    )
    return {
        "occurrence_count": int(measurement.get("occurrences") or len(signal.evidence)),
        "first_observed": first,
        "last_observed": last,
        "last_confirmed_at": last,
        "consecutive_misses": 0,
        "confirmation_count": 1,
        "transaction_ids": signal.transaction_ids[-MAX_EVIDENCE:],
        "transactions": evidence_entries(signal.evidence),
    }


def evidence_entries(txns: tuple[Txn, ...] | list[Txn]) -> list[dict[str, object]]:
    newest = sorted(txns, key=lambda txn: txn.posted_at, reverse=True)[:MAX_EVIDENCE]
    return [
        {
            "date": txn.posted_at.isoformat(),
            "description": txn.description[:MAX_EVIDENCE_DESCRIPTION],
            "amount": txn.amount,
            "type": "expense" if txn.is_debit else "income",
        }
        for txn in newest
    ]


def _meets_thresholds(candidate: Candidate) -> bool:
    support, confidence = candidate.draft.support, candidate.draft.confidence
    if candidate.is_trait:
        is_single_observation_trait = candidate.signal.type in SINGLE_OBSERVATION_TRAIT_TYPES
        if candidate.signal.type == SIG_TRAIT_BRAND_SWITCH or is_single_observation_trait:
            return confidence >= TRAIT_PROMOTION_MIN_CONFIDENCE
        return (
            int(support["occurrence_count"]) >= TRAIT_PROMOTION_MIN_OBSERVATIONS
            and confidence >= TRAIT_PROMOTION_MIN_CONFIDENCE
        )
    cadence = str(candidate.draft.structured.get("cadence"))
    first, last = support.get("first_observed"), support.get("last_observed")
    span = (date.fromisoformat(str(last)) - date.fromisoformat(str(first))).days
    return (
        int(support["occurrence_count"]) >= CADENCE_MIN_OCCURRENCES.get(cadence, 3)
        and span >= CADENCE_MIN_SPAN_DAYS.get(cadence, 60)
        and confidence >= PROMOTION_MIN_CONFIDENCE
    )


def _structured_equal(new: dict[str, object], old: dict[str, object], candidate: Candidate) -> bool:
    has_volatile_measurement = candidate.is_trait and not candidate.is_measured
    ignored = RECOMPUTED_EVERY_RUN | (TRAIT_VOLATILE if has_volatile_measurement else frozenset())
    return all(new.get(key) == old.get(key) for key in (set(new) | set(old)) - ignored)


def _reconcile_facts(
    candidates: list[Candidate], stored: dict[str, FinancialFact], mode: GenerationMode
) -> list[FactWrite]:
    writes = []
    for candidate in candidates:
        draft = candidate.draft
        prior = stored.get(draft.fact_key)
        if prior is None:
            outright = mode is GenerationMode.BACKFILL and _meets_thresholds(candidate)
            status = FactStatus.ACTIVE if outright else FactStatus.PROVISIONAL
            writes.append(
                FactWrite(draft.model_copy(update={"status": status}), candidate.signal, True, True)
            )
            continue
        if prior.status is FactStatus.RETIRED:
            continue
        support = _merge_support(draft.support, prior.support)
        confirmations = int(support["confirmation_count"])
        promotes = (
            prior.status is FactStatus.PROVISIONAL
            and confirmations >= PROMOTION_MIN_RUNS
            and _meets_thresholds(candidate)
        )
        status = FactStatus.ACTIVE if promotes else prior.status
        if _structured_equal(draft.structured, prior.structured, candidate):
            if promotes:
                update = {"status": status, "support": support, "statement": prior.statement}
                writes.append(
                    FactWrite(draft.model_copy(update=update), candidate.signal, False, False)
                )
            continue
        direction_flipped = not candidate.is_trait and draft.structured.get(
            "direction"
        ) != prior.structured.get("direction")
        if direction_flipped and prior.status is FactStatus.ACTIVE:
            continue
        update = {"status": status, "support": support, "statement": prior.statement}
        writes.append(FactWrite(draft.model_copy(update=update), candidate.signal, False, True))
    return writes


def _merge_support(new: dict[str, object], old: dict[str, object]) -> dict[str, object]:
    merged_ids = list(dict.fromkeys([*new["transaction_ids"], *old.get("transaction_ids", [])]))
    return {
        **new,
        "confirmation_count": int(old.get("confirmation_count") or 0) + 1,
        "transaction_ids": merged_ids[:MAX_EVIDENCE],
        "source_refs": old.get("source_refs", []),
    }


def _drift(
    signals: list[Signal], facts: list[FinancialFact], written: set[str], today: date
) -> tuple[list[FactWrite], list[EventWrite]]:
    """Make each drift outcome durable. The expectation advances on every outcome, so a miss
    means a missed cycle and not a missed day."""
    by_flow = {
        (fact.subject_key, fact.structured.get("direction")): fact
        for fact in facts
        if fact.status in (FactStatus.ACTIVE, FactStatus.WEAKENING)
        and fact.structured.get("cadence")
    }
    fact_writes, event_writes = [], []
    for signal in signals:
        if signal.type != SIG_COMMITMENT_DRIFT:
            continue
        fact = by_flow.get((signal.subject_key, signal.measurement["direction"]))
        if fact is None or fact.fact_key in written:
            continue
        measurement = signal.measurement
        support = dict(fact.support)
        structured = dict(fact.structured)
        confidence, status, transition = fact.confidence, fact.status, None
        if measurement["kind"] == "miss":
            misses = int(measurement["consecutive_misses"])
            support["consecutive_misses"] = misses
            confidence = max(0.0, round(confidence - CONFIDENCE_DECAY_PER_MISS, 4))
            if misses >= MISSES_BEFORE_RETIRED:
                status, transition = FactStatus.RETIRED, "stopped"
            elif misses >= MISSES_BEFORE_WEAKENING:
                status, transition = FactStatus.WEAKENING, "may_have_stopped"
            anchor = date.fromisoformat(str(structured["expected_next"]))
        else:
            support["consecutive_misses"] = 0
            support["confirmation_count"] = int(support.get("confirmation_count") or 0) + 1
            support["last_confirmed_at"] = measurement["occurred_at"]
            if status is FactStatus.WEAKENING:
                status = FactStatus.ACTIVE
            anchor = date.fromisoformat(str(measurement["occurred_at"]))
        structured["expected_next"] = _advance(structured, anchor, today).isoformat()
        draft = FactDraft(
            fact_key=fact.fact_key,
            dimension=fact.dimension,
            subject_key=fact.subject_key,
            subject_display=fact.subject_display,
            statement=fact.statement,
            structured=structured,
            support=support,
            confidence=confidence,
            status=status,
        )
        fact_writes.append(FactWrite(draft, None, False, False))
        if transition:
            event_writes.append(_transition_event(fact, signal, transition, today))
    return fact_writes, event_writes


def _advance(structured: dict[str, object], anchor: date, today: date) -> date:
    """The first expected date still ahead of today, in whole cycles from the anchor."""
    cadence = Cadence(str(structured["cadence"]))
    gap = float(structured.get("gap_days_median") or 30)
    cycles = 1
    while (expected := next_occurrence(anchor, cadence, gap, cycles)) <= today:
        cycles += 1
    return expected


def _superseded_by_switch(
    candidates: list[Candidate], stored: dict[str, FinancialFact], written: set[str]
) -> list[FactWrite]:
    """A brand switch flips the affinity and also retires the old commitment."""
    writes = []
    for candidate in candidates:
        if candidate.signal.type != SIG_TRAIT_BRAND_SWITCH:
            continue
        fact_key = f"{DIM_COMMITMENT}#{candidate.signal.measurement['merchant_key']}"
        prior = stored.get(fact_key)
        if prior is None or fact_key in written or prior.status is FactStatus.RETIRED:
            continue
        draft = FactDraft.model_validate(
            {**prior.model_dump(include=set(FactDraft.model_fields)), "status": FactStatus.RETIRED},
            strict=False,
        )
        writes.append(FactWrite(draft, None, False, False))
    return writes


def _retired_measured_traits(
    candidates: list[Candidate], stored: dict[str, FinancialFact], written: set[str]
) -> list[FactWrite]:
    """A usage or card charge with no row left in the window is history, not a memory."""
    measured_now = {candidate.draft.fact_key for candidate in candidates}
    writes = []
    for prior in stored.values():
        is_stale = (
            prior.dimension in MEASURED_DIMENSIONS
            and prior.status is not FactStatus.RETIRED
            and prior.fact_key not in measured_now
            and prior.fact_key not in written
        )
        if not is_stale:
            continue
        draft = FactDraft.model_validate(
            {**prior.model_dump(include=set(FactDraft.model_fields)), "status": FactStatus.RETIRED},
            strict=False,
        )
        writes.append(FactWrite(draft, None, False, False))
    return writes


# Events ---------------------------------------------------------------------------------


def dedup_key(event_type: str, transaction_ids: list[str], identity_hint: str = "") -> str:
    """An event that proves an absence cites no rows, so it passes an identity hint."""
    basis = ",".join(sorted(transaction_ids)) or identity_hint
    return f"{event_type}#{hashlib.sha256(basis.encode()).hexdigest()[:16]}"


def default_title(signal: Signal) -> str:
    if signal.type in DEFAULT_TITLES:
        return DEFAULT_TITLES[signal.type]
    subject = signal.subject_display
    return {
        SIG_INCOME_EVENT: f"Abono destacado de {subject}",
        SIG_ACQUISITION: f"Compra grande en {subject}",
        SIG_SPEND_ANOMALY: f"Gasto inusual en {subject}",
    }.get(signal.type, f"Movimiento en {subject}")


def _signal_events(signals: list[Signal]) -> list[EventWrite]:
    writes = []
    for signal in signals:
        event_type = EVENT_TYPE_BY_SIGNAL.get(signal.type)
        if event_type is None:
            continue
        measurement = signal.measurement
        writes.append(
            EventWrite(
                EventDraft(
                    dedup_key=dedup_key(event_type, signal.transaction_ids),
                    event_type=event_type,
                    life_domain=str(measurement.get("life_domain") or "money"),
                    title=default_title(signal),
                    narrative="",
                    importance=0.5,
                    certainty=Certainty(str(measurement.get("certainty") or "confirmed")),
                    occurred_at=date.fromisoformat(str(measurement["occurred_at"])),
                    evidence=_event_evidence(signal),
                    structured=measurement,
                ),
                signal,
            )
        )
    return writes


def _event_evidence(signal: Signal) -> dict[str, object]:
    return {
        "signal_id": signal.signal_id,
        "transaction_ids": signal.transaction_ids[-MAX_EVIDENCE:],
        "transactions": evidence_entries(signal.evidence),
    }


def _started_events(fact_writes: list[FactWrite]) -> list[EventWrite]:
    """Only a daily run sees a start. A backfill sees a five-year-old plan as new."""
    writes = []
    for write in fact_writes:
        signal = write.signal
        if not write.is_new or signal is None or signal.type != SIG_RECURRENCE:
            continue
        structured = write.draft.structured
        subject, cadence = write.draft.subject_display, cadence_label(structured["cadence"])
        is_credit = structured.get("direction") == "credit"
        title = (
            f"Empezó un ingreso {cadence} de {subject}"
            if is_credit
            else f"Empezó un cargo {cadence} de {subject}"
        )
        writes.append(
            EventWrite(
                EventDraft(
                    dedup_key=dedup_key(EVT_COMMITMENT_CHANGE, signal.transaction_ids),
                    event_type=EVT_COMMITMENT_CHANGE,
                    life_domain="money",
                    title=title,
                    narrative=f"Empezó un flujo {cadence} nuevo con {subject}.",
                    importance=IMPORTANCE_STARTED,
                    certainty=Certainty.CONFIRMED,
                    occurred_at=date.fromisoformat(str(structured["first_seen"])),
                    evidence=_event_evidence(signal),
                    structured=structured,
                ),
                None,
            )
        )
    return writes


def _transition_event(
    fact: FinancialFact, signal: Signal, transition: str, today: date
) -> EventWrite:
    subject = fact.subject_display
    titles = {
        "stopped": f"Se detuvo el cargo recurrente de {subject}",
        "may_have_stopped": f"Puede que se haya detenido el cargo recurrente de {subject}",
    }
    return EventWrite(
        EventDraft(
            dedup_key=dedup_key(EVT_COMMITMENT_CHANGE, [], f"{fact.fact_key}#{transition}"),
            event_type=EVT_COMMITMENT_CHANGE,
            life_domain="money",
            title=titles[transition],
            narrative=TRANSITION_NARRATIVES[transition].format(subject=subject),
            importance=IMPORTANCE_STOPPED if transition == "stopped" else IMPORTANCE_CHANGED,
            certainty=Certainty.CONFIRMED,
            occurred_at=today,
            evidence={"signal_id": signal.signal_id, "transaction_ids": []},
            structured={"kind": transition, **signal.measurement},
        ),
        None,
    )


def _jaccard(first: list[str], second: list[str]) -> float:
    a, b = set(first), set(second)
    return len(a & b) / len(a | b) if a and b else 0.0


def _dedup_events(writes: list[EventWrite], stored: list[FinancialEvent]) -> list[EventWrite]:
    known = {event.dedup_key for event in stored}
    clusters = [event for event in stored if event.event_type in CLUSTER_EVENT_TYPES]
    fresh: list[EventWrite] = []
    for write in writes:
        draft = write.draft
        if draft.dedup_key in known:
            continue
        ids = list(draft.evidence.get("transaction_ids", []))
        overlaps = draft.event_type in CLUSTER_EVENT_TYPES and any(
            event.event_type == draft.event_type
            and _jaccard(ids, list(event.evidence.get("transaction_ids", [])))
            >= CLUSTER_MERGE_JACCARD
            for event in clusters
        )
        if overlaps:
            continue
        known.add(draft.dedup_key)
        fresh.append(write)
    return fresh


def _link_evidence(result: Reconciliation) -> None:
    """Each written fact cites the new events that share its signal or its rows."""
    for index, write in enumerate(result.facts):
        signal_id = write.signal.signal_id if write.signal else None
        rows = set(write.draft.support.get("transaction_ids", []))
        refs = [
            event.draft.dedup_key
            for event in result.events
            if (signal_id and event.draft.evidence.get("signal_id") == signal_id)
            or rows & set(event.draft.evidence.get("transaction_ids", []))
        ]
        if refs:
            prior_refs = list(write.draft.support.get("source_refs", []))
            support = {
                **write.draft.support,
                "source_refs": list(dict.fromkeys([*prior_refs, *refs]))[:MAX_EVIDENCE],
            }
            result.facts[index].draft = write.draft.model_copy(update={"support": support})
