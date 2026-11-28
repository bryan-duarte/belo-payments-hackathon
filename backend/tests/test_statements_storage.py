from datetime import date
from decimal import Decimal
from uuid import uuid4

from contracts.belo import TransactionDirection
from contracts.money import Currency
from contracts.statements import BankRef, StatementSource, StatementStatus
from core.db import Pools
from modules.statements import StatementsRepository
from modules.statements.banks import resolve
from modules.statements.repository import NewStatement, NewTransaction, StatementHeader

HEADER = StatementHeader(
    card_last4="1234",
    period_start=date(2026, 10, 1),
    period_end=date(2026, 10, 31),
    due_date=date(2026, 11, 15),
    currency=Currency.CLP,
    total_due=Decimal("152990"),
    minimum_due=Decimal("15299"),
)


def _transactions(count: int) -> list[NewTransaction]:
    return [
        NewTransaction(
            posted_at=date(2026, 10, 1 + index % 28),
            description=f"COMERCIO {index}",
            amount=Decimal(1000 + index),
            currency=Currency.CLP,
            direction=TransactionDirection.DEBIT,
            installment=None,
            fingerprint=f"fp-{index}",
        )
        for index in range(count)
    ]


def test_resolve_knows_bci_and_makes_a_generic_bank() -> None:
    assert resolve("BCI").slug == "bci"
    assert resolve("  banco falabella ").slug == "falabella"
    generic = resolve("Banco X")
    assert generic.slug == "banco-x"
    assert generic.display_name == "Banco X"
    assert generic.sender_domains == ()


async def test_a_second_insert_of_the_same_rows_adds_nothing(pools: Pools) -> None:
    repository = StatementsRepository(pools.product.sessionmaker)
    owner_id = uuid4()
    await repository.ensure_banks(owner_id, [BankRef(slug="bci", display_name="BCI")])
    [statement_id] = await repository.add_found(
        [
            NewStatement(
                owner_id=owner_id,
                bank_slug="bci",
                source=StatementSource.GMAIL,
                source_ref="msg-1",
                filename="estado.pdf",
                attachment_id="att-1",
                received_at=None,
            )
        ]
    )
    second_statement_id = await repository.add_downloaded(
        NewStatement(
            owner_id=owner_id,
            bank_slug="bci",
            source=StatementSource.UPLOAD,
            source_ref="upload-1",
            filename="estado-2.pdf",
            attachment_id=None,
            received_at=None,
        ),
        sha256="sha-2",
        pdf_enc="encrypted",
    )
    assert second_statement_id is not None

    first_insert = await repository.save_extraction(
        owner_id, statement_id, HEADER, _transactions(650)
    )
    second_insert = await repository.save_extraction(
        owner_id, second_statement_id, HEADER, _transactions(650)
    )

    assert first_insert == 650
    assert second_insert == 0
    rows = await repository.transactions_since(owner_id, date(2026, 10, 1))
    assert len(rows) == 650
    [view] = await repository.views(owner_id, [statement_id])
    assert view.status == StatementStatus.EXTRACTED
    assert view.transaction_count == 650
    assert view.total_due is not None and view.total_due.amount == Decimal("152990")


async def test_add_found_is_idempotent_per_message_and_file(pools: Pools) -> None:
    repository = StatementsRepository(pools.product.sessionmaker)
    owner_id = uuid4()
    found = NewStatement(
        owner_id=owner_id,
        bank_slug="bci",
        source=StatementSource.GMAIL,
        source_ref="msg-1",
        filename="estado.pdf",
        attachment_id="att-1",
        received_at=None,
    )

    first_ids = await repository.add_found([found])
    second_ids = await repository.add_found([found])

    assert first_ids == second_ids


async def test_duplicate_pdf_bytes_are_not_stored_twice(pools: Pools) -> None:
    repository = StatementsRepository(pools.product.sessionmaker)
    owner_id = uuid4()
    upload = NewStatement(
        owner_id=owner_id,
        bank_slug="bci",
        source=StatementSource.UPLOAD,
        source_ref="upload",
        filename="a.pdf",
        attachment_id=None,
        received_at=None,
    )

    first_id = await repository.add_downloaded(upload, "same-sha", "encrypted")
    second_id = await repository.add_downloaded(upload, "same-sha", "encrypted")

    assert first_id is not None
    assert second_id is None
    assert await repository.id_by_sha256(owner_id, "same-sha") == first_id
