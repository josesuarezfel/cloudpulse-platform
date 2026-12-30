"""Unit tests for password hashing, JWT signing/verification, and RBAC."""

from __future__ import annotations

import unittest

from cloudpulse.auth import create_jwt, has_permission, hash_password, verify_jwt, verify_password


class TestAuthAndRBAC(unittest.TestCase):
    def test_password_hash_and_verify(self) -> None:
        salt, digest = hash_password("MyStrongPass!99")
        self.assertTrue(verify_password("MyStrongPass!99", salt, digest))
        self.assertFalse(verify_password("WrongPass", salt, digest))
        self.assertFalse(verify_password("", salt, digest))

    def test_jwt_create_and_verify(self) -> None:
        secret = "unit-test-secret"
        token = create_jwt({"sub": "jose", "role": "admin"}, secret, ttl_seconds=60)
        claims = verify_jwt(token, secret)
        self.assertIsNotNone(claims)
        assert claims is not None
        self.assertEqual(claims["sub"], "jose")
        self.assertEqual(claims["role"], "admin")

    def test_jwt_rejects_wrong_secret_and_tampering(self) -> None:
        token = create_jwt({"sub": "jose", "role": "viewer"}, "secret-a", ttl_seconds=60)
        self.assertIsNone(verify_jwt(token, "secret-b"))
        self.assertIsNone(verify_jwt(token + "tampered", "secret-a"))

    def test_jwt_rejects_expired_token(self) -> None:
        token = create_jwt({"sub": "jose", "role": "admin"}, "secret-a", ttl_seconds=-10)
        self.assertIsNone(verify_jwt(token, "secret-a"))

    def test_rbac_matrix(self) -> None:
        self.assertTrue(has_permission("viewer", "read"))
        self.assertFalse(has_permission("viewer", "audit"))
        self.assertFalse(has_permission("viewer", "write_resources"))
        self.assertFalse(has_permission("viewer", "delete_resources"))

        self.assertTrue(has_permission("operator", "audit"))
        self.assertTrue(has_permission("operator", "write_resources"))
        self.assertFalse(has_permission("operator", "delete_resources"))

        self.assertTrue(has_permission("admin", "delete_resources"))
        self.assertTrue(has_permission("admin", "manage_tenants"))


if __name__ == "__main__":
    unittest.main()
