import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.api.router import api_router
from app.core.config import settings
from app.core.security import create_refresh_token, build_refresh_fingerprint
from app.db.base import Base
from app.db.session import get_db
from app.models import User


class AuthApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="auth-tests-", suffix=".db", delete=False)
        self.temp_db.close()
        self.engine = create_engine(f"sqlite:///{Path(self.temp_db.name).as_posix()}", connect_args={"check_same_thread": False})

        @event.listens_for(self.engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        self.SessionLocal = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
        Base.metadata.create_all(bind=self.engine)

        self.app = FastAPI()
        self.app.include_router(api_router, prefix=settings.api_v1_prefix)

        def override_get_db():
            db = self.SessionLocal()
            try:
                yield db
            finally:
                db.close()

        self.app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.client.close()
        self.engine.dispose()
        if os.path.exists(self.temp_db.name):
            os.unlink(self.temp_db.name)

    def test_register_login_and_reset_password_flow(self) -> None:
        register_response = self.client.post(
            f"{settings.api_v1_prefix}/auth/register",
            json={
                "account": "auth_user",
                "password": "auth123456",
                "name": "认证用户",
            },
        )
        self.assertEqual(register_response.status_code, 200)
        self.assertEqual(register_response.json()["user"]["account"], "auth_user")
        self.assertTrue(register_response.json()["refreshToken"])

        login_response = self.client.post(
            f"{settings.api_v1_prefix}/auth/login",
            json={"account": "auth_user", "password": "auth123456"},
        )
        self.assertEqual(login_response.status_code, 200)
        self.assertTrue(login_response.json()["refreshToken"])

        request_code_response = self.client.post(
            f"{settings.api_v1_prefix}/auth/request-reset-code",
            json={"account": "auth_user"},
        )
        self.assertEqual(request_code_response.status_code, 200)
        dev_code = request_code_response.json()["devCode"]
        self.assertEqual(len(dev_code), 6)

        legacy_reset_response = self.client.post(
            f"{settings.api_v1_prefix}/auth/reset-password",
            json={
                "account": "auth_user",
                "code": dev_code,
                "new_password": "auth654321",
            },
        )
        self.assertEqual(legacy_reset_response.status_code, 422)

        reset_response = self.client.post(
            f"{settings.api_v1_prefix}/auth/reset-password",
            json={
                "account": "auth_user",
                "code": dev_code,
                "newPassword": "auth654321",
            },
        )
        self.assertEqual(reset_response.status_code, 200)

        old_login_response = self.client.post(
            f"{settings.api_v1_prefix}/auth/login",
            json={"account": "auth_user", "password": "auth123456"},
        )
        self.assertEqual(old_login_response.status_code, 401)

        new_login_response = self.client.post(
            f"{settings.api_v1_prefix}/auth/login",
            json={"account": "auth_user", "password": "auth654321"},
        )
        self.assertEqual(new_login_response.status_code, 200)

    def test_refresh_token_rotates_and_old_refresh_is_invalid_after_password_reset(self) -> None:
        register_response = self.client.post(
            f"{settings.api_v1_prefix}/auth/register",
            json={
                "account": "refresh_user",
                "password": "refresh123456",
                "name": "续期用户",
            },
        )
        self.assertEqual(register_response.status_code, 200)
        initial_refresh_token = register_response.json()["refreshToken"]
        initial_access_token = register_response.json()["accessToken"]

        refresh_response = self.client.post(
            f"{settings.api_v1_prefix}/auth/refresh",
            json={"refreshToken": initial_refresh_token},
        )
        self.assertEqual(refresh_response.status_code, 200)
        self.assertEqual(refresh_response.json()["message"], "登录状态已刷新")
        self.assertTrue(refresh_response.json()["accessToken"])
        self.assertTrue(refresh_response.json()["refreshToken"])
        self.assertNotEqual(refresh_response.json()["accessToken"], initial_access_token)
        self.assertNotEqual(refresh_response.json()["refreshToken"], initial_refresh_token)

        request_code_response = self.client.post(
            f"{settings.api_v1_prefix}/auth/request-reset-code",
            json={"account": "refresh_user"},
        )
        reset_code = request_code_response.json()["devCode"]
        reset_response = self.client.post(
            f"{settings.api_v1_prefix}/auth/reset-password",
            json={
                "account": "refresh_user",
                "code": reset_code,
                "newPassword": "refresh654321",
            },
        )
        self.assertEqual(reset_response.status_code, 200)

        stale_refresh_response = self.client.post(
            f"{settings.api_v1_prefix}/auth/refresh",
            json={"refreshToken": initial_refresh_token},
        )
        self.assertEqual(stale_refresh_response.status_code, 401)
        self.assertEqual(stale_refresh_response.json()["detail"], "登录状态已失效，请重新登录")

    def test_update_profile_keeps_auth_contract(self) -> None:
        register_response = self.client.post(
            f"{settings.api_v1_prefix}/auth/register",
            json={
                "account": "profile_user",
                "password": "profile123456",
                "name": "原昵称",
            },
        )
        token = register_response.json()["accessToken"]
        headers = {"Authorization": f"Bearer {token}"}

        update_response = self.client.put(
            f"{settings.api_v1_prefix}/auth/profile",
            json={"name": "新昵称", "avatar": ""},
            headers=headers,
        )
        self.assertEqual(update_response.status_code, 200)
        self.assertEqual(update_response.json()["message"], "个人资料已更新")
        self.assertEqual(update_response.json()["user"]["name"], "新昵称")

    def test_profile_rejects_refresh_token_and_legacy_access_token(self) -> None:
        register_response = self.client.post(
            f"{settings.api_v1_prefix}/auth/register",
            json={
                "account": "token_user",
                "password": "token123456",
                "name": "令牌用户",
            },
        )
        self.assertEqual(register_response.status_code, 200)

        with self.SessionLocal() as db:
            user = db.query(User).filter(User.account == "token_user").one()
            refresh_token = create_refresh_token(
                subject=user.account,
                refresh_fingerprint=build_refresh_fingerprint(user.password_hash),
            )

        refresh_headers = {"Authorization": f"Bearer {refresh_token}"}
        refresh_response = self.client.put(
            f"{settings.api_v1_prefix}/auth/profile",
            json={"name": "仍然是令牌用户", "avatar": ""},
            headers=refresh_headers,
        )
        self.assertEqual(refresh_response.status_code, 401)
        self.assertEqual(refresh_response.json()["detail"], "登录状态已失效")

        legacy_payload = {
            "sub": "token_user",
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        }
        legacy_access_token = jwt.encode(legacy_payload, settings.secret_key, algorithm=settings.jwt_algorithm)
        legacy_headers = {"Authorization": f"Bearer {legacy_access_token}"}
        legacy_response = self.client.put(
            f"{settings.api_v1_prefix}/auth/profile",
            json={"name": "仍然是令牌用户", "avatar": ""},
            headers=legacy_headers,
        )
        self.assertEqual(legacy_response.status_code, 401)
        self.assertEqual(legacy_response.json()["detail"], "登录状态已失效")


if __name__ == "__main__":
    unittest.main()
