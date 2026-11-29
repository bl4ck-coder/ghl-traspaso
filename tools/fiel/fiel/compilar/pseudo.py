"""COMPILADOR · sonda de pseudo-elementos y reglas que matchean (solo lectura, preview GHL).
uso: python fiel/compilar/pseudo.py <pageId> <ancho> '<selector>[@i]'"""
import sys, time
from playwright.sync_api import sync_playwright
pid, ancho, sel = sys.argv[1], int(sys.argv[2]), sys.argv[3]
i = 0
if '@' in sel: sel, i = sel.rsplit('@', 1); i = int(i)
JS = r"""([sel,i]) => { const e=[...document.querySelectorAll(sel)][i]; if(!e) return null;
 const o={html:e.outerHTML.slice(0,200)};
 for (const ps of ['::before','::after']) { const c=getComputedStyle(e,ps); o[ps]=[c.content,c.display,c.height]; }
 const reglas=[]; for (const sh of document.styleSheets) { let rs; try{rs=sh.cssRules}catch{continue}
   const walk=L=>{for(const r of L){ if(r.cssRules&&!r.selectorText){ if(!r.media||matchMedia(r.media.mediaText).matches) walk(r.cssRules); continue;}
     if(!r.selectorText) continue; const base=r.selectorText.replace(/::?(before|after)\b/g,'');
     try{ if(e.matches(base)&&/content|height|line-height|min-height|padding|margin/.test(r.style.cssText)) reglas.push(r.selectorText.slice(0,160)+' {'+r.style.cssText.slice(0,160)+'}'); }catch{} } };
   walk(rs); }
 o.reglas=reglas.slice(-25); return o; }"""
with sync_playwright() as p:
    b = p.chromium.launch(channel='msedge')
    c = b.new_context(viewport={'width': ancho, 'height': 950}, reduced_motion='reduce')
    pg = c.new_page(); pg.goto(f'https://sites.leadconnectorhq.com/preview/{pid}?c={int(time.time())}', wait_until='load', timeout=90000)
    pg.wait_for_timeout(4000)
    r = pg.evaluate(JS, [sel, i])
    if not r: print('sin match')
    else:
        for k, v in r.items():
            if k == 'reglas': print('reglas:'); [print('  ', x) for x in v]
            else: print(k, v)
    b.close()
