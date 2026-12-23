#!/usr/bin/env python3
"""Audita templates, estilos y TypeScript de Angular contra los lineamientos de Angular Material.

Uso:
  audit.py [rutas...] [--json]   auditoría completa (por defecto: .); exit 1 si hay ERROR
  audit.py --info [rutas...]     además detalla los avisos informativos (selectores de botón antiguos)
  audit.py --wrappers [rutas...] [--json]
                                 inventario de componentes/servicios UI propios y si Material los reemplaza
  audit.py --hook                modo hook PostToolUse (lee el evento JSON por stdin)

Silenciar un hallazgo intencional: en la línea anterior (o la misma) poner
  mat-guidelines-ignore: regla-id — motivo      como comentario: <!-- --> en HTML, // en TS y SCSS, /* */ en CSS
"""
import json
import os
import re
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

STYLE_EXT = ('.css', '.scss', '.sass')
SKIP_DIRS = {'node_modules', 'dist', '.angular', '.git', 'coverage', '.nx'}
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}
BTN_NEW = {'matbutton', '[matbutton]', 'maticonbutton', 'matfab', 'matminifab'}
LEGACY = {'mat-button': 'matButton', 'mat-raised-button': 'matButton="elevated"',
          'mat-flat-button': 'matButton="filled"', 'mat-stroked-button': 'matButton="outlined"',
          'mat-icon-button': 'matIconButton', 'mat-fab': 'matFab', 'mat-mini-fab': 'matMiniFab'}
ICON_ONLY = {'maticonbutton', 'mat-icon-button', 'matminifab', 'mat-mini-fab'}
FAB = {'matfab', 'mat-fab'}
LABEL = {'aria-label', '[aria-label]', '[attr.aria-label]', 'aria-labelledby', '[aria-labelledby]', '[attr.aria-labelledby]'}
LINK = {'href', '[href]', '[attr.href]', 'routerlink', '[routerlink]'}
TABINDEX = {'tabindex', '[tabindex]', '[attr.tabindex]'}
NOT_FOCUSABLE = {'span', 'div', 'p', 'i', 'img', 'mat-icon', 'label', 'li', 'td', 'th', 'section', 'small', 'strong'}
CHIP_PARENTS = {'mat-chip': {'mat-chip-set', 'mat-chip-listbox', 'mat-chip-grid'},
                'mat-chip-option': {'mat-chip-listbox'}, 'mat-chip-row': {'mat-chip-grid'}}
FIELD_CONTROLS = {'mat-select', 'mat-chip-grid', 'mat-date-range-input'}
# Cada uno es una sección propia: puede tener su propia acción filled (diálogo, paso, tab, panel, card).
SECTIONS = {'ng-template', 'mat-step', 'mat-tab', 'mat-expansion-panel', 'mat-card', 'mat-toolbar', 'mat-sidenav', 'mat-drawer',
            'form', 'section', 'article', 'aside', 'fieldset'}
# Elementos/atributos que la sección Accessibility de material.angular.dev exige rotular con aria-label/-labelledby.
# ERROR = "must/always" en la documentación; WARN = "should".
NEEDS_LABEL = {
    'mat-progress-bar': ('ERROR', 'progress-sin-label'), 'mat-progress-spinner': ('ERROR', 'progress-sin-label'),
    'mat-spinner': ('ERROR', 'progress-sin-label'), 'mat-paginator': ('ERROR', 'paginator-sin-label'),
    'mat-nav-list': ('ERROR', 'lista-sin-label'), 'mat-selection-list': ('ERROR', 'lista-sin-label'),
    'mat-chip-listbox': ('ERROR', 'chips-sin-label'), 'mat-chip-grid': ('ERROR', 'chips-sin-label'),
    'mat-table': ('ERROR', 'tabla-sin-label'), 'mat-tab-nav-bar': ('ERROR', 'tab-nav-sin-label'),
    'mat-radio-group': ('WARN', 'grupo-sin-label'), 'mat-button-toggle-group': ('WARN', 'grupo-sin-label'),
    'mat-stepper': ('WARN', 'stepper-sin-label'), 'mat-horizontal-stepper': ('WARN', 'stepper-sin-label'),
    'mat-vertical-stepper': ('WARN', 'stepper-sin-label'), 'matsliderthumb': ('WARN', 'slider-sin-label'),
    'matsliderstartthumb': ('WARN', 'slider-sin-label'), 'matsliderendthumb': ('WARN', 'slider-sin-label'),
}
LABEL_WHY = {
    'progress-sin-label': 'el lector de pantalla anuncia un progreso sin saber de qué',
    'paginator-sin-label': 'debe decir qué contenido pagina ("Paginación de pedidos")',
    'lista-sin-label': 'nombra la navegación o la selección', 'chips-sin-label': 'nombra el conjunto ("Filtrar por talla")',
    'tabla-sin-label': 'nombra la tabla ("Pedidos del mes")', 'tab-nav-sin-label': 'el <nav> de tabs necesita nombre',
    'grupo-sin-label': 'nombra la pregunta del grupo', 'stepper-sin-label': 'nombra el proceso y cada paso',
    'slider-sin-label': 'nombra cada thumb (en rangos: mínimo y máximo)',
}
# No deben contener controles interactivos (autocomplete/select/list/chips/expansion/checkbox/radio/slide-toggle docs).
NO_NEST = {'mat-option', 'mat-list-option', 'mat-chip-option', 'mat-expansion-panel-header',
           'mat-checkbox', 'mat-radio-button', 'mat-slide-toggle'}
INTERACTIVE = {'button', 'input', 'select', 'textarea', 'mat-checkbox', 'mat-slide-toggle', 'mat-radio-button', 'mat-select'}
LISTS = {'mat-list', 'mat-nav-list', 'mat-action-list', 'mat-selection-list'}
CLICK_NOT_FOCUSABLE = {'mat-card', 'mat-chip', 'mat-grid-tile', 'mat-row', 'mat-cell', 'div', 'span', 'p', 'li', 'tr', 'td', 'img',
                       'section', 'article'}
ONLY_EVENT = re.compile(r'^\s*\$event\.(stopPropagation|preventDefault)\(\)\s*;?\s*$')
# Un select compacto es razonable aquí aunque tenga pocas opciones.
COMPACT = {'mat-toolbar', 'th', 'td', 'mat-cell', 'mat-header-cell', 'mat-paginator'}
# Directivas que ya fijan el type del botón: no terminan enviando el formulario por accidente.
SETS_TYPE = {'type', 'mat-dialog-close', 'matdialogclose', 'matsteppernext', 'matstepperprevious', 'matchipremove', 'mat-menu-item'}
# API de template → versión mínima (ver references/versiones.md): (tag o None, atributo o None, valor o None, versión, alternativa)
MIN_VERSION = [
    ('mat-tree', 'childrenaccessor', None, (18, 2), 'treeControl'), ('mat-tree', 'levelaccessor', None, (18, 2), 'treeControl'),
    ('mat-timepicker', None, None, (19, 0), '<input matInput type="time">'),
    ('mat-select', 'canselectnullableoptions', None, (19, 1), 'una opción con valor propio ("ninguna")'),
    ('mat-card', 'appearance', 'filled', (20, 0), 'appearance="outlined"'),
    (None, 'matcontextmenutriggerfor', None, (20, 1), 'matMenuTriggerFor en un botón ⋮'),
    ('button', 'showprogress', None, (22, 0), 'un mat-spinner pequeño dentro del botón'),
    ('a', 'showprogress', None, (22, 0), 'un mat-spinner pequeño dentro del enlace'),
    (None, 'progressindicator', None, (22, 0), 'un mat-spinner pequeño dentro del botón'),
    ('mat-slide-toggle', 'fullwidth', None, (22, 1), 'CSS (display: flex; justify-content: space-between)'),
]
BLOCK = re.compile(r'@(else if|if|else|for|empty|switch|case|default|defer|placeholder|loading|error)\b[^{}@]*\{|[{}]')
CONTINUES = {'else if', 'else', 'empty', 'placeholder', 'loading', 'error'}  # rama alternativa del bloque anterior
PICKERS = {'mat-datepicker', 'mat-date-range-picker'}


def _mask(src):
    """Reemplaza por 'x' (mismo largo y líneas) las interpolaciones y los parámetros de @if (...), @for (...): sus '<', '>', '{' y '}'
    no son HTML ni bloques."""
    x = lambda s: re.sub(r'[^\n]', 'x', s)
    src = re.sub(r'\{\{.*?\}\}|&#12[35];|&[lr]brace;', lambda m: x(m.group(0)), src, flags=re.S)
    out, i = [], 0
    for m in re.finditer(r'@(?:if|else if|for|switch|case|defer|placeholder|loading)\s*\(', src):
        if m.end() <= i:
            continue
        j, depth, quote = m.end(), 1, ''
        while j < len(src) and depth:
            c = src[j]
            if quote:
                quote = '' if c == quote else quote
            elif c in '\'"`':
                quote = c
            else:
                depth += (c == '(') - (c == ')')
            j += 1
        out += [src[i:m.end()], x(src[m.end():j - 1]), src[j - 1:j]]
        i = j
    return ''.join(out) + src[i:]


def _named(a):
    """Tiene aria-label/-labelledby con contenido, o está oculto a la tecnología asistiva."""
    if a.get('aria-hidden') == 'true' or a.get('[attr.aria-hidden]') == 'true':
        return True
    return any(a[k].strip().strip('\'"').strip() for k in a.keys() & LABEL)


def _exclusive(p, q):
    """Dos posiciones están en ramas que nunca se muestran juntas (@if/@else, @case distintos, *ngIf="x" / *ngIf="!x")."""
    return any(g in q and q[g] != b for g, b in p.items())


def _together(items):
    """Los (span, ramas) que pueden verse a la vez con al menos otro."""
    return [s for i, (s, p) in enumerate(items) if any(i != j and not _exclusive(p, q) for j, (_, q) in enumerate(items))]


def _max_together(paths):
    """Cuántos pueden verse a la vez, como máximo."""
    if len(paths) > 10:
        return len(paths)
    best = 0
    for i, p in enumerate(paths):
        best = max(best, 1 + _max_together([q for q in paths[i + 1:] if not _exclusive(p, q)]))
    return best


class Auditor(HTMLParser):
    def __init__(self, ver=None, line_offset=0, theme=None):
        super().__init__(convert_charrefs=True)
        self.ver, self.major, self.off, self.theme = ver, ver[0] if ver else None, line_offset, theme
        self.stack, self.findings, self.filled, self.fabs = [], [], {}, []
        self.label_for, self.groups, self.elements, self.root = set(), 0, 0, {}
        self.dialog_part, self.dialog_title = None, False
        self.pickers, self.picker_toggles = [], set()

    def add(self, sev, rule, msg, spans):
        self.findings.append({'line': spans[0][0], 'sev': sev, 'rule': rule, 'msg': msg, 'spans': spans})
        return self.findings[-1]

    def _path(self, a):
        """Ramas condicionales en las que está el elemento actual: {grupo: rama}."""
        path = {e['group']: e['branch'] for e in self.stack if 'group' in e}
        path.update(self._ngif(a))
        return path

    @staticmethod
    def _ngif(a):
        expr = a.get('*ngif', '').split(';')[0].strip()
        return {'ngif ' + expr.lstrip('! ('). rstrip(') '): expr.startswith('!')} if expr else {}

    def _open_block(self, kw):
        parent = self.stack[-1] if self.stack else self.root
        e = {'tag': '@', 'span': (0, 0)}
        if kw in ('case', 'default'):
            sw = self._nearest('cases')
            if sw:
                sw['cases'] += 1
                e.update(group=sw['id'], branch=sw['cases'])
        elif kw in CONTINUES and 'last' in parent:
            group, branch = parent['last']
            parent['last'] = (group, branch + 1)
            e.update(group=group, branch=branch + 1)
        else:
            self.groups += 1
            parent['last'] = (self.groups, 0)
            e.update(cases=0, id=self.groups) if kw == 'switch' else e.update(group=self.groups, branch=0)
        opts = self._nearest('opts')
        if kw == 'for' and opts:
            opts['skip'] = True
        self.stack.append(e)

    def _span(self):
        line = self.getpos()[0] + self.off
        return (line, line + (self.get_starttag_text() or '').count('\n'))

    def _nearest(self, key):
        return next((e for e in reversed(self.stack) if key in e), None)

    def handle_starttag(self, tag, attrs):
        a = {k: (v or '') for k, v in attrs}
        sp = self._span()
        anc = {e['tag'] for e in self.stack}
        legacy, new = [n for n in a if n in LEGACY], [n for n in a if n in BTN_NEW]
        if legacy or new:
            self._button(tag, a, sp, legacy, new)
        if ('matinput' in a or tag in FIELD_CONTROLS) and 'mat-form-field' not in anc:
            self.add('ERROR', 'control-sin-form-field',
                     f'<{tag}{" matInput" if "matinput" in a else ""}> fuera de <mat-form-field>: pierde label, hint, error y estilo consistente.', [sp])
        if tag in CHIP_PARENTS and not anc & CHIP_PARENTS[tag]:
            self.add('ERROR', 'chip-sin-contenedor',
                     f'<{tag}> debe ir dentro de {" / ".join(sorted(CHIP_PARENTS[tag]))}.', [sp])
        if a.keys() & {'mattooltip', '[mattooltip]'} and tag in NOT_FOCUSABLE and not a.keys() & TABINDEX:
            self.add('WARN', 'tooltip-no-enfocable',
                     f'matTooltip en <{tag}> no enfocable: quien usa teclado no lo verá. Úsalo en un elemento interactivo '
                     'o agrega tabindex="0", y no pongas ahí información esencial.', [sp])
        self._component_rules(tag, a, sp, anc)
        self._extra_rules(tag, a, sp, anc)
        if tag in ('button', 'a'):
            d = self._nearest('dlg')
            if d:
                d['dlg'].append(self._path(a))
        if a.get('type') == 'submit':
            f = self._nearest('toggles')
            if f:
                f['submit'] = True
        if tag == 'mat-slide-toggle':
            f = self._nearest('toggles')
            if f:
                f['toggles'].append(sp)
        s = self._nearest('opts')
        if s and tag == 'mat-option':
            s['opts'] += 1
        if s and '*ngfor' in a:
            s['skip'] = True
        if tag in VOID:
            return
        self.elements += 1
        e = {'tag': tag, 'span': sp, 'n': self.elements}
        for group, branch in self._ngif(a).items():
            e.update(group=group, branch=branch)
        if tag == 'mat-dialog-actions' or a.keys() & {'mat-dialog-actions', 'matdialogactions'}:
            e['dlg'] = []
        if tag == 'mat-select':
            e.update(opts=0, skip=bool(a.keys() & {'multiple', '[multiple]'} or anc & COMPACT))
        if tag == 'mat-tab':
            e['tab_named'] = _named(a) or any(a[k].strip() for k in a.keys() & {'label', '[label]'})
        if self._unnamed_table:
            e['unnamed_table'] = self._unnamed_table
        if self._clicked:
            e['clicked'] = self._clicked
        if tag == 'form':
            e.update(toggles=[], submit=bool(a.keys() & {'(ngsubmit)', '(submit)'}))
        if tag == 'mat-form-field':
            e.update(ff_label=False, ff_ctrl=False, ff_ctrl_labeled=False, ff_dp=False,
                     ff_hint=bool(a.keys() & {'hintlabel', '[hintlabel]'}))
        if tag == 'mat-list-item' or tag == 'mat-list-option' or 'mat-list-item' in a:
            e.update(li_line=False, li_title=False)
        if tag in PICKERS:
            e['dp_actions'] = False
        if tag in NO_NEST or tag in INTERACTIVE or (tag == 'a' and a.keys() & LINK):
            e['host'] = tag
        self.stack.append(e)

    def _component_rules(self, tag, a, sp, anc):
        keys = a.keys()
        self._unnamed_table = self._clicked = None
        for key in [tag, *a]:
            if key in NEEDS_LABEL and not _named(a):
                sev, rule = NEEDS_LABEL[key]
                f = self.add(sev, rule, f'<{tag}> ({key}) sin aria-label/aria-labelledby: {LABEL_WHY[rule]}.', [sp])
                f['id'] = a.get('id') or a.get('[id]')
                if rule == 'tabla-sin-label':
                    self._unnamed_table = f
                break
        if tag == 'caption':  # un <caption> nativo nombra la tabla
            table = self._nearest('unnamed_table')
            if table:
                table['unnamed_table']['drop'] = True
        if tag == 'label':
            self.label_for |= {a[k] for k in keys & {'for', '[for]', '[attr.for]'} if a[k]}
        if keys & {'matbadge', '[matbadge]'} and not keys & {'matbadgedescription', '[matbadgedescription]'}:
            self.add('ERROR', 'badge-sin-descripcion',
                     'matBadge sin matBadgeDescription: el conteo no llega al lector de pantalla.', [sp])
        if (tag == 'mat-sort-header' or 'mat-sort-header' in a) and not keys & {'sortactiondescription', '[sortactiondescription]'}:
            self.add('ERROR', 'sort-sin-descripcion',
                     'mat-sort-header sin sortActionDescription ("Ordenar por …"): el encabezado no dice que ordena.', [sp])
        if 'matchipremove' in a and tag != 'button':
            self.add('ERROR', 'chip-remove-en-icono', f'matChipRemove en <{tag}>: aplícalo siempre a un <button>.', [sp])
        if tag == 'mat-icon' and '(click)' in a:
            self.add('ERROR', 'icono-clicable',
                     'mat-icon con (click): un ícono no es interactivo ni enfocable. Usa <button matIconButton aria-label="…">.', [sp])
        if tag in CLICK_NOT_FOCUSABLE and '(click)' in a and not keys & TABINDEX and not ONLY_EVENT.match(a['(click)']):
            self._clicked = self.add('WARN', 'click-sin-teclado',
                     f'(click) en <{tag}> no enfocable: el teclado no puede activarlo. Pon un <a>/<button> dentro '
                     '(o tabindex + rol + manejo de teclado).', [sp])
        if keys & {'matmenutriggerfor', '[matmenutriggerfor]'} and tag not in ('button', 'a'):
            self.add('WARN', 'menu-trigger-no-boton',
                     f'matMenuTriggerFor en <{tag}>: el disparador debe ser un <button>. Para clic derecho usa matContextMenuTriggerFor.', [sp])
        if tag == 'mat-tree' and '[treecontrol]' in a:
            self.add('WARN', 'tree-control-legacy',
                     'mat-tree con treeControl: usa childrenAccessor/levelAccessor (treeControl no aplica la accesibilidad del árbol).', [sp])
        lst = next((e['tag'] for e in reversed(self.stack) if e['tag'] in LISTS), None)
        if tag == 'mat-list-item' and lst == 'mat-list' and keys & {'(click)', 'routerlink', '[routerlink]'}:
            self.add('WARN', 'lista-interactiva',
                     'mat-list-item interactivo dentro de mat-list: usa mat-nav-list con <a mat-list-item> o '
                     'mat-action-list con <button mat-list-item>.', [sp])
        if tag in INTERACTIVE or (tag == 'a' and keys & LINK):  # el teclado ya tiene cómo activar la card o fila clicable
            clicked = self._nearest('clicked')
            if clicked:
                clicked['clicked']['drop'] = True
        if (tag in INTERACTIVE or (tag == 'a' and keys & LINK)) and not keys & {'matchipremove', 'matchiptrailingicon'}:
            host = next((e['host'] for e in reversed(self.stack) if 'host' in e), None)
            if host:
                self.add('WARN', 'control-anidado',
                         f'<{tag}> interactivo dentro de <{host}>: los controles anidados confunden a la tecnología asistiva.', [sp])
            elif 'mat-menu' in anc and 'mat-menu-item' not in a:
                self.add('WARN', 'control-anidado',
                         f'<{tag}> dentro de mat-menu sin mat-menu-item: un menú solo debe contener mat-menu-item.', [sp])
        ff = self._nearest('ff_label')
        if ff:
            if tag == 'mat-label':
                ff['ff_label'] = True
            if tag == 'mat-hint':
                ff['ff_hint'] = True
            if keys & {'matinput', 'matnativecontrol'} or tag in FIELD_CONTROLS:
                ff['ff_ctrl'] = True
                ff['ff_ctrl_labeled'] |= _named(a)
                ff['ff_id'] = a.get('id') or a.get('[id]')
            if '[matdatepicker]' in a or tag == 'mat-date-range-input':
                ff['ff_dp'] = True
        li = self._nearest('li_line')
        if li:
            li['li_line'] |= 'matlistitemline' in a
            li['li_title'] |= 'matlistitemtitle' in a
        if tag in ('mat-datepicker-actions', 'mat-date-range-picker-actions'):
            dp = self._nearest('dp_actions')
            if dp:
                dp['dp_actions'] = True
        if tag in PICKERS:
            ref = next((k[1:] for k in a if k.startswith('#')), None)
            self.pickers.append((ref, sp))
        if tag == 'mat-datepicker-toggle':
            self.picker_toggles.add((a.get('[for]') or a.get('for') or '').strip().lower())

    def _extra_rules(self, tag, a, sp, anc):
        plain = {k.strip('[]()'): v for k, v in a.items()}
        if self.ver:
            for t, attr, value, ver, instead in MIN_VERSION:
                if (t in (None, tag) and (attr is None or attr in plain) and self.ver < ver
                        and (value is None or plain[attr].strip('\'"') == value)):
                    name = f'<{t}>' if attr is None else f'{attr}="{value}"' if value else attr
                    self.add('ERROR', 'api-version', f'{name} existe desde Angular Material {ver[0]}.{ver[1]} '
                             f'(proyecto en {self.ver[0]}.{self.ver[1]}). Usa {instead}.', [sp])
        near = next((e['tag'] for e in reversed(self.stack) if e['tag'] in ('form', 'ng-template', 'mat-menu')), None)
        if tag == 'button' and near == 'form' and '(click)' in a and not plain.keys() & SETS_TYPE and 'attr.type' not in plain:
            self.add('WARN', 'boton-sin-type',
                     '<button> con (click) dentro de un form y sin type: además de ejecutar la acción, envía el formulario. '
                     'Agrega type="button".', [sp])
        if tag == 'mat-card' and 'mat-card' in anc:
            self.add('WARN', 'card-anidada', 'mat-card dentro de mat-card: aplana la jerarquía o separa con espacio o mat-divider.', [sp])
        if tag == 'img' and not plain.keys() & {'alt', 'attr.alt'} and a.get('aria-hidden') != 'true':
            self.add('WARN', 'img-sin-alt', '<img> sin alt: descríbela, o usa alt="" si es decorativa.', [sp])
        if self.theme == 'm3' and 'color' in plain and (tag.startswith('mat-') or set(a) & (BTN_NEW | set(LEGACY))):
            self.add('WARN', 'color-sin-efecto',
                     f'color="{plain["color"]}" en <{tag}> no tiene efecto en temas M3: usa el rol que corresponde con '
                     'mat.<componente>-overrides (ver references/diseno/tema.md) o quítalo.', [sp])
        if tag in ('mat-dialog-content', 'mat-dialog-actions') or plain.keys() & {'mat-dialog-content', 'mat-dialog-actions'}:
            self.dialog_part = self.dialog_part or sp
        if plain.keys() & {'mat-dialog-title', 'matdialogtitle'}:
            self.dialog_title = True
        if plain.keys() & {'mat-tab-label', 'mattablabel'}:
            tab = self._nearest('tab_named')
            if tab:
                tab['tab_named'] = True

    def _button(self, tag, a, sp, legacy, new):
        if self.major is not None and self.major < 20 and new:
            self.add('ERROR', 'api-boton-no-disponible',
                     f'{new[0]} requiere Angular Material v20+ (proyecto en v{self.major}); sin la directiva queda sin estilo. '
                     'Usa mat-flat-button / mat-stroked-button / mat-raised-button / mat-button / mat-icon-button / mat-fab / mat-mini-fab.', [sp])
        if self.major is not None and self.major >= 20:
            for n in legacy:
                self.add('INFO', 'boton-legacy', f'Selector antiguo `{n}` (sigue funcionando); en código nuevo (v20+) usa `{LEGACY[n]}`.', [sp])
        kinds = set(legacy) | set(new)
        icon_only = kinds & ICON_ONLY or (kinds & FAB and not a.keys() & {'extended', '[extended]'})
        if icon_only and not _named(a):
            self.add('ERROR', 'icon-button-sin-label',
                     'Botón solo-ícono sin aria-label/aria-labelledby: el lector de pantalla no sabe qué hace (matTooltip no lo reemplaza).', [sp])
        if tag == 'button' and a.keys() & {'routerlink', '[routerlink]'}:
            self.add('ERROR', 'button-navega', '<button> con routerLink: para navegar usa <a matButton routerLink="...">.', [sp])
        if tag == 'a' and not a.keys() & LINK:
            self.add('ERROR', 'a-sin-destino', '<a> con estilo de botón sin href/routerLink: si ejecuta una acción usa <button>.', [sp])
        if 'filled' in (a.get('matbutton'), a.get('[matbutton]', '').strip('\'" ')) or 'mat-flat-button' in a:
            section = next((e['n'] for e in reversed(self.stack) if e['tag'] in SECTIONS), None)
            self.filled.setdefault(section, []).append((sp, self._path(a)))
        if kinds & FAB:
            self.fabs.append((sp, self._path(a)))

    def handle_data(self, data):
        if self.stack and self.stack[-1]['tag'] in ('style', 'script'):
            return
        for m in BLOCK.finditer(data):
            if m.group(1):
                self._open_block(m.group(1))
            elif m.group(0) == '{':  # llave que no es de un bloque: ICU, @let
                self.stack.append({'tag': '{', 'span': (0, 0)})
            else:
                i = next((i for i in range(len(self.stack) - 1, -1, -1) if self.stack[i]['tag'] in '@{'), None)
                if i is not None:
                    for e in reversed(self.stack[i:]):
                        self._close_el(e)
                    del self.stack[i:]

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i]['tag'] == tag:
                for e in reversed(self.stack[i:]):
                    self._close_el(e)
                del self.stack[i:]
                return

    def _close_el(self, e):
        span = (e['span'][0], self.getpos()[0] + self.off)
        actions = _max_together(e.get('dlg', []))
        if actions > 2:
            self.add('WARN', 'dialog-mas-de-2-acciones',
                     f'mat-dialog-actions con {actions} acciones: máximo 2 (confirmar y descartar).', [span])
        if e.get('tab_named') is False:
            self.add('WARN', 'tab-sin-label', '<mat-tab> sin label ni <ng-template mat-tab-label>: la pestaña queda sin nombre.', [e['span']])
        if 'opts' in e and not e['skip'] and 2 <= e['opts'] <= 5:
            self.add('WARN', 'select-pocas-opciones',
                     f'mat-select con {e["opts"]} opciones fijas: con ≤5 opciones y espacio disponible usa '
                     'mat-radio-group (o mat-button-toggle-group si son opuestas).', [span])
        if e.get('submit') and e.get('toggles'):
            self.add('WARN', 'slide-toggle-en-form-con-submit',
                     'mat-slide-toggle en un form que se envía: el switch implica efecto inmediato; '
                     'si se guarda al enviar usa mat-checkbox.', e['toggles'])
        if e.get('ff_ctrl') and not e['ff_label'] and not e['ff_ctrl_labeled']:
            f = self.add('ERROR', 'campo-sin-label',
                         'mat-form-field sin <mat-label> ni aria-label en el control: el placeholder no es un label.', [e['span']])
            f['id'] = e.get('ff_id')
        if e.get('ff_dp') and not e['ff_hint']:
            self.add('WARN', 'datepicker-sin-formato',
                     'Campo de fecha sin <mat-hint> con el formato (p. ej. DD-MM-AAAA): comunícalo siempre.', [e['span']])
        if e.get('li_line') and not e['li_title']:
            self.add('ERROR', 'lista-multilinea-sin-titulo',
                     'Ítem de lista con matListItemLine pero sin matListItemTitle: es obligatorio en ítems multilínea.', [e['span']])
        if e.get('dp_actions') is False:
            self.add('WARN', 'datepicker-sin-confirmacion',
                     f'<{e["tag"]}> sin mat-datepicker-actions (Cancelar/Aplicar): la sección de accesibilidad de la documentación '
                     'recomienda la confirmación. Agrégala si elegir una fecha tiene consecuencias.', [e['span']])

    def finish(self):
        for e in reversed(self.stack):
            self._close_el(e)
        self.stack = []
        for items in self.filled.values():
            spans = _together(items)
            if spans:
                self.add('WARN', 'multiples-filled',
                         f'{len(spans)} botones filled en la misma sección (líneas {", ".join(str(s[0]) for s in spans)}): '
                         'una sola acción principal por sección; degrada las demás a tonal/outlined/text.', spans)
        fabs = _together(self.fabs)
        if fabs:
            self.add('WARN', 'multiples-fab',
                     f'{len(fabs)} FAB (líneas {", ".join(str(s[0]) for s in fabs)}): un FAB por pantalla.', fabs)
        if self.dialog_part and not self.dialog_title:
            self.add('WARN', 'dialog-sin-titulo',
                     'Diálogo sin mat-dialog-title: queda sin nombre accesible, salvo que lo abras con ariaLabel.', [self.dialog_part])
        for ref, sp in self.pickers:
            if ref and ref not in self.picker_toggles:
                self.add('ERROR', 'datepicker-sin-toggle',
                         f'Datepicker #{ref} sin <mat-datepicker-toggle [for]="{ref}">: es la única forma de abrirlo '
                         'para lectores de pantalla en móvil.', [sp])
        self.findings = [f for f in self.findings if not f.pop('drop', False)
                         and (f.pop('id', None) or None) not in self.label_for]


def ignored(lines, f):
    for s in f['spans']:
        for ln in (s[0] - 1, s[0]):
            if 1 <= ln <= len(lines) and 'mat-guidelines-ignore' in lines[ln - 1] and f['rule'] in lines[ln - 1]:
                return True
    return False


def _inline(text, key):
    """(inicio, contenido) de los literales `key: '...'` o `key: ['...', '...']` dentro de un decorador @Component."""
    for m in re.finditer(rf"\b{key}\s*:\s*(\[\s*)?(?=['\"`])", text):
        start = text.rfind('@Component', 0, m.start())
        if start < 0 or re.search(r'\bclass\s+[A-Z]\w*', text[start:m.start()]):
            continue
        i = m.end()
        while i < len(text) and text[i] in '\'"`':
            quote, i = text[i], i + 1
            begin = i
            while i < len(text) and text[i] != quote:
                i += 2 if text[i] == '\\' else 1
            yield begin, text[begin:i]
            i += 1
            more = re.compile(r'\s*,\s*').match(text, i) if m.group(1) else None
            i = more.end() if more else len(text)


def _args(text, i):
    """Argumentos de la llamada cuyo '(' está justo antes de i."""
    args, depth, quote, begin = [], 0, '', i
    while i < len(text):
        c = text[i]
        if quote:
            if c == '\\':
                i += 1
            elif c == quote:
                quote = ''
        elif c in '\'"`':
            quote = c
        elif c in '([{':
            depth += 1
        elif c in ')]}':
            if not depth:
                break
            depth -= 1
        elif c == ',' and not depth:
            args.append(text[begin:i].strip())
            begin = i + 1
        i += 1
    return [a for a in args + [text[begin:i].strip()] if a]


def ts_findings(text):
    """Reglas sobre MatSnackBar, MatDialog y MatBottomSheet que solo se ven en el TypeScript."""
    out = []
    if '@angular/material' not in text:
        return out
    for m in re.finditer(r'\b(\w+)\.open\s*\(', text):
        line_start = text.rfind('\n', 0, m.start()) + 1
        if re.match(r'\s*(//|\*|/\*)', text[line_start:m.start()]):
            continue
        line = text.count('\n', 0, m.start()) + 1
        name, args = m.group(1).lower(), _args(text, m.end())
        config = args[-1] if len(args) > 1 and args[-1].startswith('{') else ''
        add = lambda rule, msg: out.append({'line': line, 'spans': [(line, line + ' '.join(args).count('\n'))],
                                            'sev': 'WARN', 'rule': rule, 'msg': msg})
        if 'snack' in name:
            if (len(args) > 2 and args[1] not in ('undefined', 'null', "''", '""')
                    and re.search(r'\bduration\s*:\s*(?!0\b|undefined\b)', config)):
                add('snackbar-accion-con-duracion', 'Snackbar con acción y duration: desaparece antes de que quien usa lector de pantalla '
                    'llegue al botón. Quita duration (y revisa el default global).')
            continue
        if 'sheet' in name and 'arialabel' not in ' '.join(args).lower() and (config or len(args) == 1):
            add('bottom-sheet-sin-label', 'MatBottomSheet sin ariaLabel en la configuración: el panel queda sin nombre accesible.')
        if ('sheet' in name or 'dialog' in name) and re.search(r'\bdisableClose\s*:\s*true', config):
            add('overlay-disable-close', 'disableClose: true rompe el cierre con Escape. Úsalo solo para evitar pérdida de datos.')
    return out


COLOR = re.compile(r'#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})\b|\b(?:rgb|hsl|hwb|oklch|oklab)a?\(', re.I)
MATERIAL_VAR = re.compile(r'mdc-|mat-(sys|app|autocomplete|badge|bottom-sheet|button|card|checkbox|chip|datepicker|dialog|divider|expansion|fab|'
                          r'form-field|grid-list|icon|list|menu|optgroup|option|paginator|progress|radio|ripple|select|sidenav|'
                          r'slide-toggle|slider|snack-bar|sort|stepper|tab|table|timepicker|toolbar|tooltip|tree)-')
STYLE_RULES = {
    'estilo-interno-material': 'usan clases internas de Material (.mat-mdc-*, .mdc-*), que cambian entre versiones. '
                               'Usa mat.<componente>-overrides.',
    'token-a-mano': 'definen a mano variables internas de Material (--mat-*, --mdc-*). Usa mat.theme-overrides o mat.<componente>-overrides: '
                    'validan los nombres.',
    'color-fijo': 'tienen colores escritos a mano, que no siguen el tema ni el modo oscuro. Usa los roles var(--mat-sys-*) '
                  '(ver references/diseno/tokens.md).',
}


def style_lines(text, theme, scss=True):
    """[(regla, línea)] de un bloque de estilos."""
    keep = lambda m: re.sub(r'[^\n]', ' ', m.group(0))
    text = re.sub(r'/\*.*?\*/|url\([^)]*\)', keep, text, flags=re.S)
    if scss:
        text = re.sub(r'(?<!:)//[^\n]*', keep, text)
    at = lambda pos: text.count('\n', 0, pos) + 1
    out = [('estilo-interno-material', at(m.start())) for m in re.finditer(r'(?<![\w-])\.(?:mat-mdc|mdc)-[\w-]+', text)]
    for m in re.finditer(r'(?<![\w$-])(--|\$)?([\w-]+)\s*:\s*([^;{}]+)(?=[;}])', text):
        prefix, prop, value = m.groups()
        if prefix == '--' and MATERIAL_VAR.match(prop):
            out.append(('token-a-mano', at(m.start())))
        elif not prefix and theme in ('m3', 'm3-color') and not prop.endswith('shadow') and COLOR.search(value):  # --x y $x definen la paleta
            out.append(('color-fijo', at(m.start(3))))
    return sorted(set(out), key=lambda x: x[1])


def style_findings(text, theme, scss, lines, offset=0, ranges=None):
    """Un hallazgo por regla y bloque, con todas sus líneas (así la deuda de estilos no inunda el reporte)."""
    by_rule = {}
    for rule, ln in style_lines(text, theme, scss):
        ln += offset
        span = (ln, ln)
        if not ignored(lines, {'spans': [span], 'rule': rule}) and (ranges is None or any(lo <= ln <= hi for lo, hi in ranges)):
            by_rule.setdefault(rule, []).append(span)
    out = []
    for rule, spans in by_rule.items():
        shown = ', '.join(str(s[0]) for s in spans[:8]) + (' …' if len(spans) > 8 else '')
        out.append({'line': spans[0][0], 'spans': spans, 'sev': 'WARN', 'rule': rule,
                    'msg': f'{len(spans)} línea(s) ({shown}) {STYLE_RULES[rule]}'})
    return out


def audit_source(path, text, ver, theme=None, ranges=None):
    lines, out = text.splitlines(), []
    if path.suffix in STYLE_EXT:
        return style_findings(text, theme, path.suffix != '.css', lines, 0, ranges)
    chunks = list(_inline(text, 'template')) if path.suffix == '.ts' else [(0, text)]
    for start, tpl in chunks:
        p = Auditor(ver, text.count('\n', 0, start), theme)
        p.feed(_mask(tpl))
        p.close()
        p.finish()
        out += p.findings
    if path.suffix == '.ts':
        out += ts_findings(text)
    out = [f for f in out if not ignored(lines, f)]
    if path.suffix == '.ts':
        for start, css in _inline(text, 'styles'):
            out += style_findings(css, theme, True, lines, text.count('\n', 0, start), ranges)
    return sorted(out, key=lambda f: f['line'])


# --- Tema del proyecto ---
M3_SASS = re.compile(r'@include\s+[\w-]+\.theme\(|define-theme\(')
M2_SASS = re.compile(r'define-(?:light|dark)-theme\(|define-palette\(')
M3_PREBUILT = re.compile(r'prebuilt-themes/(?:azure-blue|rose-red|cyan-orange|magenta-violet)')
M2_PREBUILT = re.compile(r'prebuilt-themes/(?:indigo-pink|deeppurple-amber|pink-bluegrey|purple-green)')


def _with_imports(path, depth=4):
    """Texto de una hoja de estilos más el de sus @use/@import/@forward locales. En .css, Sass no se compila."""
    if not path.is_file():
        return ''
    text = read(path)
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
    if path.suffix == '.css':
        return '\n'.join(re.findall(r'prebuilt-themes/[\w-]+', text))
    text = re.sub(r'(?<!:)//[^\n]*', '', text)
    for ref in re.findall(r"@(?:use|import|forward)\s+['\"]([^'\"@]+)['\"]", text) if depth else []:
        base = path.parent / ref
        for c in (base, base.with_name(base.name + '.scss'), base.with_name('_' + base.name + '.scss'),
                  base / '_index.scss', base / 'index.scss'):
            if c.is_file():
                text += '\n' + _with_imports(c, depth - 1)
                break
    return text


def project_theme(start):
    """(tema, hoja global): tema = 'm3' | 'm2' | '' (hay estilos globales, pero sin tema) | None (no se pudo determinar)."""
    root = next((d for d in [start, *start.parents] if (d / 'angular.json').is_file()), None)
    if not root:
        return None, None
    styles = [s for block in re.findall(r'"styles"\s*:\s*\[(.*?)\]', read(root / 'angular.json'), re.S)
              for s in re.findall(r'"([^"]+\.(?:css|scss|sass))"', block)]
    if not styles:
        return None, None
    text = '\n'.join(s if 'prebuilt-themes' in s else _with_imports(root / s) for s in styles)
    index = root / 'src/index.html'
    text += read(index) if index.is_file() else ''
    signals = lambda t: ('m3' if M3_SASS.search(t) or M3_PREBUILT.search(t) else 'm2' if M2_SASS.search(t) or M2_PREBUILT.search(t) else '')
    theme = signals(text)
    if not theme and (root / 'src').is_dir():  # tema incluido desde un componente
        theme = signals('\n'.join(_with_imports(f, 0) for f in iter_files(root / 'src', ('.scss', '.sass'))))
    if theme == 'm3' and 'color-variants-backwards-compatibility(' in text:
        theme = 'm3-color'  # color="…" sí funciona
    return theme, next((root / s for s in styles if 'prebuilt-themes' not in s and (root / s).is_file()), root / 'angular.json')


# --- Inventario de wrappers y componentes UI propios ---
# Palabras del nombre (inglés/español; "a-b" = par consecutivo) → equivalente en Angular Material.
# None = Material no lo cubre.
_EQ = [
    ('matButton / matIconButton / matFab', 'button btn boton'),
    ('matIconButton', 'icon-button boton-icono'),
    ('mat-icon', 'icon icono'),
    ('mat-form-field + matInput', 'input field form-field text-field textfield campo campo-texto entrada'),
    ('mat-form-field + textarea matInput (cdkTextareaAutosize)', 'textarea'),
    ('mat-select', 'select combobox combo selector'),
    ('mat-select (si guarda un valor) o mat-menu (si son acciones)', 'dropdown desplegable'),
    ('mat-autocomplete', 'autocomplete typeahead autocompletar'),
    ('mat-checkbox', 'checkbox casilla'),
    ('mat-radio-group', 'radio radio-group'),
    ('mat-slide-toggle (on/off) o mat-button-toggle-group (opciones opuestas)', 'toggle switch interruptor'),
    ('mat-button-toggle-group', 'segmented'),
    ('mat-slider', 'slider range deslizador'),
    ('mat-datepicker / mat-date-range-input',
     'datepicker date-picker date-input date-range calendar calendario selector-fecha'),
    ('mat-timepicker (v19+)', 'timepicker time-picker time-input selector-hora'),
    ('MatDialog', 'modal dialog popup confirm dialogo confirmacion'),
    ('MatBottomSheet', 'bottom-sheet bottomsheet action-sheet'),
    ('MatSnackBar', 'toast toaster snackbar snack-bar notification notifications notify notificacion'),
    ('MatSnackBar si es temporal; un aviso fijo en la página no tiene equivalente', 'alert alerta aviso'),
    ('matTooltip', 'tooltip'),
    ('mat-menu (acciones) o CDK Overlay (contenido interactivo)', 'popover'),
    ('mat-menu', 'menu context-menu'),
    ('mat-tab-group / mat-tab-nav-bar', 'tabs tab tabset pestanas pestana'),
    ('mat-expansion-panel / mat-accordion',
     'accordion collapse collapsible expansion expandable acordeon colapsable'),
    ('mat-stepper', 'stepper wizard steps asistente pasos'),
    ('mat-table + matSort + mat-paginator', 'table datatable data-table tabla'),
    ('mat-table (datos) o mat-grid-list (mosaicos)', 'grid'),
    ('mat-paginator', 'paginator pagination pager paginacion paginador'),
    ('mat-list-item', 'list-item'),
    ('mat-card', 'card tarjeta'),
    ('mat-chip', 'chip chips tag tags pill etiqueta'),
    ('matBadge', 'badge insignia'),
    ('mat-progress-spinner / mat-progress-bar', 'spinner loader loading cargando cargador'),
    ('mat-progress-bar', 'progress progress-bar progreso barra-progreso'),
    ('mat-sidenav / mat-drawer', 'sidebar sidenav drawer side-menu offcanvas barra-lateral'),
    ('mat-toolbar', 'navbar topbar toolbar appbar header encabezado cabecera barra-superior'),
    ('mat-divider', 'divider separator separador divisor'),
    ('mat-tree', 'tree arbol'),
    (None, 'avatar breadcrumb breadcrumbs migas skeleton carousel carrusel rating stars estrellas '
           'upload uploader dropzone file-upload subir-archivo'),
]
EQUIV = {w: eq for eq, words in _EQ for w in words.split()}
OVERLAYS = ('MatDialog', 'MatSnackBar', 'MatBottomSheet')  # únicos equivalentes que un servicio puede reimplementar
SAME_KIT = 'el componente Material equivalente de cada módulo usado (dos kits de UI rompen la consistencia)'
LIBS = {
    'ngx-toastr': 'MatSnackBar',
    'sweetalert2': 'MatDialog (confirmaciones) / MatSnackBar (avisos)',
    '@sweetalert2/ngx-sweetalert2': 'MatDialog (confirmaciones) / MatSnackBar (avisos)',
    'ngx-smart-modal': 'MatDialog',
    'ngx-spinner': 'mat-progress-spinner / mat-progress-bar',
    'ngx-pagination': 'mat-paginator',
    '@ng-select/ng-select': 'mat-select / mat-autocomplete',
    'ngx-material-timepicker': 'mat-timepicker (v19+)',
    'ngx-bootstrap': SAME_KIT, '@ng-bootstrap/ng-bootstrap': SAME_KIT, 'primeng': SAME_KIT, 'ng-zorro-antd': SAME_KIT,
}
DECORATOR = re.compile(r'@(Component|Directive|Injectable)\s*\(([\s\S]*?)\)\s*'
                       r'(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+(\w+)')
CREATES_DOM = re.compile(r'document\.|Renderer2|createComponent|ViewContainerRef|appendChild|ApplicationRef')


def _equiv(name):
    """'app-confirm-dialog' / '[appTooltip]' / 'ToastService' → (palabra, equivalente) o None."""
    first = re.split(r'[,\s]', name.strip())[0]
    tokens = [t.lower() for t in re.findall(r'[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])', first)]
    for i in range(len(tokens) - 1, -1, -1):  # desde el final: el núcleo del nombre suele ir al final
        for key in (f'{tokens[i - 1]}-{tokens[i]}' if i else None, tokens[i]):
            if key in EQUIV:
                return key, EQUIV[key]
    return None


def ui_components(path, text):
    """Componentes, directivas y servicios propios cuyo nombre corresponde a una pieza de UI."""
    matches = list(DECORATOR.finditer(text))
    file_material = {'material/' + x for x in re.findall(r"@angular/material/([\w-]+)", text)}
    out = []
    for n, m in enumerate(matches):
        kind, body, cls = m.groups()
        sel = re.search(r"selector\s*:\s*['\"`]([^'\"`]+)", body)
        hit = _equiv(sel.group(1) if sel else cls)
        if not hit:
            continue
        tpl = ''
        t = re.search(r'''template\s*:\s*(['"`])([\s\S]*?)\1''', body)
        u = re.search(r"templateUrl\s*:\s*['\"`]([^'\"`]+)", body)
        if t:
            tpl = t.group(2)
        elif u and (path.parent / u.group(1)).is_file():
            tpl = read(path.parent / u.group(1))
        material = sorted(set(re.findall(r'<(mat-[a-z-]+)', tpl))
                          | set(re.findall(r'[\s\[](mat[A-Z]\w*|mat-[a-z-]+)', tpl)) | file_material)
        if kind == 'Injectable':
            src = text[m.start():matches[n + 1].start() if n + 1 < len(matches) else len(text)]
            if not (hit[1] or '').startswith(OVERLAYS) or not (material or CREATES_DOM.search(src)):
                continue  # servicio de estado/datos, no de UI
        first = re.split(r'[,\s]', sel.group(1).strip())[0] if sel else ''
        out.append({
            'nombre': cls if not sel else first if '[' in first else f'<{first}>',
            'tipo': 'SIN-EQUIVALENTE' if hit[1] is None else 'WRAPPER' if material else 'REIMPLEMENTA',
            'equivalente': hit[1], 'material': material, 'clase': cls, 'selector': first,
            'delgado': bool(material and tpl and len(re.findall(r'<[a-z][\w-]*', tpl)) <= 3),
            'line': text.count('\n', 0, m.start()) + 1,
        })
    return out


def _use_pattern(item):
    sel = item['selector']
    if not sel:
        return rf"\b{item['clase']}\b"
    attr = re.search(r'\[([\w-]+)', sel)
    if attr:
        return rf'[\s\[]{re.escape(attr.group(1))}[\s\]=>/]'
    return rf'<{re.escape(sel)}[\s>/]'


def inventory(root):
    files = [(os.path.relpath(f), read(f)) for f in iter_files(root)]
    items = []
    for rel, text in files:
        if rel.endswith('.ts'):
            items += [dict(x, file=rel) for x in ui_components(Path(rel), text)]
    for it in items:  # usos = archivos que lo usan
        pat = re.compile(_use_pattern(it))
        it['usos'] = sum(1 for rel, text in files if rel != it['file'] and pat.search(text))
    # Un wrapper se coloca por selector en templates. Sin usos por selector es una página (ruta),
    # el contenido de un MatDialog/MatBottomSheet o código muerto: no es un wrapper.
    no_wrappers = sum(1 for it in items if it['selector'] and not it['usos'])
    items = [it for it in items if not it['selector'] or it['usos']]
    libs = {}
    for d in [root if root.is_dir() else root.parent, *root.parents]:
        pkg = d / 'package.json'
        if pkg.is_file():
            data = json.loads(read(pkg))
            deps = {**data.get('dependencies', {}), **data.get('devDependencies', {})}
            libs = {lib: eq for lib, eq in LIBS.items() if lib in deps}
            break
    return items, libs, no_wrappers


def print_inventory(items, libs, no_wrappers):
    groups = [('REIMPLEMENTA', 'Reimplementa algo que Angular Material ya ofrece → candidato a reemplazar'),
              ('WRAPPER', 'Envuelve Angular Material → decide si aporta valor'),
              ('SIN-EQUIVALENTE', 'Sin equivalente en Angular Material → mantener')]
    for tipo, title in groups:
        group = sorted((i for i in items if i['tipo'] == tipo), key=lambda i: -i['usos'])
        if group:
            print(f'{title} ({len(group)}):')
        for i in group:
            mats = i['material']
            extra = f"  usa: {', '.join(mats[:6])}{' …' if len(mats) > 6 else ''}" if mats else ''
            extra += '  [posible pass-through]' if i['delgado'] else ''
            extra += f"  → {i['equivalente']}" if i['equivalente'] else ''
            print(f"  {i['file']}:{i['line']}  {i['nombre']}  usos: {i['usos']}{extra}")
    if libs:
        print('Librerías de UI con equivalente en Angular Material:')
        for lib, eq in libs.items():
            print(f'  {lib} → {eq}')
    if not items and not libs:
        print('Sin componentes UI propios reconocibles por nombre.')
    if no_wrappers:
        print(f'({no_wrappers} componente(s) con nombre de UI no se usan por selector: páginas, contenido de '
              'diálogos o código muerto; no son wrappers.)')


def material_version(start):
    """(usa_material, (major, minor)|None) buscando hacia arriba node_modules y package.json."""
    for d in [start, *start.parents]:
        try:
            mod = d / 'node_modules/@angular/material/package.json'
            if mod.is_file():
                return True, tuple(int(n) for n in json.loads(mod.read_text())['version'].split('.')[:2])
            pkg = d / 'package.json'
            if pkg.is_file():
                data = json.loads(pkg.read_text())
                spec = {**data.get('dependencies', {}), **data.get('devDependencies', {})}.get('@angular/material')
                if spec:
                    m = re.search(r'(\d+)(?:\.(\d+))?', spec)
                    return True, (int(m.group(1)), int(m.group(2) or 0)) if m else None
        except (OSError, ValueError, KeyError):
            continue
    return False, None


def iter_files(root, exts=('.html', '.ts')):
    if root.is_file():
        yield root
        return
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for n in files:
            if n.endswith(exts) and not n.endswith(('.spec.ts', '.d.ts')):
                yield Path(dirpath) / n


def read(path):
    return path.read_text(encoding='utf-8', errors='replace')


def edited_ranges(ti, text, response=None):
    if 'content' in ti:  # Write
        return [(1, text.count('\n') + 1)]
    hunks = response.get('structuredPatch') if isinstance(response, dict) else None
    if hunks:  # el diff real: también ubica lo que se borró (p. ej. un aria-label)
        out = []
        for h in hunks:
            ln = h['newStart']
            for change in h['lines']:
                if change[:1] in '+-':
                    out.append((ln, ln))
                ln += change[:1] in '+ '
        return out
    news = [e.get('new_string', '') for e in ti.get('edits', [])] or [ti.get('new_string', '')]
    out = []
    for new in filter(None, news):
        i = text.find(new)
        while i != -1:
            start = text.count('\n', 0, i) + 1
            out.append((start, start + new.count('\n')))
            i = text.find(new, i + 1)
    return out


def hook(event):
    ti = event.get('tool_input') or {}
    path = Path(ti.get('file_path') or '')
    if path.suffix not in ('.html', '.ts', *STYLE_EXT) or path.name.endswith(('.spec.ts', '.d.ts')) or not path.is_file():
        return
    uses, ver = material_version(path.parent)
    if not uses:
        return
    text = read(path)
    ranges = edited_ranges(ti, text, event.get('tool_response'))
    hits = [f for f in audit_source(path, text, ver, project_theme(path.parent)[0], ranges)
            if any(s <= hi and e >= lo for s, e in f['spans'] for lo, hi in ranges)]
    if 'content' in ti and path.suffix == '.ts':  # componente nuevo (o reescrito) que reimplementa Material
        lines = text.splitlines()
        for it in ui_components(path, text):
            f = {'line': it['line'], 'spans': [(it['line'], it['line'])], 'sev': 'WARN', 'rule': 'reimplementa-material',
                 'msg': f"{it['nombre']} parece reimplementar {it['equivalente']}: usa el componente de Angular "
                        'Material (o un wrapper existente del proyecto) salvo que no cubra un requisito real. '
                        'Si es una página o un componente de feature (no una pieza de UI reutilizable), ignora el aviso.'}
            if it['tipo'] == 'REIMPLEMENTA' and not ignored(lines, f):
                hits.append(f)
    if not hits:
        return
    body = '\n'.join(f"- L{f['line']} {f['sev']} {f['rule']}: {f['msg']}" for f in hits)
    msg = (f'mat-guidelines (skill angular-material-guidelines) en {path}:\n{body}\n'
           'Corrige los ERROR. En las WARN corrige o, si la regla no aplica aquí, agrega en la línea anterior '
           '`mat-guidelines-ignore: <regla> — motivo` como comentario (`<!-- -->` en HTML, `//` en TS y SCSS). '
           'Las INFO son sugerencias.')
    if any(f['sev'] == 'ERROR' for f in hits):
        out = {'decision': 'block', 'reason': msg}
    else:
        out = {'hookSpecificOutput': {'hookEventName': 'PostToolUse', 'additionalContext': msg}}
    print(json.dumps(out, ensure_ascii=False))


def main(argv):
    if '--hook' in argv:
        try:
            hook(json.load(sys.stdin))
        except Exception:  # un hook roto nunca debe trabar la edición
            pass
        return 0
    paths = [a for a in argv if not a.startswith('--')] or ['.']
    if '--wrappers' in argv:
        for p in paths:
            items, libs, no_wrappers = inventory(Path(p).resolve())
            if '--json' in argv:
                print(json.dumps({'componentes': items, 'librerias': libs, 'no_wrappers': no_wrappers},
                                 ensure_ascii=False, indent=2))
            else:
                print_inventory(items, libs, no_wrappers)
        return 0
    results, versions, themes = [], set(), set()
    for p in paths:
        root = Path(p).resolve()
        base = root if root.is_dir() else root.parent
        _, ver = material_version(base)
        theme, sheet = project_theme(base)
        versions.add(ver)
        themes.add(theme)
        uses_material = False
        for f in iter_files(root, ('.html', '.ts', *STYLE_EXT)):
            text = read(f)
            uses_material |= f.suffix == '.ts' and '@angular/material' in text
            results += [dict(x, file=os.path.relpath(f)) for x in audit_source(f, text, ver, theme)]
        if theme == '' and uses_material:
            css = sheet.suffix == '.css' and re.search(r"@use\s+['\"]@angular/material", read(sheet))
            results.insert(0, {'file': os.path.relpath(sheet), 'line': 1, 'spans': [(1, 1)], 'sev': 'ERROR', 'rule': 'sin-tema',
                               'msg': 'El proyecto usa Angular Material sin ningún tema: los componentes quedan sin colores, tipografía ni formas. '
                                      + ('La hoja tiene @use de Sass, pero es .css y no se compila: cámbiala a .scss. ' if css else '')
                                      + 'Configura mat.theme() (ver references/diseno/tema.md).'})
    count = Counter(r['sev'] for r in results)
    if '--json' in argv:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            if r['sev'] != 'INFO' or '--info' in argv:
                print(f"{r['file']}:{r['line']}  {r['sev']:<5} {r['rule']}: {r['msg']}")
        names = {'m3': 'M3', 'm3-color': 'M3', 'm2': 'M2 (se eliminará en una versión futura)', '': 'ninguno', None: 'desconocido'}
        version = ', '.join('v%d.%d' % v if v else 'versión desconocida' for v in versions)
        print(f"\n{count['ERROR']} error(es), {count['WARN']} advertencia(s). Angular Material: {version}. "
              f"Tema: {', '.join(names[x] for x in themes)}.")
        if count['INFO'] and '--info' not in argv:
            print(f"Además, {count['INFO']} selector(es) de botón antiguos que siguen funcionando (detalle con --info).")
    return 1 if count['ERROR'] else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
