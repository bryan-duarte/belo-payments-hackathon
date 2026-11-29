from datetime import UTC, date, datetime
from uuid import uuid4

from clients.prompts import PromptsClient
from contracts.financial_memory import (
    EventTitleDraft,
    EventTitleDrafts,
    FactStatementDraft,
    FactStatementDrafts,
    FactStatus,
    FinancialFact,
    GenerationMode,
    MerchantProfile,
)
from modules.financial_memory.interpret import Interpreter, scrub_numerals
from modules.financial_memory.normalize import build_txns
from modules.financial_memory.reconcile import reconcile
from modules.financial_memory.service import default_statement
from modules.financial_memory.signals import detect_signals
from modules.prompts import PROMPTS, PromptsService
from tests.financial_fixtures import row

TODAY = date(2026, 11, 20)
NETFLIX = MerchantProfile.model_validate(
    {
        "merchant_key": "netflix_com",
        "commitment_kind": "subscription",
        "spend_category": "streaming",
    },
    strict=False,
)


def _netflix_signals(months: tuple[int, ...], facts: list[FinancialFact], today: date = TODAY):
    rows = [row("NETFLIX.COM", 7990, date(2026, month, 3)) for month in months]
    profiles = {"netflix_com": NETFLIX}
    return detect_signals(build_txns(rows, profiles), profiles, facts, today)


def _stored(draft) -> FinancialFact:
    return FinancialFact.model_validate(
        {**draft.model_dump(), "id": uuid4(), "version": 1, "updated_at": datetime.now(UTC)}
    )


def test_backfill_asserts_a_strong_pattern_and_a_rerun_changes_nothing() -> None:
    signals = _netflix_signals((8, 9, 10, 11), [])
    first = reconcile(signals, [], [], GenerationMode.BACKFILL, TODAY)
    [commitment] = [w for w in first.facts if w.draft.dimension == "commitment"]
    assert commitment.is_new and commitment.draft.status is FactStatus.ACTIVE
    stored = [_stored(write.draft) for write in first.facts]
    again = reconcile(
        _netflix_signals((8, 9, 10, 11), stored), stored, [], GenerationMode.DAILY, TODAY
    )
    assert again.facts == []
    assert again.events == []


def test_three_missed_cycles_retire_a_commitment() -> None:
    signals = _netflix_signals((8, 9, 10, 11), [])
    facts = [
        _stored(w.draft) for w in reconcile(signals, [], [], GenerationMode.BACKFILL, TODAY).facts
    ]
    statuses = []
    for today in (date(2026, 12, 20), date(2027, 1, 20), date(2027, 2, 20)):
        result = reconcile(
            _netflix_signals((8, 9, 10, 11), facts, today), facts, [], GenerationMode.DAILY, today
        )
        [drift] = [w for w in result.facts if w.draft.dimension == "commitment"]
        facts = [_stored(drift.draft) if f.fact_key == drift.draft.fact_key else f for f in facts]
        statuses.append(drift.draft.status)
    assert statuses == [FactStatus.ACTIVE, FactStatus.WEAKENING, FactStatus.RETIRED]


def test_scrub_removes_invented_numbers_only() -> None:
    assert scrub_numerals("The user pays 7.990 for Netflix, not 15.000", [7990.0]) == (
        "The user pays 7.990 for Netflix, not"
    )


class _ScriptedLlm:
    def __init__(self, answer) -> None:
        self.answer = answer

    async def extract(self, model_kind, system, user_content, schema):
        return self.answer


async def test_interpreter_drops_unknown_ids_and_needs_the_prefix() -> None:
    [signal] = [s for s in _netflix_signals((8, 9, 10), []) if s.type == "recurrence"]
    answer = FactStatementDrafts(
        statements=[
            FactStatementDraft(
                signal_id=signal.signal_id, statement="El usuario paga Netflix todos los meses"
            ),
            FactStatementDraft(signal_id="sig_invented", statement="El usuario es rico"),
        ]
    )
    prompts = PromptsClient(PromptsService(PROMPTS))
    statements = await Interpreter(_ScriptedLlm(answer), prompts).statements([signal])
    assert statements == {signal.signal_id: "El usuario paga Netflix todos los meses"}
    no_prefix = FactStatementDrafts(
        statements=[FactStatementDraft(signal_id=signal.signal_id, statement="Pays Netflix")]
    )
    assert await Interpreter(_ScriptedLlm(no_prefix), prompts).statements([signal]) == {}
    titles = EventTitleDrafts(events=[EventTitleDraft(signal_id="x", title="Nope")])
    assert await Interpreter(_ScriptedLlm(titles), prompts).titles([signal]) == {}


def test_a_fact_the_model_did_not_word_reads_in_spanish() -> None:
    signals = _netflix_signals((8, 9, 10, 11), [])
    plan = reconcile(signals, [], [], GenerationMode.BACKFILL, TODAY)
    [commitment] = [w for w in plan.facts if w.draft.dimension == "commitment"]

    statement = default_statement(commitment)

    assert statement == "El usuario tiene un cargo mensual de Netflix.com"
