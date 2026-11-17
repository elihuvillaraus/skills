# Checkpoint — Recursos / CLI y monitor 0.8
Updated: 2026-11-17 12:46 · Status: DONE

## Done this session
- El dueño aprobó explícitamente actualizar con respaldo. Recursos 0.8.0/build 10 está instalada y abierta en ~/Applications/Recursos.app.
- App PID 96976 y motor PID 96962, con prioridad nice 10. API autenticada con capacity.version=1, CPU y núcleos actuales. Firma comprobada después del arranque; ejecutable y seis módulos coinciden con el bundle probado. Seis registros de trabajo conocidos conservados.
- Respaldo íntegro de 0.7.1 en /Users/elihuvillaraus/Backups/Recursos/Recursos-0.7.1-before-agent-control-20261117-113836.app. Se conservó también el bundle sustituido en /Users/elihuvillaraus/.agents/skills/resource-guard/docs/tasks/agent-control/build/Recursos-0.7.1-replaced-20261117-123850.app. No se borraron colas ni preferencias ni se interrumpieron cargas ajenas.
- CLI capacidad/inspeccionar/ejecutar y panel nativo terminados: 363 pruebas Python, 77 Swift, ocho capturas R2 y evaluadores independientes con mutaciones detectadas.
- Autopilot consulta capacidad antes de despertar cómputo. Fuente y documentación sincronizadas al espejo local; sin publicación remota.

## In progress
- What: None.
- Where: installation.json y evidence/installed-verification.json contienen el recibo final.
- Why paused: None; instalación y verificación completadas.

## Next steps (ordered, actionable)
1. Usar `recursos capacidad --json` antes de iniciar trabajo pesado y `recursos ejecutar --timeout 900 --espera-max 120 --hilos 2 --cwd /ruta -- programa argumentos` para coordinarlo.
2. Vitest conserva test-safe; nunca anidar ambos ejecutores porque comparten turno.
3. Si se solicita revertir, restaurar el respaldo exacto de 0.7.1 y reiniciar únicamente Recursos y su motor. No hacer push sin otra autorización.

## Learnings / gotchas
- Coordinación cooperativa: 0 allow, 75 defer, 69 unknown. No es un límite duro de CPU/RAM ni controla las cargas externas ya iniciadas.
- En un arranque manual del motor empaquetado, usar PYTHONDONTWRITEBYTECODE=1 en el entorno. La opción -B del lanzador no se hereda al daemon. El arranque nativo de la app ya establece esa variable.
- El primer arranque manual creó cinco .pyc que invalidaron el sello. Se movieron de forma recuperable a /Users/elihuvillaraus/.agents/skills/resource-guard/docs/tasks/agent-control/build/runtime-cache-before-repair-20261117-124233; después se reinició con la variable heredada. El bundle no tiene caché y la firma vuelve a ser válida tras operar. No cambió el artefacto aprobado.
- Conservar controles de identidad y ventanas temporales. Las regresiones de hijos breves, identidad reciclada y hueco >24 s detectan los fallos originales.
- Probar builds de revisión con estado y puerto aislados; no reutilizar el servidor instalado para certificar un bundle nuevo.

## Blockers
- None. Bandeja/backlog no están expuestos; la aprobación explícita y su ejecución constan en installation.json.

## Key context
- Branch: main (espejo local). Commits de producto: be04413 (CLI), 4aa40a8 (monitor); documentación inicial 1e24955. Sin worktree ni push.
- Fuente canónica: /Users/elihuvillaraus/.agents/skills/resource-guard. Espejo: /Users/elihuvillaraus/Docs/SaaS/skills-repo/resource-guard.
- Related files: delivery.html, installation.json, evidence/installed-verification.json, evidence/installation-cache-repair.json, evidence/release-manifest.json, evidence/python-tests-final.txt, evidence/swift-tests-final.txt.
- Related tasks: US001 y US002 completas; instalación autorizada completada.
