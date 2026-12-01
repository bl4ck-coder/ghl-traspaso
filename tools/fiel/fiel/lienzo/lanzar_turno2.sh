#!/bin/bash
# LIENZO · tanda 8: relanza turno2.sh esperando SOLO fiel/locks/LIENZO.go (K53: las señales las crea el COORDINADOR).
# t15: el log va a ${LOG:-turno-t9.log} (antes pisaba turno-t8.log).
# La señal vieja «V31+ en AVISOS» lo habría hecho entrar en un hueco fuera de turno. Plazo 06:30.
cd "$(dirname "$0")/../.."
A18_PAGINAS=${A18_PAGINAS:-*} SENAL='^ZZZ-NUNCA ' HASTA=${HASTA:-06:30} TOPE=${TOPE:-1800} exec bash fiel/lienzo/turno2.sh > ${LOG:-fiel/lienzo/turno-t9.log} 2>&1
