#!/bin/bash
# COMPILADOR · repasa varias páginas en serie con pasar.sh y anota «en proceso»/«listo para verificar» en ESTADO (D12).
# Uso (desde la raíz de trabajo, tools/fiel/): bash fiel/compilar/repaso.sh <nota> pag1 pag2 ...   (log: scratch/comp/repaso.log)
cd "$(dirname "$0")/../.."
nota="$1"; shift
LOG=${FIEL_SCRATCH:-${TMPDIR:-/tmp}/fiel}/comp/repaso.log
for p in "$@"; do
  pid=$(PYTHONUTF8=1 uv run -q --with tinycss2 --with beautifulsoup4 python -c "import sys;sys.path.insert(0,'fiel/compilar');from compilar import PAGINAS;print(PAGINAS['$p'][1])")
  printf '%s · compilador · en proceso · %s · %s · pasar.sh (%s) · ruta: API\r\n' "$(date '+%d/%m %H:%M')" "$p" "$pid" "$nota" >> ESTADO.md
  echo "== $(date +%H:%M:%S) $p" >> $LOG
  bash fiel/compilar/pasar.sh "$p" >> $LOG 2>&1; rc=$?
  isla=$(PYTHONUTF8=1 python fiel/compilar/isla_ok.py "$p" 2>&1)
  echo "pasar $p EXIT=$rc · $isla" >> $LOG
  if [ $rc -eq 0 ]; then
    printf '%s · compilador · listo para verificar · %s · %s · %s; %s · ruta: API\r\n' "$(date '+%d/%m %H:%M')" "$p" "$pid" "$nota" "$isla" >> ESTADO.md
  else
    printf '%s · compilador · falló pasar.sh (EXIT=%s) · %s · %s · %s · ruta: API\r\n' "$(date '+%d/%m %H:%M')" "$rc" "$p" "$pid" "$nota" >> ESTADO.md
  fi
done
echo "FIN $(date +%H:%M:%S)" >> $LOG
