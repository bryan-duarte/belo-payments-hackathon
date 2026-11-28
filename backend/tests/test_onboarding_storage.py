from uuid import uuid4

from contracts.onboarding import (
    GmailConnectForm,
    OnboardingBank,
    OnboardingStatus,
    OnboardingStep,
)
from core.db import Pools
from modules.onboarding import OnboardingRepository


async def test_append_message_returns_increasing_seq_values(pools: Pools) -> None:
    repository = OnboardingRepository(pools.product.sessionmaker)
    owner_id = uuid4()
    first = await repository.append_message(owner_id, "agent", "text", text="Hola")
    second = await repository.append_message(owner_id, "agent", "form", form=GmailConnectForm())
    assert second.seq > first.seq
    assert second.form_id is not None and isinstance(second.form, GmailConnectForm)
    assert [message.seq for message in await repository.messages(owner_id, first.seq)] == [
        second.seq
    ]


async def test_a_form_is_answered_only_once(pools: Pools) -> None:
    repository = OnboardingRepository(pools.product.sessionmaker)
    owner_id = uuid4()
    form = await repository.append_message(owner_id, "agent", "form", form=GmailConnectForm())
    assert form.form_id is not None
    assert (await repository.open_form(owner_id)) == form
    assert await repository.mark_answered(owner_id, form.form_id) is True
    assert await repository.mark_answered(owner_id, form.form_id) is False
    assert await repository.open_form(owner_id) is None


async def test_the_session_is_created_once_and_completes_at_done(pools: Pools) -> None:
    repository = OnboardingRepository(pools.product.sessionmaker)
    owner_id = uuid4()
    assert await repository.create_session(owner_id) is True
    assert await repository.create_session(owner_id) is False
    banks = [OnboardingBank(slug="bci", display_name="BCI")]
    await repository.move(owner_id, OnboardingStep.BANKS, banks=banks)
    session = await repository.get_session(owner_id)
    assert session is not None and session.banks == banks
    assert owner_id in await repository.stalled_owners()
    await repository.move(owner_id, OnboardingStep.DONE)
    done = await repository.get_session(owner_id)
    assert done is not None
    assert done.status is OnboardingStatus.COMPLETED and done.completed_at is not None
    assert owner_id not in await repository.stalled_owners()
