"""EDITABLES · D28.3 · prototipo (NO es código vigente): respuestas de preguntas frecuentes ABIERTAS en el lienzo del editor.

Qué cambia (solo el CSS del lienzo = general.general.pageStyles / <pag>.css; la preview no se toca):
  1. saca las reglas `#previewer .crich-text-ID>div>.tiptap>(p|blockquote):nth-child(n)…{display:none!important}` que
     escondían la respuesta (lienzo.py las pone porque en la preview en reposo el <details> está cerrado);
  2. pinta cada tarjeta como la fuente con el <details> ABIERTO: el cuerpo de `#previewer .<clase>[open]{…}` y de
     `#previewer .<clase>[open] summary i{…}` que ya trae el mismo CSS del lienzo (lienzo.py los porta tal cual, pero en
     el editor no hay <details>, así que nunca aplicaban);
  3. arma la tarjeta en grilla: fila 1 = pregunta + ícono (el `.tiptap::after`), fila 2 = respuesta a todo el ancho, con
     los mismos márgenes que la `.respuesta` de la fuente (la tiptap ya tiene el padding del summary; la respuesta se
     sale de él con márgenes negativos y vuelve a poner el suyo);
  4. dibuja la cruz del ícono (en el lienzo el ícono es un pseudo y sus ::before/::after no existen) con dos degradés.
Medidas de la familia de equipo.css/servicio.css/_b/base.css (las 9 páginas): summary padding 16 20 16 26, alto mínimo 72,
gap 18, ícono 38; respuesta padding 0 26 22, p margin 0 0 .7em. Si otra fuente usa otras medidas, ver NOTA-COMPILADOR.md.
"""
import re

ABIERTAS_VERSION = 'ab1'


def _cuerpo(css, sel):
    """último cuerpo de la regla exacta `sel{…}` en el CSS (sin anidar)."""
    m = list(re.finditer(r'(?:^|[}\s])' + re.escape(sel) + r'\{([^{}]*)\}', css))
    return m[-1].group(1) if m else ''


def quitar_ocultas(css, ids):
    """saca `#previewer .crich-text-ID>div>.tiptap>X{display:none!important}` si X no es la pregunta (hijo 1)."""
    alt = '|'.join(re.escape(i[len('rich-text-'):]) for i in ids)
    pat = re.compile(r'(?<=[}\n])[ \t]*#previewer \.crich-text-(?:' + alt + r')>div>\.tiptap>(?!(?:h[1-6]|:is\(h1[^)]*\)):nth-child\(1\))'
                     r'[^{},]*\{display:none!important\}\r?\n?')
    n = len(pat.findall(css))
    return pat.sub('', css), n


def reglas(css, ids, clase='pregunta'):
    lista = ','.join('.c' + i for i in ids)                       # rich-text-X → .crich-text-X
    T = f'#previewer#previewer :is({lista})>div'
    abierta = _cuerpo(css, f'#previewer .{clase}[open]')
    icono = _cuerpo(css, f'#previewer .{clase}[open] summary i')
    imp = lambda b: ';'.join(d.strip() + ('' if '!important' in d else '!important') for d in b.split(';') if d.strip())
    azul = 'var(--azul)'
    cruz = (f'linear-gradient({azul},{azul}) center/14px 2px no-repeat,linear-gradient({azul},{azul}) center/2px 14px no-repeat')
    fondo_icono = re.search(r'background:([^;]+)', icono)
    fondo_icono = fondo_icono.group(1) if fondo_icono else '#fff'
    out = [
        f'/* EDITABLES {ABIERTAS_VERSION} · D28.3: respuestas de preguntas frecuentes abiertas y editables en el lienzo */',
        f'{T}{{{imp(abierta)}}}' if abierta else '',
        f'{T}>.tiptap{{display:grid!important;grid-template-columns:minmax(0,1fr) auto!important;'
        f'grid-template-rows:minmax(40px,auto)!important;align-items:center!important;column-gap:18px!important;row-gap:0!important}}',
        f'{T}>.tiptap>:first-child{{grid-column:1!important;grid-row:1!important;justify-self:start!important}}',
        f'{T}>.tiptap::after{{grid-column:2!important;grid-row:1!important;{imp(icono.replace("background:" + fondo_icono, ""))};'
        f'background:{cruz},{fondo_icono}!important}}',
        f'{T}>.tiptap>:not(:first-child){{grid-column:1/-1!important;display:block!important;cursor:text}}',
        # respuesta con un solo nivel (div.respuesta>p que TipTap aplanó a p): la p hace de respuesta
        f'{T}>.tiptap>p:not(:first-child){{margin:0 6px .7em 0!important}}',
        f'{T}>.tiptap>p:nth-child(2){{margin-top:16px!important}}',
        f'{T}>.tiptap>p:not(:first-child):last-child{{margin-bottom:6px!important}}',
        # respuesta con varios párrafos (blockquote.respuesta.fz-bq): el blockquote es la .respuesta
        f'{T}>.tiptap>blockquote:not(:first-child){{margin:16px -20px -16px -26px!important}}',
    ]
    return '\n'.join(x for x in out if x) + '\n'


def lienzo_abiertas(css, ids, clase='pregunta'):
    if not ids: return css, 0
    css, n = quitar_ocultas(css, ids)
    return css + '\n' + reglas(css, ids, clase), n
