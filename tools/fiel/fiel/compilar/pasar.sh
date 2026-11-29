#!/bin/bash
# COMPILADOR · ciclo completo para UNA página: leer fresco → compilar (2 veces, idempotencia) → lock → respaldo → guardar → releer con backoff → soltar lock.
# Uso (desde la raíz de trabajo, tools/fiel/): bash fiel/compilar/pasar.sh <pagina>
set -u
pag="$1"
cd "$(dirname "$0")/../.."
export PYTHONUTF8=1 TAB_NAME=hermes-comp
S=${FIEL_SCRATCH:-${TMPDIR:-/tmp}/fiel}/comp
pid=$(python -c "import sys;sys.path.insert(0,'fiel/compilar');from compilar import PAGINAS;print(PAGINAS['$pag'][1])" 2>/dev/null || uv run -q --with tinycss2 --with beautifulsoup4 python -c "import sys;sys.path.insert(0,'fiel/compilar');from compilar import PAGINAS;print(PAGINAS['$pag'][1])")
L=fiel/locks/$pid.lock
[ -f "$L" ] && { echo "LOCK ajeno: $(cat $L)"; exit 2; }
echo "compilador $(date +%H:%M) $pag" > "$L"
trap 'rm -f "$L"' EXIT
timeout 120 node comun/api.cjs leer "$pid" "$S/$pag-base.json" || exit 3
cp "$S/$pag-base.json" "fiel/compilar/respaldos/$pag-$(date +%m%d-%H%M%S).json"
C="uv run -q --with tinycss2 --with beautifulsoup4 python ${COMP:-fiel/compilar/compilar_r3.py} $pag --base $S/$pag-base.json"   # COMP=fiel/compilar/compilar_r3.py para la v1d (ronda 3)
$C > "$S/$pag-compilar.log" || { cat "$S/$pag-compilar.log"; exit 4; }
cp "fiel/compilar/salida/$pag.json" "$S/$pag-c1.json"
$C > /dev/null; cmp -s "$S/$pag-c1.json" "fiel/compilar/salida/$pag.json" || { echo "NO IDEMPOTENTE"; exit 5; }
r=$(timeout 150 node comun/api.cjs guardar "$pid" "fiel/compilar/salida/$pag.json"); echo "$r" | cut -c1-60
echo "$r" | grep -q '"status":201' || exit 6
for t in 4 10 20 40; do
  sleep $t
  timeout 120 node comun/api.cjs leer "$pid" "$S/$pag-post.json" >/dev/null || continue
  python - "$S/$pag-post.json" "fiel/compilar/salida/$pag.json" <<'EOF' && { echo "RELECTURA igual"; exit 0; }
import json,sys
a=json.load(open(sys.argv[1],encoding='utf-8'))['pageData'];b=json.load(open(sys.argv[2],encoding='utf-8'))['pageData']
ok=json.dumps(a['sections'],sort_keys=True)==json.dumps(b['sections'],sort_keys=True) and a['general']==b['general'] and a.get('pageStyles')==b.get('pageStyles') and a.get('trackingCode')==b.get('trackingCode')
sys.exit(0 if ok else 1)
EOF
done
echo "RELECTURA DISTINTA"; exit 7
