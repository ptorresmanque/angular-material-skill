# Snackbar — `MatSnackBar`

Mensaje breve y no intrusivo en el borde inferior sobre el resultado de un proceso. Fuentes: [Angular Material](https://material.angular.dev/components/snack-bar/overview) · [M3](https://m3.material.io/components/snackbar/guidelines).

## Úsalo cuando
- Hay una confirmación de importancia baja o media: "Pedido guardado", "Copiado al portapapeles".
- Una acción se puede deshacer: "Eliminado · Deshacer".

## No lo uses cuando
- Es un error crítico o algo que el usuario **debe** leer: usa `MatDialog` o un mensaje fijo en la página.
- Es un error de validación de un campo: usa `mat-error`.
- Es información que el usuario necesitará después: el snackbar desaparece.

## API clave
- `snackBar.open(mensaje, accion?, config)` o `openFromComponent(Componente, config)`.
- Contenido propio: `matSnackBarLabel`, `matSnackBarActions`, `matSnackBarAction`.
- Configuración:
  - `duration`, `politeness` (`polite` por defecto; `assertive` para errores).
  - `horizontalPosition`, `verticalPosition`, `panelClass`.
- `MatSnackBarRef`: `onAction()`, `afterDismissed()`, `dismiss()`.
- `MAT_SNACK_BAR_DEFAULT_OPTIONS`: duración y posición por defecto para toda la app.
- Solo se muestra uno a la vez: abrir otro cierra el anterior.

## Reglas
- Texto corto (1–2 líneas), en pasado o presente, sin títulos ni íconos decorativos.
- **Máximo una acción**, opcionalmente con un "Cerrar". La acción es un verbo corto ("Deshacer", "Ver").
- **Si tiene acción, no le pongas `duration`**: quien usa lector de pantalla necesita tiempo para llegar a ella. Ciérralo cuando el usuario actúe. `[auditor: snackbar-accion-con-duracion]`
- **Sin acción, puede cerrarse solo (4–10 s), pero solo si el resultado también se ve en la página.** M3 pide evitar en web los snackbars que desaparecen sin otro aviso: quien ve poco o lee lento no alcanza a leerlos. Por ejemplo, el botón pasa de "Guardar" a "Guardado", o el elemento nuevo aparece en la lista. Si no hay otro aviso, agrega la acción "Cerrar" y no uses `duration`.
- La acción del snackbar debe tener también otra forma de ejecutarse (atajo, menú): el snackbar no mueve el foco.
- No cubras la navegación inferior ni el FAB: ajusta la posición si hace falta.

## Accesibilidad
- Se anuncia con una región `aria-live`, sin mover el foco.
- Si el usuario movió el foco al snackbar y este se cierra, devuélvele el foco a un lugar lógico.

## Ejemplo
```ts
const ref = this.snackBar.open('Pedido eliminado', 'Deshacer'); // con acción: sin duration
ref.onAction().subscribe(() => this.restaurar(pedido));

// sin acción: se cierra solo porque el botón de la página también cambia a "Guardado"
this.guardado.set(true);
this.snackBar.open('Cambios guardados', undefined, { duration: 6000 });
```
