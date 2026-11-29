"""COMPILADOR · ronda 3 · prototipo de arreglos sobre compilar.py SIN tocarlo mientras corre el repaso de las 14.
Uso (desde la raíz de trabajo, tools/fiel/): uv run -q --with tinycss2 --with beautifulsoup4 python fiel/compilar/compilar_r3.py <args de compilar.py>
Cuando un arreglo se prueba en la ORQ (orq.sh) y no empeora ninguna puerta, se pasa a compilar.py.
"""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import compilar  # noqa

ARREGLOS = os.environ.get('R3', 'pie,atomo,ua,d7,body').split(',')   # v1d = los cinco, probados en la ORQ 27/11

P = compilar.PUENTES
if 'pie' in ARREGLOS:
    # V13.1/V13.2 «Consejo:», «©»: el texto de la fuente ES el nodo con clase (p.fila: padding-inline). El h/p interno de GHL
    # no es nodo de la fuente → display:contents en TODOS los fz-uno (antes solo fz-caja), así la caja del texto es la de la fuente.
    P = P.replace('{P} :where(.fz-uno.fz-caja>div>:is(h1,h2,h3,h4,h5,h6,p,blockquote)){display:contents}',
                  '{P} :where(.fz-uno>div>:is(h1,h2,h3,h4,h5,h6,p,blockquote)){display:contents}')
if 'atomo' in ARREGLOS:
    # V13.2 círculos 01–06: el átomo (span.punto-n) es ítem flex/grid de su li en la fuente; el div interno de GHL
    # (display:block) lo dejaba inline dentro de un bloque. display:contents → el átomo vuelve a ser hijo directo del padre.
    P = P.replace('{P} :where(.fz-atomo>div){display:block;margin:0;padding:0}', '{P} :where(.fz-atomo>div){display:contents}')
if 'ua' in ARREGLOS:
    # V13.3 retrato de Daniel: <figure> de la fuente tiene el margen del navegador (1em 40px) y en GHL es un div → 0.
    # Devolver los márgenes por defecto de las etiquetas que pasan a div (el puente fz-n los pone en 0 con !important;
    # las reglas de la fuente que los cambian van con !important y más especificidad, así que siguen ganando).
    P = P.replace('{P} :where(.fz-uno,.fz-atomo,', '{P} :where(.fz-n.fz-figure,.fz-n.fz-blockquote){margin:1em 40px!important}\n'
                  '{P} :where(.fz-n.fz-dl){margin-top:1em;margin-bottom:1em}\n{P} :where(.fz-n.fz-dd){margin-left:40px!important}\n'
                  '{P} :where(.fz-uno,.fz-atomo,', 1)
compilar.PUENTES = P

if 'wrap' in ARREGLOS:
    # R4 · reloj-sos 390 «Recordatorios…» Δw −11,4 (y otras líneas corridas): GHL pone body{overflow-wrap:break-word}
    # y parte una palabra que en la fuente desborda la columna. La fuente hereda `normal` del navegador: devolverlo en la raíz
    # (heredable; las reglas de la fuente que lo cambian siguen ganando porque van sobre los nodos).
    compilar.PUENTES = compilar.PUENTES + '\n{P}{overflow-wrap:normal;word-wrap:normal}\n'
if 'sombra' in ARREGLOS:
    # R4 · I08 (4 gracias, P1 768/390 bloque del calendario): la fila del widget conectado (agregada por GHL, la fuente no
    # la tiene) es posterior y posicionada: su fondo blanco tapa la sombra de la tarjeta anterior (`.g-prep`, static).
    # La fila de la fuente que va justo antes del widget sube a su propio contexto (relative + z-index:1) y su sombra
    # vuelve a pintar encima, como en la fuente sobre el fondo. :where → cualquier position/z-index de la fuente gana.
    compilar.PUENTES = compilar.PUENTES + '{P} .c-row.fz-n:has(+ .fz-widget-fila){position:relative;z-index:1}\n'   # sin :where: el puente fz-n pone position:static con la misma especificidad (medido en la ORQ: no aplicaba)
if 'd7b' in ARREGLOS:
    # R4 · Home blog 1920 Δy +36: `.suscribir{align-items:center}`; en la fuente el texto (128 px) es más alto que la maqueta
    # del formulario (96 px) y queda arriba. El widget conectado mide 200 px y el centrado baja el texto 36 px. El hermano
    # de la columna D7 va arriba (`align-self:start`), como queda en la fuente. Probado en memoria (prueba_caja.py):
    # 1920 6176,5 → 6140,3 (= fuente), 390 sin cambio. Solo vale si el hermano de la fuente es más alto que la maqueta
    # (Home blog, medido); en Home contacto la fuente ya usa align-items:start (sin efecto).
    compilar.PUENTES = compilar.PUENTES + '{P} :where(.inner>.c-row.fz-n:has(~ .c-row>.inner>.fz-d7)){align-self:start}\n'
if 'd7min' in ARREGLOS:
    # R4 · I12.2 · Home contacto 390 Δw −12 (7 textos): en la fuente la maqueta `form.formulario` (min-content 362 por el
    # <select>) ensancha la pista 1fr de `.fila-contacto` (≤1100 px, una columna) a 362; D7 la saca y la pista mide 350.
    # La pista conserva el min-content que tenía la maqueta. Solo Home (única página con maqueta D7 dentro de grilla de 1 pista).
    _initM = compilar.Compilador.__init__
    _PU = compilar.PUENTES
    def _init_min(self, nombre, base_pd):
        _initM(self, nombre, base_pd)
        compilar.PUENTES = _PU + ('@media (max-width:1100px){{P} .fila-contacto{grid-template-columns:minmax(362px,1fr)!important}}\n'
                                  if nombre == 'home' else '')
    compilar.Compilador.__init__ = _init_min
if 'atomo' in ARREGLOS:
    # V13.4b tensiómetro 768 «La más baja» Δx +21: dentro de un átomo los nodos llevan `fz-n` pero NO las marcas de posición,
    # y la regla estructural es `:where(.fz-i-3, :not(.fz-n):nth-child(3))` → no matchea nunca. Marcar también los nodos
    # de átomos y svg con sus marcas de posición de la fuente (son hermanos reales también en GHL, así que coincide).
    _hojaA = compilar.Compilador.hoja
    def _hoja_atomo(self, e, path, els):
        t = compilar.tipo(e)
        if t not in ('img', 'texto'):
            for d in [e] + e.find_all(True):
                extra = [c for c in self.posicion(d) if c not in (d.get('class') or [])]
                if extra: d['class'] = list(d.get('class') or []) + extra
        return _hojaA(self, e, path, els)
    compilar.Compilador.hoja = _hoja_atomo

if 'body' in ARREGLOS:
    # V13.5 héroe del reloj-sos (y las 4 fichas): reglas `.eq-reloj-sos .producto{width:58%}` empiezan con una clase del
    # <body> de la fuente. Reescritas como `#preview-container .eq-reloj-sos .producto` nunca matchean: la isla pone la
    # clase en el <body> de GHL, que es ANCESTRO de #preview-container. Tratar las clases de <html>/<body> de la fuente
    # como las de html (`.js`): van delante del prefijo → `.eq-reloj-sos #preview-container .producto`.
    _initb = compilar.Compilador.__init__
    def _init_body(self, nombre, base_pd):
        _initb(self, nombre, base_pd)
        cl = set(self.sopa.body.get('class') or []) | set((self.sopa.html.get('class') or []) if self.sopa.html else [])
        compilar.HTML_CLASES = {'js', 'no-js'} | cl
    compilar.Compilador.__init__ = _init_body

if 'd7' in ARREGLOS:
    # D7 (ronda 3): formulario conectado cuya maqueta (con comentario «GHL: formulario <id>») vive dentro de una fila/columna
    # de la fuente → el widget va EN EL LUGAR de la maqueta (una columna neutra fz-anon, display:contents → el widget es
    # el ítem del grid de la fuente), no en fila propia al final de la sección (D1).
    from bs4 import BeautifulSoup, Comment
    _init0 = compilar.Compilador.__init__

    def _init(self, nombre, base_pd):
        _init0(self, nombre, base_pd)
        self.d7_slot, self.d7_col = {}, {}
        if not self.reemplaza: return
        self.sopa = BeautifulSoup(self.html, 'html.parser')   # la versión de _init0 ya borró las maquetas
        for f in self.sopa.select('form[data-maqueta]'):
            sec = f.find_parent('section')
            if sec is None or sec.get('id') not in self.reemplaza: continue
            c = f.find_previous_sibling(string=lambda s: isinstance(s, Comment))
            import re as _re
            m = _re.search(r'GHL:\s*formulario\s+([A-Za-z0-9]{12,})', str(c or ''))
            if f.parent is not sec and f.parent.name != 'section':
                # hueco: lo ocupa el widget. Con id en el comentario, por formId; si no (blog: «Subscribe to email list»), por sección
                f.attrs = {'data-fz-d7': m.group(1) if m else 'sec:' + sec['id']}; f.clear()
            else:
                f.decompose()
    compilar.Compilador.__init__ = _init

    _hijos0 = compilar.Compilador.hijos_de
    def _hijos_de(self, e, path, nodo, els):
        hs = compilar.hijos(e)
        if nodo['type'] == 'row' and any(c.has_attr('data-fz-d7') for c in hs):
            # misma lógica que hijos_de de fila, con el hueco D7 como columna propia
            grupo = None
            for i, c in enumerate(hs):
                if c.has_attr('data-fz-d7'):
                    grupo = None
                    col = self._col(f'{path}/{i}/d7', ['fz-anon', 'fz-d7']); els.append(col); nodo['child'].append(col['id'])
                    self.d7_slot[c['data-fz-d7']] = col['id']
                elif compilar.tipo(c) == 'cont':
                    grupo = None; self.poner(c, f'{path}/{i}', nodo, els)
                else:
                    if grupo is None:
                        grupo = self._col(f'{path}/{i}/anon', ['fz-anon']); els.append(grupo); nodo['child'].append(grupo['id'])
                    x = self.hoja(c, f'{path}/{i}', els); grupo['child'].append(x['id'])
            ncol = len(nodo['child'])
            for el in els:
                if el['id'] in nodo['child']: el['noOfColumns'] = ncol
            return
        return _hijos0(self, e, path, nodo, els)
    compilar.Compilador.hijos_de = _hijos_de

    _poner0 = compilar.Compilador.poner
    def _poner(self, e, path, padre, els):
        if e.has_attr('data-fz-d7'):
            if padre['type'] == 'row':
                col = self._col(path + '/d7', ['fz-anon', 'fz-d7']); els.append(col); padre['child'].append(col['id'])
            else:   # bajo columna o sección: fila + columna neutras (display:contents), el widget queda en el flujo del padre
                fa = self._fila(path + '/d7', ['fz-anon']); els.append(fa); padre['child'].append(fa['id'])
                col = self._col(path + '/d7', ['fz-anon', 'fz-d7']); els.append(col); fa['child'].append(col['id'])
            self.d7_slot[e['data-fz-d7']] = col['id']
            return
        return _poner0(self, e, path, padre, els)
    compilar.Compilador.poner = _poner

    _wid0 = compilar.Compilador.widgets
    def _widgets(self, secciones):
        puestos = _wid0(self, secciones)
        if not self.d7_slot: return puestos
        for s in secciones:
            E = {x['id']: x for x in s['elements']}
            for fr in [x for x in s['elements'] if 'fz-widget-fila' in (x.get('extra', {}).get('customClass', {}).get('value') or [])]:
                cw = E[fr['child'][0]]; w = E[cw['child'][0]]
                fid = (w.get('extra', {}).get('formId') or {}).get('value')
                slot = self.d7_slot.get(fid)
                if not slot and s['id'].startswith('section-'):
                    slot = self.d7_slot.pop('sec:' + s['id'][len('section-'):], None)
                if not slot or slot not in E: continue
                E[slot]['child'].append(w['id'])                    # el widget pasa al hueco de la maqueta
                s['metaData']['child'].remove(fr['id'])
                s['elements'] = [x for x in s['elements'] if x['id'] not in (fr['id'], cw['id'])]
                for p in puestos:
                    if p['widget'] == w['id']: p['d7'] = slot
        return puestos
    compilar.Compilador.widgets = _widgets

# ---- Ronda 4 · L03: átomos del lienzo (fiel/compilar/atomos.py, dueño LIENZO). Todo bajo #previewer: la preview no cambia.
# ATOMOS_PY = lista de páginas (coma) o 'todas' o '' (apagado). Por defecto, la familia gracias (la única medida por LIENZO).
_AT = os.environ.get('ATOMOS_PY', 'gracias-gestion,gracias-cuidadores,gracias-adaptacion,gracias-kit')
ATOMOS_PAGS = set(x for x in _AT.split(',') if x)
def _atomos_en(nombre):
    return 'todas' in ATOMOS_PAGS or nombre in ATOMOS_PAGS
# Solo cuando corre como programa (pasar.sh/orq.sh/repaso.sh): fiel/lienzo/compilar_a.py importa este módulo y agrega
# atomos.py por su cuenta; si se activara también acá, los átomos se registrarían dos veces.
if ATOMOS_PAGS and __name__ == '__main__':
    _hojaT = compilar.Compilador.hoja
    def _hoja_reg(self, e, path, els):
        x = _hojaT(self, e, path, els)
        if _atomos_en(self.nombre):
            cc = x.get('extra', {}).get('customClass', {}).get('value') or []
            reg = self.__dict__.setdefault('atomos_reg', [])
            if 'fz-atomo' in cc: reg.append((x['id'], e, False))
            elif 'fz-uno' in cc and e.name in ('ul', 'ol'): reg.append((x['id'], e, True))
            elif 'fz-uno' in cc and e.get('class'): reg.append((x['id'], e, 'caja'))
        return x
    compilar.Compilador.hoja = _hoja_reg
    _cssT = compilar.css_pagina
    def _css_atomos(C, log):
        import lienzo, atomos
        lienzo.ATOMOS = _atomos_en(C.nombre)
        css, anim = _cssT(C, log)
        if lienzo.ATOMOS:
            css = css + '\n' + atomos.css_atomos(C, anim, log, compilar)
        return css, anim
    compilar.css_pagina = _css_atomos

if 'urange' in ARREGLOS:
    # R4 · oxímetro «≤ 90 %» Δw −2,7: la fuente carga Bricolage/Figtree desde Google Fonts, que sirve SUBCONJUNTOS
    # (latin, latin-ext, vietnamese) con unicode-range. «≤» (U+2264) no está en ninguno y el navegador lo dibuja con una
    # fuente del sistema (Segoe UI Black, 24,3 px). En GHL subimos los archivos completos y Figtree sí lo tiene (21,6 px).
    # Si la fuente usa Google, el @font-face de GHL lleva el mismo unicode-range que Google (unión de los subconjuntos).
    # La home usa archivos locales completos (heroe-ax.css): ahí no se toca.
    _initU = compilar.Compilador.__init__
    _FUENTES0 = compilar.FUENTES
    def _init_ur(self, nombre, base_pd):
        _initU(self, nombre, base_pd)
        compilar.FUENTES = _FUENTES0
        if 'fonts.googleapis.com' in self.html:
            compilar.FUENTES = _fuentes_con_rango(_FUENTES0)
    compilar.Compilador.__init__ = _init_ur

def _fuentes_con_rango(fu):
    import re as _re, json as _json
    from pathlib import Path as _P
    rangos = _json.loads((_P(__file__).resolve().parent / 'google-rangos.json').read_text(encoding='utf-8'))
    def rep(m):
        b = m.group(0); fam = _re.search(r'font-family:"([^"]+)"', b).group(1)
        return b[:-1] + ';unicode-range:' + rangos[fam] + '}' if fam in rangos else b
    return _re.sub(r'@font-face\{[^}]*\}', rep, fu)

if 'i14' in ARREGLOS:
    # R5 · I14 · «mapa» de gestión y cuidadores (P1 bloque 8, Δy +2 a 768/390): `.fila-zona h2+p{margin-top:16px}` se
    # reescribía con hermano envuelto W = :where(.c-wrapper,.c-column,.c-row) y matcheaba el p.zona-nota de la OTRA columna
    # (columnas hermanas en GHL; en la fuente están en otro div). En GHL el envoltorio propio de un texto/átomo es un
    # .c-wrapper que no es columna ni fila: W sin .c-column/.c-row. Medido por INVESTIGACIÓN en las 14 previews: solo
    # cambian 2 nodos (los dos .zona-nota). Solo en la preview (el lienzo #previewer tiene otra cadena, dueño LIENZO).
    _relI = compilar._relativo
    _selI = compilar.reescribir_selector
    _EN_PREV14 = [False]
    def _relativo_i14(toks):
        if not _EN_PREV14[0] or not any(c in ('+', '~') for c, _ in toks):
            return _relI(toks)
        acc = ''
        for comb, comp in toks:
            c2 = compilar.reescribir_compuesto(comp)
            if comb is None: acc = c2
            elif comb == ' ': acc = f'{acc} {c2}'
            elif comb == '>': acc = f'{acc} {c2}:where(:not({acc} .fz-n {c2}))'
            elif comb in '+~':
                pre_acc, ult = compilar.toks_last(acc)
                W = ':where(.c-wrapper:not(.c-column):not(.c-row))'
                A = f':is({acc},{pre_acc}{W}:has({ult}))'
                acc = f':is({A}{comb}{c2},{A}{comb}{W} {c2})'
        return acc
    def _sel_i14(sel, pfx=compilar.PFX):
        _EN_PREV14[0] = (pfx == compilar.PFX)
        try: return _selI(sel, pfx)
        finally: _EN_PREV14[0] = False
    compilar._relativo = _relativo_i14
    compilar.reescribir_selector = _sel_i14

if 'hijo' in ARREGLOS:
    # R4 · Kit P1 bloques 3/5/6/8 (3–20 %): `.kd-host>*:not(.kd-aura)…{position:relative}` se reescribe a
    # `.kd-host *:not(...):where(:not(.kd-host .fz-n *))` («descendiente sin otro nodo fuente en el medio»). Eso también
    # matchea los nodos que METE un script (`.kd-aura > i`): les pone position:relative y las manchas de luz quedan en 0×0.
    # En la preview, `A > B` exige además que entre A y B haya SOLO envoltorios de GHL (medido en 5 páginas con
    # fiel/compilar/hijos.py y el HTML del servidor: .inner, .c-wrapper, .text-output, .fz-anon, .fz-svgw, div sin clase).
    # Solo con el prefijo de la preview: el lienzo (lienzo.py) llama al mismo reescritor con #previewer y tiene otra cadena.
    ENV = ':not(.fz-n,.inner,.c-wrapper,.text-output,.fz-anon,.fz-svgw,div:not([class]),div[class=""])'
    _rel0 = compilar._relativo
    _sel0 = compilar.reescribir_selector
    _EN_PREVIEW = [False]
    def _relativo_hijo(toks):
        if not _EN_PREVIEW[0] or not any(c == '>' for c, _ in toks):
            return _rel0(toks)
        acc = ''
        for comb, comp in toks:
            c2 = compilar.reescribir_compuesto(comp)
            if comb is None: acc = c2
            elif comb == ' ': acc = f'{acc} {c2}'
            elif comb == '>': acc = f'{acc} {c2}:where(:not({acc} .fz-n {c2})):where(:not({acc} {ENV} {c2}))'
            else:
                return _rel0(toks)   # con + o ~ en el mismo selector: la versión de siempre
        return acc
    def _sel_hijo(sel, pfx=compilar.PFX):
        _EN_PREVIEW[0] = (pfx == compilar.PFX)
        try: return _sel0(sel, pfx)
        finally: _EN_PREVIEW[0] = False
    compilar._relativo = _relativo_hijo
    compilar.reescribir_selector = _sel_hijo

if __name__ == '__main__':
    sys.argv = ['compilar.py'] + sys.argv[1:]
    compilar.main()
