from fastapi import APIRouter, Depends, File, Header, Request, UploadFile
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.error_mapping import to_http_exception
from app.db.session import get_db
from app.services.auth_service import (
    delete_user_account,
    login_user,
    refresh_access_token,
    register_user,
    request_password_reset_code,
    reset_password,
    update_user_avatar,
    update_user_profile,
    upload_user_avatar,
)
from app.services.service_errors import ServiceError

router = APIRouter()


class StrictPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginPayload(StrictPayload):
    account: str
    password: str


class RegisterPayload(StrictPayload):
    account: str
    password: str
    name: str | None = None


class RequestResetCodePayload(StrictPayload):
    account: str


class ResetPasswordPayload(StrictPayload):
    account: str
    code: str
    newPassword: str


class UpdateAvatarPayload(StrictPayload):
    avatar: str = ""


class UpdateProfilePayload(StrictPayload):
    name: str = ""
    avatar: str = ""


class DeleteAccountPayload(StrictPayload):
    password: str


class RefreshPayload(StrictPayload):
    refreshToken: str | None = None


@router.post("/register")
def register(payload: RegisterPayload, db: Session = Depends(get_db)) -> dict:
    try:
        return register_user(db, account=payload.account, password=payload.password, name=payload.name)
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.post("/login")
def login(payload: LoginPayload, db: Session = Depends(get_db)) -> dict:
    try:
        return login_user(db, account=payload.account, password=payload.password)
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.put("/profile")
def update_profile(payload: UpdateProfilePayload, user=Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    try:
        return update_user_profile(db, user=user, name=payload.name, avatar=payload.avatar)
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.put("/profile/avatar")
def update_avatar(payload: UpdateAvatarPayload, user=Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    try:
        return update_user_avatar(db, user=user, avatar=payload.avatar)
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.post("/profile/avatar/upload")
async def upload_avatar(
    request: Request,
    file: UploadFile = File(...),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        content = await file.read()
        return upload_user_avatar(
            db,
            user=user,
            request_base_url=str(request.base_url),
            filename=file.filename,
            content_type=file.content_type,
            content=content,
        )
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.post("/account/delete")
def delete_account(payload: DeleteAccountPayload, user=Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    try:
        return delete_user_account(db, user=user, password=payload.password)
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.post("/refresh")
def refresh(
    payload: RefreshPayload | None = None,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict:
    refresh_token = str(payload.refreshToken or "").strip() if payload else ""
    if not refresh_token and authorization and authorization.startswith("Bearer "):
        refresh_token = authorization[len("Bearer ") :].strip()

    try:
        return refresh_access_token(db, refresh_token=refresh_token)
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.post("/request-reset-code")
def request_reset_code(payload: RequestResetCodePayload, db: Session = Depends(get_db)) -> dict:
    try:
        return request_password_reset_code(db, account=payload.account)
    except ServiceError as error:
        raise to_http_exception(error) from error


@router.post("/reset-password")
def reset_password_endpoint(payload: ResetPasswordPayload, db: Session = Depends(get_db)) -> dict:
    try:
        return reset_password(db, account=payload.account, code=payload.code, new_password=payload.newPassword)
    except ServiceError as error:
        raise to_http_exception(error) from error
