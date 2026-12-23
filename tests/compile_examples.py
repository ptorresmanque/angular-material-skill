#!/usr/bin/env python3
"""Compila los ejemplos de la documentación contra una versión real de Angular Material.

Uso: python3 tests/compile_examples.py 20 | 21 | 22 [--dir carpeta]     (necesita node y npm)

Revisa que cada bloque ```html compile con strictTemplates, que cada bloque ```scss compile con Sass, que los atributos mat*
de los ejemplos existan, y que cada ejemplo pase el auditor. Un bloque ```html v22 solo se prueba desde esa versión.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / 'skills/angular-material-guidelines'
sys.path.insert(0, str(SKILL / 'scripts'))
sys.dont_write_bytecode = True
import audit  # noqa: E402

TYPESCRIPT = {20: '~5.9.0', 21: '~5.9.0', 22: '~6.0.0'}  # lo que acepta cada @angular/compiler-cli
MODULES = {
    'autocomplete': 'MatAutocompleteModule', 'badge': 'MatBadgeModule', 'button': 'MatButtonModule', 'button-toggle': 'MatButtonToggleModule',
    'card': 'MatCardModule', 'checkbox': 'MatCheckboxModule', 'chips': 'MatChipsModule', 'core': 'MatRippleModule, MatOptionModule',
    'datepicker': 'MatDatepickerModule', 'dialog': 'MatDialogModule', 'divider': 'MatDividerModule', 'expansion': 'MatExpansionModule',
    'form-field': 'MatFormFieldModule', 'grid-list': 'MatGridListModule', 'icon': 'MatIconModule', 'input': 'MatInputModule', 'list': 'MatListModule',
    'menu': 'MatMenuModule', 'paginator': 'MatPaginatorModule', 'progress-bar': 'MatProgressBarModule', 'progress-spinner': 'MatProgressSpinnerModule',
    'radio': 'MatRadioModule', 'select': 'MatSelectModule', 'sidenav': 'MatSidenavModule', 'slide-toggle': 'MatSlideToggleModule',
    'slider': 'MatSliderModule', 'snack-bar': 'MatSnackBarModule', 'sort': 'MatSortModule', 'stepper': 'MatStepperModule', 'table': 'MatTableModule',
    'tabs': 'MatTabsModule', 'timepicker': 'MatTimepickerModule', 'toolbar': 'MatToolbarModule', 'tooltip': 'MatTooltipModule', 'tree': 'MatTreeModule',
}
HEADER = """import {Component, CUSTOM_ELEMENTS_SCHEMA} from '@angular/core';
import {CommonModule} from '@angular/common';
import {FormsModule, ReactiveFormsModule} from '@angular/forms';
import {RouterModule} from '@angular/router';
import {TextFieldModule} from '@angular/cdk/text-field';
""" + ''.join(f"import {{{v}}} from '@angular/material/{k}';\n" for k, v in MODULES.items())


def blocks(lang, version):
    for md in sorted((SKILL / 'references').rglob('*.md')):
        for n, (since, code) in enumerate(re.findall(rf'^```{lang}(?: v(\d+))?\n(.*?)^```', md.read_text(), re.S | re.M)):
            if int(since or 0) <= version:
                yield f'{md.stem}-{n}'.replace('_', '-'), code


def run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def main(version, work):
    core = f'^{version}.0.0'
    shutil.rmtree(work / 'ejemplos', ignore_errors=True)
    (work / 'ejemplos').mkdir(parents=True)
    (work / 'package.json').write_text(json.dumps({'private': True, 'dependencies': {
        **{f'@angular/{p}': core for p in ('core', 'common', 'compiler', 'compiler-cli', 'forms', 'router', 'platform-browser', 'material', 'cdk')},
        'rxjs': '^7.8.0', 'tslib': '^2.6.0', 'sass': '^1.80.0', 'typescript': TYPESCRIPT.get(version, '*')}}))
    (work / 'tsconfig.json').write_text(json.dumps({
        'compilerOptions': {'target': 'ES2022', 'module': 'ES2022', 'moduleResolution': 'bundler', 'experimentalDecorators': True, 'strict': True,
                            'skipLibCheck': True, 'noEmit': True, 'lib': ['ES2022', 'DOM'], 'types': []},
        'angularCompilerOptions': {'strictTemplates': True}, 'include': ['ejemplos/*.ts']}))
    install = run(['npm', 'install', '--ignore-scripts', '--no-audit', '--no-fund'], work)
    if install.returncode:
        sys.exit(f'npm install falló:\n{install.stderr[-1500:]}')
    material = work / 'node_modules/@angular/material'
    real = json.loads((material / 'package.json').read_text())['version']
    # Selectores, inputs y outputs declarados. No basta con buscar el nombre: MatCardSmImage es una clase, no un atributo.
    declared = [d for f in material.rglob('*.d.ts') for d in re.findall(r'ɵɵ(?:Directive|Component)Declaration<(.*?)>;', f.read_text(), re.S)]
    known = {w for d in declared for s in re.findall(r'"([^"]*)"', d) for w in re.findall(r'[\w-]+', s)}
    ver, errors, total = tuple(map(int, real.split('.')[:2])), [], 0

    for name, html in blocks('html', version):
        total += 1
        cls = re.sub(r'\W', '_', name)
        (work / f'ejemplos/{name}.html').write_text(html)
        # Los componentes propios de los ejemplos (app-*) no existen: el schema los permite sin relajar lo de Material, que se revisa abajo.
        custom = 'schemas: [CUSTOM_ELEMENTS_SCHEMA], ' if '<app-' in html else ''
        (work / f'ejemplos/{name}.ts').write_text(
            HEADER + f"@Component({{selector: 'x-{name}', templateUrl: './{name}.html', {custom}imports: [CommonModule, FormsModule, ReactiveFormsModule, "
            f"RouterModule, TextFieldModule, {', '.join(MODULES.values())}]}})\nexport class C_{cls} {{ [k: string]: any; }}\n")
        for attr in set(re.findall(r'[\s\[(<*](mat[A-Z][\w]*|mat-[\w-]+)(?=[\s\])=>/])', html)):  # un atributo inventado no da error al compilar
            if attr not in known:
                errors.append(f'{name}: {attr} no existe en Angular Material {real}')
        errors += [f"{name}: el auditor reporta {f['rule']} (línea {f['line']})" for f in audit.audit_source(Path('e.html'), html, ver, 'm3')]

    out = run(['node', 'node_modules/@angular/compiler-cli/bundles/src/bin/ngc.js', '-p', 'tsconfig.json'], work)
    found = re.findall(r'^.*error.*$', re.sub(r'\x1b\[[0-9;]*m', '', out.stdout + out.stderr), re.M)
    errors += found or (['ngc terminó con error: ' + (out.stdout + out.stderr)[-800:]] if out.returncode else [])

    sheets = 0
    for name, scss in blocks('scss', version):
        sheets += 1
        path = work / f'ejemplos/{name}.scss'
        path.write_text(scss)
        out = run(['node_modules/.bin/sass', '--load-path=node_modules', '--no-source-map', '--quiet-deps', str(path)], work)
        if out.returncode:
            errors.append(f'{name}.scss: {out.stderr.strip()[:300]}')
        errors += [f"{name}.scss: el auditor reporta {f['rule']}" for f in audit.audit_source(path, scss, ver, 'm3')]

    print(f'Angular Material {real}: {total} ejemplos HTML y {sheets} SCSS, {len(errors)} error(es)')
    for e in errors:
        print('  ', e)
    return bool(errors)


if __name__ == '__main__':
    version = int(sys.argv[1])
    if '--dir' in sys.argv:
        sys.exit(main(version, Path(sys.argv[sys.argv.index('--dir') + 1]).resolve()))
    with tempfile.TemporaryDirectory() as tmp:
        sys.exit(main(version, Path(tmp).resolve()))
