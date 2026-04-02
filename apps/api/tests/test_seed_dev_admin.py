import os
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import create_engine, event, inspect, select
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.base import Base
from app.db.seed import seed_dev_admin
from app.models import User


class SeedDevAdminTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="seed-admin-tests-", suffix=".db", delete=False)
        self.temp_db.close()
        self.engine = create_engine(f"sqlite:///{Path(self.temp_db.name).as_posix()}", connect_args={"check_same_thread": False})

        @event.listens_for(self.engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        self.SessionLocal = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
        self.original_env = settings.env
        self.original_seed_enabled = settings.admin_seed_enabled
        self.original_seed_account = settings.admin_seed_account
        self.original_seed_password = settings.admin_seed_password
        self.original_seed_name = settings.admin_seed_name

        settings.env = "dev"
        settings.admin_seed_enabled = True
        settings.admin_seed_account = "seed_admin"
        settings.admin_seed_password = "seed123456"
        settings.admin_seed_name = "测试管理员"

    def tearDown(self) -> None:
        settings.env = self.original_env
        settings.admin_seed_enabled = self.original_seed_enabled
        settings.admin_seed_account = self.original_seed_account
        settings.admin_seed_password = self.original_seed_password
        settings.admin_seed_name = self.original_seed_name
        self.engine.dispose()
        if os.path.exists(self.temp_db.name):
            os.unlink(self.temp_db.name)

    def test_seed_does_not_create_tables_implicitly(self) -> None:
        changed = seed_dev_admin(engine=self.engine, session_factory=self.SessionLocal)
        self.assertFalse(changed)
        self.assertFalse(inspect(self.engine).has_table(User.__tablename__))

    def test_seed_inserts_admin_after_schema_exists(self) -> None:
        Base.metadata.create_all(bind=self.engine)

        changed = seed_dev_admin(engine=self.engine, session_factory=self.SessionLocal)
        self.assertTrue(changed)

        with self.SessionLocal() as db:
            admin = db.scalar(select(User).where(User.account == "seed_admin"))

        self.assertIsNotNone(admin)
        self.assertEqual(admin.role, "admin")
        self.assertEqual(admin.name, "测试管理员")


if __name__ == "__main__":
    unittest.main()
