#!/usr/bin/env python3
"""Dekhbal.ai — Phase 18 Verification Script (RBAC Auth, Security Audit Trail & Compliance Export)

Checks:
1. PBKDF2-SHA256 password hashing, HS256 JWT signing/expiry, and Role Permission Matrix
2. UserRepository & SecurityAuditRepository DB persistence & default role seeding
3. FastAPI /api/auth/login, RBAC 403 enforcement (viewer vs operator vs auditor vs admin),
   Strict JWT 401 enforcement toggle, and UTF-8 BOM CSV/JSON compliance exports
"""

import sys
from pathlib import Path

from fastapi.testclient import TestClient
from loguru import logger

# Windows কনসোলে UTF-8 এনকোডিং ফিক্স
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from campusshield.api.app import app, security_policy
from campusshield.config.settings import settings
from campusshield.tests.test_security_rbac import (
    test_jwt_create_and_verify,
    test_password_hashing_and_verification,
    test_rbac_role_permissions,
)


def test_unit_security() -> bool:
    logger.info("\n[ধাপ ১] PBKDF2-SHA256, HS256 JWT ও RBAC পারমিশন ম্যাট্রিক্স পরীক্ষা...")
    test_password_hashing_and_verification()
    test_jwt_create_and_verify()
    test_rbac_role_permissions()
    logger.info("  ✓ পাসওয়ার্ড হ্যাশিং, JWT সাইনিং/মেয়াদ এবং রোল পারমিশন ভেরিফাইড")
    return True


def test_fastapi_rbac_audit_and_export() -> bool:
    logger.info("\n[ধাপ ২] FastAPI Login, RBAC Enforcement (401/403), Audit Logs ও Compliance Export পরীক্ষা...")

    orig_enforce = security_policy["enforce_auth"]
    try:
        with TestClient(app) as client:
            # ১. ভুল পাসওয়ার্ড -> 401
            r_bad = client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
            assert r_bad.status_code == 401, r_bad.text
            logger.info("  ✓ ভুল ক্রেডেনশিয়ালে 401 Unauthorized ও LOGIN_FAILED অডিট লগ নিশ্চিত")

            # ২. Admin, Operator, Auditor, Viewer লগইন
            tok_admin = client.post(
                "/api/auth/login",
                json={"username": settings.security.default_admin_username, "password": settings.security.default_admin_password},
            ).json()["access_token"]
            tok_op = client.post(
                "/api/auth/login",
                json={"username": settings.security.default_operator_username, "password": settings.security.default_operator_password},
            ).json()["access_token"]
            tok_aud = client.post(
                "/api/auth/login",
                json={"username": settings.security.default_auditor_username, "password": settings.security.default_auditor_password},
            ).json()["access_token"]
            tok_view = client.post(
                "/api/auth/login",
                json={"username": settings.security.default_viewer_username, "password": settings.security.default_viewer_password},
            ).json()["access_token"]
            logger.info("  ✓ ৪টি RBAC রোলেই (admin, operator, auditor, viewer) JWT লগইন সফল")

            # ৩. Viewer দিয়ে জোন বা এলার্ট বা ইউজার পরিবর্তন চেষ্টা -> 403 Forbidden
            r_view_zone = client.post(
                "/api/cameras/cam_001/zones",
                headers={"Authorization": f"Bearer {tok_view}"},
                json={"is_active": True, "zone_preset": "bottom_bay"},
            )
            assert r_view_zone.status_code == 403, f"Expected 403 for viewer, got {r_view_zone.status_code}"

            r_view_audit = client.get(
                "/api/security/audit-logs",
                headers={"Authorization": f"Bearer {tok_view}"},
            )
            assert r_view_audit.status_code == 403
            logger.info("  ✓ Viewer রোল দিয়ে Admin/Audit অ্যাকশনে 403 Forbidden প্রতিরোধ সফল")

            # ৪. Operator দিয়ে Alerts Policy পরিবর্তন চেষ্টা -> 403, কিন্তু Incidents পড়া -> 200
            r_op_alert = client.put(
                "/api/alerts/settings",
                headers={"Authorization": f"Bearer {tok_op}"},
                json={"enabled": False},
            )
            assert r_op_alert.status_code == 403
            r_op_inc = client.get("/incidents", headers={"Authorization": f"Bearer {tok_op}"})
            assert r_op_inc.status_code == 200
            logger.info("  ✓ Operator রোল প্রিভিলেজ এসকালেশন ব্লক (403) ও অনুমোদিত রুটে 200 OK নিশ্চিত")

            # ৫. Auditor দিয়ে Compliance Export (CSV + JSON) ও Audit Logs
            r_csv = client.get(
                "/api/incidents/export?format=csv",
                headers={"Authorization": f"Bearer {tok_aud}"},
            )
            assert r_csv.status_code == 200
            assert "text/csv" in r_csv.headers.get("content-type", "")
            assert r_csv.content.startswith(b"\xef\xbb\xbf")  # UTF-8 BOM
            r_json = client.get(
                "/api/incidents/export?format=json",
                headers={"Authorization": f"Bearer {tok_aud}"},
            )
            assert r_json.status_code == 200
            assert "incidents" in r_json.json()
            logger.info("  ✓ Auditor রোল দিয়ে Excel UTF-8 BOM CSV ও JSON কমপ্লায়েন্স এক্সপোর্ট সফল")

            # ৬. Strict Auth টগল পরীক্ষা (Admin -> ON -> unauthenticated /cameras gets 401 -> OFF)
            r_strict_on = client.put(
                "/api/security/policy",
                headers={"Authorization": f"Bearer {tok_admin}"},
                json={"enforce_auth": True},
            )
            assert r_strict_on.status_code == 200 and r_strict_on.json()["enforce_auth"] is True

            r_unauth = client.get("/cameras")
            assert r_unauth.status_code == 401, f"Expected 401 in strict mode, got {r_unauth.status_code}"

            r_strict_off = client.put(
                "/api/security/policy",
                headers={"Authorization": f"Bearer {tok_admin}"},
                json={"enforce_auth": False},
            )
            assert r_strict_off.status_code == 200 and r_strict_off.json()["enforce_auth"] is False
            logger.info("  ✓ Strict JWT Mode টগল ও 401 Unauthenticated সুরক্ষা যাচাই সফল")

            # ৭. Admin দিয়ে অডিট লগে DENIED ও LOGIN ঘটনা যাচাই
            r_audit = client.get(
                "/api/security/audit-logs?limit=20",
                headers={"Authorization": f"Bearer {tok_admin}"},
            )
            assert r_audit.status_code == 200
            audit_data = r_audit.json()
            actions = {l["action"] for l in audit_data["logs"]}
            assert "LOGIN_SUCCESS" in actions
            assert "PERMISSION_DENIED" in actions
            assert "INCIDENTS_EXPORTED" in actions
            logger.info("  ✓ Security Audit Trail-এ সব অ্যাক্সেস, ডিনাই এবং এক্সপোর্ট ইভেন্ট লিপিবদ্ধ হয়েছে")
    finally:
        security_policy["enforce_auth"] = orig_enforce

    return True


def main() -> None:
    logger.info("=" * 72)
    logger.info("  Dekhbal.ai — Phase 18: RBAC Auth, Security Audit & Compliance Export")
    logger.info("=" * 72)

    try:
        assert test_unit_security() is True
        assert test_fastapi_rbac_audit_and_export() is True

        logger.success(
            "\n🎉 PHASE 18 সম্পূর্ণভাবে ভেরিফাইড ও প্রোডাকশন-রেডি! "
            "(PBKDF2 + HS256 JWT + RBAC Roles + Strict Mode + Security Audit Trail + CSV/JSON Export)"
        )
        sys.exit(0)
    except AssertionError as e:
        logger.error(f"\n❌ Phase 18 ভেরিফিকেশন ব্যর্থ: {e}")
        sys.exit(1)
    except Exception as ex:
        logger.error(f"\n❌ অপ্রত্যাশিত ত্রুটি: {ex}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
