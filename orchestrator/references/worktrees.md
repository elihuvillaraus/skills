# Ciclo de vida de worktrees

Aplica a todos los repos, no solo a uno. Cada worktree es una copia completa de dependencias y builds, no un enlace: `node_modules` 1,5–9 GB, `.next` 0,4 GB, `ios`/`android` de Expo 1,5–3,5 GB, y un `build/` nativo llegó a 34 GB en un solo worktree.

**Historia.** 2-nov-2026: 267 worktrees, ~650 GB aparentes y el disco al 99 %. 12-nov-2026: 178 worktrees, 209 GB; 145 estaban en «revisar» (114 GB) porque esa clase esperaba una decisión del usuario que nunca se pedía, y el mantenimiento automático los saltaba. Desde entonces «revisar» deja de ser un estado final: a los 14 días sin actividad se **archiva sin pérdida** (sección 4).

La fuente principal del desorden: `Agent` con `isolation: "worktree"` (crea `.claude/worktrees/agent-*` por subagente y nunca se borra si cambió algo) y los `wf_*` de los workflows. El hook ahora niega `isolation: "worktree"` siempre.

## 1. Crear (solo si hace falta)
1. ¿Hace falta? Un solo agente en el checkout principal no necesita worktree. Documentación y cambios pequeños: nunca.
2. `recursos worktrees --repo . --todos` y reutilizar el de la tarea si existe.
3. Subagentes (ralph, researchers, scouts) trabajan en el checkout o en el worktree de la tarea, con propiedad de archivos disjunta (PRD File Ownership). Nunca `isolation: "worktree"` (el hook lo niega).
4. Crear solo si otra sesión edita el mismo checkout: `git worktree add ../<repo>-wt/<slug> -b <rama> origin/main`. Uno por tarea; nunca uno por historia, por ralph ni por subagente.
5. Anotar ruta y rama en `progress.md`.
6. Instalar dependencias con el gestor del repo (`pnpm install`, `bun install`). No copiar `node_modules` de otro worktree. No correr `expo prebuild` ni `run:ios` en un worktree salvo que la tarea lo exija.

## 2. Mantener
- Commit temprano y `git push` de la rama de la tarea: lo que está en origin se cierra solo.
- Los secretos (`.env`) no viven solo en un worktree: la fuente es el checkout principal o el gestor de secretos.
- Salida de pruebas, capturas y builds nativos van al scratchpad o a carpetas en `.gitignore`. Un `build/` o `.next-*` sin ignorar bloquea `aligerar`.

## 3. Optimizar (espacio sin cerrar)
- Worktree pausado: `recursos worktrees aligerar [--repo .] [--simular]` borra solo carpetas regenerables ignoradas (`node_modules`, `.next`, `.turbo`, `build`, `.expo`, `Pods`, `.gradle`, `ios`/`android` de Expo CNG, `DerivedData`). Nunca actúa sobre activos.
- Antes de crear otro: `df -h /System/Volumes/Data`. Con menos de 60 GB libres, archivar y cerrar primero.

## 4. Cerrar y archivar
Clases de `recursos worktrees`: **activo** (proceso dentro o actividad en los últimos 7 días: no se toca), **cerrable** (HEAD en origin o mergeado, limpio), **revisar** (commits sin mergear o cambios sin commit, más de 7 días quieto), **huérfano** (registro sin carpeta).

1. Al mergear o terminar una tarea, en el mismo turno: `recursos worktrees cerrar <ruta>`; si se niega, `recursos worktrees archivar <ruta>`. Anotarlo en el informe final.
2. Cerrables: `recursos worktrees cerrar --cerrables`. Huérfanos: `recursos worktrees podar`.
3. **Archivar** (cualquier cerrable o revisar que no esté activo): `recursos worktrees archivar <ruta>…` o `archivar --revisar [--dias 14] [--repo .] [--simular]`. Antes de quitar la carpeta guarda:
   - los commits: la rama se conserva y `refs/archivo/<fecha>/<slug>` apunta a una instantánea;
   - los cambios y archivos sin commit (no generados): commit instantánea con padre HEAD, en esa ref;
   - los ignorados no regenerables (`.env`, `src/generated`…): copia en `~/Library/Application Support/resource-guard/archivo/<repo>/<fecha>/<slug>/ignorados`, con `manifest.json` y un índice en `indice.jsonl`.
   Solo se pierde lo regenerable. Se niega (y el worktree queda en «revisar» para el usuario) si hay un archivo sin commit de más de 50 MB, más de 500 MB de ignorados no generados o un proceso dentro.
4. **Restaurar**: `recursos worktrees restaurar <slug | refs/archivo/… | ruta original> [--ruta destino]`. Recrea la rama (o HEAD), los cambios sin preparar, los archivos nuevos y los ignorados copiados. Después: `pnpm install`.
5. Lo que `archivar` rechaza se lista al usuario con ruta, rama y motivo; nunca se cierra por edad sin archivar.
6. Nunca `git worktree remove --force`, `rm -rf` ni borrar la carpeta a mano. La única excepción es interna a `archivar`, después de guardar y verificar la instantánea.

## 5. Supervisión automática (no depende de que el agente lea esto)
- Hook `~/.claude/hooks/worktree-guard` (PreToolUse en `Bash`, `Agent`, `EnterWorktree`): niega `isolation: "worktree"` siempre; niega `git worktree add` y `EnterWorktree` con menos de 60 GB libres (`WT_GUARD_MIN_FREE_GB`) o con 12 worktrees en el repo de destino (`WT_GUARD_MAX_PER_REPO`; respeta `git -C <repo>`). Ante un rechazo: cerrar, archivar y aligerar; no buscar otra vía.
- Aviso de sesión `~/.claude/hooks/worktrees-session-reminder`: disco libre y conteo por repo.
- launchd `agency.marketinc.worktrees-mantener` (cada 6 h, `resource-guard/scripts/worktrees-mantener.sh`): cierra cerrables, **archiva los «revisar» con 14 días o más sin actividad**, aligera inactivos, poda huérfanos y notifica con menos de 60 GB libres. Log: `~/Library/Logs/worktrees-mantener.log`.
- Pruebas: `python3 -m unittest test_resource_worktrees` en `resource-guard/scripts` (incluye ida y vuelta archivar → restaurar).
