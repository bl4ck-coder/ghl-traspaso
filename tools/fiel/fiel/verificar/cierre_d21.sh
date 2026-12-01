#!/bin/bash
# VERIFICADOR · R5b · cierre D21 de UNA página «P6/P7 listo», con MEDICION.lock (set -C, espera su turno):
#  (1) fiel_editor.cjs: P6-editable (edición reversible H1+párrafo, restauración exacta por API) + P7 (Guardar del editor)
#  (2) fiel.py completo sobre la preview DESPUÉS de ese Guardar: P1–P5, P8 a 1920/768/390 (P7 parte 2; P4 con c284)
#  (3) P4 con muestrear_r4.py sha 40fec744 (M12, hover/foco), MU_REINTENTOS=0, a 1920 y 390
#  (4) lienzo final para P6-plano/P6-scroll (editor_rasgos.cjs, solo lectura) → suelta el lock → juicio P6-plano sin lock
#  t16 (D28): (4b) si la página tiene preguntas: sonda del editor (editor_faq.cjs sonda: clic → editable y cursor adentro,
#      juicio resumen_sonda.py) antes de soltar el lock; (5) control SEO de la preview (seo_faq.py: un solo H1, JSON-LD =
#      texto visible) sin lock. P6-plano juzga las preguntas contra la preview ABIERTA si el lienzo las muestra abiertas.
# uso (desde la raíz de trabajo, tools/fiel/): bash fiel/verificar/cierre_d21.sh <pagina> <pageId>     log: fiel/verificar/<pagina>/cierre-<fecha>/cierre.log
cd "$(dirname "$0")/../.."
export PYTHONUTF8=1 TAB_NAME=hermes-ver
p=$1; pid=$2; D=fiel/verificar/$p/cierre-$(date +%Y%m%d-%H%M%S); mkdir -p $D; LOG=$D/cierre.log
L=fiel/locks/MEDICION.lock
if [ "${SIN_LOCK:-0}" != 1 ]; then  # SIN_LOCK=1: el lock lo tiene el que llama (cierre_varias.sh)
until ( set -C; echo "verificador · $(date '+%d/%m %H:%M') · pid $$ · cierre D21 $p (editor P6/P7 + preview 3 anchos + P4 r4 + lienzo, ~25 min)" > $L ) 2>/dev/null; do sleep 4; done
# suelta SOLO su propio lock (pid $$): el 30/11 04:16 un trap que borraba «cualquier lock de verificador» soltó el de otra tanda mía
fi
trap 'grep -q "pid $$ ·" $L 2>/dev/null && rm -f $L' EXIT
echo "$(date +%H:%M:%S) lock tomado · $p $pid" >> $LOG
echo "$(date +%H:%M:%S) (1) editor P6-editable/P7" >> $LOG
timeout 900 node fiel/verificar/fiel_editor.cjs $p $D/editor >> $LOG 2>&1; echo "rc=$?" >> $LOG
echo "$(date +%H:%M:%S) (2) preview completa tras el Guardar del editor" >> $LOG
FV_PUERTO=18921 timeout 1500 uv run -q --with playwright --with pillow --with numpy python fiel/verificar/fiel.py $p >> $LOG 2>&1; echo "rc=$?" >> $LOG
for a in 1920 390; do
  echo "$(date +%H:%M:%S) (3) P4 muestrear_r4 $a" >> $LOG
  MU_REINTENTOS=0 timeout 480 uv run -q --with playwright --with pillow --with numpy python fiel/movimiento/muestrear_r4.py $p --anchos $a --ghl $pid > $D/p4r4-$a.log 2>&1; echo "rc=$? $(tail -3 $D/p4r4-$a.log | tr '\n' ' ')" >> $LOG
done
echo "$(date +%H:%M:%S) (4) lienzo final (rasgos + scroll)" >> $LOG
timeout 300 node fiel/verificar/editor_rasgos.cjs rasgos $pid $D/p6 >> $LOG 2>&1
if grep -q 'section-preguntas' $D/p6/rasgos-editor.json 2>/dev/null; then
  echo "$(date +%H:%M:%S) (4b) preguntas en el editor (clic → editable y cursor adentro)" >> $LOG
  timeout 400 node fiel/verificar/editor_faq.cjs sonda $pid $D/faq-editor.json >> $LOG 2>&1; echo "rc=$?" >> $LOG
  python fiel/r5/editables/resumen_sonda.py $D/faq-editor.json > $D/faq-editor.txt 2>&1; echo "FAQ-editor rc=$? $(head -1 $D/faq-editor.txt)" >> $LOG
fi
[ "${SIN_LOCK:-0}" != 1 ] && grep -q "pid $$ ·" $L && rm -f $L; trap - EXIT; echo "$(date +%H:%M:%S) lock suelto; juicio P6-plano" >> $LOG
timeout 500 uv run -q --with playwright python fiel/verificar/p6_plano.py $pid $D/p6 --remedir > /dev/null 2>&1
head -1 $D/p6/p6-plano.txt >> $LOG
echo "$(date +%H:%M:%S) (5) SEO de la preview (un H1, JSON-LD = visible)" >> $LOG
timeout 200 uv run -q --with playwright python fiel/verificar/seo_faq.py $pid $D/seo.json $p >> $LOG 2>&1; echo "SEO rc=$?" >> $LOG
echo "$(date +%H:%M:%S) FIN cierre $p" >> $LOG
