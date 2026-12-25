from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.auth import create_access_token, verify_password
from app.config import settings
from app.database import get_db
from app.deps import get_current_user
from app.models import User
from app.ratelimit import AttemptLimiter
from app.schemas import LoginIn, TokenOut, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])

_login_limiter = AttemptLimiter(settings.login_max_failures, settings.login_window_seconds)


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    throttle_key = f"{client_ip}:{body.email.lower()}"
    _login_limiter.check(throttle_key)

    user = db.query(User).filter(User.email == body.email).first()
    if not user or not verify_password(body.password, user.password_hash):
        _login_limiter.record(throttle_key)
        raise HTTPException(status_code=401, detail="Bad email or password")

    _login_limiter.reset(throttle_key)
    token = create_access_token(user.email, user.role, user.org_id)
    return TokenOut(access_token=token)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
