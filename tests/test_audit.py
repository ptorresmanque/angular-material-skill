#!/usr/bin/env python3
"""Pruebas del auditor. Uso: python3 tests/test_audit.py"""
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / 'skills/angular-material-guidelines/scripts/audit.py'
sys.path.insert(0, str(SCRIPT.parent))
sys.dont_write_bytecode = True
import audit  # noqa: E402

V22, V21, V20, V19 = (22, 3), (21, 2), (20, 0), (19, 2)
IMPORT = "import {MatSnackBar} from '@angular/material/snack-bar';\n"


def rules(src, ext='html', ver=V21, theme='m3'):
    return Counter(f['rule'] for f in audit.audit_source(Path('t.' + ext), src, ver, theme))


# Código correcto: no debe dar ningún hallazgo.
OK = [
    ('un filled en cada rama de @if/@else',
     '@if (a < b) {\n<button matButton="filled">Guardar</button>\n} @else {\n<button matButton="filled">Editar</button>\n}'),
    ('un filled en cada @case',
     '@switch (e()) { @case (1) { <button matButton="filled">A</button> } @default { <button matButton="filled">B</button> } }'),
    ('filled con *ngIf opuestos',
     '<button matButton="filled" *ngIf="!e">A</button><button matButton="filled" *ngIf="e">B</button>'),
    ('un filled por <form>', '<form><button matButton="filled">A</button></form><form><button matButton="filled">B</button></form>'),
    ('un filled por <section>',
     '<section><button matButton="filled">A</button></section><section><button matButton="filled">B</button></section>'),
    ('spinner decorativo', '<button matButton>Guardando…<mat-spinner diameter="18" aria-hidden="true" /></button>'),
    ('tabla con <caption>', '<table mat-table [dataSource]="d"><caption>Pedidos</caption></table>'),
    ('slider con <label for>', '<mat-slider><input id="v" matSliderThumb></mat-slider><label for="v">Volumen</label>'),
    ('campo con <label for>', '<label for="n">N</label><mat-form-field><input matInput id="n"></mat-form-field>'),
    ('select compacto en toolbar',
     '<mat-toolbar><mat-form-field><mat-label>Rol</mat-label><mat-select><mat-option>A</mat-option><mat-option>B</mat-option>'
     '</mat-select></mat-form-field></mat-toolbar>'),
    ('select con @for',
     '<mat-form-field><mat-label>P</mat-label><mat-select>@for (o of os; track o) {<mat-option>{{o}}</mat-option><mat-option>x</mat-option>}'
     '</mat-select></mat-form-field>'),
    ('div que solo frena el clic', '<div (click)="$event.stopPropagation()">x</div>'),
    ('card clicable con enlace adentro', '<mat-card (click)="ver()"><a href="/x">Ver</a></mat-card>'),
    ('boton submit sin type', '<form (ngSubmit)="g()"><button matButton="filled">Guardar</button></form>'),
    ('mat-dialog-close dentro de form', '<form><button matButton mat-dialog-close (click)="x()">Cerrar</button></form>'),
    ('tres acciones, dos a la vez',
     '<h2 mat-dialog-title>T</h2><mat-dialog-actions><button matButton>A</button>@if (x) {<button matButton>B</button>} @else {'
     '<button matButton>C</button>}</mat-dialog-actions>'),
    ('ICU y @let con llaves', '@let x = {a: 1};\n<p>{n, plural, =1 {uno} other {varios}}</p>\n@if (x) {<button matButton="filled">A</button>} '
     '@else {<button matButton="filled">B</button>}'),
    ('aria-label interpolado', '<button matIconButton aria-label="Borrar {{ n }}"><mat-icon>delete</mat-icon></button>'),
    ('mat-tab con plantilla', '<mat-tab-group><mat-tab><ng-template mat-tab-label>Uno</ng-template></mat-tab></mat-tab-group>'),
    ('imagen decorativa', '<img src="a.png" alt="">'),
    ('ignore', '<!-- mat-guidelines-ignore: img-sin-alt — demo -->\n<img src="a.png">'),
]

# Código incorrecto: debe dar exactamente estas reglas.
BAD = [
    ('dos filled juntos', '<button matButton="filled">A</button><button matButton="filled">B</button>', {'multiples-filled': 1}),
    ('dos filled por binding', '<button [matButton]="\'filled\'">A</button><button [matButton]="\'filled\'">B</button>', {'multiples-filled': 1}),
    ('filled fuera y dentro de @if', '<button matButton="filled">A</button>@if (x) {<button matButton="filled">B</button>}', {'multiples-filled': 1}),
    ('dos @if independientes', '@if (a) {<button matButton="filled">A</button>} @if (b) {<button matButton="filled">B</button>}',
     {'multiples-filled': 1}),
    ('div clicable', '<div (click)="abrir()">Abrir</div>', {'click-sin-teclado': 1}),
    ('fila clicable', '<table mat-table aria-label="x"><tr mat-row (click)="ver()"></tr></table>', {'click-sin-teclado': 1}),
    ('aria-label vacío', '<button matIconButton aria-label=""><mat-icon>x</mat-icon></button>', {'icon-button-sin-label': 1}),
    ('botón sin type en form', '<form><button matButton (click)="c()">Cancelar</button></form>', {'boton-sin-type': 1}),
    ('card anidada', '<mat-card><mat-card-content><mat-card>x</mat-card></mat-card-content></mat-card>', {'card-anidada': 1}),
    ('color sin efecto en M3', '<button matButton color="warn">Eliminar</button><mat-chip-set><mat-chip color="primary">a</mat-chip></mat-chip-set>',
     {'color-sin-efecto': 2}),
    ('imagen sin alt', '<mat-card><img mat-card-image src="a.png"></mat-card>', {'img-sin-alt': 1}),
    ('tab sin label', '<mat-tab-group><mat-tab></mat-tab></mat-tab-group>', {'tab-sin-label': 1}),
    ('diálogo sin título', '<mat-dialog-content>x</mat-dialog-content>', {'dialog-sin-titulo': 1}),
    ('icon button', '<button matIconButton><mat-icon>edit</mat-icon></button>', {'icon-button-sin-label': 1}),
    ('button que navega', '<button matButton routerLink="/x">Ir</button>', {'button-navega': 1}),
    ('a sin destino', '<a matButton (click)="go()">Acción</a>', {'a-sin-destino': 1}),
    ('control sin form-field', '<input matInput>', {'control-sin-form-field': 1}),
    ('campo sin label', '<mat-form-field><input matInput placeholder="Nombre"></mat-form-field>', {'campo-sin-label': 1}),
    ('chip suelto', '<mat-chip-option>Sola</mat-chip-option>', {'chip-sin-contenedor': 1}),
    ('select con pocas opciones',
     '<mat-form-field><mat-label>x</mat-label><mat-select><mat-option>A</mat-option><mat-option>B</mat-option></mat-select></mat-form-field>',
     {'select-pocas-opciones': 1}),
    ('switch en form que se envía', '<form (ngSubmit)="s()"><mat-slide-toggle>Activo</mat-slide-toggle></form>', {'slide-toggle-en-form-con-submit': 1}),
    ('diálogo con 3 acciones',
     '<h2 mat-dialog-title>T</h2><mat-dialog-actions><button matButton>A</button><button matButton>B</button><button matButton>C</button></mat-dialog-actions>',
     {'dialog-mas-de-2-acciones': 1}),
    ('tooltip en span', '<span matTooltip="info">?</span>', {'tooltip-no-enfocable': 1}),
    ('selector antiguo', '<button mat-flat-button (click)="x = a > b">Legacy</button>', {'boton-legacy': 1}),
    ('progress sin label', '<mat-progress-bar mode="indeterminate"></mat-progress-bar>', {'progress-sin-label': 1}),
    ('paginador sin label', '<mat-paginator [length]="10"></mat-paginator>', {'paginator-sin-label': 1}),
    ('lista de navegación',
     '<mat-nav-list><a mat-list-item href="/a"><span matListItemLine>x</span><button>y</button></a></mat-nav-list>',
     {'lista-sin-label': 1, 'lista-multilinea-sin-titulo': 1, 'control-anidado': 1}),
    ('chips sin label', '<mat-chip-listbox><mat-chip-option>A<button matChipRemove>x</button></mat-chip-option></mat-chip-listbox>',
     {'chips-sin-label': 1}),
    ('chip clicable y remove en ícono', '<mat-chip-set><mat-chip (click)="f()">B</mat-chip><mat-icon matChipRemove>x</mat-icon></mat-chip-set>',
     {'click-sin-teclado': 1, 'chip-remove-en-icono': 1}),
    ('tabla y sort', '<table mat-table><tr><th mat-sort-header>Fecha</th></tr></table>', {'tabla-sin-label': 1, 'sort-sin-descripcion': 1}),
    ('tab nav', '<nav mat-tab-nav-bar [tabPanel]="p"></nav>', {'tab-nav-sin-label': 1}),
    ('radio', '<mat-radio-group><mat-radio-button value="1">Uno <a href="/t">términos</a></mat-radio-button></mat-radio-group>',
     {'grupo-sin-label': 1, 'control-anidado': 1}),
    ('stepper', '<mat-stepper></mat-stepper>', {'stepper-sin-label': 1}),
    ('slider', '<mat-slider><input matSliderThumb></mat-slider>', {'slider-sin-label': 1}),
    ('badge', '<button matIconButton aria-label="Avisos" matBadge="3"></button>', {'badge-sin-descripcion': 1}),
    ('ícono clicable', '<mat-icon (click)="borrar()">delete</mat-icon>', {'icono-clicable': 1}),
    ('menú', '<span [matMenuTriggerFor]="m">⋮</span><mat-menu #m><button mat-menu-item>Ok</button><input type="text"></mat-menu>',
     {'menu-trigger-no-boton': 1, 'control-anidado': 1}),
    ('tree', '<mat-tree [dataSource]="t" [treeControl]="tc"></mat-tree>', {'tree-control-legacy': 1}),
    ('lista interactiva', '<mat-list><mat-list-item (click)="x()">L</mat-list-item></mat-list>', {'lista-interactiva': 1}),
    ('datepicker incompleto',
     '<mat-form-field><mat-label>F</mat-label><input matInput [matDatepicker]="pk"><mat-datepicker #pk /></mat-form-field>',
     {'datepicker-sin-formato': 1, 'datepicker-sin-toggle': 1, 'datepicker-sin-confirmacion': 1}),
]

# (nombre, código, extensión, tema, reglas)
OTHER = [
    ('snackbar con acción y duration', IMPORT + "this.snackBar.open('Eliminado', 'Deshacer', { duration: 3000 });", 'ts', 'm3', {'snackbar-accion-con-duracion': 1}),
    ('snackbar sin acción', IMPORT + "this.snackBar.open('Guardado', undefined, { duration: 3000 });", 'ts', 'm3', {}),
    ('snackbar con acción sin duration', IMPORT + "this.snackBar.open('Eliminado', 'Deshacer');", 'ts', 'm3', {}),
    ('overlays', IMPORT + "this.dialog.open(X, { disableClose: true });\nthis.bottomSheet.open(Hoja);\n// this.bottomSheet.open(Otra);", 'ts', 'm3',
     {'overlay-disable-close': 1, 'bottom-sheet-sin-label': 1}),
    ('window.open no es un overlay', IMPORT + "window.open('https://x.cl', '_blank');", 'ts', 'm3', {}),
    ('template con comillas simples', "@Component({ selector: 'x', template: '<button matIconButton></button>' })\nexport class X {}", 'ts', 'm3',
     {'icon-button-sin-label': 1}),
    ('template con backtick escapado', "@Component({ template: `<p>{{ \\`a ${n}\\` }}</p><button matIconButton></button>` })\nexport class X {}", 'ts', 'm3',
     {'icon-button-sin-label': 1}),
    ('template fuera de @Component', "const correo = { template: '<input matInput>' };", 'ts', 'm3', {}),
    ('styles inline', "@Component({ template: '', styles: [`a { color: red }`, `.b { color: #fff; }`] })\nexport class X {}", 'ts', 'm3', {'color-fijo': 1}),
    ('clases internas y tokens a mano', '::ng-deep .mat-mdc-button { padding: 0 }\n:root { --mat-sys-primary: #123456; }', 'css', 'm3',
     {'estilo-interno-material': 1, 'token-a-mano': 1}),
    ('colores fijos: un hallazgo por archivo', '.a { color: #fff; }\n.b { background: rgb(0 0 0 / 50%); }', 'scss', 'm3', {'color-fijo': 1}),
    ('definiciones de paleta, ids y comentarios', '$marca: #123456;\n:root { --marca: #123456; }\n#fff { margin: 0 }\n// color: #fff;\n.a { color: var(--mat-sys-primary); }',
     'scss', 'm3', {}),
    ('sombras y variables propias', '.a { box-shadow: 0 1px 2px rgb(0 0 0 / 20%); }\n:root { --mat-primary-color: #90caf9; }', 'css', 'm3', {}),
    ('sin tema M3 no hay tokens que exigir', '.a { color: #fff; }', 'scss', 'm2', {}),
    ('ignore en estilos', '/* mat-guidelines-ignore: color-fijo — logo */\n.a { color: #fff; }', 'css', 'm3', {}),
]


def test_templates():
    for name, src in OK:
        assert not rules(src), (name, rules(src))
    for name, src, expected in BAD:
        assert rules(src) == expected, (name, rules(src))
    for name, src, ext, theme, expected in OTHER:
        assert rules(src, ext, theme=theme) == expected, (name, rules(src, ext, theme=theme))
    assert not rules('<button matButton color="warn">x</button>', theme='m2')
    src = 'import x;\n@Component({\n  template: `\n    <button matIconButton></button>`\n})'
    assert [f['line'] for f in audit.audit_source(Path('c.ts'), src, V21)] == [4]


def test_versions():
    cases = [('<button matButton [showProgress]="g()">Guardar</button>', V22, V21), ('<mat-slide-toggle fullWidth>x</mat-slide-toggle>', (22, 1), (22, 0)),
             ('<mat-card appearance="filled"></mat-card>', V20, V19), ('<div [matContextMenuTriggerFor]="m"></div>', (20, 1), V20)]
    for src, good, bad in cases:
        assert not rules(src, ver=good), (src, rules(src, ver=good))
        assert 'api-version' in rules(src, ver=bad), src
        assert not rules(src, ver=None), src
    assert rules('<button matButton>x</button>', ver=V19) == {'api-boton-no-disponible': 1}


def project(root, styles='src/styles.scss', sheet='', files=None):
    (root / 'src/app').mkdir(parents=True)
    (root / 'package.json').write_text('{"dependencies": {"@angular/material": "^21.0.0", "ngx-toastr": "^19"}}')
    (root / 'angular.json').write_text(json.dumps({'projects': {'x': {'architect': {'build': {'options': {'styles': [styles]}}}}}}))
    if not styles.startswith('@'):
        (root / styles).write_text(sheet)
    for name, text in {'app/a.ts': "import {MatButton} from '@angular/material/button';", **(files or {})}.items():
        (root / 'src' / name).write_text(text)


def run(root, *args, stdin=None):
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=root, input=stdin, capture_output=True, text=True)


def test_theme():
    use = "@use '@angular/material' as mat;\n"
    cases = [
        ('src/styles.scss', use + 'html { @include mat.theme((color: mat.$azure-palette)); }', {}, 'm3'),
        ('src/styles.scss', "@use './tema';", {'_tema.scss': use + 'html { @include mat.theme(()); }'}, 'm3'),
        ('@angular/material/prebuilt-themes/azure-blue.css', '', {}, 'm3'),
        ('@angular/material/prebuilt-themes/indigo-pink.css', '', {}, 'm2'),
        ('src/styles.css', '@import "@angular/material/prebuilt-themes/rose-red.css";', {}, 'm3'),
        ('src/styles.scss', use + '$t: mat.m2-define-light-theme(());', {}, 'm2'),
        ('src/styles.scss', 'body { margin: 0 }', {}, ''),
        ('src/styles.css', use + ':root { --mat-sys-primary: #fff; }', {}, ''),
        ('src/styles.scss', '// @include mat.theme(());', {}, ''),
    ]
    for styles, sheet, files, expected in cases:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            project(root, styles, sheet, files)
            assert audit.project_theme(root / 'src/app')[0] == expected, (styles, sheet)
            found = [f for f in json.loads(run(root, 'src', '--json').stdout) if f['rule'] == 'sin-tema']
            assert bool(found) == (expected == ''), (styles, sheet, found)
            if found and styles.endswith('.css'):
                assert 'cámbiala a .scss' in found[0]['msg']


def test_hook():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        page = '<h1>x</h1>\n<button matIconButton><mat-icon>x</mat-icon></button>\n<mat-paginator />\n'
        project(root, sheet='@include mat.theme(());', files={'app/p.html': page, 'app/s.scss': '.a { color: #fff; }\n.b { color: #000; }\n'})

        def hook(name, tool_input, response=None):
            event = {'tool_input': {'file_path': str(root / 'src/app' / name), **tool_input}, 'tool_response': response}
            out = run(root, '--hook', stdin=json.dumps(event))
            assert out.returncode == 0 and not out.stderr, out.stderr
            return json.loads(out.stdout) if out.stdout else None

        assert hook('p.html', {'old_string': 'y', 'new_string': '<h1>x</h1>'}) is None  # la deuda previa no se reporta
        patch = {'structuredPatch': [{'newStart': 1, 'lines': [' <h1>x</h1>', '-<button matIconButton aria-label="x">', '+<button matIconButton>', ' <mat-paginator />']}]}
        out = hook('p.html', {'old_string': ' aria-label="x"', 'new_string': ''}, patch)  # borrar un aria-label sí
        assert out['decision'] == 'block' and 'icon-button-sin-label' in out['reason'] and 'paginator' not in out['reason'], out
        out = hook('s.scss', {'old_string': 'y', 'new_string': '.b { color: #000; }'})
        assert '1 línea(s) (2)' in out['hookSpecificOutput']['additionalContext'], out
        assert audit.edited_ranges({'new_string': '<b>\n</b>'}, 'a\n<b>\n</b>\nc') == [(2, 3)]
        (root / 'package.json').write_text('{}')
        assert hook('p.html', {'content': page}) is None  # sin Angular Material no actúa


def test_wrappers():
    comps = '''
@Component({ selector: 'app-modal', template: `<div class="backdrop"><ng-content /></div>` })
export class ModalComponent {}
@Component({ selector: 'app-button', template: '<button mat-flat-button><ng-content /></button>' })
export class ButtonComponent {}
@Component({ selector: 'app-tabla-productos', template: `<table><tr><td>x</td></tr></table>` })
export class TablaProductosComponent {}
@Component({ selector: 'app-user-avatar', template: `<img [src]="url">` })
export class UserAvatarComponent {}
@Component({ selector: 'app-product-page', template: `<mat-card></mat-card>` })
export class ProductPageComponent {}
@Directive({ selector: '[appTooltip]' })
export class TooltipDirective {}
@Injectable({ providedIn: 'root' })
export class ToastService { show() { document.body.appendChild(el); } }
@Injectable({ providedIn: 'root' })
export class MenuService { items = []; }
'''
    got = {i['nombre']: (i['tipo'], i['equivalente'], i['delgado']) for i in audit.ui_components(Path('x.ts'), comps)}
    assert got == {'<app-modal>': ('REIMPLEMENTA', 'MatDialog', False),
                   '<app-button>': ('WRAPPER', 'matButton / matIconButton / matFab', True),
                   '<app-tabla-productos>': ('REIMPLEMENTA', 'mat-table + matSort + mat-paginator', False),
                   '<app-user-avatar>': ('SIN-EQUIVALENTE', None, False),
                   '[appTooltip]': ('REIMPLEMENTA', 'matTooltip', False),
                   'ToastService': ('REIMPLEMENTA', 'MatSnackBar', False)}, got
    assert re.search(audit._use_pattern({'selector': '[appTooltip]'}), '<span appTooltip="x">')
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        project(root, files={'ui.ts': comps, 'page.html': '<app-modal></app-modal><app-button>Ok</app-button>'})
        out = json.loads(run(root, '--wrappers', 'src', '--json').stdout)
        assert {i['nombre']: i['usos'] for i in out['componentes']} == {'<app-modal>': 1, '<app-button>': 1, 'ToastService': 0}, out
        assert out['no_wrappers'] == 3 and out['librerias'] == {'ngx-toastr': 'MatSnackBar'}, out


def test_docs():
    """Cada regla citada en la documentación existe en el auditor, y cada regla del auditor está en los README."""
    base = SCRIPT.parent.parent
    code = SCRIPT.read_text()
    cited = {r for md in base.rglob('*.md') for r in re.findall(r'\[auditor: ([\w-]+)\]', md.read_text())}
    assert not [r for r in cited if f"'{r}'" not in code], [r for r in cited if f"'{r}'" not in code]
    known = set(re.findall(r"(?:add\((?:'\w+', )?|'rule': |'(?:ERROR|WARN)', )'([a-z][a-z0-9]*(?:-[a-z0-9]+)+)'", code)) | set(audit.STYLE_RULES)
    for name in ('README.md', 'README.en.md'):
        missing = sorted(r for r in known if f'`{r}`' not in (base.parent.parent / name).read_text())
        assert not missing, (name, missing)


if __name__ == '__main__':
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            try:
                fn()
                print('ok  ', name)
            except AssertionError as e:
                failed += 1
                print('FALLA', name, e)
    sys.exit(bool(failed))
