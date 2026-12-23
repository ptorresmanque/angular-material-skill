# Tokens: color, tipografía, forma, elevación y espacio

Cómo dar estilo a tus propios componentes para que se vean como parte de Material. Fuentes: [Theming your components](https://material.angular.dev/guide/theming-your-components) · M3: [color](https://m3.material.io/styles/color/roles), [tipografía](https://m3.material.io/styles/typography/applying-type), [forma](https://m3.material.io/styles/shape/corner-radius-scale), [elevación](https://m3.material.io/styles/elevation/applying-elevation), [espaciado](https://m3.material.io/foundations/layout/grids-spacing/spacing).

`mat.theme()` publica variables CSS `--mat-sys-*`. Úsalas en vez de valores fijos: siguen la paleta y el modo oscuro solas. `[auditor: color-fijo]` En v21+ también existen como clases (`mat-bg-surface-container`, `mat-font-title-lg`) si incluyes `@include mat.system-classes();`.

## Color: elige por función, no por apariencia

| Necesitas… | Fondo | Texto e íconos encima |
|---|---|---|
| Fondo de la página | `surface` | `on-surface`; secundario: `on-surface-variant` |
| Zona de navegación o panel que se distingue del fondo | `surface-container` | `on-surface` |
| Más o menos énfasis en paneles anidados | `surface-container-lowest`, `-low`, `-high`, `-highest` | `on-surface` |
| Lo más importante de la pantalla | `primary` | `on-primary` |
| Destacar un bloque sin competir con la acción principal | `primary-container` | `on-primary-container` |
| Elemento seleccionado, énfasis bajo | `secondary-container` | `on-secondary-container` |
| Acento puntual (novedad, detalle) | `tertiary-container` | `on-tertiary-container` |
| Error | `error` o `error-container` | `on-error` u `on-error-container` |
| Aviso temporal que contrasta con todo | `inverse-surface` | `inverse-on-surface` |

- **Respeta los pares:** el texto sobre `X` es siempre `on-X`. Mezclar pares (por ejemplo `primary-container` sobre `primary`) rompe el contraste.
- Los colores `…-container` son para rellenos, nunca para texto ni íconos.
- Bordes: `outline` para límites que importan (el borde de un campo); `outline-variant` para lo decorativo (dividers, borde de una card).
- La misma zona usa el mismo color en todos los tamaños de pantalla.
- El color nunca es la única señal: acompáñalo de texto o ícono.

```scss
.aviso {
  display: flex;
  gap: 12px;
  padding: 16px;
  background: var(--mat-sys-primary-container);
  color: var(--mat-sys-on-primary-container);
  border-radius: var(--mat-sys-corner-medium);
  font: var(--mat-sys-body-medium);
}
```

### Estados que M3 no trae (éxito, advertencia)
M3 solo define `error`. Si necesitas éxito o advertencia, declara tus propios pares **una vez**, junto al tema, con versión clara y oscura:

```scss
html {
  --app-exito-fondo: light-dark(#c8f0d0, #12512a);
  --app-exito-texto: light-dark(#0b3d1a, #c8f0d0);
  --app-alerta-fondo: light-dark(#ffe2b0, #5c3d00);
  --app-alerta-texto: light-dark(#4a2f00, #ffe2b0);
}
```
Estos cuatro pares superan 7:1 de contraste. Si los cambias, comprueba al menos 4,5:1 en ambos modos. No uses el prefijo `--mat-` para variables propias.

## Tipografía: un rol por nivel

| Uso | Token | Elemento habitual |
|---|---|---|
| Cifra o frase protagonista (un KPI, una portada) | `display-small` a `display-large` | — |
| Título de la página | `headline-small` (en pantallas grandes, hasta `headline-large`) | `h1` |
| Título de sección, card o panel | `title-large` | `h2` |
| Subsección, encabezado de grupo | `title-medium` | `h3` |
| Texto por defecto, celdas de tabla | `body-medium` | `p`, `td` |
| Lectura larga, introducción, ítems de lista | `body-large` | `p` |
| Ayudas, notas, fechas | `body-small` + `on-surface-variant` | `small` |
| Texto dentro de botones, chips y pestañas | `label-large` | (lo aplica el componente) |

```scss
h1 {
  margin: 0;
  font: var(--mat-sys-headline-small);
  letter-spacing: var(--mat-sys-headline-small-tracking);
}
```

- Cada token trae tamaño, alto de línea, peso y familia. No los combines con un `font-size` suelto.
- El nivel del encabezado (`h1`, `h2`…) lo define la estructura del contenido; el tamaño, el token. No elijas `h4` porque "se ve más chico", y no saltes niveles.
- Una pantalla típica usa 3 o 4 roles. Si necesitas más, probablemente falta jerarquía, no otro tamaño.
- Texto largo: limita el ancho a unos 60–75 caracteres (`max-width: 70ch`). Es una regla práctica de lectura.

## Forma

| Token | Radio | Úsalo en |
|---|---|---|
| `corner-extra-small` | 4 px | elementos chicos (un menú, un tooltip) |
| `corner-small` | 8 px | miniaturas, etiquetas |
| `corner-medium` | 12 px | cards y paneles |
| `corner-large` | 16 px | contenedores grandes destacados |
| `corner-extra-large` | 28 px | diálogos y hojas |
| `corner-full` | completo | avatares, píldoras |

Un elemento interior lleva un radio menor que su contenedor.

## Elevación
- Separa superficies con **diferencia de tono** (`surface` frente a `surface-container`) antes que con sombra: es lo que hace M3 por defecto y funciona en modo oscuro.
- Usa sombra (`--mat-sys-level1` a `level3`) solo en lo que flota sobre el contenido. Los niveles 4 y 5 quedan para estados como arrastrar.
- No combines borde, sombra y fondo distinto en el mismo elemento: elige una señal.

## Espacio
Angular Material no publica tokens de espaciado. Define una escala propia y no uses valores fuera de ella:

```scss
html {
  --app-espacio-1: 4px;
  --app-espacio-2: 8px;
  --app-espacio-3: 12px;
  --app-espacio-4: 16px;
  --app-espacio-6: 24px;
  --app-espacio-8: 32px;
}
```

- **La cercanía comunica relación:** entre elementos de un grupo, 8–12 px; entre grupos, 24–32 px. Si todo está a la misma distancia, nada se agrupa.
- Prueba con espacio antes de agregar un divider o una card.
- Márgenes de la página en M3: 16 px bajo 600 px de ancho, y 24 px desde 840 px.
- Usa `gap` en el contenedor en vez de márgenes en cada hijo.

## Movimiento
- Los componentes ya animan lo suyo. Agrega movimiento propio solo si explica un cambio (algo que aparece, se mueve o se quita).
- Respeta `prefers-reduced-motion` en toda animación propia.
