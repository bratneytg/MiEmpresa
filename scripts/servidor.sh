#!/usr/bin/env bash
# Utilidades del servidor casero de MiEmpresa (Ubuntu + Docker + Tailscale).
# Se ejecuta DENTRO del servidor, en la carpeta del proyecto:
#
#   bash scripts/servidor.sh instalar           Crea .env con claves nuevas, construye y arranca (y activa las actualizaciones)
#   bash scripts/servidor.sh usuario            Crea o cambia el usuario y la contraseña
#   bash scripts/servidor.sh publicar           Publica MiEmpresa en internet por el puerto 8443 de Tailscale Funnel
#   bash scripts/servidor.sh actualizar         Descarga cambios de GitHub y reconstruye si los hay (vuelve atrás si no arranca)
#   bash scripts/servidor.sh actualizaciones    Programa `actualizar` cada 10 minutos (cron); "off" para quitarlo
#   bash scripts/servidor.sh estado             Resumen corto, para pegarlo en el chat
#   bash scripts/servidor.sh logs               Últimas líneas de la API y del worker
#   bash scripts/servidor.sh copia              Copia de seguridad de la base de datos y del .env en ~/miempresa-copias
#
# Puertos: la app escucha solo en 127.0.0.1:MIEMPRESA_PORT (8750 por defecto) y se publica en el 8443
# de Tailscale Funnel. No toca el 443 (EConsultor), el 10000 ni el panel de EConsultor (8444).
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$DIR"
LOG="${HOME}/miempresa-actualizar.log"
FALLIDA="${HOME}/.miempresa-actualizacion-fallida"   # versión que no arrancó: no se reintenta en bucle
TS_PUERTO=8443
# cron trae un PATH mínimo
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:${PATH}"

ok() { echo "[OK] $*"; }
aviso() { echo "[AVISO] $*"; }
alerta() { echo "[ALERTA] $*"; }

puerto() { grep -oP '^MIEMPRESA_PORT=\K[0-9]+' .env 2>/dev/null || echo 8750; }

# Espera hasta 3 minutos a que la API responda.
esperar_sana() {
  local p; p="$(puerto)"
  for _ in $(seq 1 36); do
    curl -fsS -m 3 "http://127.0.0.1:${p}/api/health" >/dev/null 2>&1 && return 0
    sleep 5
  done
  return 1
}

construir() {
  MIEMPRESA_COMMIT="$(git rev-parse --short HEAD)" docker compose up -d --build --remove-orphans
}

# ───────── instalar ─────────
instalar() {
  command -v docker >/dev/null || { alerta "Falta Docker. Instálalo con: curl -fsSL https://get.docker.com | sh"; exit 1; }
  if [ ! -f .env ]; then
    cp .env.example .env
    local secret vault
    secret="$(python3 -c 'import secrets;print(secrets.token_urlsafe(64))')"
    vault="$(python3 -c 'import base64,os;print(base64.urlsafe_b64encode(os.urandom(32)).decode())')"
    sed -i "s|^MIEMPRESA_SECRET_KEY=.*|MIEMPRESA_SECRET_KEY=${secret}|; s|^MIEMPRESA_VAULT_KEY=.*|MIEMPRESA_VAULT_KEY=${vault}|" .env
    chmod 600 .env
    ok ".env creado con claves nuevas. Guarda una copia de MIEMPRESA_VAULT_KEY en un sitio seguro."
  fi
  local p; p="$(puerto)"
  if ss -ltn "( sport = :${p} )" 2>/dev/null | grep -q LISTEN && ! docker compose ps -q api 2>/dev/null | grep -q .; then
    alerta "El puerto ${p} ya lo usa otra app. Cambia MIEMPRESA_PORT en .env y vuelve a ejecutar."
    exit 1
  fi
  construir
  if esperar_sana; then ok "MiEmpresa funcionando en http://127.0.0.1:${p}"; else alerta "No arranca. Mira: bash scripts/servidor.sh logs"; exit 1; fi
  actualizaciones
  echo
  echo "Siguiente paso:  bash scripts/servidor.sh usuario"
}

usuario() { docker compose exec api python -m app.cli crear-usuario; }

# ───────── Tailscale ─────────
publicar() {
  sudo tailscale funnel --bg --https="${TS_PUERTO}" "http://127.0.0.1:$(puerto)"
  ok "Publicado en $(direccion)"
  rm -f /tmp/miempresa-aviso-funnel
  echo "$(date -Is) Publicada en el ${TS_PUERTO} de Tailscale Funnel" >> "$LOG"
}

# Comprueba que el 8443 del Funnel sigue apuntando a MiEmpresa (otro script podría haberlo cambiado).
funnel_ok() {
  tailscale serve status --json 2>/dev/null | P="$(puerto)" TP="${TS_PUERTO}" python3 -c '
import json, os, sys
try:
    c = json.load(sys.stdin)
except Exception:
    sys.exit(2)
for hp, web in (c.get("Web") or {}).items():
    if hp.endswith(":" + os.environ["TP"]):
        for h in (web.get("Handlers") or {}).values():
            if (":" + os.environ["P"]) in str(h.get("Proxy", "")):
                sys.exit(0 if (c.get("AllowFunnel") or {}).get(hp) else 3)
sys.exit(1)'
}

direccion() {
  local dom
  dom="$(tailscale status --json 2>/dev/null | python3 -c 'import json,sys;print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))' 2>/dev/null || true)"
  echo "https://${dom:-<servidor>.ts.net}:${TS_PUERTO}"
}

# ───────── actualizar ─────────
actualizar() {
  # Evita que dos ejecuciones se pisen (una a mano y otra de cron).
  exec 9>/tmp/miempresa-actualizar.lock
  flock -n 9 || exit 0
  if [ -f "$LOG" ] && [ "$(stat -c%s "$LOG")" -gt 1048576 ]; then tail -n 2000 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"; fi

  # Avisa (una vez por hora) si el puerto del Funnel ya no apunta a MiEmpresa.
  local r=0; funnel_ok || r=$?
  if [ "$r" -ne 0 ] && [ "$r" -ne 2 ] && { [ ! -f /tmp/miempresa-aviso-funnel ] || [ -n "$(find /tmp/miempresa-aviso-funnel -mmin +60)" ]; }; then
    echo "$(date -Is) [ALERTA] El ${TS_PUERTO} de Tailscale ya no publica MiEmpresa. Arréglalo con: bash scripts/servidor.sh publicar"
    touch /tmp/miempresa-aviso-funnel
  fi

  git fetch -q origin
  local rama actual remoto en_marcha
  rama="$(git rev-parse --abbrev-ref HEAD)"
  actual="$(git rev-parse HEAD)"
  remoto="$(git rev-parse "origin/${rama}")"
  en_marcha="$(docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' "$(docker compose ps -q api 2>/dev/null)" 2>/dev/null | sed -n 's/^MIEMPRESA_COMMIT=//p' || true)"

  if [ "$actual" = "$remoto" ]; then
    # Código al día pero la app en marcha es de otra versión (p. ej. tras un git pull a mano): se reconstruye.
    if [ -n "$en_marcha" ] && [ "$en_marcha" != "$(git rev-parse --short HEAD)" ]; then
      echo "$(date -Is) La app en marcha (${en_marcha}) no es la del código: reconstruyendo"
      construir && esperar_sana && echo "$(date -Is) Listo: $(git log -1 --format='%h %s')" \
        || echo "$(date -Is) [ALERTA] No arranca. Mira: bash scripts/servidor.sh logs"
    fi
    return 0
  fi
  if [ -f "$FALLIDA" ] && [ "$(cat "$FALLIDA")" = "$remoto" ]; then return 0; fi

  echo "$(date -Is) Hay cambios en origin/${rama}: $(git log -1 --format='%h %s' "$remoto")"
  git pull -q --ff-only origin "$rama"
  if construir && esperar_sana; then
    rm -f "$FALLIDA"
    docker image prune -f >/dev/null
    echo "$(date -Is) Listo: $(git log -1 --format='%h %s')"
  else
    # La versión nueva no arranca: se vuelve a la anterior y no se reintenta hasta que haya otra.
    echo "$(date -Is) [ALERTA] La versión ${remoto:0:7} no arranca. Vuelvo a ${actual:0:7}."
    echo "$remoto" > "$FALLIDA"
    git reset -q --hard "$actual"
    construir || true
    esperar_sana && echo "$(date -Is) Versión anterior funcionando." \
      || echo "$(date -Is) [ALERTA] Tampoco arranca la anterior: bash scripts/servidor.sh logs"
  fi
}

actualizaciones() {
  if [ "${1:-}" = "off" ]; then
    ( crontab -l 2>/dev/null | grep -vF "${DIR}/scripts/servidor.sh actualizar" || true ) | crontab -
    ok "Actualizaciones automáticas desactivadas."
    return
  fi
  local tarea="*/10 * * * * ${DIR}/scripts/servidor.sh actualizar >> ${LOG} 2>&1"
  # Solo se toca la línea de MiEmpresa: las tareas de EConsultor, Horaculo, etc. se quedan como están.
  ( crontab -l 2>/dev/null | grep -vF "${DIR}/scripts/servidor.sh actualizar" || true; echo "$tarea" ) | crontab -
  ok "Cada 10 minutos se comprobará GitHub. Registro en ${LOG}"
  echo "     Si una versión nueva no arranca, vuelve sola a la anterior y deja un [ALERTA] en el registro."
}

# ───────── información ─────────
estado() {
  echo "MiEmpresa $(git log -1 --format='%h (%cr) %s')"
  local p; p="$(puerto)"
  if curl -fsS -m 3 "http://127.0.0.1:${p}/api/health" >/dev/null 2>&1; then ok "API respondiendo en 127.0.0.1:${p}"; else alerta "La API no responde en 127.0.0.1:${p}"; fi
  if docker compose ps --status running -q worker 2>/dev/null | grep -q .; then ok "Worker en marcha"; else alerta "El worker no está en marcha"; fi
  local r=0; funnel_ok || r=$?
  case "$r" in
    0) ok "Publicada en $(direccion)" ;;
    3) aviso "El ${TS_PUERTO} apunta a MiEmpresa pero solo dentro de Tailscale (no Funnel)" ;;
    2) aviso "No se pudo leer la configuración de Tailscale" ;;
    *) alerta "No está publicada en el ${TS_PUERTO}. Hazlo con: bash scripts/servidor.sh publicar"
       echo "     Ahora mismo el ${TS_PUERTO} de Tailscale tiene:"
       tailscale serve status 2>/dev/null | grep -A1 ":${TS_PUERTO} " | sed 's/^/       /' || true ;;
  esac
  if crontab -l 2>/dev/null | grep -qF "${DIR}/scripts/servidor.sh actualizar"; then ok "Actualizaciones automáticas: activadas (cada 10 min)"
  else aviso "Actualizaciones automáticas: desactivadas (bash scripts/servidor.sh actualizaciones)"; fi
  git fetch -q origin 2>/dev/null || true
  [ "$(git rev-parse HEAD)" = "$(git rev-parse '@{u}' 2>/dev/null || git rev-parse HEAD)" ] || aviso "Hay una versión más nueva en GitHub (se instalará sola en menos de 10 min)"
  # Solo alertas de la última hora (las antiguas ya pueden estar resueltas)
  if [ -f "$LOG" ]; then
    local recientes
    recientes="$(LIMITE="$(date -u -d '1 hour ago' +%s)" python3 -c '
import os, sys, datetime
lim = int(os.environ["LIMITE"])
for l in open(sys.argv[1], errors="ignore"):
    if "ALERTA" not in l: continue
    try:
        t = datetime.datetime.fromisoformat(l.split(" ", 1)[0]).timestamp()
    except ValueError:
        continue
    if t >= lim: print(l.rstrip())
' "$LOG" | tail -n 3)"
    if [ -n "$recientes" ]; then echo "Alertas de la última hora:"; echo "$recientes"; fi
  fi
}

logs() { docker compose logs --tail "${1:-80}" api worker; }

copia() {
  local dest="${HOME}/miempresa-copias" f
  mkdir -p "$dest"; chmod 700 "$dest"
  f="${dest}/miempresa-$(date +%Y%m%d-%H%M%S).tar.gz"
  docker compose exec -T api python -c "import sqlite3;s=sqlite3.connect('/data/miempresa.db');d=sqlite3.connect('/tmp/copia.db');s.backup(d);d.close()"
  docker compose cp api:/tmp/copia.db "${dest}/miempresa.db"
  tar -czf "$f" -C "$dest" miempresa.db -C "$DIR" .env
  rm -f "${dest}/miempresa.db"; chmod 600 "$f"
  ok "Copia guardada en $f (incluye el .env con la clave de la bóveda: guárdala en sitio seguro)"
}

case "${1:-}" in
  instalar) instalar ;;
  usuario) usuario ;;
  publicar) publicar ;;
  actualizar) actualizar ;;
  actualizaciones) actualizaciones "${2:-}" ;;
  estado) estado ;;
  logs) logs "${2:-80}" ;;
  copia) copia ;;
  *) sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//' ;;
esac
