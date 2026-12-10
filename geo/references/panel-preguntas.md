# Panel de preguntas: medir si las IA te recomiendan

Mide la cuota de voz en asistentes de IA sin herramientas de pago. Se repite cada mes con las mismas preguntas, para comparar contra sí mismo.

## 1. Las preguntas (30 a 50 por idioma y mercado)

Escríbelas como las teclea una persona en un chat, no como palabras clave. Reparte por intención:

| Intención | Proporción | Ejemplo (app de entrenamiento) |
|---|---|---|
| Recomendación sin marca | 40 % | «¿Qué app me arma un plan de fuerza y cardio para bajar de peso?» |
| Problema o pregunta de fondo | 30 % | «¿Es seguro el plan de gimnasio que me dio una IA?» |
| Comparación o alternativa | 15 % | «¿Qué app de entrenamiento se ajusta a cómo dormí?» |
| Marca (exactitud) | 15 % | «¿Qué es FitIQ?», «¿FitIQ funciona con Garmin?» |

Usa el vocabulario local: México («rutina», «gym»), España («entreno», «gimnasio») y EE. UU.

## 2. Ejecución

- Asistentes: ChatGPT (con búsqueda), Google (AI Overviews o AI Mode), Gemini, Perplexity, Claude, Copilot y Meta AI si aplica al mercado.
- Corre cada pregunta tres veces por asistente, en una sesión sin historial o en incógnito. Las respuestas cambian entre ejecuciones; en ChatGPT, cerca del 50 % de las apps recomendadas cambia de una vez a otra (AppTweak).
- Fija el país y el idioma de la sesión cuando el asistente lo permita.

## 3. Registro (una fila por pregunta, asistente y ejecución)

```csv
fecha,mercado,idioma,asistente,ejecucion,pregunta,intencion,menciona_marca,posicion,url_citada_propia,urls_citadas,competidores,hechos_correctos,nota
2026-12-10,MX,es,chatgpt,1,"¿Qué app me arma un plan de fuerza y cardio?",recomendacion,no,,,"youtube.com/...;reddit.com/...","A;B",n/a,
```

- `posicion`: el lugar de la marca en la lista recomendada. Se deja vacío si no aparece.
- `hechos_correctos`: sí, no o n/a. Si es «no», anota el error y busca la página de origen (tuya o de un tercero) para corregirla.

## 4. Cálculo

- **Cuota de voz por asistente:** preguntas con mención de la marca en al menos 2 de 3 ejecuciones, divididas entre el total de preguntas del asistente.
- **Cuota de citas:** respuestas que citan una URL propia o la ficha de la tienda, divididas entre el total de respuestas.
- **Exactitud:** respuestas de marca con los hechos correctos, divididas entre las respuestas de marca.
- **Fuentes que más pesan:** cuenta los dominios citados. Ahí se decide dónde conseguir menciones fuera del sitio.

## 5. Ritmo

- **Línea base:** antes de publicar contenido nuevo.
- **Mensual:** las mismas preguntas. Agrega preguntas nuevas en una pestaña aparte para no romper la serie.
- **Reporte:** cuota de voz por asistente y mercado, más el cambio contra el mes anterior, los 5 dominios más citados y los errores de hechos encontrados con su corrección.
