"""Authentication routes: register, login, logout, and current user."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..models import User, UserSession
from ..password_security import hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])

AUTH_COOKIE_NAME = "briefready_auth"
SESSION_DAYS = 14


def _hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: str
    name: str
    email: str


def get_current_user(
    briefready_auth: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not briefready_auth:
        raise HTTPException(status_code=401, detail="Authentication required.")

    token_hash = _hash_token(briefready_auth)
    session = (
        db.query(UserSession)
        .filter(UserSession.token_hash == token_hash)
        .first()
    )
    if not session:
        raise HTTPException(status_code=401, detail="Invalid or expired session.")

    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        db.delete(session)
        db.commit()
        raise HTTPException(status_code=401, detail="Session expired.")

    user = db.query(User).filter(User.id == session.user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found.")
    return user


def _issue_session_cookie(response: Response, user: User, db: Session) -> None:
    cfg = get_settings()
    raw_token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)
    db.add(
        UserSession(
            user_id=user.id,
            token_hash=_hash_token(raw_token),
            expires_at=expires,
        )
    )
    db.commit()
    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=cfg.cookie_secure,
        samesite=cfg.cookie_samesite,
        max_age=SESSION_DAYS * 86400,
        path="/",
    )


@router.post("/register", response_model=UserResponse, status_code=201)
def register(body: RegisterRequest, response: Response, db: Session = Depends(get_db)):
    email_norm = body.email.strip().lower()
    if db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user = User(
        name=body.name.strip(),
        email=email_norm,
        password_hash=hash_password(body.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    _issue_session_cookie(response, user, db)
    return UserResponse(id=user.id, name=user.name, email=user.email)


@router.post("/login", response_model=UserResponse)
def login(body: LoginRequest, response: Response, db: Session = Depends(get_db)):
    email_norm = body.email.strip().lower()
    user = db.query(User).filter(User.email == email_norm).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    _issue_session_cookie(response, user, db)
    return UserResponse(id=user.id, name=user.name, email=user.email)


@router.post("/logout")
def logout(
    response: Response,
    briefready_auth: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    if briefready_auth:
        token_hash = _hash_token(briefready_auth)
        db.query(UserSession).filter(UserSession.token_hash == token_hash).delete()
        db.commit()
    response.delete_cookie(key=AUTH_COOKIE_NAME, path="/")
    return {"status": "ok"}


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)):
    return UserResponse(id=user.id, name=user.name, email=user.email)
