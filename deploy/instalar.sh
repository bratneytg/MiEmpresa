#!/usr/bin/env bash
# Instalación de MiEmpresa en el servidor Ubuntu.  Uso:  bash deploy/instalar.sh
set -euo pipefail
cd "$(dirname "$0")/.."

command -v docker >/dev/null || { echo "Falta Docker. Instálalo con: curl -fsSL https://get.docker.com | sh"; exit 1; }

if [ ! -f .env ]; then
  cp .env.example .env
  SECRET=$(python3 -c "import secrets;print(secrets.token_urlsafe(64))")
  VAULT=$(python3 -c "import base64,os;print(base64.urlsafe_b64encode(os.urandom(32)).decode())")
  sed -i "s|^MIEMPRESA_SECRET_KEY=.*|MIEMPRESA_SECRET_KEY=$SECRET|; s|^MIEMPRESA_VAULT_KEY=.*|MIEMPRESA_VAULT_KEY=$VAULT|" .env
  chmod 600 .env
  echo "✔ .env creado con claves nuevas (guarda una copia de MIEMPRESA_VAULT_KEY en sitio seguro)"
fi

docker compose up -d --build
echo "✔ MiEmpresa arrancado en http://127.0.0.1:$(grep -oP '^MIEMPRESA_PORT=\K.*' .env || echo 8750)"

echo
read -rp "¿Crear (o cambiar) ahora el usuario y la contraseña? [s/N] " r
if [[ "$r" =~ ^[sS]$ ]]; then
  docker compose exec api python -m app.cli crear-usuario
fi

cat <<'TXT'

Para publicarlo en internet con Tailscale Funnel (puertos permitidos: 443, 8443 o 10000):

    sudo tailscale funnel --bg --https=10000 http://127.0.0.1:8750
    tailscale funnel status

La dirección será  https://<tu-servidor>.<tu-red>.ts.net:10000
TXT
