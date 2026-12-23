# Composición de pantallas

Cómo armar una pantalla completa: estructura, tamaños, estados y tres pantallas tipo. Fuentes M3: [breakpoints](https://m3.material.io/foundations/layout/breakpoints/overview), [espaciado](https://m3.material.io/foundations/layout/grids-spacing/spacing), [lista y detalle](https://m3.material.io/foundations/layout/canonical-examples/list-detail). Lo marcado como *(práctica)* es criterio de UX, no una regla oficial.

Contenido: [Tamaños](#tamaños-de-pantalla) · [Estructura](#estructura-común) · [Estados](#estados-obligatorios) · [Listado](#pantalla-tipo-1-listado) · [Formulario](#pantalla-tipo-2-formulario) · [Lista y detalle](#pantalla-tipo-3-lista-y-detalle) · [Revisión](#lista-de-revisión)

## Tamaños de pantalla

| M3 | Ancho | Paneles | Navegación con Angular Material | Margen |
|---|---|---|---|---|
| Compact | menos de 600 px | 1 | `mat-sidenav mode="over"` + botón ☰ | 16 px |
| Medium | 600–839 px | 1 (2 si hay poco contenido) | `mode="over"` | 16–24 px |
| Expanded | 840–1199 px | 2 | `mode="side"` | 24 px |
| Large | 1200–1599 px | 2 | `mode="side"` | 24 px |
| Extra-large | 1600 px o más | hasta 3 | `mode="side"` | 24 px |

**Ojo:** las constantes `Breakpoints` del CDK usan los cortes anteriores (600, 960, 1280, 1920), no los de M3. Usa tus propias consultas, y las mismas en CSS y en TypeScript:

```ts
// compact: () => boolean, para usar en el template
private readonly breakpoints = inject(BreakpointObserver);
readonly compacto = toSignal(
  this.breakpoints.observe('(max-width: 839.98px)').pipe(map(r => r.matches)),
  { initialValue: false },
);
```

- Si el cambio es solo de tamaño o posición, usa CSS (`@media`, `grid`). Usa `BreakpointObserver` cuando cambia el **componente** (tabla → lista, menú → bottom sheet).
- Al pasar a un tamaño mayor no agrandes todo: muestra más (otro panel, más columnas).

## Estructura común
1. **Encabezado:** título de la página (`h1`) y su acción principal. Una sola acción `filled` por pantalla o sección.
2. **Controles** que afectan el contenido (búsqueda, filtros), justo sobre él.
3. **Contenido**, con su estado (carga, vacío, error).
4. **Acciones del contenido**, cerca de lo que afectan.

```scss
.pagina {
  display: grid;
  gap: 24px;
  max-width: 1200px;
  margin-inline: auto;
  padding: 16px;

  @media (min-width: 840px) { padding: 24px; }
}

.encabezado {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 16px;

  h1 { margin: 0; font: var(--mat-sys-headline-small); }
}
```

- El rol `main` va una sola vez, normalmente en `mat-sidenav-content`. No lo repitas en cada página.
- No pongas todo dentro de cards: el fondo de la página ya es un contenedor.

## Estados obligatorios
Toda vista que depende de datos define estos cuatro. Los tres últimos son los que más se olvidan.

| Estado | Qué mostrar |
|---|---|
| **Carga** | Bajo 200 ms, nada. Después, una `mat-progress-bar` sobre el contenido. Al recargar, conserva los datos anteriores en vez de vaciar la pantalla. |
| **Vacío, primera vez** | Qué es esto y cómo empezar, con la acción para crear. |
| **Sin resultados** | Que el filtro no encontró nada, con la acción "Limpiar filtros". No es lo mismo que "vacío". |
| **Error** | Qué pasó en palabras simples y "Reintentar", en el lugar del contenido. No uses solo un snackbar: desaparece y la pantalla queda en blanco sin explicación. |

```scss
.estado {
  display: grid;
  justify-items: center;
  gap: 8px;
  padding: 48px 16px;
  text-align: center;
  color: var(--mat-sys-on-surface-variant);

  h2 { margin: 0; font: var(--mat-sys-title-large); color: var(--mat-sys-on-surface); }
  p { margin: 0 0 16px; max-width: 50ch; }
}
```

## Pantalla tipo 1: listado
Para buscar, comparar y entrar a un elemento. Tabla en pantallas anchas; lista en las angostas.

```html
<div class="pagina">
  <header class="encabezado">
    <h1>Pedidos</h1>
    <a matButton="filled" routerLink="/pedidos/nuevo"><mat-icon>add</mat-icon>Nuevo pedido</a>
  </header>

  <section class="filtros" aria-label="Filtros">
    <mat-form-field subscriptSizing="dynamic">
      <mat-label>Buscar por cliente o número</mat-label>
      <mat-icon matIconPrefix>search</mat-icon>
      <input matInput type="search" [formControl]="busqueda">
    </mat-form-field>
    <mat-chip-listbox multiple aria-label="Filtrar por estado" [formControl]="estados">
      @for (e of opcionesEstado; track e.id) {
        <mat-chip-option [value]="e.id">{{ e.nombre }}</mat-chip-option>
      }
    </mat-chip-listbox>
  </section>

  @if (cargando()) {
    <mat-progress-bar mode="indeterminate" aria-label="Cargando pedidos" />
  }

  @if (error()) {
    <div class="estado" role="alert">
      <mat-icon>cloud_off</mat-icon>
      <h2>No pudimos cargar los pedidos</h2>
      <p>Revisa tu conexión e inténtalo de nuevo.</p>
      <button matButton="tonal" type="button" (click)="recargar()">Reintentar</button>
    </div>
  } @else if (pedidos().length) {
    @if (compacto()) {
      <mat-nav-list aria-label="Pedidos">
        @for (p of pedidos(); track p.id) {
          <a mat-list-item [routerLink]="['/pedidos', p.id]">
            <span matListItemTitle>{{ p.cliente }}</span>
            <span matListItemLine>N.º {{ p.numero }} · {{ p.estado }}</span>
            <span matListItemMeta>{{ p.total | number }}</span>
          </a>
        }
      </mat-nav-list>
    } @else {
      <table mat-table [dataSource]="pedidos()" matSort (matSortChange)="ordenar($event)" aria-label="Pedidos">
        <ng-container matColumnDef="numero">
          <th mat-header-cell *matHeaderCellDef>N.º</th>
          <td mat-cell *matCellDef="let p"><a [routerLink]="['/pedidos', p.id]">{{ p.numero }}</a></td>
        </ng-container>
        <ng-container matColumnDef="cliente">
          <th mat-header-cell *matHeaderCellDef mat-sort-header sortActionDescription="Ordenar por cliente">Cliente</th>
          <td mat-cell *matCellDef="let p">{{ p.cliente }}</td>
        </ng-container>
        <ng-container matColumnDef="total">
          <th mat-header-cell *matHeaderCellDef class="numero">Total ($)</th>
          <td mat-cell *matCellDef="let p" class="numero">{{ p.total | number }}</td>
        </ng-container>
        <tr mat-header-row *matHeaderRowDef="columnas; sticky: true"></tr>
        <tr mat-row *matRowDef="let fila; columns: columnas"></tr>
      </table>
    }
    <mat-paginator [length]="total()" [pageSize]="25" [pageSizeOptions]="[10, 25, 50]"
                   (page)="paginar($event)" aria-label="Paginación de pedidos" />
  } @else if (!cargando()) {
    <div class="estado">
      <mat-icon>inbox</mat-icon>
      @if (hayFiltros()) {
        <h2>Ningún pedido coincide</h2>
        <p>Prueba con otra búsqueda o quita algún filtro.</p>
        <button matButton="tonal" type="button" (click)="limpiarFiltros()">Limpiar filtros</button>
      } @else {
        <h2>Aún no hay pedidos</h2>
        <p>Cuando registres el primero, aparecerá aquí.</p>
      }
    </div>
  }
</div>
```
```scss
.filtros {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 16px;

  mat-form-field { flex: 1 1 320px; }
}

// Con el elemento en el selector: una clase sola pierde contra los estilos de mat-table
th.numero,
td.numero { text-align: end; font-variant-numeric: tabular-nums; }
```

- Entra al detalle con un enlace en la celda que identifica la fila, no con `(click)` en la fila: así funciona con teclado y se puede abrir en otra pestaña.
- Guarda búsqueda, filtros, orden y página en la URL (query params), para que "atrás" y compartir el enlace funcionen. *(práctica)*
- En compact, la acción principal puede ser un `matFab extended` en vez del botón del encabezado, pero no ambos.

## Pantalla tipo 2: formulario
Para crear o editar. Una columna, agrupada por tema.

```html
<form class="pagina formulario" [formGroup]="form" (ngSubmit)="guardar()">
  <header class="encabezado"><h1>Nuevo cliente</h1></header>

  <fieldset>
    <legend>Datos de contacto</legend>
    <mat-form-field>
      <mat-label>Nombre</mat-label>
      <input matInput formControlName="nombre" autocomplete="name" required>
      <mat-error>Ingresa el nombre del cliente</mat-error>
    </mat-form-field>
    <mat-form-field>
      <mat-label>Correo</mat-label>
      <input matInput type="email" formControlName="correo" autocomplete="email" required>
      <mat-hint>Le enviaremos aquí los comprobantes</mat-hint>
      <mat-error>Ingresa un correo válido, como nombre@empresa.cl</mat-error>
    </mat-form-field>
  </fieldset>

  <fieldset>
    <legend id="lbl-tipo">Tipo de cliente</legend>
    <mat-radio-group formControlName="tipo" aria-labelledby="lbl-tipo">
      <mat-radio-button value="persona">Persona</mat-radio-button>
      <mat-radio-button value="empresa">Empresa</mat-radio-button>
    </mat-radio-group>
  </fieldset>

  @if (errorAlGuardar()) {
    <p class="error" role="alert">No pudimos guardar los cambios. Tus datos siguen aquí: inténtalo de nuevo.</p>
  }

  <div class="acciones">
    <a matButton routerLink="/clientes">Cancelar</a>
    <button matButton="filled" type="submit">{{ guardando() ? 'Guardando…' : 'Guardar cliente' }}</button>
  </div>
</form>
```
```scss
.formulario {
  max-width: 640px;

  fieldset { display: grid; gap: 8px; margin: 0; padding: 0; border: 0; }
  legend { padding: 0 0 12px; font: var(--mat-sys-title-medium); }
  mat-radio-group { display: grid; }
  .acciones { display: flex; justify-content: flex-end; gap: 8px; }

  .error {
    margin: 0;
    padding: 16px;
    border-radius: var(--mat-sys-corner-medium);
    background: var(--mat-sys-error-container);
    color: var(--mat-sys-on-error-container);
  }
}
```

- **Una columna:** se lee y se completa más rápido. Pon dos campos en una fila solo si forman un dato (código de área y teléfono). *(práctica)*
- **Pide solo lo necesario.** Si casi todos los campos son obligatorios, marca los opcionales con "(opcional)". *(práctica)*
- **No deshabilites Guardar en formularios largos:** el usuario no sabe qué falta. Al enviar con errores, llama a `form.markAllAsTouched()` y lleva el foco al primer campo inválido. En uno corto (1–3 campos) sí puedes deshabilitarlo. *(práctica)*
- **Nunca pierdas lo escrito:** si falla el guardado, conserva los datos. Si el usuario sale con cambios sin guardar, confirma con un `MatDialog` (`canDeactivate`).
- Más de unos 8 campos: divide en secciones con título. Si además hay un orden obligatorio, usa `mat-stepper`. *(práctica)*
- Al guardar bien, lleva al detalle o al listado y confirma con un snackbar: el elemento guardado ya se ve en la página.

## Pantalla tipo 3: lista y detalle
Para revisar varios elementos seguidos (mensajes, clientes, configuraciones). Dos paneles desde 840 px; uno solo en pantallas menores.

```html
<div class="lista-detalle">
  @if (!compacto() || !cliente()) {
    <mat-nav-list aria-label="Clientes">
      @for (c of clientes(); track c.id) {
        <a mat-list-item [routerLink]="['/clientes', c.id]" [activated]="!compacto() && c.id === cliente()?.id">
          <span matListItemTitle>{{ c.nombre }}</span>
          <span matListItemLine>{{ c.correo }}</span>
        </a>
      }
    </mat-nav-list>
  }

  @if (cliente(); as c) {
    <article class="detalle" aria-labelledby="titulo-detalle">
      <header class="encabezado">
        @if (compacto()) {
          <a matIconButton routerLink="/clientes" aria-label="Volver a clientes"><mat-icon>arrow_back</mat-icon></a>
        }
        <h1 id="titulo-detalle">{{ c.nombre }}</h1>
        <a matButton="tonal" [routerLink]="['/clientes', c.id, 'editar']">Editar</a>
        <button matIconButton type="button" [matMenuTriggerFor]="mas" aria-label="Más acciones">
          <mat-icon>more_vert</mat-icon>
        </button>
        <mat-menu #mas>
          <button mat-menu-item (click)="duplicar(c)">Duplicar</button>
          <button mat-menu-item (click)="eliminar(c)">Eliminar</button>
        </mat-menu>
      </header>

      <dl>
        <dt>Correo</dt><dd>{{ c.correo }}</dd>
        <dt>Teléfono</dt><dd>{{ c.telefono || 'Sin registrar' }}</dd>
      </dl>
    </article>
  } @else if (!compacto()) {
    <div class="estado"><h2>Elige un cliente</h2><p>Verás aquí sus datos.</p></div>
  }
</div>
```
```scss
.lista-detalle {
  display: grid;
  gap: 24px;
  padding: 16px;

  @media (min-width: 840px) {
    grid-template-columns: 360px 1fr;
    padding: 24px;
  }
}

.detalle {
  h1 { flex: 1; margin: 0; font: var(--mat-sys-headline-small); }
  dl { display: grid; grid-template-columns: max-content 1fr; gap: 12px 24px; }
  dt { color: var(--mat-sys-on-surface-variant); }
  dd { margin: 0; }
}
```

- El botón "volver" aparece **solo con un panel**; el estado seleccionado, **solo con dos** (M3).
- El elemento elegido va en la URL (`/clientes/42`), no solo en memoria. *(práctica)*
- Los pares dato–valor van en un `<dl>`, no en inputs deshabilitados.
- Las acciones destructivas van dentro del menú y confirman con un `MatDialog` (ver `tema.md`, sección 6).

## Lista de revisión
- [ ] Hay una sola acción principal, y se identifica en un vistazo.
- [ ] El título de la página es un `h1` y los niveles no se saltan.
- [ ] Están los cuatro estados: carga, vacío, sin resultados y error.
- [ ] Funciona a 360, 700 y 1280 px de ancho, sin scroll horizontal.
- [ ] Se revisó en modo claro y oscuro.
- [ ] Todo se puede hacer con teclado, y el foco se ve.
- [ ] Los espacios salen de la escala, y lo relacionado está más cerca que lo que no lo está.
- [ ] Los colores y la tipografía salen de tokens.
