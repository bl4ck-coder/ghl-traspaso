#!/bin/bash
# VERIFICADOR · cierre D21 de varias páginas en UN turno de MEDICION.lock (set -C, firmado con pid; suelta solo el suyo).
# uso (desde la raíz de trabajo, tools/fiel/): bash fiel/verificar/cierre_varias.sh <pagina>:<pageId> [...]
cd "$(dirname "$0")/../.."
L=fiel/locks/MEDICION.lock
until ( set -C; echo "verificador · $(date '+%d/%m %H:%M') · pid $$ · cierre D21 de $# páginas ($*) ~22 min c/u" > $L ) 2>/dev/null; do sleep 4; done
trap 'grep -q "pid $$ ·" $L 2>/dev/null && rm -f $L' EXIT
for x in "$@"; do echo "$(date +%H:%M:%S) cierre ${x%%:*}"; SIN_LOCK=1 bash fiel/verificar/cierre_d21.sh ${x%%:*} ${x##*:}; done
echo "$(date +%H:%M:%S) FIN cierre_varias"
