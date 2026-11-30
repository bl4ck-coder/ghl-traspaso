"""VERIFICADOR · juicio de P6/P7 a partir de lo que dejó fiel_editor.cjs en <dir>.

  uv run -q --with playwright --with pillow --with numpy python fiel/verificar/fiel_editor_juicio.py <pagina> <dir>

P6a (lienzo): en cada preset (desktop ~1235, tablet 810, mobile 390) el lienzo se compara con la FUENTE servida al
   mismo ancho: misma cantidad de bloques, textos emparejados por texto (faltan/sobran), caja relativa a su bloque
   ±8 px (el lienzo no ejecuta isla ni @media de viewport: tolerancia mayor que P2), 0 elementos fuera del lienzo,
   y los textos de la fuente están en bloques NATIVOS editables (no dentro de un c-custom-code).
P6b (edición reversible): H1 y párrafo editados aparecen en el pageData, en la preview y al reabrir; restaurado exacto.
P7 (guardar sin cambios): qué cambió el guardado (diff de pageData) — se informa; P1–P5 se re-corren con fiel.py.
"""
import json, sys, importlib.util
from pathlib import Path

AQUI = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('fiel', AQUI / 'fiel.py'); F = importlib.util.module_from_spec(spec); spec.loader.exec_module(F)

TOL = 8
import os
ESTATICA = os.environ.get('P6_ESTATICA', '1') != '0'   # R5: comparar también contra la fuente sin scripts


def diff(a, b, ruta='', out=None, lim=60):
    out = [] if out is None else out
    if len(out) >= lim: return out
    if type(a) != type(b): out.append(f'{ruta}: tipo'); return out
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a: out.append(f'{ruta}.{k}: nuevo')
            elif k not in b: out.append(f'{ruta}.{k}: borrado')
            else: diff(a[k], b[k], f'{ruta}.{k}', out, lim)
    elif isinstance(a, list):
        if len(a) != len(b): out.append(f'{ruta}: largo {len(a)}→{len(b)}')
        for i, (x, y) in enumerate(zip(a, b)): diff(x, y, f'{ruta}[{i}]', out, lim)
    elif a != b:
        out.append(f'{ruta}: «{str(a)[:60]}» → «{str(b)[:60]}»')
    return out


JS_FUERA = r"""() => { const R = {left: 0, right: document.documentElement.clientWidth}, B = window.__fvBCR || (e => e.getBoundingClientRect());
  const f = [...document.querySelectorAll('body *')].filter(e => { const r = B(e); return r.width > 2 && (r.right > R.right + 2 || r.left < R.left - 2); });
  return {n: f.length, max: Math.round(Math.max(0, ...f.map(e => { const r = B(e); return Math.max(r.right - R.right, R.left - r.left); })) * 10) / 10}; }"""


def fuera_fuente(nav, url, w):
    """desborde horizontal de la fuente a ese ancho (mismo criterio que el lienzo de fiel_editor.cjs)."""
    ctx = nav.new_context(viewport={'width': w, 'height': 950}, device_scale_factor=1, reduced_motion='reduce')
    pg = ctx.new_page(); pg.goto(url, wait_until='load', timeout=90000); pg.wait_for_timeout(2500)
    r = pg.evaluate(JS_FUERA); ctx.close(); return r


def main():
    nombre, d = sys.argv[1], Path(sys.argv[2])
    archivo, pid = F.PAGINAS[nombre]
    L = json.loads((d / 'lienzo-inicial.json').read_text(encoding='utf-8'))
    ed = json.loads((d / 'editor.json').read_text(encoding='utf-8'))
    res = {'P6': {'fallas': []}, 'P7': {'fallas': [], 'info': []}}
    from playwright.sync_api import sync_playwright
    srv = F.servidor()
    try:
        with sync_playwright() as p:
            nav = p.chromium.launch(channel='msedge')
            for preset, lz in L.items():
                w = lz['ancho']
                F.ALTOS.setdefault(w, 950)
                A, _, _ = F.medir_lado(nav, F.ORIGEN + archivo, w, interaccion=False)
                # R5 (L05): el lienzo no corre scripts. Un texto vale si coincide con la fuente CON scripts o con la fuente
                # ESTÁTICA (mismo HTML sin <script>: estado inicial de carruseles, contadores, paso activo). Falla si no
                # coincide con ninguna de las dos.
                A0, _, _ = F.medir_lado(nav, F.ORIGEN + archivo, w, interaccion=False, js=False) if ESTATICA else (None, 0, 0)
                fa = res['P6']['fallas']
                if len(A['bloques']) != len(lz['bloques']):
                    fa.append(f'{preset} ({w}px): {len(A["bloques"])} bloques en la fuente, {len(lz["bloques"])} en el lienzo')
                # el lienzo muestra rótulos propios de GHL sobre la isla («HTML/Javascript personalizado») y el texto
                # crudo sin text-transform: emparejo sin mayúsculas y reporto la diferencia de mayúsculas aparte
                lzt = [t for t in lz['textos'] if not t.get('enCodigo') and t['k'] not in ('HTML/Javascript personalizado',)]
                low = lambda L: [dict(t, k=t['k'].lower()) for t in L]
                pares, falta, sobra = F.emparejar_textos(low(A['textos']), low(lzt))
                lz = dict(lz, textos=lzt)
                mays = [A['textos'][i]['k'] for i, j in pares if A['textos'][i]['k'] != lzt[j]['k']]
                if mays: fa.append(f'{preset}: {len(mays)} textos con mayúsculas distintas en el lienzo (text-transform de la fuente no aplica), ej. «{mays[0][:40]}»')
                corr = lambda X, i, j: [round(lzt[j]['box'][k] - X['textos'][i]['box'][k], 1) for k in range(4)]
                bien = lambda X, i, j: X['textos'][i]['b'] == lzt[j]['b'] and max(abs(x) for x in corr(X, i, j)) <= TOL
                if A0 is not None:
                    pares0, falta0, sobra0 = F.emparejar_textos(low(A0['textos']), low(lzt))
                    ok0 = {j for i, j in pares0 if bien(A0, i, j)}
                    k0 = {t['k'].lower() for t in A0['textos']}; kA = {t['k'].lower() for t in A['textos']}
                    fal0 = {A0['textos'][i]['k'].lower() for i in falta0}
                else:
                    pares0, ok0, k0, kA, fal0, sobra0 = [], set(), None, None, set(), list(range(len(lzt)))
                acept = []
                for i in falta[:60]:
                    k = A['textos'][i]['k'].lower()
                    if k0 is not None and (k not in k0 or k not in fal0): acept.append(f'«{A["textos"][i]["k"][:30]}»'); continue
                    fa.append(f'{preset}: texto de la fuente ausente en el lienzo, bloque {A["textos"][i]["b"]}: «{A["textos"][i]["k"][:60]}»')
                if A0 is not None:   # textos de la fuente estática que no están en el lienzo y tampoco en la fuente con scripts visibles
                    for i in falta0[:40]:
                        k = A0['textos'][i]['k'].lower()
                        if k in kA: continue   # ya lo juzgó la fuente con scripts
                        acept.append(f'«{A0["textos"][i]["k"][:30]}» (solo sin scripts)')
                for j in sobra[:40]:
                    if j in {jj for _, jj in pares0}: 
                        if j in ok0: acept.append(f'«{lzt[j]["k"][:30]}» = fuente estática'); continue
                    if j in set(sobra0) or j not in ok0:
                        fa.append(f'{preset}: texto de más en el lienzo, bloque {lz["textos"][j]["b"]}: «{lz["textos"][j]["k"][:60]}»')
                for i, j in pares:
                    a, b = A['textos'][i], lz['textos'][j]
                    dd = corr(A, i, j)
                    if a['b'] == b['b'] and max(abs(x) for x in dd) > TOL:
                        if j in ok0: acept.append(f'«{a["k"][:30]}» en su lugar de la fuente estática'); continue
                        fa.append(f'{preset}: bloque {a["b"]} «{a["k"][:45]}» corrido en el lienzo Δ{dd}')
                    if b['enCodigo']:
                        fa.append(f'{preset}: «{a["k"][:45]}» está dentro de un bloque de código (no editable)')
                if acept: res['P6'].setdefault('aceptados_estado_inicial', []).append(f'{preset}: ' + ', '.join(acept[:12]) + (f' (+{len(acept) - 12})' if len(acept) > 12 else ''))
                if lz['fuera']:
                    # R5 (L06): si la fuente al mismo ancho ya desborda lo mismo (body{overflow:clip}), no es falla del lienzo.
                    sf = fuera_fuente(nav, F.ORIGEN + archivo, w)
                    lm = lz.get('fuera_max')
                    if sf['n'] and (lm is None or lm <= sf['max'] + 2):
                        acept.append(f'{lz["fuera"]} elementos salen del lienzo (máx {lm} px) y la fuente a {w} px ya desborda {sf["n"]} (máx {sf["max"]} px)')
                        res['P6'].setdefault('aceptados_estado_inicial', []).append(f'{preset}: desborde igual a la fuente: ' + acept[-1])
                    else:
                        fa.append(f'{preset}: {lz["fuera"]} elementos salen del lienzo (máx {lm} px; fuente a {w} px: {sf["n"]}, máx {sf["max"]} px)')
            nav.close()
    finally:
        srv.shutdown()
    p6 = ed.get('pasos', {}).get('p6', {})
    if ed.get('error'): res['P6']['fallas'].append('editor: ' + ed['error'])
    for paso, g in (('P7', (ed.get('pasos', {}).get('p7') or {}).get('guardar')), ('P6', p6.get('guardar'))):
        if g is not None and not g.get('ok'):   # R5: el guardado del editor falló (modal de error o sin pedido de escritura)
            res[paso]['fallas'].append('el «Guardar» del editor FALLÓ: ' + '; '.join((g.get('modales') or [])[:2]) + (' · ' + (g.get('errores') or [''])[0][:160] if g.get('errores') else '') + ('' if g.get('escrituras') else ' · sin pedido de escritura'))
    if p6:
        if p6.get('preview_marcas', 0) < 2: res['P6']['fallas'].append(f'edición no llegó a la preview ({p6.get("preview_marcas")} de 2 marcas)')
        if p6.get('lienzo_marcas', 0) < 2: res['P6']['fallas'].append(f'edición no está al reabrir ({p6.get("lienzo_marcas")} de 2)')
        if not p6.get('restaurado_igual'): res['P6']['fallas'].append('RESTAURACIÓN NO EXACTA del pageData: revisar p6-restaurado.json vs p6-base.json')
        if p6.get('preview_tras_restaurar', 1): res['P6']['fallas'].append('la preview sigue mostrando la edición tras restaurar')
    elif not ed.get('error'):
        pass
    if not (d / 'p7-despues.json').exists():
        res['P7'] = {'fallas': [], 'estado': 'no medido'}
    else:
        a = json.loads((d / 'antes.json').read_text(encoding='utf-8'))['pageData']
        b = json.loads((d / 'p7-despues.json').read_text(encoding='utf-8'))['pageData']
        cambios = diff(a, b)
        res['P7']['info'] = cambios
        # R5: el diff por posición de lista es ruidoso (el editor reordena elements); queda como info. P7 se decide con
        # (a) el Guardar del editor funcionó (arriba) y (b) fiel.py sobre la preview DESPUÉS del guardado: P1–P5/P8 igual.
        res['P7']['nota'] = 'P7 = Guardar del editor sin error + fiel.py sobre la preview después del guardado (P1–P5, P8 iguales a la corrida previa)'
    (d / 'juicio.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    if not p6:
        res['P6']['parcial'] = 'solo P6a (lienzo); P6b (edición reversible) no corrió'
    for g in ('P6', 'P7'):
        print(g, res[g].get('estado') or ('PASA' if not res[g]['fallas'] else f'FALLA ({len(res[g]["fallas"])})'), res[g].get('parcial', ''))
        for x in res[g].get('aceptados_estado_inicial', []): print('  (aceptado, estado inicial sin scripts)', x[:300])
        for x in res[g]['fallas'][:15]: print('  -', x)


if __name__ == '__main__':
    main()
