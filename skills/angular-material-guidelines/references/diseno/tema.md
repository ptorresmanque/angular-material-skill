# Tema: color, tipografía, densidad y modo oscuro

Cómo configurar y personalizar el tema de Angular Material (v19+). Fuentes: [Theming](https://material.angular.dev/guide/theming) · [Theming your components](https://material.angular.dev/guide/theming-your-components) · [M3: densidad](https://m3.material.io/foundations/layout/grids-spacing/density).

Para aplicar el tema en tus propios componentes, sigue con `tokens.md`. Para componer pantallas, `pantallas.md`.

## 1. Primero: ¿qué tema tiene el proyecto?

| Señal en los estilos globales | Tema | Qué hacer |
|---|---|---|
| `mat.theme(…)`, o `azure-blue`, `rose-red`, `cyan-orange`, `magenta-violet` | M3 | Seguir esta guía |
| `mat.define-theme(…)` | M3 con la API anterior | Mantener. Al migrar, pasar a `mat.theme` |
| `mat.m2-define-…`, o `indigo-pink`, `deeppurple-amber`, `pink-bluegrey`, `purple-green` | M2 | Mantener en lo existente y proponer migrar: los temas M2 se eliminarán en una versión futura |
| Ninguna | **Sin tema** `[auditor: sin-tema]` | Configurarlo antes de escribir más UI: sin tema, los componentes quedan sin colores, tipografía ni formas |

Un archivo `.css` no compila Sass: si `styles.css` tiene `@use '@angular/material'`, no hace nada. Cámbialo a `styles.scss` y actualiza `angular.json`.

## 2. Configuración base
Un solo archivo de tema, incluido en los estilos globales:

```scss
@use '@angular/material' as mat;

html {
  color-scheme: light dark;
  @include mat.theme((
    color: (primary: mat.$azure-palette, tertiary: mat.$violet-palette),
    typography: (plain-family: Roboto, brand-family: Roboto),
    density: 0,
  ));
}

body {
  margin: 0;
  background: var(--mat-sys-surface);
  color: var(--mat-sys-on-surface);
  font: var(--mat-sys-body-medium);
}

// Enlaces de texto: sin esto usan el azul del navegador
a { color: var(--mat-sys-primary); }
```

- **Color:** elige la paleta por la marca. Si la marca tiene un color propio, genera la paleta con `ng generate @angular/material:theme-color` en vez de forzar el hex en cada componente: la herramienta calcula todos los tonos.
- **Tipografía:** `plain-family` para el texto y `brand-family` para títulos. Carga la fuente con los pesos 400, 500 y 700, que son los que usan los componentes.
- **`mat.theme` solo declara lo que le pasas:** si omites `typography`, no hay variables de tipografía.

## 3. Modo oscuro
`mat.theme` define cada color con `light-dark()`, así que el modo depende solo de `color-scheme`:

| Quieres… | Usa |
|---|---|
| Seguir el sistema del usuario | `color-scheme: light dark` |
| Solo claro | `color-scheme: light` |
| Que el usuario elija | `color-scheme: light dark` por defecto, y una clase o atributo que lo fije |

```scss
html { color-scheme: light dark; }
html[data-tema='claro'] { color-scheme: light; }
html[data-tema='oscuro'] { color-scheme: dark; }
```

- Sin `color-scheme`, siempre se aplican los colores claros.
- Ofrece tres opciones (Sistema, Claro, Oscuro) con un `mat-button-toggle-group` y guarda la preferencia.
- No escribas un segundo tema para el modo oscuro ni reglas `.dark .componente { … }`. Si un componente propio se ve mal en oscuro, es porque usa colores fijos en vez de tokens.
- Revisa cada pantalla en los dos modos: imágenes y logos también (por ejemplo, un logo negro sobre fondo oscuro).

## 4. Densidad
La escala va de `0` (por defecto) a `-5`. Cada paso reduce unos 4 px el alto de los componentes.

- Deja la app en `0`. Bajarla reduce la accesibilidad: M3 pide objetivos táctiles de al menos 48×48 px.
- Úsala solo donde hay que comparar mucha información, como una tabla de datos en escritorio, y **solo en ese contenedor**:

```scss
@use '@angular/material' as mat;

.tabla-densa {
  @include mat.theme((density: -2));
}
```

- No la cambies en datepickers, menús ni diálogos: aparecen sobre el contenido y no compiten por espacio.
- No la cambies sola según el tamaño de pantalla. Si varios usuarios la necesitan, ofrécela como preferencia.

## 5. Personalizar: el orden correcto
Usa el primer nivel que resuelva lo que necesitas:

1. **El tema** (`mat.theme`): paleta, fuentes, densidad.
2. **Un rol del sistema** (`mat.theme-overrides`): cambia un color o forma en toda la app o en un contenedor.
3. **Un componente** (`mat.<componente>-overrides`): cambia solo ese componente. Los tokens disponibles están en la pestaña *Styling* de su documentación.
4. **CSS propio con tokens**, solo en tus componentes (ver `tokens.md`).

Lo que no se hace:
- **Apuntar a clases internas** (`.mat-mdc-…`, `.mdc-…`), con o sin `::ng-deep` y `!important`. Angular las considera privadas y cambian entre versiones. `[auditor: estilo-interno-material]`
- **Definir a mano `--mat-sys-…` o `--mat-button-…`.** Usa los mixins: validan que el nombre exista y siguen funcionando si se renombra. `[auditor: token-a-mano]`

```scss
@use '@angular/material' as mat;

html {
  // Rol del sistema: esquinas medianas menos redondeadas en toda la app
  @include mat.theme-overrides((corner-medium: 8px));

  // Un componente
  @include mat.card-overrides((outlined-outline-color: var(--mat-sys-outline-variant)));
}
```

## 6. `color="warn"` y las acciones destructivas
`color="primary | accent | warn"` **no tiene efecto en M3**: un botón "Eliminar" con `color="warn"` se ve igual que los demás. `[auditor: color-sin-efecto]` Usa una clase con los roles de error:

```scss
@use '@angular/material' as mat;

.accion-destructiva {
  @include mat.button-overrides((
    filled-container-color: var(--mat-sys-error),
    filled-label-text-color: var(--mat-sys-on-error),
    outlined-label-text-color: var(--mat-sys-error),
    text-label-text-color: var(--mat-sys-error),
  ));
}
```
```html
<button matButton="filled" class="accion-destructiva" type="button" (click)="eliminar()">Eliminar</button>
```

- El color acompaña al texto: el botón dice "Eliminar", no solo se ve rojo.
- Reserva el rojo para la confirmación final. En la pantalla previa, el botón "Eliminar" va como text u outlined.

## 7. Accesibilidad del tema
- Foco visible: si el proyecto necesita indicadores más marcados, agrega `@include mat.strong-focus-indicators();` en el tema.
- Angular Material no aplica estilos por `prefers-contrast` por su cuenta. Si lo necesitas, define la media query y ajusta los roles con `mat.theme-overrides`.
- No bajes el contraste para "suavizar" textos: usa `on-surface-variant`, que ya está calculado.

## Lista de revisión
- [ ] Hay un solo tema, en un archivo `.scss` incluido en `angular.json`.
- [ ] `color-scheme` está declarado y las pantallas se revisaron en claro y en oscuro.
- [ ] La fuente se carga con los pesos 400, 500 y 700.
- [ ] No hay clases internas, `--mat-*` a mano ni `color="…"` en M3.
