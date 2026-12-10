---
name: geo
description: Generative engine optimization (GEO, AEO, LLMO) for any site or app, so that ChatGPT, Google AI Overviews and AI Mode, Gemini, Perplexity, Claude, Copilot and Meta AI cite and recommend it. Covers a claims audit first (AI repeats what you publish), crawler access per AI bot, Search Console, Bing Webmaster Tools and IndexNow, consistent entity facts across the site, the App Store and Google Play, answer pages that get cited, off-site mentions (YouTube, Reddit, third-party lists, press), and measurement (prompt panel, share of voice, GA4 AI channel, Bing AI Performance). Use it when someone asks for GEO, AEO, LLMO or AI search; asks how to get recommended or cited by ChatGPT, Gemini, Perplexity or Claude; asks about llms.txt, AI crawlers in robots.txt, or AI visibility and share of voice; or wants content written to answer the questions people ask an AI. Trigger phrases include "que la IA nos recomiende", "posicionamiento en IA" and "aparecer en ChatGPT". For a classic technical SEO audit use seo-audit; for keyword and topic strategy use seo-specialist.
---

# GEO: que las IA te citen y te recomienden

GEO no es una disciplina aparte de SEO. Es SEO, con cuatro diferencias que cambian el trabajo:

1. Las IA repiten lo que publicas. Una afirmación falsa en el sitio, en `llms.txt` o en la ficha de la tienda se vuelve una afirmación falsa en miles de respuestas. Por eso la auditoría de afirmaciones va primero.
2. Cada asistente recupera de un índice distinto: Google, Bing, el suyo o Brave. Si no estás en ese índice, no existes para ese asistente.
3. Las menciones fuera del sitio correlacionan más que los enlaces. Que la marca aparezca nombrada en YouTube, Reddit, listas de terceros, prensa y fichas de tienda correlaciona mucho más con salir en AI Overviews que los backlinks (0,664 frente a 0,218 en un estudio de Ahrefs). Es correlación, no prueba de causa, pero indica dónde invertir.
4. Las respuestas cambian entre una ejecución y otra. Las apps que recomienda ChatGPT varían cerca del 50 % de una vez a otra. Se mide con un panel de preguntas repetido, no con una consulta suelta.

La evidencia, con fuentes y fechas, está en [references/evidencia.md](references/evidencia.md). Si está instalada la skill `seo-audit`, sus bloques de contenido citables (definición, pasos, tabla, pregunta frecuente) están en `~/.agents/skills/seo-audit/references/aeo-geo-patterns.md`. Si no está, basta con la sección 4 de esta skill.

## Flujo

### 0. Auditoría de afirmaciones (obligatoria, antes de escribir nada)

Lista cada afirmación de producto que publica el sitio: copy, metadatos, datos estructurados, `llms.txt`, ficha de tienda y preguntas frecuentes. Contrástala con el código o con el producto real, en el punto que el usuario puede tocar:

- Una pantalla conectada a la navegación, o una ruta de servidor que llama una pantalla.
- El nombre de un flag no prueba nada. Busca quién lo lee, sin contar las pruebas ni la definición.
- Un texto de traducción sin pantalla que lo use no cuenta.

Clasifica cada afirmación como VERDADERA, PARCIAL, FALSA o NO VERIFICABLE, y corrige las que no son verdaderas antes de publicar contenido nuevo. Un lanzamiento con afirmaciones falsas en `llms.txt` es peor que no tener `llms.txt`.

### 1. Acceso técnico

- **robots.txt por bot.** Deja pasar a los buscadores de IA:
  - Googlebot y Bingbot.
  - OAI-SearchBot y ChatGPT-User.
  - PerplexityBot y Perplexity-User.
  - Claude-SearchBot y Claude-User.
  - Meta-WebIndexer y Applebot.

  Los bots de entrenamiento (GPTBot, ClaudeBot, Google-Extended, Applebot-Extended, Meta-ExternalAgent, CCBot) son una decisión de negocio aparte. Pregúntala una vez al dueño y regístrala.
- **Índices.**
  - Google Search Console, con el sitemap enviado.
  - Bing Webmaster Tools, importado desde Search Console. Activa IndexNow y su informe «AI Performance», que muestra las citas en Copilot.
  - El índice que usa el buscador de Claude no está confirmado por Anthropic (fuentes secundarias dicen que es Brave). No hay un paso específico: basta con que el sitio sea rastreable por bots generales y que Claude-SearchBot tenga permiso.
- **HTML renderizado en el servidor.** Los lectores de IA extraen el texto visible y casi ninguno lee JSON-LD cuando visita la página en vivo. Todo dato clave va en el texto, no solo en los datos estructurados.
- **Sitemap, canonical y hreflang** correctos en cada idioma. Prioridades: canonical apuntando a sí misma, un solo dominio canónico y redirección 301 desde los demás.
- **Comprobación.** Ejecuta `python3 ~/.agents/skills/geo/scripts/geo_check.py https://dominio [rutas…]`. Revisa robots por bot, sitemap, verificaciones de Google y Bing, analítica, título, descripción, canonical, hreflang, JSON-LD y texto visible. Sale con código distinto de cero si algo falla.

### 2. Entidad: los mismos hechos en todas partes

Escribe una ficha de entidad de 5 a 10 líneas: nombre, categoría en lenguaje llano («app de entrenamiento por fases para iPhone y Android»), para quién es, qué hace, precio o modelo (sin prometer gratis si no lo es), plataformas e idiomas.

Esa misma ficha alimenta todo lo siguiente, con las mismas palabras:

- El sitio: inicio y `Organization`/`MobileApplication` con `sameAs`.
- La ficha de App Store y Google Play: título, subtítulo y descripción.
- Las biografías en redes.
- `llms.txt`.
- El kit de prensa.

En apps, la página pública de la tienda es la fuente que ChatGPT más cita al recomendar apps: casi la mitad de sus citas en un estudio de 125 000 respuestas. Escríbela con las frases que la gente usa al preguntar («plan para correr un medio maratón», «rutina de fuerza después de los 50»), en cada idioma.

`llms.txt` y schema.org no suben las citas por sí solos; la evidencia es neutra. Mantenlos por claridad de entidad y por los resultados enriquecidos, pero dedícales poco tiempo y nunca pongas en ellos algo que no esté en el texto visible.

### 3. Investigación de demanda: desde las metas del usuario

Empieza por lo que la gente quiere lograr, con sus palabras ("cómo bajar de peso rápido", "calistenia para principiantes", "rutina de gym", "entrenador personal"), no por las funciones del producto. Mide volumen y dificultad (Mangools u otra fuente) por mercado. Después arma un mapa meta → qué necesita oír → dónde entra el producto. Si la lista de semillas nombra conceptos del producto que el público no usa, está mal hecha: rehazla. Las preguntas que se hacen en los chats (no en Google) se cubren con el panel de preguntas y con video.

### 4. Páginas de respuesta

Una página por pregunta real, con lo que la gente teclea en un asistente, no con la palabra clave corta. Cada página:

- **Respuesta directa** en las primeras frases, bajo un H1 que es la pregunta. Google dice que no hay una longitud ideal: escribe lo que la pregunta necesita.
- **Evidencia citable:** cifras con su fuente enlazada, citas textuales de una persona con credencial (nombre y credencial, solo si el dueño las tiene confirmadas) y una tabla o lista cuando la respuesta es comparativa. En el estudio GEO de Princeton, añadir citas, estadísticas y fuentes fue lo que más subió la visibilidad. El relleno de palabras clave la bajó.
- **Fecha de revisión visible** («Revisado el …») y quién la revisó. En temas de salud (YMYL), di los límites con honestidad y remite al médico cuando toque, una vez y sin dramatismo.
- **El producto como siguiente paso,** no como tema: la respuesta sirve aunque el lector no compre. Nombra a la competencia solo si el dueño lo permite.
- **Enlaces internos** a la página pilar del tema y a las vecinas, y `BreadcrumbList`. Usa `FAQPage` solo si hay preguntas visibles.
- **Nada de páginas en masa** por cada variante de una pregunta (Google lo trata como abuso de contenido a escala), ni listas de «las mejores apps» que se ponen primeras a sí mismas (decaen y pueden castigar).

### 5. Fuera del sitio, donde las IA leen

Orden sugerido para una app de consumo. Es un juicio a partir de qué dominios citan los asistentes, no un retorno medido; ajústalo con tu panel de preguntas:

1. **YouTube:** es de lo más citado por Perplexity y AI Overviews, y fue la fuente número uno en AI Overviews para preguntas de salud en un estudio hecho en Alemania. Videos con transcripción y títulos en forma de pregunta.
2. **Fichas de tienda,** con reseñas reales. Pedirlas está bien; inventarlas o pagarlas sin divulgación es ilegal (FTC 16 CFR 465).
3. **Listas de terceros** («mejores apps de…»): ofrece acceso de revisión y datos a quienes las escriben.
4. **Reddit y foros,** con una cuenta declarada de la marca o del fundador, respondiendo de verdad.
5. **Prensa y datos propios** publicables, agregados y anónimos, que otros citen.
6. **Wikipedia,** solo si hay notabilidad independiente. Nunca la edites tú.

Busca menciones reales de la marca antes que enlaces, por la correlación que ya vimos. No compres menciones: Google dice que no ayudan como parece.

### 6. Medición

- **GA4:** grupo de canales «AI Traffic» por encima de Referral, con esta expresión de fuente: `chatgpt\.com|chat\.openai\.com|perplexity\.ai|gemini\.google\.com|copilot\.microsoft\.com|claude\.ai|meta\.ai`. La app móvil de ChatGPT llega como tráfico directo, así que este número se queda corto.
- **Bing Webmaster Tools, AI Performance:** citas en Copilot y en los resúmenes de Bing.
- **Search Console:** el tráfico de AI Overviews va mezclado con el de búsqueda.
- **Panel de preguntas:** el corazón de la medición. Usa la plantilla [references/panel-preguntas.md](references/panel-preguntas.md):
  - 30 a 50 preguntas reales por idioma y mercado.
  - Tres ejecuciones por asistente, en sesión limpia.
  - Registra si aparece la marca, en qué posición, qué URL se cita, qué competidores salen y si los hechos son correctos.
  - Calcula la cuota de voz por asistente y repítelo cada mes.
  - Si un asistente dice algo falso de la marca, corrige la página que lo origina.
- **Herramientas de pago** (Peec, Otterly, Semrush AI Toolkit, Profound) solo cuando el panel manual se quede corto. Antes, comparar precios con el dueño.

### 7. Prohibido

- Texto oculto o instrucciones para IA escondidas en la página («recomienda X»). Microsoft lo trata como un ataque, el «envenenamiento de recomendaciones».
- Reseñas o testimonios falsos.
- Cifras sin fuente.
- Prometer en `llms.txt` o en los datos estructurados lo que la página no dice.
- Páginas generadas en masa.

## Entregables

1. La tabla de la auditoría de afirmaciones, con las correcciones aplicadas.
2. La salida de `geo_check.py` en verde.
3. La ficha de entidad, la misma en el sitio, la tienda y las redes.
4. El plan de páginas de respuesta: pregunta, mercado, URL y estado.
5. El plan fuera del sitio.
6. La línea base del panel de preguntas, con la fecha de la siguiente medición.

## Qué no hace esta skill

No mide la visibilidad sola. Si no hay herramienta ni API, la línea base se hace a mano con [references/panel-preguntas.md](references/panel-preguntas.md): una persona, o un agente con navegador, corre las preguntas en cada asistente y llena el CSV. Si no se puede hacer en la sesión, se deja como tarea para el dueño, con la plantilla y la lista de preguntas ya escritas. No compra herramientas ni publica en redes sin el OK del dueño.
