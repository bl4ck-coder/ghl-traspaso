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
