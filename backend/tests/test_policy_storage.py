from decimal import Decimal
from uuid import uuid4

from contracts.policy import DEFAULT_POLICY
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
