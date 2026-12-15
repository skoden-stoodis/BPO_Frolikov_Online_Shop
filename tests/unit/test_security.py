from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from app.config import settings
from app.models import as_aware_utc
from app.security import (
    _create_token,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_hash_is_not_plaintext():
    hashed = hash_password("Secret123")
    assert hashed != "Secret123"
    assert hashed.startswith("$2")


def test_verify_correct_password():
    assert verify_password("Secret123", hash_password("Secret123")) is True


def test_verify_wrong_password():
    assert verify_password("Wrong123", hash_password("Secret123")) is False


def test_hash_is_salted():
    assert hash_password("Secret123") != hash_password("Secret123")


def test_access_token_claims():
    payload = decode_token(create_access_token(5))
    assert payload["sub"] == "5"
    assert payload["type"] == "access"
    assert payload["exp"] > payload["iat"]


def test_refresh_token_claims():
    payload = decode_token(create_refresh_token(7))
    assert payload["sub"] == "7"
    assert payload["type"] == "refresh"


def test_refresh_lives_longer_than_access():
    access = decode_token(create_access_token(1))
    refresh = decode_token(create_refresh_token(1))
    assert refresh["exp"] > access["exp"]


def test_expired_token_rejected():
    token = _create_token("1", timedelta(seconds=-10), "access")
    with pytest.raises(ValueError):
        decode_token(token)


def test_token_signed_with_other_key_rejected():
    payload = {
        "sub": "1",
        "type": "access",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
    }
    token = jwt.encode(payload, "another-secret", algorithm=settings.algorithm)
    with pytest.raises(ValueError):
        decode_token(token)


def test_tampered_signature_rejected():
    header, body, signature = create_access_token(1).split(".")
    with pytest.raises(ValueError):
        decode_token(f"{header}.{body}.{signature[::-1]}")


def test_garbage_token_rejected():
    with pytest.raises(ValueError):
        decode_token("not-a-jwt")


def test_as_aware_utc_adds_timezone_to_naive():
    result = as_aware_utc(datetime(2030, 1, 1, 12, 0, 0))
    assert result.tzinfo == timezone.utc


def test_as_aware_utc_keeps_aware_value():
    value = datetime(2030, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    assert as_aware_utc(value) == value
