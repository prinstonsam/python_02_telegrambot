from typing import Any

from jose import ExpiredSignatureError, JWTError, jwt

from app.core.config import settings


class JWTValidationError(ValueError):
    pass


def decode_and_validate(token: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALG])
    except ExpiredSignatureError as exc:
        raise JWTValidationError("token expired") from exc
    except JWTError as exc:
        raise JWTValidationError("invalid token") from exc

    if "sub" not in payload:
        raise JWTValidationError("missing sub")
    return payload
