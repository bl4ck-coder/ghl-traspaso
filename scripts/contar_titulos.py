"""Count headings per saved GHL pageData: native Headline (level selectable) vs bundled inside another element.

usage: PYTHONUTF8=1 python contar_titulos.py page1.json [page2.json ...]
A heading counts as native only when its element is `c-heading`; any <h1>-<h6> inside a
`c-rich-text` (or other) element is bundled: it publishes as a heading but the client cannot
choose its level in the editor. Exit code 1 if any bundled heading is found.
"""
import json, re, sys


def elements(o, out):
    if isinstance(o, dict):
        if o.get('type') == 'element':
            out.append(o)
        for v in o.values():
            elements(v, out)
    elif isinstance(o, list):
        for v in o:
            elements(v, out)
    return out


def main(paths):
    bad = 0
    for p in paths:
        els = elements(json.load(open(p, encoding='utf-8')), [])
        nat, bund, ejemplos = 0, 0, []
        for e in els:
            s = json.dumps(e, ensure_ascii=False)
            n = len(re.findall(r'<h[1-6]\b', s))
            if not n:
                continue
            if e.get('tagName') == 'c-heading':
                nat += n
            else:
                bund += n
                t = re.findall(r'<h[1-6][^>]*>(.*?)</h', s)
                if t and len(ejemplos) < 3:
                    ejemplos.append(re.sub(r'<[^>]*>', '', t[0])[:50])
        bad += bund
        print(f'{p}: native {nat} · bundled {bund}' + (f' · e.g. {ejemplos}' if ejemplos else ''))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
