# Método: Eisenhower + OKR + valor esperado

## Por qué las tres capas
- **OKR** dice qué importa este ciclo. Sin él, "importante" es opinión del momento.
- **Valor esperado** (probabilidad × dinero) desempata entre cosas igual de alineadas. El dueño trabaja primero el proyecto con más probabilidad, más cercano y más dinero; el segundo cercano pero de mucho menos dinero va detrás.
- **Eisenhower** convierte el puntaje en acción: hacer, agendar, delegar o archivar. El puntaje ordena dentro del cuadrante.

## Fórmula
```
valor_esperado = prob × monto_usd                (trato)
              = fracción[impacto] × mediana(valor_esperado de los tratos)   (sin dinero)
cercanía       = 1 / (1 + días / 30)               (días al cierre o al vencimiento; sin fecha = 90)
alineación     = 1,0 KR · 0,6 objetivo · 0,25 ninguno
puntaje        = valor_esperado × cercanía × alineación
```
Todos los números son supuestos de partida. Cambian con `config` en el JSON de entrada (`prob_por_etapa`, `alineacion`, `urgente_dias`, `urgente_cierre_dias`, `dias_cercania`, `cuota_q2`, `impacto_fraccion`).

## Calibrar la probabilidad (obligatorio antes de confiar en el puntaje)
La tabla `prob_por_etapa` es un supuesto. Para sustituirla por datos: de los tratos cerrados del negocio, tasa de ganados por la etapa en la que estaban N días antes del cierre. Con menos de ~20 tratos cerrados por etapa, decirlo y mantener el supuesto etiquetado. PDG ya guarda la probabilidad por etapa del pipeline (`stageRef.probability`, PRD-64) y el monto en moneda base (`baseAmountCents`); `reunir.py` los usa. La tabla del script queda de respaldo.

## Cuadrantes
| | Urgente | No urgente |
|---|---|---|
| Importante | Q1 hacer ya (o delegar con fecha de hoy) | Q2 bloque protegido en el calendario |
| No importante | Q3 delegar | Q4 archivar con deshacer |

Cuota: reservar al menos el 20 % de las horas del día a Q2, o el día se lo come Q1. Las horas que sobran tras Q1 y Q2 van al Q3 que solo tú puedes hacer.

## Bloques de tiempo
Capacidad = minutos libres de la jornada completa (9–18 h por defecto, igual que PDG) menos lo ocupado del calendario, fusionado. Cada elemento del plan, en orden, ocupa el primer hueco que cabe desde ahora, redondeado a cuartos de hora, contando lo ya colocado: la misma regla que `findSlot` de PDG. Un elemento grande puede quedar después de uno chico si la mañana no tiene hueco suficiente; eso es correcto (no se parte un bloque).

## Delegar bien
Una delegación es un acuerdo, no un aviso: quién, qué, para cuándo, cómo se sabe que está hecho. En PDG es una `Promise` (REQUEST → ACCEPT/DECLINE/contraoferta → COMPLETE) ligada a la tarea, al KR y al trato. Una promesa vencida sin completar es una brecha de integridad y se limpia: se vuelve a prometer con fecha nueva o se declara imposible; nunca se pospone en silencio.

## Escalera de seguimiento (el dueño solo ve excepciones)
1. Al 50 % del plazo: comprobar evidencia, sin aviso.
2. Al 90 % o sin movimiento: recordatorio a quien tiene la tarea.
3. Vencida o bloqueada: excepción al dueño con acción propuesta.
4. Cumplida: se cierra tras verificar la evidencia.
