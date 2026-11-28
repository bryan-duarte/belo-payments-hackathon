from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import delete, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.belo import BeloConnectionStatus, BeloTokens
from modules.belo_gateway.crypto import TokenCipher
from modules.belo_gateway.models import BeloConnectionRow, BeloOAuthClientRow, BeloOAuthStateRow
from modules.belo_gateway.oauth import BeloClientRegistration


@dataclass(frozen=True)
class PendingConnect:
    owner_id: UUID
    issuer: str
    client_id: str
    code_verifier: str
    created_at: datetime


@dataclass(frozen=True)
class StoredConnection:
    owner_id: UUID
    issuer: str
    client_id: str
    tokens: BeloTokens
    status: BeloConnectionStatus
    connected_at: datetime


class BeloConnectionsRepository:
    """Per-user Belo OAuth state. Every secret column is Fernet-encrypted."""

    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession], cipher: TokenCipher) -> None:
        self._sessionmaker = sessionmaker
        self._cipher = cipher

    async def get_client(self, issuer: str) -> BeloClientRegistration | None:
        async with self._sessionmaker() as session:
            row = await session.get(BeloOAuthClientRow, issuer)
            if row is None:
                return None
            return BeloClientRegistration(
                client_id=row.client_id,
                client_secret=self._cipher.decrypt_optional(row.client_secret_enc),
                token_endpoint_auth_method=row.token_endpoint_auth_method,
                redirect_uri=row.redirect_uri,
            )

    async def save_client(self, issuer: str, client: BeloClientRegistration) -> None:
        values = {
            "redirect_uri": client.redirect_uri,
            "client_id": client.client_id,
            "client_secret_enc": self._cipher.encrypt_optional(client.client_secret),
            "token_endpoint_auth_method": client.token_endpoint_auth_method,
            "registered_at": datetime.now(UTC),
        }
        statement = insert(BeloOAuthClientRow).values(issuer=issuer, **values)
        statement = statement.on_conflict_do_update(index_elements=["issuer"], set_=values)
        async with self._sessionmaker() as session:
            await session.execute(statement)
            await session.commit()

    async def add_pending(
        self, state: str, owner_id: UUID, issuer: str, client_id: str, code_verifier: str
    ) -> None:
        row = BeloOAuthStateRow(
            state=state,
            owner_id=owner_id,
            issuer=issuer,
            client_id=client_id,
            code_verifier_enc=self._cipher.encrypt(code_verifier),
            created_at=datetime.now(UTC),
        )
        async with self._sessionmaker() as session:
            session.add(row)
            await session.commit()

    async def pop_pending(self, state: str) -> PendingConnect | None:
        statement = (
            delete(BeloOAuthStateRow)
            .where(BeloOAuthStateRow.state == state)
            .returning(BeloOAuthStateRow)
        )
        async with self._sessionmaker() as session:
            row = (await session.execute(statement)).scalar_one_or_none()
            await session.commit()
            if row is None:
                return None
            return PendingConnect(
                owner_id=row.owner_id,
                issuer=row.issuer,
                client_id=row.client_id,
                code_verifier=self._cipher.decrypt(row.code_verifier_enc),
                created_at=row.created_at,
            )

    async def delete_pending_older_than(self, max_age: timedelta) -> int:
        cutoff = datetime.now(UTC) - max_age
        statement = delete(BeloOAuthStateRow).where(BeloOAuthStateRow.created_at < cutoff)
        async with self._sessionmaker() as session:
            result = await session.execute(statement)
            await session.commit()
            return result.rowcount or 0

    async def save_connection(
        self, owner_id: UUID, issuer: str, client_id: str, tokens: BeloTokens
    ) -> None:
        now = datetime.now(UTC)
        values = {
            "issuer": issuer,
            "client_id": client_id,
            "access_token_enc": self._cipher.encrypt(tokens.access_token),
            "refresh_token_enc": self._cipher.encrypt_optional(tokens.refresh_token),
            "expires_at": tokens.expires_at,
            "scope": " ".join(tokens.scopes),
            "status": BeloConnectionStatus.CONNECTED.value,
            "connected_at": now,
            "updated_at": now,
        }
        statement = insert(BeloConnectionRow).values(owner_id=owner_id, **values)
        statement = statement.on_conflict_do_update(index_elements=["owner_id"], set_=values)
        async with self._sessionmaker() as session:
            await session.execute(statement)
            await session.commit()

    async def update_tokens(self, owner_id: UUID, tokens: BeloTokens) -> None:
        values = {
            "access_token_enc": self._cipher.encrypt(tokens.access_token),
            "refresh_token_enc": self._cipher.encrypt_optional(tokens.refresh_token),
            "expires_at": tokens.expires_at,
            "status": BeloConnectionStatus.CONNECTED.value,
        }
        if tokens.scopes:
            values["scope"] = " ".join(tokens.scopes)
        await self._update(owner_id, values)

    async def mark_needs_reconnect(self, owner_id: UUID) -> None:
        await self._update(owner_id, {"status": BeloConnectionStatus.NEEDS_RECONNECT.value})

    async def get_connection(self, owner_id: UUID) -> StoredConnection | None:
        async with self._sessionmaker() as session:
            row = await session.get(BeloConnectionRow, owner_id)
            if row is None:
                return None
            return StoredConnection(
                owner_id=row.owner_id,
                issuer=row.issuer,
                client_id=row.client_id,
                tokens=BeloTokens(
                    access_token=self._cipher.decrypt(row.access_token_enc),
                    refresh_token=self._cipher.decrypt_optional(row.refresh_token_enc),
                    expires_at=row.expires_at,
                    scopes=row.scope.split(),
                ),
                status=BeloConnectionStatus(row.status),
                connected_at=row.connected_at,
            )

    async def delete_connection(self, owner_id: UUID) -> None:
        async with self._sessionmaker() as session:
            await session.execute(
                delete(BeloConnectionRow).where(BeloConnectionRow.owner_id == owner_id)
            )
            await session.commit()

    async def _update(self, owner_id: UUID, values: dict[str, object]) -> None:
        statement = (
            update(BeloConnectionRow).where(BeloConnectionRow.owner_id == owner_id).values(**values)
        )
        async with self._sessionmaker() as session:
            await session.execute(statement)
            await session.commit()
