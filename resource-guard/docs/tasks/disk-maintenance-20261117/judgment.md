# Juicio del mantenimiento

PRD inicial: rechazado por ambos jueces. No implementar purga recurrente con ese contrato. Hallazgos compartidos: raíz exacta no clasifica como generada, falta vínculo del padre aprobado en servidor, respuesta de execute perdida sin operation_id, instalación0.8 no carga módulos nuevos. También deben corregirse los límites de runner frente a worker, revocación, journals desconocidos/llenos, listener/cliente HTTP y garantías reales de escritores.

P0 separado US001-audit.md: auditoría pasiva aprobada por A; B pidió no-clobber también para --output. Incorporado explícitamente junto a Docker.raw no-follow, prueba de hijo tmutil colgado/salida excesiva y límite de syscall kernel. Las correcciones son concretas y están en el contrato. JUICIO_APROBADO solo para P0, sin autorización de eliminar datos.

P1 mantiene el objetivo de limpieza: corregir contrato y basarlo en rutas y efectos medidos; no habilitar por silencio ni por aprobación de un juez. La única aprobación de borrar/activar purga tiene que venir del dueño.
