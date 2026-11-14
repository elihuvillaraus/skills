// Historias (para qué existe cada pantalla) y flujos (carriles que unen pantallas).
// Una pantalla se registra en screens/*.js con S.add(); aquí solo se nombran sus ids en `steps`, en el orden en que alguien las recorre.
// Contrato completo: ver references/screen-contract.md del skill estudio-pantallas.

S.story('H1', 'Ver la lista y abrir un elemento');
S.story('H2', 'Editar un elemento');

// Vista Producto (opcional): grupos en filas, niveles en columnas. tier: 'mvp' (mínimo para producción) | 'v1' | 'ideal'.
S.group('g1', 'Uso diario', 1);
S.group('g2', 'Cuenta', 2);

S.flow({
  id: 'ejemplo-a',
  name: 'Lista y detalle',
  who: 'Quien abre la app a diario',
  why: 'Flujo de ejemplo: una lista que lleva a un detalle. Bórralo o reemplázalo por tus flujos reales.',
  group: 'g1', tier: 'mvp',
  steps: ['ejemplo-lista', 'ejemplo-detalle'],
});

S.flow({
  id: 'ejemplo-b',
  name: 'Ajustes',
  who: 'Quien quiere cambiar algo',
  why: 'Segundo flujo de ejemplo, con una pantalla que lleva un pin de preguntas abiertas.',
  group: 'g2', tier: 'v1',
  steps: ['ejemplo-ajustes', 'ejemplo-privacidad'],
});
