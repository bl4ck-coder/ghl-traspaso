#!/bin/bash
# COMPILADOR · ronda 4: para cada página, espera la ORQ libre, toma el lock, compila+guarda en la ORQ (orq.sh) y mide la
# preview de la ORQ con fiel.py --ghl --sin-p4, y suelta el lock (D16: guardado → medición → soltar, una página a la vez).
# Uso (desde la raíz de trabajo, tools/fiel/): [COMP=fiel/lienzo/compilar_a.py] [ANCHOS=1920,768,390] bash fiel/compilar/orq_medir.sh <etiqueta> pag1 pag2 ...
cd "$(dirname "$0")/../.."
export PYTHONUTF8=1 TAB_NAME=hermes-comp
ID=$(python comun/caso.py orq); L=fiel/locks/$ID.lock; et="$1"; shift
OUT=${FIEL_SCRATCH:-${TMPDIR:-/tmp}/fiel}/comp/ver/$et; mkdir -p "$OUT"
for p in "$@"; do
  until [ ! -f "$L" ]; do sleep 20; done
  echo "compilador $(date +%H:%M:%S) orq $p ($et) guardar+medir (<=15 min)" > "$L"
  echo "== $(date +%H:%M:%S) $p" >> "$OUT/log"
  LOCK_PROPIO=1 timeout 300 bash fiel/compilar/orq.sh "$p" "${COMP:-fiel/compilar/compilar.py}" >> "$OUT/log" 2>&1
  FV_PUERTO=18924 timeout 840 uv run -q --with playwright --with pillow --with numpy python fiel/verificar/fiel.py "$p" --ghl $ID --anchos "${ANCHOS:-1920,768,390}" --sin-p4 --salida "$OUT" >> "$OUT/log" 2>&1
  echo "fin $p rc=$? $(date +%H:%M:%S)" >> "$OUT/log"
  rm -f "$L"; sleep 5
done
echo "FIN $(date +%H:%M:%S)" >> "$OUT/log"
