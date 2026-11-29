#!/bin/bash
# MOVIMIENTO · ronda 2 (D5): prueba del runtime en COMPILADO NATIVO, no en mock.
# Para cada página: armar runtime → leer snapshot fresco del borrador REAL (solo lectura) → compilar.py hacia mi scratch
# → guardar en MI ORQ <ORQ> (guardar_orq.sh: lock + relectura) → muestrear ORQ contra la fuente
# (1920,390 y 390 reducido). Nunca escribe en las 14.
# Uso (desde la raíz de trabajo, tools/fiel/): bash fiel/movimiento/nativo.sh pag1 pag2 …   [SOLO=1920 para un ancho]  → log fiel/movimiento/muestras/nativo4.log
export PYTHONUTF8=1 TAB_NAME=hermes-mov
M=${FIEL_SCRATCH:-${TMPDIR:-/tmp}/fiel}/mov
R="uv run -q --with playwright --with pillow --with numpy python fiel/movimiento/muestrear.py"
L=fiel/movimiento/muestras/nativo4.log
for p in "$@"; do
  echo "### $p $(date +%H:%M:%S)" >> $L
  # K12: el runtime de prueba se arma en mi scratch; fiel/runtime/runtime-*.json solo cambia con «armar.py todas» tras pasar
  FIEL_RT_DIR=$M/rt python fiel/runtime/armar.py $p >> $L 2>&1 || { echo "armar falló" >> $L; continue; }
  pid=$(uv run -q --with tinycss2 --with beautifulsoup4 python -c "import sys;sys.path.insert(0,'fiel/compilar');from compilar import PAGINAS;print(PAGINAS['$p'][1])")
  timeout 120 node comun/api.cjs leer "$pid" "$M/base-$p.json" >> $L 2>&1 || { echo "leer falló" >> $L; continue; }
  mkdir -p "$M/nat"
  uv run -q --with tinycss2 --with beautifulsoup4 python ${COMP:-fiel/compilar/compilar.py} $p --base "$M/base-$p.json" --salida "$M/nat" --sin-runtime > "$M/nat/$p.log" 2>&1 || { echo "compilar falló: $(tail -3 $M/nat/$p.log)" >> $L; continue; }
  python fiel/runtime/insertar.py "$M/nat/$p.json" "$M/rt/runtime-$p.json" "$M/nat/$p.json" >> $L 2>&1 || { echo "insertar falló" >> $L; continue; }
  bash fiel/movimiento/guardar_orq.sh "$M/nat/$p.json" 2>&1 | tail -1 >> $L; [ ${PIPESTATUS[0]} -eq 0 ] || { echo "guardar falló" >> $L; continue; }
  sleep 4
  if [ -n "$SOLO" ]; then
    timeout 590 $R $p --ghl $(python comun/caso.py orq) --anchos $SOLO --salida fiel/movimiento/muestras/nat 2>&1 | grep -v '^\s*$' | cut -c1-900 >> $L
  else
    timeout 590 $R $p --ghl $(python comun/caso.py orq) --anchos 1920,390 --salida fiel/movimiento/muestras/nat 2>&1 | grep -v '^\s*$' | cut -c1-900 >> $L
    timeout 420 $R $p --ghl $(python comun/caso.py orq) --anchos 390 --reducido --salida fiel/movimiento/muestras/nat 2>&1 | grep -v '^\s*$' | cut -c1-900 >> $L
  fi
  grep -q '^MOVIMIENTO' fiel/locks/$(python comun/caso.py orq).lock 2>/dev/null && rm -f fiel/locks/$(python comun/caso.py orq).lock
done
echo "### FIN $(date +%H:%M:%S)" >> $L
