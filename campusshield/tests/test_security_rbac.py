"""Dekhbal.ai — Authentication, RBAC & JWT Unit Tests (Phase 18)"""

import time

from campusshield.security import (
    AuthenticatedUser,
    Role,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hashing_and_verification():
    pw = "CampusShield@2026"
    h1 = hash_password(pw)
    h2 = hash_password(pw)
    # র‍্যান্ডম সল্ট থাকার কারণে একই পাসওয়ার্ডে দুটি আলাদা হ্যাশ তৈরি হবে
    assert h1 != h2
    assert h1.startswith("pbkdf2_sha256$")
    assert verify_password(pw, h1) is True
    assert verify_password(pw, h2) is True
    assert verify_password("wrong_pass", h1) is False
    assert verify_password("", h1) is False


def test_jwt_create_and_verify():
    token, exp_ts = create_access_token(
        user_id="usr_001",
        username="admin",
        role="admin",
        full_name="System Admin",
        expires_minutes=60,
        secret_key="unit-test-secret",
    )
    assert exp_ts > time.time()
    payload = decode_access_token(token, secret_key="unit-test-secret")
    assert payload["sub"] == "usr_001"
    assert payload["username"] == "admin"
    assert payload["role"] == "admin"

    # ভুল সিক্রেট কী দিয়ে ডিকোড করতে চাইলে ব্যর্থ হবে
    try:
        decode_access_token(token, secret_key="wrong-secret")
        assert False, "Expected ValueError on tampered signature"
    except ValueError:
        pass

    # মেয়াদোত্তীর্ণ টোকেন ব্যর্থ হবে
    expired_tok, _ = create_access_token(
        user_id="usr_002",
        username="viewer",
        role="viewer",
        expires_minutes=-1,
        secret_key="unit-test-secret",
    )
    try:
        decode_access_token(expired_tok, secret_key="unit-test-secret")
        assert False, "Expected ValueError on expired token"
    except ValueError:
        pass


def test_rbac_role_permissions():
    admin = AuthenticatedUser(user_id="1", username="a", full_name="A", role=Role.ADMIN.value)
    operator = AuthenticatedUser(user_id="2", username="o", full_name="O", role=Role.OPERATOR.value)
    auditor = AuthenticatedUser(user_id="3", username="au", full_name="Au", role=Role.AUDITOR.value)
    viewer = AuthenticatedUser(user_id="4", username="v", full_name="V", role=Role.VIEWER.value)

    assert admin.has_permission("users:write") is True
    assert admin.has_permission("zones:write") is True

    assert operator.has_permission("incidents:write") is True
    assert operator.has_permission("alerts:write") is False
    assert operator.has_permission("users:write") is False

    assert auditor.has_permission("audit:read") is True
    assert auditor.has_permission("export:read") is True
    assert auditor.has_permission("incidents:write") is False

    assert viewer.has_permission("monitoring:read") is True
    assert viewer.has_permission("incidents:write") is False
    assert viewer.has_permission("audit:read") is False
