from sqlalchemy.exc import IntegrityError

from app.core.exceptions import (
    InvalidCredentialsError,
    UserAlreadyExistsError,
    UserNotFoundError,
)
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import User
from app.repositories.users import UsersRepository


class AuthUseCase:
    def __init__(self, users: UsersRepository) -> None:
        self._users = users

    async def register(self, email: str, password: str, role: str = "user") -> User:
        if await self._users.get_by_email(email) is not None:
            raise UserAlreadyExistsError()
        try:
            return await self._users.create(
                email=email,
                password_hash=hash_password(password),
                role=role,
            )
        except IntegrityError as exc:
            raise UserAlreadyExistsError() from exc

    async def login(self, email: str, password: str) -> str:
        user = await self._users.get_by_email(email)
        if user is None or not verify_password(password, user.password_hash):
            raise InvalidCredentialsError()
        return create_access_token(sub=str(user.id), role=user.role)

    async def me(self, user_id: int) -> User:
        user = await self._users.get_by_id(user_id)
        if user is None:
            raise UserNotFoundError()
        return user
