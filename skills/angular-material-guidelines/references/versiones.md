# Versión mínima de cada API

Comprobado contra los paquetes publicados de `@angular/material` y `@angular/cdk` (17.3 a 22.3). Usar una API en una versión anterior a la suya tiene dos efectos posibles:
- **No compila**, si es un input con corchetes (`[showProgress]`) o un elemento.
- **Falla en silencio**, si es un atributo suelto (`matButton`, `fullWidth`): queda sin estilo ni comportamiento. Es el caso más peligroso.

El auditor revisa las que se usan en templates. `[auditor: api-version]` `[auditor: api-boton-no-disponible]`

| API | Desde | Antes de esa versión |
|---|---|---|
| `matButton="…"`, `matIconButton`, `matFab`, `matMiniFab` | 20.0 | `mat-flat-button`, `mat-stroked-button`, `mat-icon-button`… |
| `mat-card appearance="filled"` | 20.0 | `outlined` o `raised` |
| `matContextMenuTriggerFor` | 20.1 | `matMenuTriggerFor` en un botón ⋮ |
| `[showProgress]` y `progressIndicator` en botones | 22.0 | `mat-spinner` dentro del botón, a mano |
| `fullWidth` en `mat-slide-toggle` | 22.1 | CSS (`display: flex; justify-content: space-between`) |
| `disabledInteractive` en `mat-menu-item` | 22.2 | ítem `disabled` y explicar el motivo en otro lugar |
| `mat-timepicker` | 19.0 | `<input matInput type="time">` |
| `canSelectNullableOptions` en `mat-select` | 19.1 | una opción con un valor propio ("ninguna") |
| `childrenAccessor` / `levelAccessor` en `mat-tree` | 18.2 | `treeControl` (sin las mejoras de accesibilidad) |
| Sass `mat.theme()`, `mat.theme-overrides()` | 19.0 | `mat.define-theme()` + `mat.all-component-themes()` |
| Sass `mat.<componente>-overrides()` | 18.0 | tokens propios de cada tema |
| Sass `mat.system-classes()` (`mat-bg-*`, `mat-font-*`) | 21.0 | `var(--mat-sys-*)` en tu CSS |

## Eliminado
| API | Desde | Reemplazo |
|---|---|---|
| `checkboxPosition` en `mat-list-option` | 22.0 | `togglePosition` |
| Temas M2 precompilados (`indigo-pink.css` y similares) | aún existen, pero se eliminarán | `azure-blue.css`, `rose-red.css`, `cyan-orange.css`, `magenta-violet.css` o `mat.theme()` |
