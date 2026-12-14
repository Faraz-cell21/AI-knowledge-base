from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.schemas.auth import TokenResponse, UserRegister


def create_token_response(
    user: User,
    raw_refresh_token: str,
) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(str(user.id)),
        refresh_token=raw_refresh_token,
        expires_in=settings.access_token_expire_minutes * 60,
    )


async def issue_refresh_token(
    session: AsyncSession,
    user: User,
    family_id=None,
) -> tuple[str, RefreshToken]:
    raw_token = create_refresh_token()
    token_hash = hash_refresh_token(raw_token)

    refresh_record = RefreshToken(
        user_id=user.id,
        token_hash=token_hash,
        family_id=family_id or uuid4(),
        expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days),
    )

    session.add(refresh_record)
    await session.flush()

    return raw_token, refresh_record


async def register_user(
    session: AsyncSession,
    data: UserRegister,
) -> User:
    user = User(
        email=str(data.email).lower(),
        hashed_password=hash_password(data.password),
        full_name=data.full_name,
    )

    session.add(user)

    try:
        await session.commit()
        await session.refresh(user)
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc

    return user


async def authenticate_user(
    session: AsyncSession,
    email: str,
    password: str,
) -> User:
    result = await session.execute(select(User).where(User.email == email.lower()))
    user = result.scalar_one_or_none()

    if user is None or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is inactive.",
        )

    return user


async def login_user(
    session: AsyncSession,
    email: str,
    password: str,
) -> TokenResponse:
    user = await authenticate_user(session, email, password)

    raw_token, _ = await issue_refresh_token(session, user)
    await session.commit()

    return create_token_response(user, raw_token)


async def refresh_user_session(
    session: AsyncSession,
    raw_token: str,
) -> TokenResponse:
    token_hash = hash_refresh_token(raw_token)

    result = await session.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash).with_for_update()
    )
    stored_token = result.scalar_one_or_none()

    if stored_token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        )

    now = datetime.now(UTC)

    # Reuse of a previously rotated token revokes its entire family.
    if stored_token.revoked_at is not None:
        await session.execute(
            update(RefreshToken)
            .where(
                RefreshToken.family_id == stored_token.family_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        await session.commit()

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token reuse detected. Please log in again.",
        )

    expires_at = stored_token.expires_at

    # SQLite can return naive datetimes; PostgreSQL returns aware datetimes.
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)

    if expires_at <= now:
        stored_token.revoked_at = now
        await session.commit()

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired. Please log in again.",
        )

    user_result = await session.execute(select(User).where(User.id == stored_token.user_id))
    user = user_result.scalar_one_or_none()

    if user is None or not user.is_active:
        stored_token.revoked_at = now
        await session.commit()

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="This account is unavailable.",
        )

    new_raw_token, new_record = await issue_refresh_token(
        session,
        user,
        family_id=stored_token.family_id,
    )

    stored_token.revoked_at = now
    stored_token.replaced_by_token_hash = new_record.token_hash

    await session.commit()

    return create_token_response(user, new_raw_token)


async def revoke_refresh_token(
    session: AsyncSession,
    raw_token: str,
) -> None:
    token_hash = hash_refresh_token(raw_token)

    result = await session.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash).with_for_update()
    )
    stored_token = result.scalar_one_or_none()

    if stored_token is not None and stored_token.revoked_at is None:
        stored_token.revoked_at = datetime.now(UTC)
        await session.commit()
