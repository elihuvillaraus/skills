# Recursos — mantenimiento de disco con alcance aprobado

Rigor Tier: Beta. Estado: contrato para juicio. Fuente: carpeta canónica resource-guard. No cambiar UI ni crear otro motor de eliminación.

## Objetivo y evidencia
El dueño pide revisar y automatizar optimización/limpieza. Su captura etiqueta 1.42 TB como Datos del sistema. APFS confirma Data al93%, unos151GB libres. Docker.raw tiene258GB asignados y429GB aparentes. Time Machine está copiando un respaldo con estimación de1.79TB/23.35millones de archivos; no se considera una copia completa verificada. Los recorridos actuales son parciales y conservan errores de privacidad. Nunca sumar padres e hijos o prometer que los bloques sumados sean recuperación física exclusiva.

El mantenimiento antiguo cada6h ya fue deshabilitado y descargado estando detenido; se preservaron plist y script. Incluía podas Docker genéricas y archivado con --force. No reactivarlo ni ejecutarlo para esta tarea. Ver automation-audit.md y evidence/maintenance-paused.json.

Meta: un mecanismo periódico que registre espacio y crecimiento, prepare alcance verificable y solo elimine generados de rutas exactas cuando el dueño apruebe la política. Juez: pruebas con datos/servidor propios, mutación que enrojece una guarda, verificación del servicio y mediciones antes/después. No borrar nada real antes de aprobación.

Modelos: Sol coordina y juzga. Luna y Haiku ya no están expuestos; implementación/evaluación con Sol disponible, sin afirmar equivalencia medida. Un autor, una historia y una iteración, sin builds grandes durante presión. Dos jueces ciegos antes de implementar.

## US001 — CLI y programación de mantenimiento

Ownership: scripts/resource_maintenance.py (nuevo), scripts/test_resource_maintenance.py (nuevo), scripts/recursos.py (solo dispatch disco), scripts/resource_storage.py (solo raíces aprobadas), scripts/install_disk_maintenance.py (nuevo). No editar mutadores heredados de worktrees, su instalador, ni frontend nativo.

### SPEC_DONE — interfaz pública

`recursos disco estado [--json]`: lectura ligera, sin recorrer árboles ni arrancar Docker. Reusar resource_capacity.disk_metrics para /System/Volumes/Data y stat de la ruta exacta Docker.raw. Separar aparentes/asignados/capacidad disponible. Muestreo con UTC/status/source y desconocidos explícitos. Aviso >=85% ocupado; crítico >=90% o disponible<100GiB. El umbral y las unidades se publican; no presentar caché/ocupación como presión de RAM. La auditoría debe funcionar sin la app y sin una política de borrado.

`recursos disco auditar [--json]`: persiste muestra/historial acotado en RESOURCE_GUARD_STATE/maintenance con directorio0700 y archivos0600, archivo temporal y rename atómico. Un lock no bloqueante evita corridas simultáneas. Máximo120muestras, sin crecer logs indefinidamente. Conserva última observación válida con su fecha, jamás la rejuvenece al fallar. Ningún du/Git/proceso/Docker/backup mutante. Time Machine se consulta solo con `tmutil status` acotado; interpretar plist con plistlib y no regex frágil. Fallo o ausencia es unknown, no respaldo detenido. No hacer limpieza en auditar.

`recursos disco politica --archivo JSON [--json]`: validar y mostrar el alcance de una política PROPUESTA, sin habilitarla ni eliminar. Máximo16 destinos, rutas absolutas exactas, sin solapamientos ni ancestros/symlinks, bajo el home del usuario actual y distintos del home. Solo directorios generados reconocidos por el motor (node_modules, .next y .next-*, target, dist, build, .expo, .turbo, coverage, __pycache__, .pytest_cache, .venv/venv). Nunca raíces genéricas de cachés, sesiones, backups, Docker, volúmenes, imágenes, snapshots, Papelera, .git, credenciales, temporales o datos personales. La lista de nombres no prueba elegibilidad: Recovery seguirá decidiendo con evidencia fresca.

Cada destino registra identidad del padre directo (device/inode/uid) y operación `purge_generated`. El directorio objetivo puede regenerarse con otro inode; el padre aprobado no puede ser sustituido. Si no existe el objetivo, marcar absent sin inventar0bytes. La política necesita version1, owner_uid, targets, cooldown_seconds (>=86400), max_targets_per_run (1..16), enabled=false y approved=false al proponer. Campos desconocidos/tipos bool como enteros, NaN/Inf, destinos duplicados o fuera de alcance se rechazan. No resolver symlinks para convertir una ruta no autorizada en autorizada.

`recursos disco activar --archivo JSON --confirmacion DIGEST`: solo después de que el dueño apruebe el alcance visible. La confirmación debe vincular la serialización canónica de todos los campos/rutas/identidades/límites, no una frase genérica. Guarda política aprobada con permisos privados y fecha. No ejecutar inmediatamente ni activar el job de forma implícita. No permitir editar una política aprobada sin volver a proponer/aprobar; cualquier cambio invalida digest. Este comando es una capacidad administrativa local: el agente de esta tarea NO lo invoca antes de aprobación explícita en chat.

`recursos disco ejecutar [--json]`: usa el único lock de mantenimiento. Sin política aprobada => audita y `awaiting_approval`; ninguna mutación. Si política aprobada, valida otra vez fichero/digest/owner/parentes/ausencia de symlinks/alcance. Consulta capacidad mediante callback a recursos.capacity_assessment (sin import circular) y Time Machine. Defer o unknown, respaldo activo/unknown, historial de enfriamiento vigente, backend no disponible o cualquier evidencia insuficiente => resultado explícito y ninguna eliminación. Máximo180s de trabajo total; no loops infinitos ni reintentos de mutación tras resultado incierto.

### SPEC_DONE — integración con el motor de almacenamiento

No implementar borrado, trash, rmtree, prune ni remove de git nuevos. Reusar exclusivamente el servidor existente y sus endpoints autenticados /api/storage/volumes, /scans, /scan, /plans, /execute y /operation. Resolver destinos únicamente a partir de IDs opacos emitidos por el servidor y cotejar la ruta exacta aprobada. Crear plan fresco con operación purge_generated; comprobar que todos los destinos del plan son los aprobados (sin padres/hijos adicionales ni cambios de operación). Solo entonces devolver al servidor su nonce/confirmation y `irreversible_acknowledged=true` amparado por la política explícita del dueño. El servidor mantiene todos sus límites e invariantes; ningún aumento de límites o excepción a actividad/Git/TCC.

Para disponer de ámbitos pequeños sin recorrer todo Home, `resource_storage.default_roots()` puede añadir las rutas de una política aprobada válida al iniciar el motor. Configuración local de confianza, no rutas recibidas por HTTP. Sin política o con archivo inválido: raíces originales siguen funcionando; error queda en diagnóstico de mantenimiento. IDs reales del servidor, nunca IDs inventados. Cambiar política requiere reinicio seguro del motor antes de que una raíz nueva esté disponible; el runner informa `engine_refresh_required`, no reinicia ni mata automáticamente. El código de esta tarea no sustituye una app instalada ni cambia el motor vivo sin autorización posterior.

Cliente local: solo http://127.0.0.1:<puerto> de panel.json, token en header, nunca imprimir URL/fragmento/token. Leer fichero con validación de dueño/tipo/permisos/tamaño y verificar PID/inicio del servidor; no seguir un panel.json ajeno/symlink ni enviar token a servidor remoto. HTTPtimeouts y lecturas <=1MiB; paginar <=200, máximo10000objetos. No arrancar app/Docker ni habilitar privilegios. Si hay escaneo/operación del usuario activa, respetar409 y aplazar.

Escanear un destino cada vez por su raíz aprobada del catálogo. Recoger todas las páginas y exigir estado terminal y cobertura completa del objeto. La app ya protege el worker y Recovery. Antes de ejecutar cada plan se vuelve a comprobar política/gates/parentes y presupuesto. Recoger el resultado del mismo operation_id hasta terminal o deadline; un timeout tras aceptación es unknown y queda persistido, nunca se reenvía execute. Tras reinicio, recuperar ese mismo operation_id antes de considerar más trabajo; no limpiar otro destino mientras el resultado anterior sea desconocido. Registrar intención y resultado de manera durable ANTES/tras el envío, sin tokens secretos en recibos públicos. Si falla guardar el journal, no iniciar mutación. Cooldown conservador tras resultado aceptado/desconocido para evitar tormentas de reconstrucción.

El plan solo se puede ejecutar si el objeto del target exacto está clasificado elegible como generado y sin protecciones. Archivos rastreados, credenciales, Git anidado, procesos/escritores/proyecto activo o evidencia incompleta siguen bloqueados por Recovery. Un rechazo no convierte el destino en libre ni dispara una alternativa. Los bytes del plan no equivalen a espacio físico exclusivo. Registrar capacidad del volumen antes y después como cambio observado con actividad concurrente, no como cifra atribuible garantizada.

### Programador

scripts/install_disk_maintenance.py --output DIR prepara un plist revisable; --install instala una etiqueta NUEVA agency.marketinc.disk-maintenance, intervalo21600s, LowPriorityIO, Nice15 y timeout del comando interno180s. Ejecuta `recursos disco ejecutar --json`, que por defecto solo audita. No reactivar ni sobrescribir el job antiguo. No reemplazar plist ajeno: validar que un existente coincide con esta tarea o usar salida separada. Instalar el modo de auditoría está autorizado como parte de la automatización solicitada; activar la política de borrado sigue requiriendo la aprobación concreta. No meter lógica de borrado en shell/launchd ni lanzar scans pesados por RunAtLoad si los gates no permiten. No bucles watch.

### Criterios y pruebas

1. Sensor válido/ausente/fallo, unidades, umbral90%, historial limitado/atómico y lock concurrente. Ningún mutador ejecutado por auditar ni por defecto.
2. Política: digest afecta cualquier campo; rechaza ruta general, datos personales, symlink, inode del padre cambiado, propietario falso, solapamiento, tipo inválido/corrupción y edición posterior.
3. Gates: capacidad defer/unknown, tmutil activo/fallido, cooldown y409 => ni scan ni execute. Consulta tmutil real se prueba con salida plist/macOS fixture propia; no tocar Time Machine.
4. Recorrido/plan: scopeID servido, objeto exacto, paginación/cobertura, plan sin destinos extra. Fichero de política jamás permite rutas arbitrarias en HTTP.
5. Ejecución: flujo fresco confirmado con servidor local propio que reproduce contratos; resultado conservado tras reinicio; crash/error de persistencia antes del envío => cero execute; timeout después de aceptar => unknown sin replay. El evaluador rompe una guarda en copia aislada y el test debe fallar.
6. Plist y dry-run del programador, permisos privados, no comandos Docker/Git ni borrados propios. Integración no modifica señales/cola/acciones existentes. Suite Python previa sigue pasando cuando haya capacidad.
7. Diagnóstico actual conserva cobertura parcial y los errores TCC; no inventar atribución exacta de SystemData ni recuperación física. Ningún borrado real antes de presentar las rutas, operación y efecto al dueño.

### Assumptions
- Limpieza recurrente significa únicamente generados de rutas exactas expresamente aprobadas, en momentos elegibles; no limpieza universal del sistema ni apagado de trabajo ajeno.
- Si el motor no admite/protege un destino, se mantiene protegido. No ampliar clasificadores en esta historia para hacer que un candidato pase.
- Alcance sin frontend: CLI y job nuevo; Almacenamiento existente muestra los scopes/planes/operaciones cuando el motor cargue la política.

## Estado
- [ ] Juicio del contrato.
- [ ] Implementación y pruebas.
- [ ] Evaluador y regresión.
- [ ] Auditoría periódica instalada y comprobada.
- [ ] Inventario y propuesta concreta de recuperación; autorización del dueño para datos exactos antes de activar purga.
