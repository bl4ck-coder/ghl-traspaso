"""COMÚN (piloto2, 26/11) · arreglos reusables sobre el pageData de un borrador (archivo de `node comun/api.cjs leer`).
Edita el JSON en disco; después: `node comun/api.cjs guardar <pageId> <archivo>` (con el editor de esa página CERRADO).

uso: python comun/arreglar.py <_pd-ID.json> [--pie] [--anclas] [--pegadas] [--form SECCION=FORMID ...] [--css]
  --pie      CSS: pie (última sección con fondo #004677) con TODO el texto blanco (hijos incluidos, BITÁCORA 43/A07).
  --anclas   reescribe href de anclas de la HOME en cualquier página: /home#x o #x (si x no es sección propia)
             → /home#section-… según borradores.json['/home'].anchors. #privacidad/#terminos quedan y se listan.
  --pegadas  despega palabras pegadas que dejó el aplanado de la fuente (</strong>X, X<strong>, «…cargoVer …»).
  --form SEC=FORMID  agrega un formulario NATIVO (c-form) al final de la columna de la sección SEC.
             Solo IDs reales del inventario (FORM_ID contacto base, FORM_ID novedades).
  --css      bloque visual común (botones en píldora para links «Ver…», tarjetas, fondos de sección, ver CSS abajo).
Imprime qué cambió. Idempotente.
"""
import json, re, sys, random, string
from pathlib import Path

P = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent)); from caso import FORMS  # noqa: E402
MARCA = '/* COMUN piloto2 */'


def nid(n=10):
    return ''.join(random.choice(string.ascii_letters + string.digits + '_-') for _ in range(n))


def textos(pd):
    for s in pd['sections']:
        for e in s['elements']:
            t = e.get('extra', {}).get('text')
            if isinstance(t, dict) and isinstance(t.get('value'), str):
                yield s, e, t


def css_pie(footer):
    return f"""
#{footer},#{footer} .c-row,#{footer} .c-column{{background-color:#004677!important}}
#{footer} :is(.c-rich-text,.c-paragraph,.c-heading,.c-sub-heading) :is(*,a,a *),#{footer} .text-output :is(p,li,span,strong,em,b,i,div){{color:#fff!important}}
#{footer} a[href]{{text-decoration:underline;text-underline-offset:.18em}}
"""


CSS_COMUN = """
/* píldoras: un párrafo que es solo un link «Ver…/Conocer…/Volver…» se ve como botón */
.c-section .c-rich-text p:not(li p):not(.link-sec):has(> a:only-child) > a,.c-section .c-rich-text p:not(li p) > a:has(> strong:first-child){display:inline-flex;align-items:center;gap:.5em;padding:.72em 1.25em;border-radius:999px;background:#005eb8;color:#fff!important;text-decoration:none!important;font-weight:700;line-height:1.2;margin-block:6px}
.c-section .c-rich-text p:not(li p):not(.link-sec):has(> a:only-child) > a::after{content:"→"}
.c-section .c-rich-text p:not(li p):not(.link-sec):has(> a:only-child) > a *{color:#fff!important}
.c-section .c-rich-text p:has(> a[href^="mailto"]:only-child) > a,.c-section .c-rich-text p:has(> a[href^="tel"]:only-child) > a{background:none;color:#005eb8!important;padding:0;border-radius:0}
.c-section .c-rich-text p:has(> a[href^="mailto"]:only-child) > a::after,.c-section .c-rich-text p:has(> a[href^="tel"]:only-child) > a::after{content:none}
/* tarjetas: cada h3 de un bloque de servicios/pasos arranca una tarjeta visual */
.c-section .c-form,.c-section .c-blog-subscribe-form{margin-top:22px;padding:clamp(18px,3vw,32px);border-radius:24px;background:#fff;box-shadow:0 18px 40px rgba(8,46,75,.10)}
/* rótulo chico sobre cada h2 (fuente: .rotulo) */
.c-section .c-rich-text p.rotulo,.c-section .c-rich-text .rotulo{color:#005eb8!important;font-size:14px!important;font-weight:700!important;letter-spacing:.08em;text-transform:uppercase;margin-bottom:4px!important}
/* tarjetas con foto: columnas con clase «tarjeta» (bloques.py rehacer(..., clase='tarjeta')) */
.c-column.tarjeta>.inner,.tarjeta>.inner{background:#fff;border-radius:24px;overflow:hidden;box-shadow:0 18px 40px rgba(8,46,75,.10);padding:0 0 18px!important;height:100%}
.tarjeta .c-image{padding:0!important}
.tarjeta .c-image img{width:100%!important;max-width:100%!important;aspect-ratio:3/2;object-fit:cover;border-radius:0}
.tarjeta .c-rich-text{padding:6px 22px 0!important}
.tarjeta h3{font-size:clamp(20px,1.6vw,26px)!important;margin-top:8px!important}
.c-section .c-rich-text .precio strong{font-size:clamp(30px,3vw,44px);color:#082e4b}
.c-section .c-rich-text .precio-chico{font-weight:700;color:#005eb8!important}
/* foto de Daniel: chica, redondeada, con pie de vidrio */
.c-image.daniel img,.daniel img{max-width:420px!important;width:100%;border-radius:28px;aspect-ratio:4/5;object-fit:cover}
.text-output.pie-foto{max-width:420px;margin:-70px 0 0 16px!important;padding:12px 16px!important;border-radius:16px;background:rgba(255,255,255,.86);backdrop-filter:blur(8px);position:relative;z-index:1}
/* cifras en grilla de 4 */
.text-output.cifras>div{display:grid;grid-template-columns:repeat(4,1fr);gap:16px}
.cifras p{margin:0!important}.cifras strong{display:block;font-size:clamp(28px,3vw,40px);color:#005eb8}
.text-output.zonas>div{display:flex;flex-wrap:wrap;gap:8px 28px}.zonas p{margin:0!important}
@media(max-width:650px){.text-output.cifras>div{grid-template-columns:repeat(2,1fr)}.pie-foto{margin:-50px 8px 0!important}}
/* títulos: GHL pone font-weight:400 en los h2/h3 de .text-output; la fuente usa 800/750 */
.c-section .text-output :is(h1,h2),.c-section .text-output :is(h1,h2) *{font-weight:800!important}
.c-section .text-output :is(h3,h4),.c-section .text-output :is(h3,h4) *{font-weight:750!important}
/* listas numeradas (pasos) como círculos con número */
.c-section .text-output ol{list-style:none!important;counter-reset:paso;display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:22px;padding:0!important}
.c-section .text-output ol>li{counter-increment:paso;position:relative;padding-top:52px}
.c-section .text-output ol>li::before{content:counter(paso);position:absolute;top:0;left:0;width:40px;height:40px;border-radius:50%;background:#fff;color:#005eb8;font-weight:800;display:grid;place-items:center;box-shadow:0 6px 16px rgba(8,46,75,.12)}
/* lista con tilde verde (fuente: viñetas con check) */
.c-section .text-output ul:not(.list-none)>li::marker{color:#00c49a}
/* tarjeta de vidrio (fuente .vidrio), link secundario sin píldora, foto del héroe, sello */
.text-output.vidrio{background:rgba(234,246,253,.9);border:1px solid #fff;border-radius:22px;padding:22px 26px!important;box-shadow:0 18px 40px rgba(8,46,75,.10)}
.c-section .c-rich-text p.link-sec>a{background:none!important;color:#005eb8!important;padding:0!important;text-decoration:underline!important}
.c-section .c-rich-text p.link-sec>a *{color:#005eb8!important}
.c-section .c-rich-text p.zonas-chicas{font-size:14px!important}
.c-image.heroe-foto img,.heroe-foto img{max-width:100%!important;width:100%;border-radius:28px;aspect-ratio:4/5;object-fit:cover}
.text-output.sello{display:inline-block;margin:-90px 0 0 20px!important;padding:10px 16px!important;border-radius:16px;background:rgba(255,255,255,.88);position:relative;z-index:1}
.c-row:has(.heroe-foto) .c-heading :is(h1,h2,*){text-align:left!important}
.text-output.bajada p{max-width:38ch;margin-inline:auto;color:#082e4b!important;font-size:18px!important;font-weight:400!important;text-transform:none!important;letter-spacing:0!important}
@media(max-width:650px){.c-section .c-rich-text p:has(> a:only-child) > a{width:100%;justify-content:center}}
"""


def poner_css(pd, bloque, clave):
    """Agrega/reemplaza un bloque marcado en los dos lugares donde GHL guarda el CSS de la página."""
    hecho = 0
    # la clave va DENTRO del comentario: «/*…*/[pie]» suelto se lee como selector y rompe la regla siguiente
    ini, fin = f'/* COMUN piloto2 [{clave}] */', f'/* COMUN piloto2 [/{clave}] */'
    def put(s):
        for a, b in ((ini, fin), (f'{MARCA}[{clave}]', f'{MARCA}[/{clave}]')):
            s = re.sub(re.escape(a) + r'.*?' + re.escape(b), '', s, flags=re.S)
        return s.rstrip() + f'\n{ini}{bloque}{fin}\n'
    g = pd.get('general', {}).get('general', {})
    if isinstance(g.get('pageStyles'), str):
        g['pageStyles'] = put(g['pageStyles']); hecho += 1
    if isinstance(pd.get('pageStyles'), str):
        pd['pageStyles'] = put(pd['pageStyles']); hecho += 1
    return hecho


def pie(pd):
    footer = pd['sections'][-1]['id']
    n = poner_css(pd, css_pie(footer), 'pie')
    print(f'pie: CSS blanco para #{footer} en {n} lugares')


def anclas(pd):
    home = json.load(open(P / 'borradores.json', encoding='utf-8'))['/home']['anchors']
    propias = {s['id'] for s in pd['sections']}
    es_home = any(v in propias for v in home.values())
    alias = {'kit': 'productos', 'equipo': 'quienes'}
    faltan, cambios = set(), 0
    for s, e, t in textos(pd):
        def rep(m):
            nonlocal cambios
            href = m.group(1)
            mm = re.fullmatch(r'(/home)?#([\w-]+)', href) or re.fullmatch(r'(/)#([\w-]+)', href)
            if not mm or mm.group(2).startswith('section-'):
                return m.group(0)
            k = alias.get(mm.group(2), mm.group(2))
            if k in home:
                dest = ('#' if es_home else '/home#') + home[k]
                cambios += 1
                return f'href="{dest}"'
            faltan.add(href)
            return m.group(0)
        t['value'] = re.sub(r'href="([^"]*)"', rep, t['value'])
    print(f'anclas: {cambios} reescritas; sin destino: {sorted(faltan)}')


def pegadas(pd):
    n = 0
    reglas = [
        # el aplanado juntó bloques (<b>/<small>/<span> de la fuente): se separan con salto de línea, no con espacio
        (r'</strong>(?=[\wÁÉÍÓÚÑáéíóúñ$¿(])', '</strong><br>'),
        (r'(?<=[\wáéíóúñ.,:%)])<strong>', '<br><strong>'),
        (r'(?<=[a-záéíóúñ0-9])(?=(Ver|Conocer|Leer) (el|la|los|las|cuidadores|más)\b)', '<br>'),
        (r'</b>(?=[\wÁÉÍÓÚÑáéíóúñ$])', '</b><br>'),
    ]
    for s, e, t in textos(pd):
        v = t['value']
        for a, b in reglas:
            v, k = re.subn(a, b, v); n += k
        t['value'] = v
    plano = ' '.join(re.sub('<[^>]+>', ' ', t['value']) for _, _, t in textos(pd))
    quedan = re.findall(r'\S*[a-záéíóúñ0-9%][A-ZÁÉÍÓÚÑ]\S*', re.sub(r'<br>', ' ', plano))
    print(f'pegadas: {n} arreglos; quedan sospechosas: {quedan[:12]}')


def form(pd, sec, form_id):
    if form_id not in FORMS:
        sys.exit(f'formulario {form_id} no está en el inventario; no invento IDs')
    s = next(x for x in pd['sections'] if x['id'] == sec)
    if any(e.get('tagName') == 'c-form' and e['extra']['formId']['value'] == form_id for e in s['elements']):
        print(f'form: {form_id} ya estaba en {sec}'); return
    T = json.load(open(Path(__file__).with_name('plantillas.json'), encoding='utf-8'))['c-form']
    el = json.loads(json.dumps(T)); k = nid()
    el['id'] = 'form-' + k; el['extra']['nodeId'] = 'cform-' + k
    el['extra']['formId'] = {'value': form_id, 'text': FORMS[form_id]}
    el['wrapper']['marginTop'] = {'unit': 'px', 'value': 18}
    cols = [e for e in s['elements'] if e['type'] == 'col']
    cols[-1]['child'].append(el['id'])
    s['elements'].append(el)
    print(f'form: {form_id} agregado en {sec} ({el["id"]})')


if __name__ == '__main__':
    a = sys.argv[1:]
    f = Path(a.pop(0)); d = json.load(open(f, encoding='utf-8')); pd = d['pageData']
    i = 0
    while i < len(a):
        o = a[i]
        if o == '--pie': pie(pd)
        elif o == '--anclas': anclas(pd)
        elif o == '--pegadas': pegadas(pd)
        elif o == '--css': print('css común en', poner_css(pd, CSS_COMUN, 'comun'), 'lugares')
        elif o == '--form': i += 1; sec, fid = a[i].split('='); form(pd, sec, fid)
        i += 1
    json.dump(d, open(f, 'w', encoding='utf-8'), ensure_ascii=False)
