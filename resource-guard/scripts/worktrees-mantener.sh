#!/bin/bash
# Mantenimiento periódico de worktrees (launchd agency.marketinc.worktrees-mantener, cada 6 h).
# Cierra los cerrables (limpios y respaldados en remoto), aligera node_modules/builds de los inactivos,
# refresca el caché del aviso de sesión y avisa si el disco baja de 60 GB libres. Nunca toca trabajo sin commit.
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
LOG="$HOME/Library/Logs/worktrees-mantener.log"
CACHE="$HOME/Library/Application Support/resource-guard/worktrees.json"
{
  echo "== $(date '+%F %T')"
  recursos worktrees cerrar --cerrables 2>&1 | grep -v "^No se cierra"
  recursos worktrees aligerar 2>&1 | grep -v "^No se aligera"
  recursos worktrees podar 2>&1
  mkdir -p "$(dirname "$CACHE")"
  recursos worktrees --json > "$CACHE.tmp" 2>/dev/null && mv "$CACHE.tmp" "$CACHE"
  free=$(df -g /System/Volumes/Data | awk 'NR==2{print $4}')
  echo "libre: ${free} GB"
  if [ "${free:-999}" -lt 60 ]; then
    osascript -e "display notification \"Quedan ${free} GB libres. Revisa: recursos worktrees --todos\" with title \"Disco casi lleno\" sound name \"Basso\""
  fi
} >> "$LOG" 2>&1
