"""Utilidades de línea de comandos.

  python -m app.cli crear-usuario          # crea o cambia el usuario y la contraseña (pregunta de forma oculta)
  python -m app.cli cerrar-sesiones        # invalida todas las sesiones abiertas (móvil, PC, web)
"""
import getpass
import sys

from sqlalchemy import select, update

from .db import init_db, session_scope
from .models import RefreshToken, User
from .security import hash_password


def crear_usuario() -> None:
    username = input("Usuario: ").strip()
    if len(username) < 3:
        sys.exit("El usuario debe tener al menos 3 caracteres.")
    pw = getpass.getpass("Contraseña (mín. 10 caracteres): ")
    if len(pw) < 10:
        sys.exit("La contraseña debe tener al menos 10 caracteres.")
    if getpass.getpass("Repite la contraseña: ") != pw:
        sys.exit("Las contraseñas no coinciden.")
    with session_scope() as db:
        user = db.scalar(select(User).limit(1))
        if user is None:
            db.add(User(username=username, password_hash=hash_password(pw)))
            print(f"Usuario «{username}» creado.")
        else:
            user.username, user.password_hash = username, hash_password(pw)
            user.token_version += 1
            db.execute(update(RefreshToken).values(revoked=True))
            print(f"Usuario actualizado a «{username}». Se han cerrado todas las sesiones.")


def cerrar_sesiones() -> None:
    with session_scope() as db:
        for u in db.scalars(select(User)):
            u.token_version += 1
        db.execute(update(RefreshToken).values(revoked=True))
    print("Todas las sesiones cerradas.")


if __name__ == "__main__":
    init_db()
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    {"crear-usuario": crear_usuario, "cerrar-sesiones": cerrar_sesiones}.get(cmd, lambda: print(__doc__))()
