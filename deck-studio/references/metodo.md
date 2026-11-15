# Método · guion primero, cobertura, una idea por lámina

El deck v6 de la defensa ante América Móvil (15-nov-2026) salió bien a la primera revisión porque el guion y la matriz de cobertura existieron antes que una sola línea de HTML. Los decks v3, v4 y v5 se rehicieron porque se diseñó primero y se pensó después.

## 1. Entrada: qué leer antes de escribir

- **Lo que pide el cliente**, en sus documentos: RFP, guía de evaluación, agenda, correo de invitación. El orden del deck es el del documento que califica (la guía de requisitos), no el de una lista de agenda copiada de otro proceso. En AMX la agenda traía la lista de otro concurso; el orden correcto eran los once temas de la guía PCA.
- **La marca real**: tokens, logos y tipografía del producto (DESIGN.md, archivo de tokens, la home). Nunca adivinarlos.
- **La UI real del producto**: sus pantallas en el repo, HTML de maquetas existentes o capturas. De ahí sale la réplica.
- **Las cifras verificadas** con su fuente (base de producción, ensayo con fecha, documento del cliente). Lo que no tenga fuente no entra en pantalla.
- **La memoria y la retro previa**: retros del usuario sobre decks anteriores (las de AMX están resumidas en [reglas-duras.md](reglas-duras.md)).

## 2. Guion (`guion.md`), antes del HTML

Encabezado: quién presenta, ante quién, cuánto dura, en qué orden y por qué. Luego, por lámina:

- **ID · capítulo**, y de qué material previo sale.
- **Titular**, con sus cambios por paso si el titular cambia.
- **Se ve**: la escena, dibujada desde el mecanismo de la idea (un flujo que cruza una lente, una matriz que pasa del caos al orden, puntos que se encienden de mil en mil).
- **Revelado**: qué entra en cada paso. La lámina se construye; ningún paso es decorativo.
- **Boceto ASCII** a 64 columnas.
- **Nota del presentador**: lo que se dice, con las cifras en palabras. La nota cuenta; la pantalla muestra.

Formato completo: [`plantilla/guion.md`](../plantilla/guion.md). El usuario aprueba el guion (texto + ASCII) antes de construir. Si el deck es grande, se construye primero un prototipo de 4 o 5 láminas representativas y se pide el visto bueno al patrón antes de hacer el resto.

## 3. Matriz de cobertura (`COBERTURA.md`)

Cuatro tablas, formato en [`plantilla/COBERTURA.md`](../plantilla/COBERTURA.md):

1. **Agenda o temas del cliente → lámina dueña y láminas de apoyo.** Todo punto que el cliente va a calificar tiene dueña.
2. **Requisitos obligatorios → lámina** y cómo se responde.
3. **Mensajes únicos**: cada mensaje se dice una sola vez, en su lámina dueña. Si otra lámina necesita tocarlo, lo hace con otra cifra o desde otro ángulo. En el v5, «nos conectamos a todo» aparecía tres veces antes de llegar a su diagrama; la retro lo marcó como repetitivo.
4. **Cifras y su fuente**.

## 4. Una idea por lámina, construida con revelado

- Ni **muro de datos** (v4: la pantalla llena de todo desde el primer segundo) ni **láminas sueltas sin contexto** (v5: una cifra por lámina, sin relación entre ellas). El punto medio aprobado: una lámina que arranca con una cosa y se completa paso a paso. Lo que en el v5 eran tres o cuatro láminas es una sola en el v6.
- Patrón base: **la lista se acumula a la izquierda y el visual cambia a la derecha** (la fila activa crece; las anteriores quedan atenuadas). Ver [patrones.md](patrones.md).
- **Composición**: título a la izquierda junto a su visual cuando la lámina es título + un visual, centrado en vertical; arriba y a todo lo ancho sólo si el visual ocupa la pantalla entera. Un título solo arriba con aire desperdiciado debajo fue retro directa.
- **Números grandes**: la cifra activa a 120–200 px. Cada cifra con su contexto (denominador, comparación o equivalencia: «433 h = 18 días de audio, analizados en 108 min»). Una cifra que no se entiende sola se dimensiona: días, años, veces más rápido.
- **Fondo por capítulo**: blanco por defecto; el color profundo de la marca en portada, escala y cierre; noche en seguridad; piedra en casos o producto. El cambio de fondo le dice a la audiencia que empezó otra cosa.
- **Réplica fiel de la UI real**: si el producto ya tiene pantallas, se replican en HTML con sus clases, tipografía, colores y un espacio Demo, y un cursor las recorre. Así la audiencia ve el producto, no una promesa en una lámina («ya veremos si es cierto cuando veamos la demo» deja de existir).
- **Movimiento con sentido**: la portada nunca está quieta (la onda de una llamada que siempre respira; un flujo que nunca se detiene). Cada paso tiene una transición que se ve correr.

## 5. Copy desde el valor

- Cada titular dice qué gana el cliente, en sus palabras. «Tres plataformas integradas resuelven este reto desde el primer día» en lugar de «Diez productos de IA. Tres resuelven este reto».
- Concreto en lugar de genérico: «Cada país opera con su infraestructura y sus herramientas actuales» en lugar de «cada país conserva lo que ya tiene».
- Hablar bien de lo que el cliente ya hizo: su proyecto anterior es un caso de éxito sobre el que se construye, nunca un problema que venimos a arreglar.
- Pasar el texto visible por `/copywriting` y `/humanizer` antes del QA.
- El vocabulario del sistema: antes de nombrar algo en pantalla, buscar cómo se llama ya en el producto y en los documentos del cliente.

## 6. Entrega

`deck.html` (un archivo, sin red) + `guion.md` + `COBERTURA.md` + `RETRO-ATENDIDA.md` (si hubo retro: cada punto textual → qué se hizo → dónde) + `qa/RESUMEN-QA.md`. Ruta clicable en el chat. Teclas: → y espacio avanzan, ← regresa, N notas, B respaldo, F pantalla completa, P oculta el pie.
