#!/bin/bash
# MOVIMIENTO · guarda un pageData en MI ORQ (<ORQ>) por API, con lock, y relee con backoff.
# Uso: bash fiel/movimiento/guardar_orq.sh <archivo.json>   (desde la raíz de trabajo, tools/fiel/)
set -e
ID=$(python comun/caso.py orq)
export TAB_NAME=hermes-mov PYTHONUTF8=1
F="$1"; L=fiel/locks/$ID.lock
# D16 (ronda 4): la ORQ es compartida con el COMPILADOR. Esperar si hay lock ajeno; el lock queda puesto hasta que
# nativo.sh termina de medir (guardado → medición → soltar). SUELTA=1 lo suelta acá mismo.
n=0; while [ -f "$L" ] && ! grep -q '^MOVIMIENTO' "$L"; do n=$((n+1)); [ $n -gt 120 ] && { echo "lock ajeno >60 min: $(cat $L)"; exit 3; }; sleep 30; done
echo "MOVIMIENTO $(date -Iseconds) guardar+medir $F (≤15 min)" > "$L"
timeout 150 node comun/api.cjs guardar $ID "$F"
for s in 4 8 15; do
  sleep $s
  timeout 120 node comun/api.cjs leer $ID ${FIEL_SCRATCH:-${TMPDIR:-/tmp}/fiel}/mov/orq-leido.json >/dev/null 2>&1 || true
  if python -c "
import json,sys
a=json.load(open(sys.argv[1],encoding='utf-8')); a=a.get('pageData',a)
b=json.load(open(sys.argv[2],encoding='utf-8'))['pageData']
ok=[s['id'] for s in a['sections']]==[s['id'] for s in b['sections']] and a['general']['general']['pageStyles']==b['general']['general']['pageStyles']
print('relectura', 'IGUAL' if ok else 'DISTINTA'); sys.exit(0 if ok else 1)" "$F" ${FIEL_SCRATCH:-${TMPDIR:-/tmp}/fiel}/mov/orq-leido.json; then break; fi
done
[ -n "$SUELTA" ] && rm -f "$L"; true
