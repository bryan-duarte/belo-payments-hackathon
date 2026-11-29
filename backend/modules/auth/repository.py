from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from contracts.auth import UserCredentials
from modules.auth.errors import EmailTakenError, NicknameTakenError
from modules.auth.models import UserRow


class UsersRepository:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def insert(self, email: str, password_hash: str) -> UUID:
        user = UserRow(email=email, password_hash=password_hash)
        async with self._sessionmaker() as session:
            session.add(user)
            try:
                await session.commit()
            except IntegrityError as error:
                raise EmailTakenError from error
            return user.id

    async def insert_nickname_user(self, nickname: str, email: str, password_hash: str) -> UUID:
        user = UserRow(email=email, password_hash=password_hash, nickname=nickname)
        async with self._sessionmaker() as session:
            session.add(user)
            try:
                await session.commit()
            except IntegrityError as error:
                raise NicknameTakenError from error
            return user.id

    async def insert_demo_user(self, email: str, password_hash: str) -> UUID:
        user = UserRow(email=email, password_hash=password_hash, is_demo=True)
        async with self._sessionmaker() as session:
            session.add(user)
            try:
                await session.commit()
            except IntegrityError as error:
                raise EmailTakenError from error
            return user.id

    async def is_demo(self, user_id: UUID) -> bool:
        async with self._sessionmaker() as session:
            flag = await session.scalar(select(UserRow.is_demo).where(UserRow.id == user_id))
            return bool(flag)

    async def get_by_nickname(self, nickname: str) -> UserCredentials | None:
        async with self._sessionmaker() as session:
            result = await session.execute(select(UserRow).where(UserRow.nickname == nickname))
            return _to_credentials(result.scalar_one_or_none())

    async def set_password_hash(self, user_id: UUID, password_hash: str) -> None:
        statement = update(UserRow).where(UserRow.id == user_id).values(password_hash=password_hash)
        async with self._sessionmaker() as session:
            await session.execute(statement)
            await session.commit()

    async def get_by_email(self, email: str) -> UserCredentials | None:
        async with self._sessionmaker() as session:
            result = await session.execute(select(UserRow).where(UserRow.email == email))
            return _to_credentials(result.scalar_one_or_none())

    async def list_ids(self) -> list[UUID]:
        async with self._sessionmaker() as session:
            return list((await session.scalars(select(UserRow.id).order_by(UserRow.id))).all())

    async def get_by_id(self, user_id: UUID) -> UserCredentials | None:
        async with self._sessionmaker() as session:
            result = await session.execute(select(UserRow).where(UserRow.id == user_id))
            return _to_credentials(result.scalar_one_or_none())


def _to_credentials(user: UserRow | None) -> UserCredentials | None:
    if user is None:
        return None
    return UserCredentials(
        user_id=user.id,
        email=user.email,
        password_hash=user.password_hash,
        nickname=user.nickname,
        is_demo=user.is_demo,
    )
