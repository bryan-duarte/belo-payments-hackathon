from datetime import UTC, datetime
from uuid import uuid4

import pytest

from contracts.agent import RunPurpose, RunStatus, RunView
from modules.inbox.service import _run_item


def _run(purpose: RunPurpose, status: RunStatus, offers_found: int | None) -> RunView:
    return RunView(
        id=uuid4(),
        instruction="Promos para Rappi",
        status=status,
        summary="Encontré dos promos.",
        limit_hit=None,
        operation_id=None,
        created_at=datetime.now(UTC),
        purpose=purpose,
        offers_found=offers_found,
    )


@pytest.mark.parametrize(
    ("purpose", "status", "stored", "shown"),
    [
        (RunPurpose.RESEARCH, RunStatus.COMPLETED, 2, 2),
        (RunPurpose.RESEARCH, RunStatus.COMPLETED, 0, 0),
        (RunPurpose.RESEARCH, RunStatus.COMPLETED, None, 0),
        (RunPurpose.RESEARCH, RunStatus.RUNNING, None, None),
        (RunPurpose.RESEARCH, RunStatus.FAILED, None, None),
        (RunPurpose.CHAT, RunStatus.COMPLETED, None, None),
    ],
)
def test_only_a_finished_research_run_reports_its_offers(
    purpose: RunPurpose, status: RunStatus, stored: int | None, shown: int | None
) -> None:
    assert _run_item(_run(purpose, status, stored), None, None).offers_found == shown
