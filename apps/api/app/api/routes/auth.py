import logging
import secrets

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.config import settings
from app.core.database import get_db
from app.core.errors import CaptchaInvalid, InvalidAdminInvite
from app.schemas.auth import (
    AdminRegistrationInput,
    CaptchaResponse,
    CredentialsInput,
    UserResponse,
)
from app.services.auth_service import AuthService
from app.services.captcha import create_captcha, verify_captcha

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_ttl_hours * 60 * 60,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        path="/",
    )


def ensure_captcha(payload: CredentialsInput) -> None:
    if not settings.captcha_enabled:
        return
    if not verify_captcha(payload.captcha_id, payload.captcha_code):
        logger.info("Authentication event=captcha result=failure")
        raise CaptchaInvalid()


@router.get("/captcha", response_model=CaptchaResponse)
def captcha(response: Response) -> CaptchaResponse:
    captcha_id, image, _ = create_captcha()
    response.headers["Cache-Control"] = "no-store"
    return CaptchaResponse(id=captcha_id, image=image)


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: CredentialsInput,
    response: Response,
    db: Session = Depends(get_db),
) -> UserResponse:
    ensure_captcha(payload)
    user, token = AuthService(db).register(payload.email, payload.password)
    set_session_cookie(response, token)
    logger.info("Authentication event=register result=success user_id=%s", user.id)
    return UserResponse.model_validate(user)


@router.post("/admin-register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def admin_register(
    payload: AdminRegistrationInput,
    response: Response,
    db: Session = Depends(get_db),
) -> UserResponse:
    ensure_captcha(payload)
    expected = settings.admin_invite_code.get_secret_value()
    if not secrets.compare_digest(payload.invite_code.strip(), expected):
        logger.warning("Authentication event=admin_register result=invalid_invite")
        raise InvalidAdminInvite()
    user, token = AuthService(db).register_admin(payload.email, payload.password)
    set_session_cookie(response, token)
    logger.info("Authentication event=admin_register result=success user_id=%s", user.id)
    return UserResponse.model_validate(user)


@router.post("/admin-login", response_model=UserResponse)
def admin_login(
    payload: CredentialsInput,
    response: Response,
    db: Session = Depends(get_db),
) -> UserResponse:
    ensure_captcha(payload)
    user, token = AuthService(db).login_admin(payload.email, payload.password)
    set_session_cookie(response, token)
    logger.info("Authentication event=admin_login result=success user_id=%s", user.id)
    return UserResponse.model_validate(user)


@router.post("/login", response_model=UserResponse)
def login(
    payload: CredentialsInput,
    response: Response,
    db: Session = Depends(get_db),
) -> UserResponse:
    ensure_captcha(payload)
    user, token = AuthService(db).login(payload.email, payload.password)
    set_session_cookie(response, token)
    logger.info("Authentication event=login result=success user_id=%s", user.id)
    return UserResponse.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> Response:
    token = request.cookies.get(settings.session_cookie_name)
    AuthService(db).logout(token)
    response.delete_cookie(
        key=settings.session_cookie_name,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        path="/",
    )
    logger.info("Authentication event=logout result=success")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserResponse)
def current_user(user: CurrentUser) -> UserResponse:
    return UserResponse.model_validate(user)
