import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from cryptography.fernet import Fernet, InvalidToken

from . import config

ALGO = "HS256"
_fernet = Fernet(config.VAULT_KEY.encode())


# ------------------------------------------------------------ contraseñas ---
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


# Hash ficticio para igualar tiempos cuando el usuario no existe.
DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


# ----------------------------------------------------------------- tokens ---
def create_access_token(user_id: int, token_version: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=config.ACCESS_TOKEN_MINUTES)
    return jwt.encode({"sub": str(user_id), "tv": token_version, "exp": exp, "typ": "access"}, config.SECRET_KEY, ALGO)


def decode_access_token(token: str) -> dict | None:
    try:
        data = jwt.decode(token, config.SECRET_KEY, algorithms=[ALGO])
    except jwt.PyJWTError:
        return None
    return data if data.get("typ") == "access" else None


def new_refresh_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(48)
    return raw, hash_token(raw)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


# ------------------------------------------------------------------ bóveda ---
def encrypt_secret(value: str) -> str:
    return _fernet.encrypt(value.encode()).decode()


def decrypt_secret(value: str) -> str | None:
    try:
        return _fernet.decrypt(value.encode()).decode()
    except InvalidToken:
        return None
