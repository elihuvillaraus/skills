# Scrollytelling: patrón y trampas medidas

## Patrón

Escena fija (`position: sticky`) + pasos de texto que la atraviesan. Cada paso, al cruzar una línea
de activación, cambia el **estado** del gráfico (énfasis, filtro, anotación) y cuenta su cifra.
No es animación ligada al píxel de scroll: es un cambio discreto con transición de 0.5–0.8 s.

Escalera de técnica, para en el primer peldaño que funcione:
1. `IntersectionObserver` + CSS (lo que usa la plantilla; sin dependencias).
2. CSS scroll-driven animations (`animation-timeline: view()`) para efectos continuos sencillos.
3. GSAP ScrollTrigger sólo si hace falta scrub continuo con línea de tiempo (lo trae `scroll-world`).

## Disposición

- **Escritorio (> 860 px):** pasos a la izquierda (~42 %), gráfico fijo a la derecha, centrado en
  alto. Línea de activación al 50 %. Paso inactivo al 35 % de opacidad; el activo llega a 1.
- **Móvil (≤ 860 px):** gráfico fijo arriba (~44 dvh) y **por encima** de las tarjetas
  (`z-index`); las tarjetas se leen en la mitad libre de abajo y se esconden bajo el gráfico al
  subir. Línea de activación al 75 %. Nombres cortos en el gráfico (`cortos` en los datos).
- `min-height` en `dvh`, nunca `h-screen`/`100vh`. Medida de texto 42 ch. Relleno lateral 16 px.

## Movimiento reducido

`prefers-reduced-motion: reduce` → sin transiciones CSS, `animation: false` en ECharts, cifras
directas sin conteo, `scroll-behavior: auto`. Los pasos siguen funcionando: el estado cambia, sólo
que sin animar. `capturar.mjs` corre un pase así.

## Trampas que ya costaron una vuelta (no volver a deducir)

| Síntoma | Causa | Arreglo en la plantilla |
| --- | --- | --- |
| En móvil las tarjetas tapan el gráfico justo cuando lo describen | Tarjetas con `z-index` mayor que la escena | Escena encima; tarjetas pasan por debajo; línea al 75 % |
| El nodo de origen sale entero de color aunque sólo una parte sigue el camino | Pintar de acento los extremos de toda banda resaltada | Acento sólo a nodos nombrados; extremos opacos y neutros |
| «65.8» y «%» en renglones distintos en la tabla móvil | Espacio normal antes de `%` | ` %` |
| Color transparente o gráfico roto sin error | `var()`, `oklch()` o `var(--color-…)` de Tailwind v4 pasado tal cual a ECharts | `token()` resuelve a `rgba()` con sonda + lienzo (como `leerTokens` de TRUTH) |
| `ghostex visual check` muestra el Sankey sin bandas y una cifra «941» | Fotografía la página completa al cargar, a media animación y con `dvh` estirado | Estados por paso con `capturar.mjs`; ghostex sólo para desbordes |
| `ghostex visual check` se niega a abrir la página | Sólo acepta HTML autocontenido (incrusta imágenes, no scripts locales) | `empaquetar.py` antes de verificar o publicar |
| Prosa con cifras viejas tras cambiar los datos | Cifras tecleadas en el HTML | `data-valor` / `data-metric` calculados desde el JSON |
| Sankey que dibuja un flujo imposible | Un nodo intermedio donde entra ≠ sale | La plantilla lo detecta y lo dice en pantalla |
