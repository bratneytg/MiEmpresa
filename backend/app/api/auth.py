from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from .. import config
from ..db import get_db
from ..models import LoginAttempt, RefreshToken, User
from ..security import (
    DUMMY_HASH,
    create_access_token,
    hash_password,
    hash_token,
    new_refresh_token,
    verify_password,
)
from .deps import client_ip, current_user

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginIn(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=256)
    device: str = Field(default="", max_length=120)


class RefreshIn(BaseModel):
    refresh_token: str = Field(max_length=200)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(max_length=256)
    new_password: str = Field(min_length=10, max_length=256)


def _issue(db: Session, user: User, device: str) -> dict:
    raw, hashed = new_refresh_token()
    db.add(RefreshToken(user_id=user.id, token_hash=hashed, device=device[:120],
                        expires_at=datetime.now(timezone.utc) + timedelta(days=config.REFRESH_TOKEN_DAYS)))
    db.commit()
    return {"access_token": create_access_token(user.id, user.token_version), "refresh_token": raw,
            "expires_in": config.ACCESS_TOKEN_MINUTES * 60, "username": user.username}


@router.get("/status")
def auth_status(db: Session = Depends(get_db)):
    """Indica si ya existe usuario (si no, hay que crearlo en el servidor con la CLI)."""
    return {"configured": db.scalar(select(func.count(User.id))) > 0}


@router.post("/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    since = datetime.now(timezone.utc) - timedelta(minutes=config.LOGIN_WINDOW_MINUTES)
    fails_ip = db.scalar(select(func.count(LoginAttempt.id)).where(
        LoginAttempt.ip == ip, LoginAttempt.success.is_(False), LoginAttempt.created_at >= since))
    fails_all = db.scalar(select(func.count(LoginAttempt.id)).where(
        LoginAttempt.success.is_(False), LoginAttempt.created_at >= since))
    if fails_ip >= config.LOGIN_MAX_ATTEMPTS or fails_all >= config.LOGIN_MAX_ATTEMPTS * 4:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            f"Demasiados intentos. Espera {config.LOGIN_WINDOW_MINUTES} minutos.")
    user = db.scalar(select(User).where(User.username == body.username.strip()))
    ok = verify_password(body.password, user.password_hash if user else DUMMY_HASH) and user is not None
    db.add(LoginAttempt(ip=ip, success=ok))
    db.commit()
    if not ok:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuario o contraseña incorrectos")
    return _issue(db, user, body.device)


@router.post("/refresh")
def refresh(body: RefreshIn, db: Session = Depends(get_db)):
    rt = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(body.refresh_token)))
    now = datetime.now(timezone.utc)
    if rt is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sesión no válida")
    expires = rt.expires_at if rt.expires_at.tzinfo else rt.expires_at.replace(tzinfo=timezone.utc)
    if rt.revoked:
        revoked_at = rt.revoked_at and (rt.revoked_at if rt.revoked_at.tzinfo else rt.revoked_at.replace(tzinfo=timezone.utc))
        if revoked_at and (now - revoked_at).total_seconds() < 60:
            # Reintento inmediato (p. ej. se perdió la respuesta en el móvil): no se trata como robo.
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sesión ya renovada")
        # Reutilización tardía de un token ya rotado: posible robo → se cierran todas las sesiones.
        db.execute(update(RefreshToken).where(RefreshToken.user_id == rt.user_id).values(revoked=True))
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sesión no válida")
    if expires < now:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sesión caducada")
    user = db.get(User, rt.user_id)
    rt.revoked, rt.revoked_at = True, now
    return _issue(db, user, rt.device)


@router.post("/logout")
def logout(body: RefreshIn, db: Session = Depends(get_db)):
    db.execute(update(RefreshToken).where(RefreshToken.token_hash == hash_token(body.refresh_token)).values(revoked=True))
    db.commit()
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"username": user.username}


@router.post("/change-password")
def change_password(body: ChangePasswordIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "La contraseña actual no es correcta")
    user.password_hash = hash_password(body.new_password)
    user.token_version += 1
    db.execute(update(RefreshToken).where(RefreshToken.user_id == user.id).values(revoked=True))
    db.commit()
    return _issue(db, user, "cambio de contraseña")


@router.get("/sessions")
def sessions(user: User = Depends(current_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    rows = db.scalars(select(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked.is_(False))
                      .order_by(RefreshToken.created_at.desc())).all()
    return [{"id": r.id, "device": r.device, "created_at": r.created_at} for r in rows
            if (r.expires_at if r.expires_at.tzinfo else r.expires_at.replace(tzinfo=timezone.utc)) > now]


@router.delete("/sessions/{sid}")
def revoke_session(sid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(update(RefreshToken).where(RefreshToken.id == sid, RefreshToken.user_id == user.id).values(revoked=True))
    db.commit()
    return {"ok": True}
