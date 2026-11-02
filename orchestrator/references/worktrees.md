# Ciclo de vida de worktrees

Aplica a todos los repos, no solo a uno. Costo medido (2-nov-2026): `node_modules` 1,5–9 GB, `.next` 0,4 GB, `ios`/`android` de Expo 1,5–3,5 GB, y un `build/` nativo llegó a 32 GB en un solo worktree. 267 worktrees sumaban ~650 GB aparentes y el disco de datos quedó al 99 %. Cada worktree es una copia completa de dependencias y builds, no un enlace.

La fuente principal del desorden: `Agent` con `isolation: "worktree"` crea `.claude/worktrees/agent-*` por subagente y, si el subagente cambió algo, nunca se borra solo (82 en baby-copilot). Lo mismo los `wf_*` de los workflows.

## 1. Crear (solo si hace falta)
1. ¿Hace falta? Un solo agente en el checkout principal no necesita worktree. Documentación y cambios pequeños: nunca.
2. `recursos worktrees --repo .` y reutilizar el de la tarea si existe.
3. Subagentes (ralph, researchers, scouts) trabajan en el checkout o en el worktree de la tarea, con propiedad de archivos disjunta (PRD File Ownership). No pasar `isolation: "worktree"` a `Agent` salvo que dos subagentes vayan a editar el mismo archivo; si se usa, integrar su rama y cerrar ese worktree en el mismo turno.
4. Crear solo si otra sesión edita el mismo checkout: `git worktree add ../<repo>-wt/<slug> -b <rama>`. Uno por tarea; nunca uno por historia, por ralph ni por subagente (las historias de una tarea comparten la rama y el worktree).
5. Anotar ruta y rama en `progress.md`.
6. Instalar dependencias con el gestor del repo (`pnpm install` o `bun install`; ambos comparten archivos con su caché global). No copiar `node_modules` de otro worktree. No correr `expo prebuild` ni `run:ios` en un worktree salvo que la tarea lo exija: `ios/`, `android/` y `build/` pesan más que el código.

## 2. Mantener
- Los secretos (`.env`) no viven solo en un worktree: la fuente es el checkout principal o el gestor de secretos. Un `.env` único en un worktree bloquea su cierre.
- Salida de pruebas y navegador (`.playwright-cli/`, capturas) va al scratchpad, no al árbol del repo.
- Un worktree sin actividad se revisa en el inventario; no se deja envejecer.

## 3. Optimizar (espacio sin cerrar)
- Worktree pausado: `recursos worktrees aligerar [--repo .] [--simular]` borra solo carpetas regenerables que git ignora y que no contienen nada rastreado (`node_modules`, `.next`, `.turbo`, `build`, `.expo`, `Pods`, `.gradle`, `ios` y `android` de Expo CNG, `DerivedData`). No toca código ni cambios sin commit; nunca actúa sobre worktrees activos.
- Antes de crear otro, comprueba espacio: `df -h /System/Volumes/Data`. Con menos de 60 GiB libres, cerrar primero los cerrables.

## 4. Eliminar
1. Inventario: `recursos worktrees --repo .` (o sin `--repo` para todos los repos).
2. Cerrables (HEAD ya en cualquier rama remota, p. ej. `origin/feat/v1`, o mergeado en la principal; limpios; sin proceso dentro): `recursos worktrees cerrar --cerrables` (de `--repo`, o de todos). La rama se conserva.
3. Huérfanos (registro sin carpeta): `recursos worktrees podar`.
4. Si se niega por ignorados no generados: `.swc`, `.next`, `.playwright-cli`, `.well-known/workflow` son regenerables (`trash`); `.env` se compara con el principal y se mueve o se descarta a mano. Borrar archivos actualiza la fecha de actividad y el worktree no se deja cerrar ese día.
5. «revisar» (commits sin mergear, cambios o archivos sin commit): lo decide el usuario. Listar ruta, rama y motivo; nunca cerrar por edad.
6. Nunca `git worktree remove --force`, `rm -rf` ni borrar la carpeta a mano.
7. Al mergear una tarea, cerrar su worktree en el mismo turno; anotarlo en el informe final.

## 5. Supervisión automática (no depende de que el agente lea esto)
- Hook `~/.claude/hooks/worktree-guard` (PreToolUse en `Bash`, `Agent`, `EnterWorktree`): niega crear un worktree (comando git, `Agent` con `isolation: "worktree"` o `EnterWorktree`) si quedan menos de 60 GB libres (`WT_GUARD_MIN_FREE_GB`) o el repo ya tiene 12 (`WT_GUARD_MAX_PER_REPO`). Si pasa, recuerda la regla. Ante un rechazo: cerrar y aligerar (paso 4 y sección 3), no buscar otra vía.
- Aviso de sesión `~/.claude/hooks/worktrees-session-reminder`: disco libre y conteo por repo.
- launchd `agency.marketinc.worktrees-mantener` (cada 6 h, `resource-guard/scripts/worktrees-mantener.sh`): cierra cerrables, aligera inactivos, poda huérfanos, refresca el caché y notifica con menos de 60 GB libres. Log: `~/Library/Logs/worktrees-mantener.log`.
- Lo que queda en «revisar» (trabajo sin respaldo remoto o sin commit) se lista al usuario con ruta, rama y motivo.
