"""Configuración leída de variables de entorno (ver deploy/.env.example)."""
import os
from pathlib import Path


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    return value if value not in (None, "") else default


DATA_DIR = Path(_env("MIEMPRESA_DATA_DIR", str(Path(__file__).resolve().parent.parent / "data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)

# SQLite por defecto; para escalar basta con poner una URL de PostgreSQL:
# postgresql+psycopg://usuario:clave@host:5432/miempresa
DATABASE_URL = _env("DATABASE_URL", f"sqlite:///{DATA_DIR / 'miempresa.db'}")

# Clave para firmar los tokens de sesión (JWT).
SECRET_KEY = _env("MIEMPRESA_SECRET_KEY")
# Clave Fernet para cifrar las API keys guardadas en la bóveda de RRHH.
VAULT_KEY = _env("MIEMPRESA_VAULT_KEY")

ACCESS_TOKEN_MINUTES = int(_env("ACCESS_TOKEN_MINUTES", "15"))
REFRESH_TOKEN_DAYS = int(_env("REFRESH_TOKEN_DAYS", "30"))

# Orígenes permitidos para CORS. Las apps nativas (Capacitor/Electron) usan los suyos.
CORS_ORIGINS = [
    o.strip()
    for o in _env(
        "CORS_ORIGINS",
        "https://localhost,http://localhost,capacitor://localhost,http://localhost:5173",
    ).split(",")
    if o.strip()
]

# Carpeta con la web compilada (frontend/dist). Si existe, la API también la sirve.
STATIC_DIR = Path(_env("MIEMPRESA_STATIC_DIR", str(Path(__file__).resolve().parent.parent.parent / "frontend" / "dist")))

WORKER_POLL_SECONDS = float(_env("WORKER_POLL_SECONDS", "2"))
WORKER_CONCURRENCY = int(_env("WORKER_CONCURRENCY", "2"))
LOGIN_MAX_ATTEMPTS = int(_env("LOGIN_MAX_ATTEMPTS", "5"))
LOGIN_WINDOW_MINUTES = int(_env("LOGIN_WINDOW_MINUTES", "15"))


def _ensure_secret_files() -> None:
    """Si no se pasan las claves por entorno, se generan una vez y se guardan en data/."""
    global SECRET_KEY, VAULT_KEY
    import secrets

    from cryptography.fernet import Fernet

    if not SECRET_KEY:
        f = DATA_DIR / "secret_key"
        if not f.exists():
            f.write_text(secrets.token_urlsafe(64))
            f.chmod(0o600)
        SECRET_KEY = f.read_text().strip()
    if not VAULT_KEY:
        f = DATA_DIR / "vault_key"
        if not f.exists():
            f.write_text(Fernet.generate_key().decode())
            f.chmod(0o600)
        VAULT_KEY = f.read_text().strip()


_ensure_secret_files()
