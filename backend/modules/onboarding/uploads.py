"""Statement uploads after onboarding: the Cartolas page sends PDFs for several banks at once."""

from uuid import UUID, uuid4

from pydantic import SecretStr

from contracts.financial_memory import GenerationMode
from contracts.statements import (
    StatementStatus,
    StatementUpload,
    StatementUploadReceipt,
    StatementView,
)
from core.logging_config import get_logger
from modules.onboarding.dependencies import OnboardingDependencies
from modules.onboarding.errors import OnboardingStepError

logger = get_logger(__name__)


class StatementUploadService:
    """Stores the PDFs at once, then reads them and refreshes the memories in the background."""

    def __init__(self, deps: OnboardingDependencies) -> None:
        self._deps = deps

    async def upload(
        self, owner_id: UUID, uploads: list[StatementUpload]
    ) -> StatementUploadReceipt:
        if not uploads:
            raise OnboardingStepError("no file to upload")
        statements = self._deps.statements
        bank_names = list(dict.fromkeys(upload.bank_name for upload in uploads))
        await statements.check_upload_limits(owner_id, bank_names, len(uploads))
        await statements.ensure_banks(owner_id, bank_names)
        stored: list[StatementView] = []
        rejected: list[str] = []
        for upload in uploads:
            try:
                view = await statements.store_upload(
                    owner_id,
                    statements.bank_slug(upload.bank_name),
                    upload.content,
                    upload.filename,
                )
            except Exception as error:
                logger.warning(
                    "statement_upload_rejected", owner_id=str(owner_id), error=type(error).__name__
                )
                rejected.append(upload.filename)
                continue
            stored.append(view)
        new_ids = [view.id for view in stored if view.status is StatementStatus.DOWNLOADED]
        self._read_in_background(owner_id, new_ids)
        return StatementUploadReceipt(statements=stored, rejected=rejected)

    async def unlock(
        self, owner_id: UUID, bank_slug: str, password: SecretStr
    ) -> list[StatementView]:
        """A wrong password raises at once; the unlocked PDFs are read in the background."""
        unlocked_ids = await self._deps.statements.save_password(owner_id, bank_slug, password)
        self._read_in_background(owner_id, unlocked_ids)
        unlocked = set(unlocked_ids)
        return [
            view
            for view in await self._deps.statements.list_statements(owner_id)
            if view.id in unlocked
        ]

    def _read_in_background(self, owner_id: UUID, statement_ids: list[UUID]) -> None:
        if not statement_ids:
            return
        self._deps.registry.spawn(
            uuid4(), self._read_and_refresh(owner_id, statement_ids), owner_id=owner_id
        )

    async def _read_and_refresh(self, owner_id: UUID, statement_ids: list[UUID]) -> None:
        views = await self._deps.statements.ingest(owner_id, statement_ids)
        has_new_rows = any(view.status is StatementStatus.EXTRACTED for view in views)
        if not has_new_rows:
            return
        try:
            await self._deps.financial_memory.generate(owner_id, GenerationMode.BACKFILL)
        except Exception:
            logger.exception("memory_backfill_failed", owner_id=str(owner_id))
