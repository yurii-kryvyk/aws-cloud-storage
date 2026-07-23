from datetime import UTC, datetime

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from app.crud.user import get_user_by_email, get_user_by_id
from app.models.user import User


def _refresh_key(user_id: int, jti: str) -> str:
    return f"refresh:{user_id}:{jti}"


async def authenticate_user(db: AsyncSession, email: str, password: str) -> User | None:
    user = await get_user_by_email(db, email)
    if not user or not verify_password(password, user.hashed_password):
        return None
    return user


async def issue_tokens(redis: Redis, user_id: int) -> tuple[str, str]:
    access_token = create_access_token(user_id)
    refresh_token, jti, expire = create_refresh_token(user_id)

    ttl_seconds = int((expire - datetime.now(UTC)).total_seconds())
    await redis.set(_refresh_key(user_id, jti), "valid", ex=ttl_seconds)

    return access_token, refresh_token


async def rotate_refresh_token(
    db: AsyncSession, redis: Redis, refresh_token: str
) -> tuple[str, str] | None:
    """Validates the refresh token against Redis, invalidates the old one, issues a new pair."""
    payload = decode_token(refresh_token)
    if not payload or payload.get("type") != "refresh":
        return None

    user_id = int(payload["sub"])
    jti = payload.get("jti")
    if not jti:
        return None
    key = _refresh_key(user_id, jti)

    exists = await redis.get(key)
    if not exists:
        return None

    user = await get_user_by_id(db, user_id)
    if not user:
        return None

    await redis.delete(key)

    return await issue_tokens(redis, user_id)


async def revoke_refresh_token(redis: Redis, refresh_token: str) -> None:
    payload = decode_token(refresh_token)
    if not payload or payload.get("type") != "refresh":
        return
    user_id = int(payload["sub"])
    jti = payload.get("jti")
    if not jti:
        return
    await redis.delete(_refresh_key(user_id, jti))
