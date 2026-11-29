#!/bin/bash
# Prueba de tools/chequear_repo.py contra verdad conocida (no toca el repo: trabaja sobre copias en un temporal).
#   1. la copia limpia PASA;  2. con un token falso plantado NO PASA;  3. con un enlace roto NO PASA;
#   4. con un id con forma de GHL NO PASA;  5. con un .py roto NO PASA.
# uso (desde la raíz del repo): bash tools/probar_chequear_repo.sh
set -u
R="$(cd "$(dirname "$0")/.." && (pwd -W 2>/dev/null || pwd))"   # ruta nativa: el python de Windows no entiende /c/...
T="$(cd "$(mktemp -d)" && (pwd -W 2>/dev/null || pwd))"; trap 'rm -rf "$T"' EXIT
copia() { rm -rf "$T/$1"; mkdir -p "$T/$1"; (cd "$R" && git ls-files --cached --others --exclude-standard -z | xargs -0 -I{} cp --parents "{}" "$T/$1/"); }
corre() { PYTHONUTF8=1 python "$R/tools/chequear_repo.py" --raiz "$T/$1" > "$T/$1.log" 2>&1; echo $?; }
fallas=0
esperar() {  # nombre, código esperado (0 pasa / 1 no pasa), categoría que tiene que aparecer
  local rc; rc=$(corre "$1")
  if [ "$rc" = "$2" ] && { [ -z "${3:-}" ] || grep -q "$3" "$T/$1.log"; }; then echo "OK   $1 (sale $rc${3:+, «$3»})"
  else echo "MAL  $1 (sale $rc, esperaba $2${3:+ con «$3»})"; tail -12 "$T/$1.log"; fallas=$((fallas+1)); fi
}
copia limpia;  esperar limpia 0
copia token;   printf 'const t = "%s%s.%s";\n' 'eyJhbGciOiJIUzI1' 'NiJ9xyzxyzxyz' 'abcdefghijk' >> "$T/token/tools/fiel/comun/caso.cjs"; esperar token 1 'jwt'
copia enlace;  printf '\nVer [la guía](references/no-existe.md) y `tools/fiel/fiel/compilar/no-existe.py`.\n' >> "$T/enlace/SKILL.md"; esperar enlace 1 'no-existe'
copia id;      printf '# pagina %s%s\n' 'AbCdEfGhIj' 'K1m2N3p4Q5' >> "$T/id/tools/fiel/fiel/compilar/reglas.py"; esperar id 1 'id-ghl'
copia sintaxis; printf 'def roto(:\n' >> "$T/sintaxis/tools/fiel/comun/caso.py"; esperar sintaxis 1 'caso.py'
echo "RESULTADO: $([ $fallas = 0 ] && echo 'la prueba pasa (5/5)' || echo "$fallas casos mal")"
exit $fallas
