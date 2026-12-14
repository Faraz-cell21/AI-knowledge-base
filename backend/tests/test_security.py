from datetime import timedelta

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)


def test_password_hashing_and_verification() -> None:
    password = "StrongPassword123!"

    hashed_password = hash_password(password)

    assert hashed_password != password
    assert verify_password(password, hashed_password)
    assert not verify_password("WrongPassword123!", hashed_password)


def test_password_hashes_are_salted() -> None:
    password = "StrongPassword123!"

    first_hash = hash_password(password)
    second_hash = hash_password(password)

    assert first_hash != second_hash
    assert verify_password(password, first_hash)
    assert verify_password(password, second_hash)


def test_access_token_creation_and_decoding() -> None:
    token = create_access_token(subject="test-user-id")

    payload = decode_access_token(token)

    assert payload is not None
    assert payload["sub"] == "test-user-id"
    assert payload["type"] == "access"


def test_expired_access_token_is_rejected() -> None:
    token = create_access_token(
        subject="test-user-id",
        expires_delta=timedelta(seconds=-1),
    )

    assert decode_access_token(token) is None


def test_invalid_access_token_is_rejected() -> None:
    assert decode_access_token("invalid.token.value") is None


def test_refresh_token_generation_and_hashing() -> None:
    first_token = create_refresh_token()
    second_token = create_refresh_token()

    assert first_token != second_token
    assert len(first_token) > 50

    first_hash = hash_refresh_token(first_token)

    assert first_hash != first_token
    assert first_hash == hash_refresh_token(first_token)
    assert first_hash != hash_refresh_token(second_token)
