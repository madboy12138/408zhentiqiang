from app.core.user_utils import serialize_user
from app.models import User


def serialize_auth_success(user: User, access_token: str, refresh_token: str) -> dict:
    return {
        "accessToken": access_token,
        "refreshToken": refresh_token,
        "user": serialize_user(user),
    }


def serialize_user_update(message: str, user: User) -> dict:
    return {
        "message": message,
        "user": serialize_user(user),
    }


def serialize_message(message: str) -> dict:
    return {"message": message}


def serialize_refresh_success(access_token: str, refresh_token: str) -> dict:
    return {
        "message": "登录状态已刷新",
        "accessToken": access_token,
        "refreshToken": refresh_token,
    }


def serialize_reset_code_response(message: str, expires_in_seconds: int, dev_code: str = "") -> dict:
    response: dict[str, str | int] = {
        "message": message,
        "expiresInSeconds": expires_in_seconds,
    }
    if dev_code:
        response["devCode"] = dev_code
    return response
