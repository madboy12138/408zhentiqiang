from sqlalchemy import inspect, select

from app.core.config import settings
from app.core.security import hash_password
from app.models import User


def seed_dev_admin(*, engine, session_factory) -> bool:
    if settings.env != "dev" or not settings.admin_seed_enabled:
        return False

    if not inspect(engine).has_table(User.__tablename__):
        return False

    account = str(settings.admin_seed_account or "").strip()
    password = str(settings.admin_seed_password or "")
    if not account or len(password) < 6:
        return False

    with session_factory() as db:
        user = db.scalar(select(User).where(User.account == account))
        if user:
            if user.role != "admin":
                user.role = "admin"
                db.add(user)
                db.commit()
                return True
            return False

        db.add(
            User(
                account=account,
                name=str(settings.admin_seed_name or account).strip() or account,
                password_hash=hash_password(password),
                role="admin",
            )
        )
        db.commit()
        return True
