from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import decode_access_token


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "No autenticado")
    data = decode_access_token(auth[7:])
    if not data:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sesión caducada")
    user = db.get(User, int(data["sub"]))
    if user is None or user.token_version != data.get("tv"):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sesión no válida")
    return user


def client_ip(request: Request) -> str:
    # Detrás de Tailscale Funnel / proxy local la IP real llega en X-Forwarded-For.
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()[:64]
    return (request.client.host if request.client else "desconocida")[:64]
