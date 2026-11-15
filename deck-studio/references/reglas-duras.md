# Reglas duras

Cada una salió de una retro real (deck AMX v3–v6, nov-2026). El build (`motor/build.mjs`) hace cumplir las que se pueden medir en texto; el QA (`motor/qa*.py`), las que se miden en pantalla. Las demás las revisa quien construye antes de enseñar nada.

| Regla | Por qué | Quién la hace cumplir |
| --- | --- | --- |
| **Cero metanotas, antetítulos-instrucción y estados.** Nada de «DIEZ PRODUCTOS DE IA · CADA UNO CON SU RESULTADO», «ejemplo», «en construcción», «pendiente», «próximamente», «beta», «roadmap» | Un antetítulo así es una instrucción para quien construye, no contenido para el cliente; un estado le dice al comprador que el producto no está listo | Build: candado de términos, clases `eyebrow/kicker/antetitulo`, líneas de 4+ palabras en mayúsculas |
| **Cero competidores, proveedores y modelos** en pantalla y en notas | Nombrar al competidor le regala la conversación; nombrar al proveedor o al modelo convierte el producto en una reventa | Build: lista base + `deck.json → prohibido` con los del cliente y su sector |
| **Sin costo propio** (margen, costo interno, costo por GPU o por token) | El costo es nuestro; al cliente se le muestra precio y valor | Build: candado |
| **Nada abre en negativo ni «no es X, es Y» / «X, no Y»** | Abrir en negativo pone en la cabeza del cliente justo lo que se niega | Build: revisa cada frase visible y cada cadena de las notas. Un dato que sí es negativo («sin servicio» como etiqueta) va en `deck.json → frasesPermitidas` |
| **Sólo cifras con fuente.** Cada lámina con una cifra trae su `.fuente`; la proyección va rotulada `cálculo` | Una cifra sin fuente es una promesa; la defensa se gana con evidencia | Build: lámina con dígitos visibles sin `.fuente` falla (escape: `data-sin-fuente="motivo"`) |
| **Toda lámina lleva nota del presentador** (`NOTAS.<ID>`) | La pantalla muestra; la nota cuenta | Build |
| **Las animaciones que no arrancan se arreglan; nunca se quitan.** Tampoco se reemplazan por respaldos estáticos | Quitar el revelado para «arreglar» una lámina fue lo que más molestó en la retro; el ritmo del revelado es lo que se aprobó | QA de animación: lo que entra va a media opacidad a los 120 ms y la captura a mitad difiere de la final. Arreglo típico: el motor fuerza un reflujo (`void sec.offsetWidth`) antes de encender lo que entra |
| **El prototipo sólo navega lo construido** | Un contador «3 / 20» con la lámina 2 sin construir se leyó como «el slide 2 no se ve» | Motor: el pie y el contador filtran los ids sin `<section>`; build: lámina huérfana (fuera de `caps`) falla; `DECK_SOLO` construye una tanda |
| **Un solo HTML, sin red** | Se presenta en Teams, a veces sin conexión fiable; un CDN caído deja la lámina en blanco | Build: rechaza `src`/`href`/`url(` hacia la red, `@import`, `<script src>`; QA: cuenta peticiones externas reales |
| **Sin riel lateral**; pie de 64 px con capítulos numerados y progreso por paso | El riel robaba 272 px a cada lámina; el pie no invade y además dice dónde va la presentación | Motor |
| **Sin cards repetidas ni pills** para listas; los casos van como tarjetas propias con su miniatura, nombre, área y quién actúa | Las pills se leyeron como «horrendas»; si ya existe la tarjeta bien hecha de un caso, se usa | Revisión |
| **Réplica fiel de la UI real** cuando el producto tiene pantallas | La audiencia cree lo que ve funcionar | Revisión |
| **Mensajes una sola vez** | Repetir «nos conectamos a todo» tres veces se leyó como relleno | `COBERTURA.md` §3 |
| **Animaciones también con «reducir movimiento»** (`REDUCE = false`) | El equipo del presentador puede tener la opción activada y el deck se vería muerto | Motor |
| **Coma de millares en es-MX y en-US; punto en es-ES** | La audiencia lee números según su país | `fmt()` en `base.js` según `deck.json → lang` |
| **Nunca nombres de clientes reales en la plantilla**; en un deck real, sólo con permiso y sin nombrar a otros clientes | Confidencialidad | Revisión |
