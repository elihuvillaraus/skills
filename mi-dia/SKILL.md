---
name: mi-dia
description: "Hilo maestro del día: con una frase («mi día») arma los bloques de tiempo de hoy por prioridad sobre los huecos reales del calendario, resume el correo (contestar hoy, leer, ignorar), deja borradores de respuesta en el buzón sin enviar nada, y separa lo que ya hacen o pueden hacer sus agentes de IA de lo que necesita su decisión. Prioriza con Eisenhower + OKRs + valor esperado (probabilidad × dinero × cercanía) y da seguimiento a lo delegado sin quitarle tiempo al dueño. Úsalo cuando diga 'mi día', 'qué hago hoy', 'arma mi día', 'time blocking', 'priorízame', 'planea mi semana', 'resumen del correo', 'borradores', 'qué hacen mis agentes', 'delega esto', 'seguimiento de lo delegado', 'triaje de correo', 'god thread' o 'hilo maestro'. Usa el MCP de PDG, el calendario de macOS y Minutes."
---

# mi-dia

PRD de la versión integrada en PDG: `~/Docs/SaaS/pdg/docs/prds/PRD-65-mi-dia.md`. Esta skill es el hilo maestro que funciona hoy sobre el MCP de PDG, y el cerebro que el PRD convierte en pantalla.

Regla de diseño: **PDG te quita trabajo, no te lo agrega.** Al dueño solo llegan excepciones y decisiones, con la recomendación ya elegida.

## La rutina «mi día» (en este orden, sin preguntar)

1. **Reunir (solo lectura, ~35 s):**
   `F=/tmp/mi-dia-$(date +%F).json; python3 ~/.agents/skills/mi-dia/scripts/reunir.py --out $F`
   Trae en un JSON compacto (permisos 0600): agenda de hoy (EventKit o AppleScript, con `aviso` si falta algo), `hoy_resumen` de cada negocio, tus tareas abiertas con el trato de cada una (monto en moneda base y probabilidad de la etapa del pipeline, no la tabla supuesta), lo delegado a personas, el correo (cada hilo ACTION con su último mensaje entrante y el borrador de Pluma; AWAITING/FYI/NOISE en conteos e importantes), la bandeja (lo que tus agentes esperan de ti), minutas de PDG y de Minutes (`minutes list`, `minutes actions`), y `mi_dia_pdg` desde `mi_dia_leer` (por negocio: plan puntuado de PDG, excepciones, capacidad y calendario de PDG —bloques que agendó y rangos ocupados—; más el estado de los trabajos de tus Taskys). Habla con el MCP por HTTP (`scripts/pdg.py`) para no meter hilos enteros en el contexto. Si una fuente falla queda `_error` y se dice; no se inventa.
2. **Puntuar y bloquear:** `python3 ~/.agents/skills/mi-dia/scripts/prioridad.py $F > /tmp/mi-dia-plan.json`. Lee `hoy`, `agenda` e `items` del mismo archivo: capacidad = horas libres reales de la jornada (9–18 h, como PDG), y cada elemento del plan recibe un bloque con la regla de PDG (`packages/calendar/src/slots.ts`: primer hueco que cabe, en cuartos de hora). Antes de correrlo puedes corregir `items` (horas, `solo_yo`, añadir lo de las minutas); no recalcules a mano.
3. **Juzgar el correo** con los hilos de `correo.accion` (con `MI_DIA_AUTO=1`, sin borradores: ver «Modo automático»):
   - **Contestar hoy:** hay mensaje entrante, el último no es tuyo y la persona espera algo. Si Pluma dejó borrador `READY` con `en_borradores`, di «revisar y enviar el borrador de Pluma»; si el de Pluma está mal (responde a alguien de tu equipo, da por hecho algo falso o el hilo ya no lo pide), dilo y recomienda descartarlo.
   - **Borrador nuevo con `correo_borrador`** solo cuando el hilo lo amerita y no hay uno bueno: un seguimiento que mueve un trato, o una respuesta que puede apoyarse en tu agenda real (p. ej. una reunión de hoy con esa persona). Corto, en la voz del dueño (firma «EV»), sin inventar fechas, montos ni compromisos. `responderATodos` solo si el hilo es de grupo. **Nunca `correo_enviar`.**
   - **Leer:** FYI importantes (cobros fallidos, avisos de plataforma, lo que el equipo resolvió con copia).
   - **Ignorar/archivar:** NOISE, acuses sin pregunta, hilos cuyo plazo ya pasó y el último mensaje tuyo.
   - Hilos con `mensajes: 0` (PDG solo tiene el asunto) no se pueden leer ni contestar: agrúpalos en una línea con su conteo.
4. **«Lo hacen tus agentes»:** tres listas cortas.
   - *Ya lo hacen:* Jev clasificó N hilos; Pluma dejó N borradores en Borradores; lo delegado a personas (`delegado_a_personas`, quién y estado; desde 2026-12-04 PDG ya no duplica un «Paso vencido» sobre una tarea con responsable; si ves uno viejo, es la misma tarea: tú solo sigues); los trabajos activos de Taskys de `mi_dia_pdg.trabajos`.
   - *Puede delegarse hoy:* lo del plan que un agente puede adelantar con una skill existente (propuesta → `exec-proposal`, demo → `demo-studio`, reporte → `reporte-ejecutivo`), con a quién (Tasky en PDG o una sesión de Ghostex) y qué entrega revisas tú. Proponer, no lanzar.
   - *Necesita tu decisión:* la bandeja agrupada por tipo (decidir · aprobar · hacer) y por repo, con las 3–5 que bloquean dinero o clientes primero. Nunca `trabajo_aprobar` ni responder pendientes por él.
5. **Entregar** en el chat, ~40 líneas máx., en este orden: bloques de hoy (hora, qué, por qué en media línea: monto × probabilidad, días, KR); correo (contestar hoy · leer · ignorar); borradores dejados (hilo y una línea); lo hacen tus agentes; datos que faltan (en un solo lote). Guarda la misma salida en `~/Documents/mi-dia/AAAA-MM-DD.md` (0600) para verla después.

## Cómo decide (resumen; detalle en `references/metodo.md`)
- **Importante** = ligado a un KR u objetivo vigente, o valor esperado ≥ la mediana de los tratos del lote.
- **Urgente** = vence en ≤3 días (lo vencido cuenta como hoy), o trato que cierra en ≤7 días.
- **Valor esperado** = probabilidad × monto. `reunir.py` usa la probabilidad de la etapa del pipeline de PDG (`stageRef.probability`); la tabla `prob_por_etapa` del script es solo respaldo y se rotula supuesto.
- **Puntaje** = valor esperado × cercanía (1/(1+días/30)) × alineación (KR 1,0, objetivo 0,6, ninguno 0,25).
- **Cuadrantes:** Q1 hacer ahora (o delegar con fecha de hoy si no es solo tuyo); Q2 bloque protegido (≥20 % de las horas); Q3 delegar, o lote corto si solo tú puedes; Q4 archivar con deshacer. Las horas que sobran tras Q1 y Q2 van al Q3 que solo tú puedes hacer (única diferencia con `planificar` de PDG).
- **Supuestos de `reunir.py`** (dilos en la salida): una tarea asignada a ti es tuya (`solo_yo`) hasta que decidas delegarla; sin estimación vale 1 h; el correo es un lote (5 min por borrador de Pluma, 15 min por hilo sin borrador).

## Calendario
- EventKit (helper `calendar-events` de Minutes) cuando la terminal tiene **acceso completo** al Calendario: expande recurrentes y tarda <1 s. Con acceso «solo escritura» o sin helper, respaldo AppleScript a Calendar.app (~35 s) que **no ve las repeticiones de eventos recurrentes**: el `aviso` lo dice y la salida debe repetirlo. Se excluyen calendarios de cumpleaños, festivos y recordatorios, y los eventos de todo el día.
- El calendario de PDG (`CalendarLink`, Stalwart/Microsoft) llega por `mi_dia_leer` (`mi_dia_pdg.negocios[].calendario` y `capacidad`). Úsalo para cruzar: un rango ocupado de PDG que no está en el calendario de macOS también resta capacidad, y un bloque que PDG ya agendó no se vuelve a proponer. Si `mi_dia_pdg._error`, dilo y sigue con el de macOS.
- Las `excepciones` de `mi_dia_leer` (lo vencido o bloqueado) van primero en Q1; el `plan` de PDG es la referencia para comparar, no se copia: el puntaje de esta skill sigue siendo el de `prioridad.py`.

## Modo automático (`MI_DIA_AUTO=1`, solo lectura) — instalado
Decisión del dueño: la corrida automática da **solo bloques de tiempo y resumen del correo**. Con `MI_DIA_AUTO=1` en el entorno (o si el prompt lo dice) se salta el paso 3 de borradores: **nunca `correo_borrador`**, ni etiquetar, comentar, enviar, aprobar ni escribir en PDG o en el buzón; un hilo que ameritaría respuesta se marca «responder (a mano)». Los borradores siguen solo cuando el dueño corre «mi día» a mano. En el paso 5 la sección de borradores dice «Modo automático: no se crearon borradores».
- **Qué corre:** LaunchAgent `~/Library/LaunchAgents/agency.marketinc.mi-dia.plist`, todos los días 7:30 (`StartCalendarInterval`; si la Mac duerme corre al despertar) → `scripts/auto.py` → `reunir.py` + `prioridad.py` + `claude -p` (modelo `MI_DIA_MODELO`, por defecto `haiku`; prompt en `scripts/auto-prompt.md`).
- **Solo lectura por construcción, no por obediencia:** `claude` corre con `--tools ""` (sin Bash ni escritura), `--strict-mcp-config` (sin PDG), `--setting-sources ""` y sin skills, así que no puede crear borradores aunque un correo se lo pida. Los correos van entre `<datos>` como texto no confiable. El script es el único que escribe: `~/Documents/mi-dia/AAAA-MM-DD.md` (0600).
- **Una vez al día:** candado + marca `~/Library/Application Support/mi-dia/hecho-AAAA-MM-DD` (se pone solo si el resumen salió bien). `python3 scripts/auto.py --force` la salta. Tiempo duro 570 s; log `~/Library/Logs/mi-dia.log`; notificación de macOS con la ruta al terminar.
- **Plan manual existente:** si ya hay un `AAAA-MM-DD.md` que no escribió la rutina, no lo pisa y deja `AAAA-MM-DD-auto.md` (macOS bloquea sin ventana al reemplazar archivos de otro proceso en Documentos).
- **Si falla el modelo:** queda el plan determinista (bloques) con el motivo y exit 1; sin marca, se puede reintentar.
- **Permisos de macOS (una vez):** el proceso de launchd no hereda los de la terminal. Para ver el calendario: Ajustes › Privacidad y seguridad › Automatización (o Calendarios) y permitir a *Python* (el del job, `/opt/homebrew/bin/python3`) sobre *Calendario*; sin eso el plan dice «sin calendario» y asume la jornada libre. Para reemplazar su propio archivo o listar la carpeta: Archivos y carpetas › *Python* › Documentos.
- **Prueba:** `python3 evals/verificar-auto.py` (claude y reunir falsos; comprueba argumentos sin herramientas, que PDG solo se llama en lectura, una vez al día, 0600, no pisar el plan manual y el respaldo).
- **Apagar:** `launchctl bootout gui/$(id -u)/agency.marketinc.mi-dia`.

## Modo seguimiento (`/mi-dia seguimiento`)
Revisa lo delegado y reporta **solo excepciones**:
- Al 50 % del plazo: comprobar evidencia sin molestar a nadie.
- Al 90 % o sin movimiento: avisar a la persona, no al dueño.
- Vencida o bloqueada: al dueño, con acción propuesta (reasignar, ampliar con motivo, cerrar como imposible). Lo vencido nunca se reprograma en silencio.
- Cierra lo cumplido tras comprobarlo; no lo supongas.
Si todo va bien, responde en una línea ("N delegadas, todas en camino").

## Equipo
Cada persona tiene su propio "mi día" sobre lo que su credencial puede ver. Nunca mezclar tareas privadas de otra persona. La vista del dueño sobre el equipo es solo de excepciones y de promesas incumplidas. Reglas de acceso: PRD-57 y `docs/mcp.md` de PDG.

## Límites
- Nada se envía ni se aprueba por el dueño: ni `correo_enviar`, ni `trabajo_aprobar`, ni `pendiente_*`. Lo externo o irreversible va a la bandeja.
- La clave de sesión de Claude Code no ve `trabajos_listar` (PRD-63, decisión 3); el estado de los trabajos de Taskys sale de `mi_dia_pdg.trabajos` (`porEstado`, `activos`, `recientes`; sin los de Centavo/Dinero). En «Ya lo hacen» usa esos activos. `mi_dia_leer` no aprueba ni delega nada.
- PDG no expone OKRs por MCP: `kr` sale solo de `keyResult` de la tarea. Decir qué dato falta y cómo se estimó.
- Umbrales de `scripts/prioridad.py`: cambiarlos con `config` en el JSON, no en el código.
- Costo del dueño por tarea delegada: objetivo ≤1 decisión de un toque.

## Evals
`evals/evals.json`: 7 casos. Correr tras cambiar la skill. Los casos 1 y 6 se verifican con el script (`evals/caso-dos-proyectos.json`, `evals/caso-bloques.json`) y el 7 con `evals/verificar-auto.py`.
