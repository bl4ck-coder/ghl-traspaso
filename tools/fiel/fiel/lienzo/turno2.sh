#!/bin/bash
# LIENZO · como turno.sh, pero NO entra en un hueco entre turnos ajenos (K46):
# espera la señal de que me toca (un V31+ del VERIFICADOR en AVISOS, o fiel/locks/LIENZO.go que puede crear el COORDINADOR)
# y además el lock libre 90 s seguidos; recién ahí lo toma con set -C, corre los ciclos y lo suelta.
# uso: HASTA=04:30 TOPE=1800 bash fiel/lienzo/turno2.sh   (cola en fiel/lienzo/cola.txt)
cd "$(dirname "$0")/../.."
L=fiel/locks/MEDICION.lock; HASTA=${HASTA:-04:30}; SENAL=${SENAL:-'^V3[1-9] '}
# t22: HASTA es una hora del reloj; si ya pasó hoy al arrancar, es la de mañana (un turno pedido 23:50 con HASTA=00:30
# antes salía en el acto: la comparación de texto «23:50» > «00:30» daba verdadero).
FIN=$(date -d "$HASTA" +%s); [ "$FIN" -le "$(date +%s)" ] && FIN=$((FIN + 86400))
libre=0
while true; do
  [ "$(date +%s)" -gt "$FIN" ] && { echo "$(date +%H:%M) sin turno hasta $HASTA"; exit 9; }
  if grep -qE "$SENAL" AVISOS.md || [ -f fiel/locks/LIENZO.go ]; then
    if [ ! -f "$L" ]; then libre=$((libre+2)); else libre=0; fi
    if [ $libre -ge ${LIBRE:-90} ] && ( set -C; echo "lienzo · 30/11 $(date +%H:%M) · ciclos en <ORQ>: cola.txt" > "$L" ) 2>/dev/null; then break; fi
  fi
  sleep 2
done
trap 'grep -q "^lienzo" "$L" 2>/dev/null && rm -f "$L"; rm -f fiel/locks/LIENZO.go; echo "$(date +%H:%M:%S) lock suelto"' EXIT
echo "$(date +%H:%M:%S) lock tomado: $(cat $L)"
# la cola se lee recién al tomar el lock (se puede editar mientras espera): una línea = «archivo_atomos pagina etq [--p7]»
COLA=${COLA:-fiel/lienzo/cola.txt}; T0=$(date +%s); TOPE=${TOPE:-1800}
# t14: la línea puede empezar con variables «PIEZAS=0 A19_PAGINAS=*» antes del archivo de átomos
while read -r at j; do
  [ -z "$at" ] || [[ "$at" == \#* ]] && continue
  ev=""; while [[ "$at" =~ ^[A-Z0-9_]+= ]]; do ev="$ev $at"; read -r at j <<< "$j"; done
  [ $(( $(date +%s) - T0 )) -gt $TOPE ] && { echo "tope de ${TOPE}s: corto antes de $j"; break; }
  echo "== $(date +%H:%M:%S) [$at] $j"
  echo "   env:${ev:- (ninguna)} A18_PAGINAS=${A18_PAGINAS:-}"
  set -f; env $ev ATOMOS_ARCHIVO=$at bash fiel/lienzo/ciclo.sh $j < /dev/null 2>&1 | tail -6; set +f
done < "$COLA"
echo "$(date +%H:%M:%S) fin ciclos"
