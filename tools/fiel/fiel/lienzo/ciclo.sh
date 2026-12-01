#!/bin/bash
# LIENZO · ciclo en mi ORQ: compilar con lienzo → guardar en <ORQ> → medir lienzo 3 presets → juicio P6a contra la fuente
# Uso (desde la raíz de trabajo, tools/fiel/): bash fiel/lienzo/ciclo.sh <pagina> <etiqueta> [--p7] [--fresco]
set -u
pag="$1"; etq="$2"; shift 2
cd "$(dirname "$0")/../.."
export PYTHONUTF8=1 TAB_NAME=hermes-lienzo FV_PUERTO=18916
S=${FIEL_SCRATCH:-${TMPDIR:-/tmp}/fiel}/lienzo
pid=$(python comun/caso.py id "$pag") || exit 3
if [ ! -f "$S/$pag-base.json" ] || [[ " $* " == *" --fresco "* ]]; then timeout 120 node comun/api.cjs leer "$pid" "$S/$pag-base.json" || exit 3; fi
uv run -q --with tinycss2 --with beautifulsoup4 python fiel/lienzo/${COMP_L:-compilar_a.py} "$pag" --base "$S/$pag-base.json" --salida "$S/out" > "$S/out/$pag.log" 2>&1 || { tail -20 "$S/out/$pag.log"; exit 4; }
F=""; [[ " $* " == *" --p7 "* ]] && F="--p7"
timeout 560 node fiel/lienzo/editor.cjs ciclo "$S/out/$pag.json" "$S/r/$etq" $F 2>&1 | tail -8
[ -f "$S/r/$etq/lienzo-inicial.json" ] || exit 5
timeout 500 uv run -q --with playwright --with pillow --with numpy python fiel/verificar/fiel_editor_juicio.py "$pag" "$S/r/$etq" > "$S/r/$etq/juicio.txt" 2>&1
head -3 "$S/r/$etq/juicio.txt"
python - "$S/r/$etq/juicio.json" <<'EOF'
import json,sys,collections,re
r=json.load(open(sys.argv[1],encoding='utf-8'))
c=collections.Counter()
for f in r['P6']['fallas']:
    m=re.match(r'(\w+)[: (]',f); k=m.group(1) if m else '?'
    t='corrido' if 'corrido' in f else 'falta' if 'ausente' in f else 'sobra' if 'de más' in f else 'mayus' if 'mayúsculas' in f else 'fuera' if 'salen' in f else 'otro'
    c[(k,t)]+=1
print(dict(c))
EOF
# K30: el resumen de cada corrida queda en el vault (el scratch se poda a las 24 h)
mkdir -p fiel/lienzo/corridas/$etq && cp "$S/r/$etq/juicio.json" "$S/r/$etq/juicio.txt" "$S/r/$etq/editor.log" fiel/lienzo/corridas/$etq/ 2>/dev/null
# D26 (30/11 02:5x): P6-scroll en el lienzo (sonda del VERIFICADOR, solo lectura) → corridas/<etq>/scroll.json
cat fiel/verificar/scroll.js fiel/lienzo/p6scroll-recorrido.js > "$S/r/$etq/_p6scroll.js"
timeout 180 node fiel/lienzo/editor.cjs eval "$S/r/$etq/_p6scroll.js" > "$S/r/$etq/scroll.json" 2> "$S/r/$etq/scroll.err"
python -c "
import json,sys
try:
  d=json.loads(open(sys.argv[1],encoding='utf-8').read()[open(sys.argv[1],encoding='utf-8').read().find('{'):])
  print('P6-scroll', {p:(len(v['nodos']),len(v['bordes']),len(v['huecos']),v['extra']) for p,v in d.items()}, '(nodos, bordes, huecos, extra px)')
except Exception as e: print('P6-scroll sin dato', e)
" "$S/r/$etq/scroll.json"
cp "$S/r/$etq/scroll.json" fiel/lienzo/corridas/$etq/ 2>/dev/null
# H17 (30/11 03:2x): P6-scroll juzgado CONTRA la preview en reposo (la fuente, P1–P5); offline, no usa GHL → corridas/<etq>/juicio-scroll.json
timeout 300 uv run -q --with playwright --with pillow --with numpy python fiel/lienzo/p6scroll_juicio.py "$pag" "$S/r/$etq/scroll.json" --salida fiel/lienzo/corridas/$etq/juicio-scroll.json 2>&1 | tail -5
# D22.2/D22.3 (30/11 03:2x): con --fv, mide la PREVIEW de mi ORQ contra la fuente a 1920 (P1–P5), para versiones que cambian el pageData (A13 en kit/gestion)
if [[ " $* " == *" --fv "* ]]; then
  timeout 900 uv run -q --with playwright --with pillow --with numpy python fiel/verificar/fiel.py "$pag" --ghl "$(python comun/caso.py orq_lienzo)" --anchos 1920 --sin-p4 --salida fiel/lienzo/corridas/fv-$etq > "$S/r/$etq/fv.txt" 2>&1
  echo "fiel.py --ghl (1920): $(grep -E 'PASA|FALLA|P[1-5]' "$S/r/$etq/fv.txt" | tail -3 | tr '\n' ' ' | cut -c1-300)"
  cp "$S/r/$etq/fv.txt" fiel/lienzo/corridas/$etq/ 2>/dev/null
fi
# tanda 8: en kit, árboles de las zonas abiertas (solo lectura)
[ "$pag" = kit ] && [ -f fiel/lienzo/sondas-kit.sh ] && bash fiel/lienzo/sondas-kit.sh "$etq"
# tanda 21: VOLCAR=section-a,section-b (variable de la línea de cola.txt) → árbol DOM real del lienzo de esas secciones (solo lectura)
[ -n "${VOLCAR:-}" ] && VOLCAR="$VOLCAR" bash fiel/lienzo/volcar.sh "$etq"
# tanda 24: REGLAS=section-x:.selector (variable de la línea de cola.txt) → reglas CSS y estilos computados reales (solo lectura)
[ -n "${REGLAS:-}" ] && REGLAS="$REGLAS" bash fiel/lienzo/reglas.sh "$etq"
# tanda 9 (30/11 04:5x): P6-plano (vara V32a del VERIFICADOR) en mi ORQ: rasgos del lienzo (solo lectura, ya con el lock del turno)
# + juicio contra la preview de la ORQ (reposo y sin JS) → corridas/<etq>/p6-plano.txt
O=${FIEL_SCRATCH:-${TMPDIR:-/tmp}/fiel}/lienzo/p6/$etq; mkdir -p "$O"
timeout 300 node fiel/verificar/editor_rasgos.cjs rasgos $(python comun/caso.py orq) "$O" 2>&1 | grep -E "ERROR|ancho" | tail -3
timeout 500 uv run -q --with playwright python fiel/verificar/p6_plano.py $(python comun/caso.py orq) "$O" --remedir > "$O/p6.out" 2>&1
echo "P6-plano: $(head -c 90 "$O/p6-plano.txt" 2>/dev/null | head -1)"
cp "$O/p6-plano.txt" "$O/p6-plano.json" fiel/lienzo/corridas/$etq/ 2>/dev/null
