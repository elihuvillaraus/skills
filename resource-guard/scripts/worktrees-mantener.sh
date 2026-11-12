#!/bin/bash
# Mantenimiento periódico de worktrees (launchd agency.marketinc.worktrees-mantener, cada 6 h).
# Cierra los cerrables (limpios y respaldados en remoto), archiva sin pérdida los «revisar» con 14+ días sin actividad
# (instantánea en refs/archivo/… + copia de .env; `recursos worktrees restaurar` los devuelve), aligera node_modules/builds de los inactivos,
# refresca el caché del aviso de sesión y avisa si el disco baja de 60 GB libres. Nunca pierde trabajo sin commit.
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
LOG="$HOME/Library/Logs/worktrees-mantener.log"
CACHE="$HOME/Library/Application Support/resource-guard/worktrees.json"
{
  echo "== $(date '+%F %T')"
  recursos worktrees cerrar --cerrables 2>&1 | grep -v "^No se cierra"
  recursos worktrees archivar --revisar --dias 14 2>&1
  recursos worktrees aligerar 2>&1 | grep -v "^No se aligera"
  recursos worktrees podar 2>&1
  # Docker: contenedores detenidos o nunca iniciados de más de 3 días, volúmenes anónimos
  # sin contenedor, imágenes colgantes y caché de build de más de 7 días. Los volúmenes con
  # nombre (bases de cada proyecto) no se tocan.
  if docker info >/dev/null 2>&1; then
    docker container prune -f --filter until=72h 2>&1 | tail -1
    docker volume prune -f 2>&1 | tail -1
    docker image prune -af --filter until=336h 2>&1 | tail -1
    docker builder prune -f --filter until=168h 2>&1 | tail -1
  fi
  mkdir -p "$(dirname "$CACHE")"
  recursos worktrees --json > "$CACHE.tmp" 2>/dev/null && mv "$CACHE.tmp" "$CACHE"
  free=$(df -g /System/Volumes/Data | awk 'NR==2{print $4}')
  echo "libre: ${free} GB"
  if [ "${free:-999}" -lt 60 ]; then
    osascript -e "display notification \"Quedan ${free} GB libres. Revisa: recursos worktrees --todos\" with title \"Disco casi lleno\" sound name \"Basso\""
  fi
} >> "$LOG" 2>&1
