#!/bin/bash
# COMPILADOR · ronda 3 (D9): compila UNA página hacia MI ORQ <ORQ> (nunca escribe en las 14).
# Lee el borrador real en solo lectura como base, compila con el compilador dado (por defecto compilar.py),
# guarda en la ORQ con lock y relee.  Uso (desde la raíz de trabajo, tools/fiel/): bash fiel/compilar/orq.sh <pagina> [fiel/compilar/compilar_r3.py]
set -u
p="$1"; COMP="${2:-fiel/compilar/compilar.py}"
cd "$(dirname "$0")/../.."
export PYTHONUTF8=1 TAB_NAME=hermes-comp
ID=$(python comun/caso.py orq)
S=${FIEL_SCRATCH:-${TMPDIR:-/tmp}/fiel}/comp/orq; mkdir -p $S
L=fiel/locks/$ID.lock
if [ "${LOCK_PROPIO:-0}" != 1 ]; then   # LOCK_PROPIO=1: el lock ya lo tomó quien llama (orq_medir.sh) y lo suelta él
  [ -f "$L" ] && { echo "LOCK ajeno: $(cat $L)"; exit 2; }
  echo "compilador $(date +%H:%M:%S) orq $p" > "$L"; trap 'rm -f "$L"' EXIT
fi
pid=$(uv run -q --with tinycss2 --with beautifulsoup4 python -c "import sys;sys.path.insert(0,'fiel/compilar');from compilar import PAGINAS;print(PAGINAS['$p'][1])")
timeout 120 node comun/api.cjs leer "$pid" "$S/base-$p.json" >/dev/null || exit 3
uv run -q --with tinycss2 --with beautifulsoup4 python "$COMP" "$p" --base "$S/base-$p.json" --salida "$S" > "$S/$p.log" 2>&1 || { tail -5 "$S/$p.log"; exit 4; }
r=$(timeout 150 node comun/api.cjs guardar $ID "$S/$p.json"); echo "$r" | cut -c1-60
echo "$r" | grep -q '"status":201' || exit 6
for t in 4 10 20; do
  sleep $t
  timeout 120 node comun/api.cjs leer $ID "$S/orq-leido.json" >/dev/null 2>&1 || continue
  python - "$S/orq-leido.json" "$S/$p.json" <<'EOF' && { echo "ORQ $p RELECTURA igual"; exit 0; }
import json,sys
a=json.load(open(sys.argv[1],encoding='utf-8'))['pageData'];b=json.load(open(sys.argv[2],encoding='utf-8'))['pageData']
sys.exit(0 if json.dumps(a['sections'],sort_keys=True)==json.dumps(b['sections'],sort_keys=True) and a['general']==b['general'] else 1)
EOF
done
echo "ORQ RELECTURA DISTINTA"; exit 7
