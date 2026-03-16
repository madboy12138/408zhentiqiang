from app.models import User


def build_avatar_url(seed: str) -> str:
    normalized = str(seed or "user").strip() or "user"
    return f"https://api.dicebear.com/7.x/thumbs/svg?seed={normalized}"


def resolve_user_avatar(account: str, avatar: str | None = None) -> str:
    normalized_avatar = str(avatar or "").strip()
    if normalized_avatar:
        return normalized_avatar
    return build_avatar_url(account)


def serialize_user(user: User) -> dict:
    return {
        "id": f"u-{user.id}",
        "account": user.account,
        "name": user.name,
        "avatar": resolve_user_avatar(user.account, user.avatar),
        "avatarValue": str(user.avatar or ""),
        "role": getattr(user, "role", "user"),
        "isAdmin": str(getattr(user, "role", "user")) == "admin",
        "createdAt": user.created_at.isoformat() if getattr(user, "created_at", None) else "",
    }
