---
name: Recursos · macOS
description: Herramienta nativa para reconocer el origen del consumo antes de actuar.
typography:
  section-title:
    fontFamily: "-apple-system"
    fontSize: "21pt"
    fontWeight: 600
    letterSpacing: "-0.35pt"
  metric:
    fontFamily: "-apple-system"
    fontSize: "23pt"
    fontWeight: 600
    letterSpacing: "-0.4pt"
  inspector-title:
    fontFamily: "-apple-system"
    fontSize: "19pt"
    fontWeight: 600
  body:
    fontFamily: "-apple-system"
    fontSize: "13pt"
  detail:
    fontFamily: "-apple-system"
    fontSize: "12pt"
  chart-label:
    fontFamily: "-apple-system"
    fontSize: "11pt"
rounded:
  table-banner: "8pt"
spacing:
  detail-gap: "6pt"
  section-gap: "14pt"
  content-inset: "18pt"
  inspector-inset: "22pt"
---

# Design System: Recursos · macOS

## Overview

**Creative North Star: "Lenguaje visual de macOS"**

Herramienta nativa de macOS para reconocer el origen y alcance del consumo antes de actuar. La autoridad visual es el lenguaje del sistema elegido por el usuario: controles SwiftUI y AppKit, sin una identidad web superpuesta.

La densidad favorece la lectura de tareas y mediciones. La selección en la tabla conecta con un inspector; las superficies, estados y símbolos pertenecen a macOS. La implementación es dirigida por código nativo, sin composición raster de referencia.

**Key Characteristics:**
- Barra lateral, toolbar compacta, tabla e inspector nativos.
- Tipografía de sistema y SF Symbols.
- Colores semánticos adaptables a apariencia clara y oscura.
- Sin animaciones continuas.

## Colors

La paleta es semántica y resuelta por macOS; no es una colección de hexadecimales web. El frontmatter omite `colors` porque las identidades SwiftUI/AppKit no son colores CSS. El sidecar conserva estas identidades en una extensión nativa, sin inventar equivalencias ni rampas.

### Primary

- **Acento del sistema:** `Color.accentColor`, azul en las capturas; símbolos de origen, enlaces y gráfica de CPU. El área de la gráfica aplica opacidad (0.09).

### Secondary

- **Advertencia del sistema:** `Color.orange`; CPU superior a 90%, diagnósticos, estado externo y avisos. No significa necesariamente fallo.
- **Éxito del sistema:** `Color.green`; lectura conectada, mensajes de éxito y pruebas aprobadas.
- **Acción destructiva:** rol SwiftUI `.destructive`, con apariencia y confirmación administradas por el sistema; no imponer un rojo fijo.

### Neutral

- **Superficie de ventana:** `NSColor.windowBackgroundColor` en el contenido.
- **Superficie de control:** `NSColor.controlBackgroundColor` en inspector y estado vacío.
- **Texto y jerarquía:** estilos `.primary`, `.secondary`, `.tertiary` y `.quaternary` de SwiftUI.
- **Separación:** `.separator`, `Divider()` y material `.bar` en el pie. La tabla utiliza filas alternas nativas.

**The Semantic Color Rule.** Conservar identidades del sistema y permitir que macOS resuelva apariencia, contraste y estado.

## Typography

La fuente es la de sistema de SwiftUI. `-apple-system` en el frontmatter identifica su familia, no una implementación CSS. Los valores `pt` representan puntos de layout nativo. No hay fuente de marca ni display externa.

### Hierarchy

- **Título de sección:** `section-title`; seminegrita.
- **Lectura de métrica:** `metric`; seminegrita y cifras monoespaciadas, con una línea y reducción mínima de escala (0.8).
- **Título del inspector:** `inspector-title`; seminegrita y texto seleccionable.
- **Cuerpo y mediciones de tabla:** `body`; títulos de fila con peso medio.
- **Detalle, estado y pie:** `detail`; jerarquía secundaria cuando corresponde.
- **Etiquetas de gráfica:** `chart-label`.
- **Encabezados auxiliares:** `.headline` nativo; no fijar su tamaño a partir de una captura.
- **Comandos e identificadores:** `.system(size: 12, design: .monospaced)`. Las cifras usan `.monospacedDigit()` sin convertir todo el cuerpo en monoespaciado.

**The Native Type Rule.** Usar el sistema tipográfico de macOS y reservar la monoespaciada para datos técnicos.

## Layout

Ventana inicial (1,200 × 800 puntos), mínimo (980 × 640). `NavigationSplitView` equilibrado: barra lateral con mínimo/ideal/máximo (180/200/230 puntos). Inspector ocultable con mínimo/ideal/máximo (265/290/350 puntos).

`GeometryReader` limita el split view al ancho y alto disponibles. La columna de detalle contiene contenido y pie; el contenido ocupa el espacio restante. La tabla crece con el alto disponible, con mínimo (120 puntos), y desplaza sus filas dentro de ese espacio. No fijar el alto del contenido a una suma que expulse el pie fuera de la ventana.

Con inspector visible y ventana de menos de 1,100 puntos de ancho, la barra lateral se contrae para preservar la comparación; el control nativo permite recuperarla. Hardware no muestra inspector de procesos ni búsqueda de tareas. Proyectos divide comparación y miembros mediante `VSplitView`, con mínimos de 150 y 180 puntos.

El contenido usa `content-inset` y `section-gap`; el inspector usa `inspector-inset` y scroll propio. El resumen dispone métricas, actividad y tabla verticalmente. El resumen mantiene un área de métricas e historiales desplazable encima de la tabla. El historial de pruebas se revela con `DisclosureGroup`, con scroll limitado (165 puntos).

**The Containment Rule.** Tabla, inspector y pie deben permanecer dentro del espacio de la ventana; las listas desplazan su propio contenido.

## Elevation & Depth

Profundidad mediante superficies semánticas, filas alternas, divisores y selección nativa. No hay sombras personalizadas en las vistas del contenido. El material de toolbar, barra lateral y pie lo administra macOS; no reconstruirlo con sombras web.

## Shapes

Las formas de botones, campos, selección y navegación pertenecen a los controles nativos. Tabla y banner comparten `table-banner`; la tabla añade un contorno `.separator` (0.5 puntos). El estado inicial de la gráfica utiliza una forma redondeada (7 puntos). Los iconos son SF Symbols, no glifos de texto ni imágenes raster.

## Components

### Navigation

`List(selection:)` con estilo `.sidebar`, grupos «Este Mac», «Trabajo» y «Revisión», etiquetas con SF Symbols y recuentos secundarios. La toolbar `.unifiedCompact` reúne búsqueda, actualización, pausa y alternancia del inspector. Los botones de icono tienen ayuda y etiqueta accesible.

### Resource Table

`Table` nativa ordenable y seleccionable, inicialmente por CPU descendente. Columnas de tarea/origen, estado, CPU, RAM y PID; cifras alineadas a la derecha. Título y subtítulo se limitan a una línea; el inspector ofrece el detalle seleccionable. El menú contextual copia datos o revela el proyecto en Finder. Filas alternas con `.inset(alternatesRowBackgrounds: true)`.

### Inspector

Scroll independiente con símbolo, título, estado y datos de la selección. Comandos, rutas e identificadores se ajustan verticalmente y permiten selección. Acciones destructivas `.bordered`, tamaño `.large`, deshabilitadas mientras se ejecutan, abren alerta nativa de confirmación. Sin selección, se muestra una explicación centrada.

### Metrics and Activity

Métricas sin tarjetas individuales, separadas del resto por un divisor. `Chart` de muestras reales: línea de acento (1.8 puntos), área tenue y dominio (0–100). RAM en uso excluye caché reutilizable; el detalle conserva la ocupada incluida caché y sus categorías. Si solo existe la medición antigua, se etiqueta RAM ocupada e incluye caché. Sin historial suficiente, explicación explícita en lugar de una serie ficticia. No hay animaciones continuas.

### Feedback and Empty States

`ProgressView` nativo para carga. Banner con SF Symbol, texto seleccionable y acción «Reconectar» o «Cerrar». Estado vacío superpuesto a la tabla con símbolo, explicación y superficie de control. Pie con indicador, pausa/conexión, hora y aclaración de CPU por núcleo.

### Projects and Shared Presentation

La tabla de proyectos separa carpeta, CPU Mac, RAM RSS y cantidad de procesos; su selección abre miembros e inspector contextual. Raíz, carpeta personal, origen desconocido y compartido conservan identidad propia. `UIFormat` centraliza nombres y compacción de rutas, fecha local y duración: solo sustituye el prefijo real de la carpeta personal por `~`; la ruta exacta sigue en ayuda, copia e inspector. No disponible no se convierte en cero.

### Docker Workspace and Review

Las pestañas Contenedores, Disco y Revisión de uso separan comparación, medición explícita y evidencia. Tabla e inspector conservan estado con símbolo y texto, tiempo de ejecución, CPU/RAM del contenedor, capa escribible, raíz compartible, montajes, redes y fechas independientes. CPU Mac representa capacidad del equipo y equivalentes de núcleos; CPU de Docker tiene otro dominio y no se suma al Mac.

Las acciones se preparan desde la selección y abren una hoja desplazable con destinos, pasos, recursos retenidos, caducidad y controles de confirmación fijados. La aceptación irreversible empieza desmarcada. Resultados por paso, parciales o desconocidos permanecen visibles al navegar; no se deduce éxito de la aceptación HTTP. La capa escribible puede perder datos al retirar un proyecto aunque su tamaño sea desconocido. Se conservan volúmenes, imágenes y cachés; un volumen anónimo puede requerir reconexión manual. Redes externas, compartidas o sin propiedad verificable se retienen; solo una red revisada, vacía y de identidad y propiedad verificadas puede eliminarse.

CPU baja, antigüedad o una lectura ausente de E/S no prueban abandono. Cobertura, métodos y tiempos pertenecen a la evidencia seleccionable. Estadísticas del contenedor, detalle y disco no simulan una misma fecha de medición.

### Menu Bar

`MenuBarExtra` de estilo `.window`, ancho (290 puntos), resumen y botones nativos; «Abrir Recursos» usa `.borderedProminent`.

## Do's and Don'ts

### Do:
- **Do** conservar controles, selección y foco nativos.
- **Do** mantener el contenido dentro de los límites disponibles de la ventana.
- **Do** mostrar mediciones reales y estados de carga, error y vacío explícitos.
- **Do** usar cifras monoespaciadas para mediciones, PID y tiempos; fuente monoespaciada para comandos e identificadores.

### Don't:
- **Don't** sustituir colores semánticos por hexadecimales fijos.
- **Don't** convertir la app en una WebView ni tomar el panel HTML como implementación nativa.
- **Don't** añadir animaciones continuas o datos ficticios.
- **Don't** interpretar varias instancias de diagnosticd como duplicados por sí mismas.
