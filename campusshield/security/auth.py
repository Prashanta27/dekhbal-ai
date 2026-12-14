"""Dekhbal.ai — Authentication, RBAC & JWT Security Engine (Phase 18)

Features:
  - NIST-aligned PBKDF2-HMAC-SHA256 password hashing with random 16-byte salt
  - Stateless HS256 JWT token signing & constant-time signature verification
  - Role-Based Access Control (RBAC): admin, operator, auditor, viewer
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from campusshield.config.settings import settings


class Role(str, Enum):
    """সিস্টেম ব্যবহারকারীর রোল (Privacy & Security Policy 4)"""
    ADMIN = "admin"
    OPERATOR = "operator"
    AUDITOR = "auditor"
    VIEWER = "viewer"


ROLE_PERMISSIONS: dict[str, list[str]] = {
    Role.ADMIN.value: ["*"],
    Role.OPERATOR.value: [
        "monitoring:read",
        "incidents:read",
        "incidents:write",
        "reports:read",
        "reports:generate",
        "analytics:read",
        "alerts:read",
    ],
    Role.AUDITOR.value: [
        "monitoring:read",
        "incidents:read",
        "reports:read",
        "analytics:read",
        "audit:read",
        "export:read",
        "alerts:read",
    ],
    Role.VIEWER.value: [
        "monitoring:read",
        "incidents:read",
        "reports:read",
        "analytics:read",
    ],
}


def get_permissions_for_role(role: str) -> list[str]:
    """নির্দিষ্ট রোলের অনুমোদিত পারমিশন তালিকা"""
    return list(ROLE_PERMISSIONS.get((role or "").lower(), ROLE_PERMISSIONS[Role.VIEWER.value]))


def hash_password(password: str, salt: str | None = None, iterations: int = 120_000) -> str:
    """PBKDF2-HMAC-SHA256 দিয়ে নিরাপদ পাসওয়ার্ড হ্যাশ তৈরি করো"""
    if not password:
        raise ValueError("পাসওয়ার্ড খালি হতে পারবে না")
    salt_hex = salt or os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_hex.encode("utf-8"),
        iterations,
    )
    return f"pbkdf2_sha256${iterations}${salt_hex}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """কনস্ট্যান্ট-টাইম পাসওয়ার্ড যাচাই"""
    if not password or not stored_hash:
        return False
    try:
        scheme, iter_str, salt_hex, expected_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        dk = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt_hex.encode("utf-8"),
            iterations,
        )
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * ((4 - len(segment) % 4) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def create_access_token(
    user_id: str,
    username: str,
    role: str,
    full_name: str = "",
    expires_minutes: int | None = None,
    secret_key: str | None = None,
) -> tuple[str, float]:
    """স্ট্যান্ডার্ড HS256 JWT অ্যাক্সেস টোকেন তৈরি করো"""
    now = int(time.time())
    exp_mins = expires_minutes if expires_minutes is not None else settings.security.token_expire_minutes
    exp = now + int(exp_mins) * 60
    key = (secret_key or settings.security.secret_key).encode("utf-8")

    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user_id,
        "username": username,
        "role": role.lower(),
        "full_name": full_name or username,
        "iat": now,
        "exp": exp,
    }

    h_seg = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_seg = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_seg}.{p_seg}".encode("ascii")
    sig = hmac.new(key, signing_input, hashlib.sha256).digest()
    s_seg = _b64url_encode(sig)
    return f"{h_seg}.{p_seg}.{s_seg}", float(exp)


def decode_access_token(token: str, secret_key: str | None = None) -> dict[str, Any]:
    """JWT টোকেনের সিগনেচার ও মেয়াদ যাচাই করে পেলোড রিটার্ন করো"""
    if not token or token.count(".") != 2:
        raise ValueError("অবৈধ টোকেন ফরম্যাট")

    h_seg, p_seg, s_seg = token.split(".", 2)
    key = (secret_key or settings.security.secret_key).encode("utf-8")
    signing_input = f"{h_seg}.{p_seg}".encode("ascii")
    expected_sig = _b64url_encode(hmac.new(key, signing_input, hashlib.sha256).digest())

    if not hmac.compare_digest(s_seg, expected_sig):
        raise ValueError("টোকেন সিগনেচার মেলেনি")

    try:
        payload = json.loads(_b64url_decode(p_seg).decode("utf-8"))
    except Exception as exc:
        raise ValueError(f"টোকেন ডিকোড ব্যর্থ: {exc}") from exc

    exp = payload.get("exp")
    if exp is None or time.time() > float(exp):
        raise ValueError("টোকেনের মেয়াদ শেষ হয়ে গেছে")

    return payload


@dataclass
class AuthenticatedUser:
    """বর্তমান রিকোয়েস্টের প্রামাণ্যিকৃত ব্যবহারকারী ও তার পারমিশন"""
    user_id: str
    username: str
    full_name: str
    role: str
    is_authenticated: bool = True
    permissions: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.role = (self.role or Role.VIEWER.value).lower()
        if not self.permissions:
            self.permissions = get_permissions_for_role(self.role)

    def has_permission(self, permission: str) -> bool:
        if "*" in self.permissions:
            return True
        return permission in self.permissions

    def to_dict(self) -> dict[str, Any]:
        return {
            "user_id": self.user_id,
            "username": self.username,
            "full_name": self.full_name,
            "role": self.role,
            "is_authenticated": self.is_authenticated,
            "permissions": self.permissions,
        }
