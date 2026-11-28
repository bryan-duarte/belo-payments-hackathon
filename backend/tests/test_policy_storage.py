from decimal import Decimal
from uuid import uuid4

from contracts.money import Currency
from contracts.policy import DEFAULT_POLICY, CounterpartyLimit, RiskSettings
from core.db import Pools
from modules.policy import PolicyRepository, PolicyService
from tests.event_recorder import EventRecorder


async def test_updates_create_new_versions(pools: Pools) -> None:
    policy = PolicyService(PolicyRepository(pools.product.sessionmaker), EventRecorder().client)
    owner_id = uuid4()
    default = await policy.active(owner_id)
    raised_limits = DEFAULT_POLICY.model_copy(
        update={"blocked_counterparties": frozenset({"  Shady   Shop "})}
    )
    second = await policy.update(owner_id, raised_limits)
    third = await policy.update(owner_id, DEFAULT_POLICY)
    active = await policy.active(owner_id)
    assert (default.version, second.version, third.version) == (1, 2, 3)
    assert active.version == 3
    assert second.blocked_counterparties == frozenset({"shady shop"})
    assert active.limits == DEFAULT_POLICY.limits
    assert active.limits[next(iter(active.limits))].auto_approve_max > Decimal("0")


async def test_risk_settings_and_counterparty_limits_round_trip(pools: Pools) -> None:
    policy = PolicyService(PolicyRepository(pools.product.sessionmaker), EventRecorder().client)
    owner_id = uuid4()
    default = await policy.active(owner_id)
    update = DEFAULT_POLICY.model_copy(
        update={
            "risk": RiskSettings(
                review_threshold=Decimal("0.4"), min_agent_confidence=Decimal("0.9")
            ),
            "counterparty_limits": (
                CounterpartyLimit(
                    counterparty="Netflix", currency=Currency.USD, max_amount=Decimal("20")
                ),
            ),
        }
    )
    saved = await policy.update(owner_id, update)
    active = await policy.active(owner_id)
    assert default.risk == RiskSettings()
    assert active == saved
    assert active.risk.review_threshold == Decimal("0.40")
    assert active.counterparty_limits[0].max_amount == Decimal("20.000000")
