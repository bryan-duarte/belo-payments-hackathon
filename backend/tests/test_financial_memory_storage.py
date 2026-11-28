from datetime import date
from uuid import uuid4

from contracts.financial_memory import (
    Certainty,
    EventDraft,
    FactDraft,
    FactStatus,
    MerchantProfile,
)
from core.db import Pools
from modules.financial_memory.repository import FinancialMemoryRepository


def _fact(statement: str) -> FactDraft:
    return FactDraft(
        fact_key="commitment#netflix",
        dimension="commitment",
        subject_key="netflix",
        subject_display="Netflix",
        statement=statement,
        structured={"cadence": "monthly"},
        support={"occurrence_count": 3},
        confidence=0.8,
        status=FactStatus.ACTIVE,
    )


def _event(dedup_key: str) -> EventDraft:
    return EventDraft(
        dedup_key=dedup_key,
        event_type="acquisition",
        life_domain="money",
        title="Large purchase at Falabella",
        narrative="",
        importance=0.5,
        certainty=Certainty.CONFIRMED,
        occurred_at=date(2026, 11, 1),
        evidence={"transaction_ids": ["a"]},
        structured={},
    )


async def test_fact_upsert_raises_the_version_by_one(pools: Pools) -> None:
    repository = FinancialMemoryRepository(pools.agent.sessionmaker)
    owner_id = uuid4()
    [first] = await repository.upsert_facts(owner_id, [_fact("The user has a Netflix plan")])
    [second] = await repository.upsert_facts(owner_id, [_fact("The user pays Netflix")])
    assert (first.version, second.version) == (1, 2)
    assert first.id == second.id
    assert [fact.statement for fact in await repository.facts(owner_id)] == [
        "The user pays Netflix"
    ]


async def test_event_insert_skips_a_known_dedup_key(pools: Pools) -> None:
    repository = FinancialMemoryRepository(pools.agent.sessionmaker)
    owner_id = uuid4()
    assert await repository.insert_events(owner_id, [_event("a#1"), _event("a#2")]) == 2
    assert await repository.insert_events(owner_id, [_event("a#1")]) == 0
    assert len(await repository.events(owner_id)) == 2


async def test_merchant_cache_never_stores_a_person(pools: Pools) -> None:
    repository = FinancialMemoryRepository(pools.agent.sessionmaker)
    owner_id = uuid4()
    shop, person = f"shop_{uuid4().hex[:8]}", f"person_{uuid4().hex[:8]}"
    await repository.save_merchant_profiles(
        owner_id,
        [
            MerchantProfile(merchant_key=shop, spend_category="groceries", life_domains=("x",)),
            MerchantProfile(merchant_key=person, is_person=True),
        ],
    )
    cached = await repository.merchant_profiles(owner_id, [shop, person])
    assert list(cached) == [shop]
    assert cached[shop].spend_category == "groceries"
    assert cached[shop].life_domains == ("x",)


async def test_merchant_cache_is_private_to_each_owner(pools: Pools) -> None:
    """One user's statement text must not change how a merchant looks to another user."""
    repository = FinancialMemoryRepository(pools.agent.sessionmaker)
    victim, attacker = uuid4(), uuid4()
    key = f"shop_{uuid4().hex[:8]}"
    await repository.save_merchant_profiles(
        attacker,
        [MerchantProfile(merchant_key=key, is_own_transfer=True, brand_display="Poisoned")],
    )
    assert await repository.merchant_profiles(victim, [key]) == {}

    await repository.save_merchant_profiles(
        victim, [MerchantProfile(merchant_key=key, spend_category="groceries")]
    )
    await repository.save_merchant_profiles(
        attacker, [MerchantProfile(merchant_key=key, spend_category="travel")]
    )
    victim_profile = (await repository.merchant_profiles(victim, [key]))[key]
    attacker_profile = (await repository.merchant_profiles(attacker, [key]))[key]
    assert (victim_profile.spend_category, victim_profile.is_own_transfer) == ("groceries", False)
    assert (attacker_profile.brand_display, attacker_profile.is_own_transfer) == ("Poisoned", True)
