#!/bin/bash
# COMPILADOR · D2 en serie: para cada página, idioma.cjs (meta.language=es-ar por el panel SEO) y después pasar.sh
# (el Guardar del editor regenera sectionStyles; pasar.sh deja el pageData compilado exacto). Log: scratch/comp/idioma.log
cd "$(dirname "$0")/../.."
export PYTHONUTF8=1 TAB_NAME=hermes-comp
L=${FIEL_SCRATCH:-${TMPDIR:-/tmp}/fiel}/comp/idioma.log
for p in "$@"; do
  echo "== $p $(date +%H:%M:%S)" >> $L
  ok=0
  for intento in 1 2; do
    timeout 450 node fiel/compilar/idioma.cjs $p >> $L 2>&1 && { ok=1; break; }
    echo "reintento $p" >> $L; sleep 20
  done
  echo "idioma $p ok=$ok" >> $L
  bash fiel/compilar/pasar.sh $p 2>&1 | tail -1 >> $L
  echo "pasar $p EXIT=${PIPESTATUS[0]} $(date +%H:%M:%S)" >> $L
done
echo FIN >> $L
