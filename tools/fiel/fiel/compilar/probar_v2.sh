#!/bin/bash
# COMPILADOR · R5 · prueba byte a byte: compilar_r3.py (R3 completo) contra compilar_v2_nuevo.py en las 14, misma base.
# Uso (desde la raíz de trabajo, tools/fiel/): bash fiel/compilar/probar_v2.sh <dir de bases> [compilador nuevo]
cd "$(dirname "$0")/../.."
export PYTHONUTF8=1
B="$1"; NUEVO="${2:-fiel/compilar/compilar_v2_nuevo.py}"
S=${FIEL_SCRATCH:-${TMPDIR:-/tmp}/fiel}/comp/v2; mkdir -p $S/ref $S/nuevo
R3_TODO=pie,atomo,ua,d7,body,wrap,urange,sombra,hijo,d7b,d7min,i14
ok=0; mal=0
for p in home gracias-kit gestion adaptacion cuidadores gracias-cuidadores gracias-gestion gracias-adaptacion sobre-adicio kit tensiometro oximetro reloj-sos termometro; do
  R3=$R3_TODO uv run -q --with tinycss2 --with beautifulsoup4 python fiel/compilar/compilar_r3.py $p --base $B/$p.json --salida $S/ref > $S/ref/$p.log 2>&1
  R3=$R3_TODO uv run -q --with tinycss2 --with beautifulsoup4 python "$NUEVO" $p --base $B/$p.json --salida $S/nuevo > $S/nuevo/$p.log 2>&1
  if cmp -s $S/ref/$p.json $S/nuevo/$p.json && cmp -s $S/ref/$p.css $S/nuevo/$p.css; then echo "IGUAL  $p $(sha256sum < $S/ref/$p.json | cut -c1-12)"; ok=$((ok+1)); else echo "DISTINTO $p"; mal=$((mal+1)); fi
done
echo "iguales $ok / distintas $mal"
