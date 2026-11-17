# Checkpoint — Recursos / CLI y monitor 0.8
Updated: 2026-11-17 11:47 · Status: IN_PROGRESS

## Done this session
- CLI `capacidad`, `inspeccionar` y `ejecutar` operativa en el enlace instalado. El ejecutor comparte FIFO y runner.lock con test-safe; aplica admisión fresca, espera y duración acotadas.
- Resumen nativo con CPU/GPU, RAM/presión, carga y núcleos. Conserva tabla, inspector y secciones previas. Ocho capturas R2 aprobadas en claro/oscuro y dos tamaños.
- 363 pruebas Python y 77 Swift aprobadas. Evaluadores independientes comprobaron mutaciones de frescura, identidad reciclada y hueco temporal.
- Bundle release 0.8.0/build 10 compilado en `build/Recursos.app`; firma local y seis módulos verificados. Motor empaquetado probado con autenticación y estado aislados; procesos de revisión detenidos.
- Autopilot README exige consultar capacidad antes de despertar cómputo. No se interrumpieron cargas ajenas ni se publicaron cambios remotos.

## In progress
- What: esperando aprobación explícita para sustituir la app instalada 0.7.1 por el bundle 0.8.0 y reiniciar únicamente Recursos y su motor.
- Where: `installation.json`; bundle `build/Recursos.app`. Copia íntegra anterior en `/Users/elihuvillaraus/Backups/Recursos/Recursos-0.7.1-before-agent-control-20261117-113836.app`.
- Why paused: AGENTS exige visto bueno para reemplazar rutas existentes. Solicitud asíncrona enviada; el silencio no autoriza instalar. La CLI nueva ya funciona; la app instalada sigue en 0.7.1.

## Next steps (ordered, actionable)
1. Recibir sí/no del dueño sobre reemplazar `~/Applications/Recursos.app` y reiniciar solo su app/motor. No volver a pedir aprobación si ya llegó un sí explícito.
2. Si aprueba, comprobar que no haya operaciones de recuperación/Docker activas; conservar colas/preferencias. Volver a verificar firma/hashes del bundle y el respaldo exacto antes del cambio recuperable.
3. Sustituir únicamente el bundle autorizado; reiniciar el motor con identidad verificada y abrir `recursos app`. Verificar versión 0.8.0/build 10, firma, hashes y API `capacity.version=1`; actualizar installation.json y delivery.html.
4. Si prefiere conservar 0.7.1, dejar el bundle preparado y registrar esa decisión. No hacer push sin otra autorización.

## Learnings / gotchas
- `capacidad`: 0 allow, 75 defer, 69 unknown. `ejecutar` puede devolver 75 sin crear hijo; la prueba real está en evidence/executor-live.json. Es coordinación cooperativa, no un tope CPU/RAM.
- Nunca anidar test-safe y ejecutar: comparten turno. No sumar memoria RSS como exclusiva ni inferir abandono de edad/CPU baja.
- Los hijos muy breves pueden quedar zombies antes de leer su identidad. El lanzamiento conserva esa metadata; limpieza sin identidad solo tiene éxito con inventario válido y grupo vacío.
- No adoptar un PGID/SID reciclado: comprobar inicio incluso después de que el hijo original terminó. Las regresiones interceptan señales simuladas, sin procesos ajenos.
- Las capturas usan un estado/puerto propios y --panel-info. Un bundle nuevo puede reutilizar un motor antiguo si se prueba con el estado predeterminado.
- Preservar evidence/python-tests.txt (R1 roja) y los informes. Los avisos ResourceWarning heredados siguen visibles; las suites finales no tuvieron fallos.

## Blockers
- Reemplazo instalado → necesita respuesta explícita del dueño. Bandeja/backlog no están expuestos; el pendiente consta aquí y en installation.json.

## Key context
- Branch: main (espejo git) · Commits: be04413 (CLI), 4aa40a8 (monitor). Sin worktree ni push.
- Fuente canónica: /Users/elihuvillaraus/.agents/skills/resource-guard. Espejo por copia: /Users/elihuvillaraus/Docs/SaaS/skills-repo/resource-guard.
- Related files: PRD.md, delivery.html, installation.json, evidence/release-manifest.json, evidence/python-tests-final.txt, evidence/swift-tests-final.txt, evidence/cli-evaluation-r2.md, evidence/monitor-evaluation.md.
- Related tasks: US001 y US002 verificadas localmente; instalación pendiente.
