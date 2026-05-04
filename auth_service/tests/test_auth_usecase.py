import pytest
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import UserAlreadyExistsError
from app.usecases.auth import AuthUseCase


class RaceConditionRepo:
    async def get_by_email(self, email: str):
        return None

    async def create(self, *, email: str, password_hash: str, role: str = "user"):
        raise IntegrityError("insert into users", {}, Exception("unique email"))


@pytest.mark.asyncio
async def test_register_maps_unique_constraint_race_to_409_error():
    uc = AuthUseCase(RaceConditionRepo())

    with pytest.raises(UserAlreadyExistsError):
        await uc.register("duplicate@example.com", "qwerty1")
