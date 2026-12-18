"""Audit headings per saved GHL pageData (v2):
- Native H1: c-heading containing <h1> (must be <= 1 per page).
- Native H2-H6: c-sub-heading containing <h2>..<h6> (preserves ToolbarHeadingPicker and never creates rogue H1 on Ctrl+A).
- Bundled/invalid: any <h1-6> inside c-rich-text/other, any <h1> outside c-heading, or any legacy fz-atomo.

Usage: PYTHONUTF8=1 python scripts/contar_titulos.py page1.json [page2.json ...]
Exit code 1 if any bundled heading, multiple H1s, or fz-atomo is found.
"""
import json
import re
import sys


def collect_elements(obj, out):
    if isinstance(obj, dict):
        if obj.get('type') == 'element':
            out.append(obj)
        for v in obj.values():
            collect_elements(v, out)
    elif isinstance(obj, list):
        for v in obj:
            collect_elements(v, out)
    return out


def main(paths):
    if not paths or '--help' in paths or '-h' in paths:
        print(__doc__.strip())
        return 0
    bad = 0
    for p in paths:
        data = json.load(open(p, encoding='utf-8'))
        pd = data.get('pageData', data) if isinstance(data, dict) else data
        els = collect_elements(pd, [])
        nat_h1, nat_sub, bund, atoms = 0, 0, 0, 0
        ejemplos = []
        for e in els:
            cls = ((e.get('extra') or {}).get('customClass') or {}).get('value') or []
            if 'fz-atomo' in cls:
                atoms += 1
            html = ((e.get('extra') or {}).get('text') or {}).get('value', '')
            if not isinstance(html, str):
                continue
            hs = re.findall(r'<h([1-6])\b', html, re.I)
            if not hs:
                continue
            tag = e.get('tagName')
            if tag == 'c-heading' and all(x == '1' for x in hs):
                nat_h1 += len(hs)
            elif tag == 'c-sub-heading' and all(x != '1' for x in hs):
                nat_sub += len(hs)
            else:
                bund += len(hs)
                m = re.findall(r'<h[1-6][^>]*>(.*?)</h[1-6]>', html, re.I | re.S)
                if m and len(ejemplos) < 3:
                    ejemplos.append(re.sub(r'<[^>]*>', '', m[0]).strip()[:50])
        if nat_h1 > 1:
            bad += nat_h1 - 1
        bad += bund + atoms
        extra = f' · e.g. {ejemplos}' if ejemplos else ''
        print(f'{p}: native_h1={nat_h1} · native_sub={nat_sub} · bundled={bund} · fz_atomo={atoms}{extra}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
