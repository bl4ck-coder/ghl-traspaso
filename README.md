# ghl-traspaso

Skill + herramientas para pasar páginas hechas con IA/código a GoHighLevel (GHL, también en marcas blancas como BizurAI) con sus elementos nativos, de forma que el cliente pueda editar textos y colores sin código.

## Qué hay
- `SKILL.md`, `references/`, `scripts/`, `templates/`: la skill `gohighlevel-pages` (en inglés, como la cargan los agentes). Rutas de traspaso, hechos del builder con su nivel (oficial / reportado / probado), reglas SEO, reglas del equipo (reunión del 25/11) y la ruta FIEL (página idéntica a la fuente, con animaciones, en preview y editor).
  - `references/compilador-fiel.md`: el compilador FIEL (fuente HTML/CSS → pageData nativo, CSS de la fuente portado entero, CSS del lienzo del editor).
  - `references/parallel-migration.md`: cómo repartir un lote entre roles/agentes y las puertas de aceptación P1–P8.
  - `references/internal-api.md`, `references/builder-facts.md`, `references/forma-ghl.md`, `references/activos-ghl.md`, `references/ask-ai-prompts.md`, `references/community-repos.md`.
  - [Caso ADICIO · Ronda 4](references/casos/adicio/fiel-ronda-4.md): resultados por borrador, causas comprobadas, arreglos probados en páginas de prueba y pendientes de preview, animaciones y editor. Lo propio de cada cliente va en `references/casos/<cliente>/`; lo general, en la skill.
- `tools/fiel/`: herramientas de la ruta FIEL (compilador, runtime/isla de movimiento, verificador P1–P8, muestreador de movimiento, lienzo del editor, activos, comunes). Ver [tools/fiel/README.md](tools/fiel/README.md).
- `tools/ghl-api/`: el pipeline anterior por API interna (armado sección por sección de la primera home). Queda de referencia; la ruta vigente es `tools/fiel/`.
- `tools/inventario/`: lectores de solo lectura para inventariar una subcuenta.
- `tools/chequear_repo.py`: chequeo obligatorio antes de cada push (abajo). `tools/probar_chequear_repo.sh` prueba que ese chequeo falla cuando tiene que fallar.

Donde la skill dice `<expediente local>/…` habla de la carpeta de trabajo del caso en la máquina de quien lo hizo (capturas, informes, briefs). No está en el repo y no hace falta para usar la skill.

## Cómo se usa
1. Copiá `SKILL.md`, `references/`, `scripts/` y `templates/` a la carpeta de skills de tu agente como `gohighlevel-pages/`. El agente la carga cuando el pedido es «una página que tiene que quedar editable en GHL».
2. Abrí un Chromium con `--remote-debugging-port=9333` y un perfil propio, y logueate vos en GHL ahí. Los scripts usan esa pestaña (variable `CDP_URL` si usás otro puerto). Nunca se pasan contraseñas por chat ni se guardan tokens en archivos.
3. Para la ruta FIEL seguí [tools/fiel/README.md](tools/fiel/README.md): los ids de tu subcuenta van en `paginas.json` dentro de `tools/fiel/` (copia de `tools/fiel/paginas.ejemplo.json`, ignorado por git). En el código y en la skill los ids son placeholders (`LOCATION_ID`, `PAGE_ID`, `FORM_ID`, `ORQ_PAGE_ID`).
4. Nunca se publica solo: los scripts guardan borradores. Publicar, activar workflows o mandar mensajes de prueba necesita una autorización aparte.

## Antes de cada push
```bash
python tools/chequear_repo.py --ids <archivos locales con los ids reales del caso>   # tiene que decir «RESULTADO: PASA»
bash tools/probar_chequear_repo.sh                                                 # 5/5
```
El chequeo busca tokens (JWT, `Bearer`, `pit-`, `sk-`), cookies, mails, teléfonos, rutas personales e ids con forma de GHL; compila cada `.py`, corre `node --check` en cada `.js/.cjs` y `bash -n` en cada `.sh`; verifica que exista cada ruta que nombran `SKILL.md`, este README y las references; y corre `scripts/revisar_forma_ghl.py`.

## ADVERTENCIA: términos de servicio de GHL
`tools/fiel/` y `tools/ghl-api/` escriben páginas con la **API interna del editor** (el token de la sesión del navegador), no con la API oficial, y manejan el builder con un navegador automatizado. Las dos cosas van contra los términos de GHL (texto citado en `references/builder-facts.md`; términos de junio 2026, releídos el 24/11):

- Exhibit A «Code of Conduct»: prohíbe usar «any robot, spider or other automatic device, process or means to access the Platform for any purpose, including monitoring or copying». Esta cubre cualquier automatización del builder, sea de quien sea el contenido.
- Obligación del cliente (ix): prohíbe la ingeniería inversa de «the … underlying structure». Esta es discutible para el JSON del editor; la anterior no.

La sanción es «suspend or terminate your **Platform Account**», o sea la cuenta de agencia entera con todas sus subcuentas: una subcuenta de prueba no aísla el riesgo. Usalas solo con el OK explícito del dueño de la cuenta, que acepta ese riesgo. No se incluye ningún token, cookie ni sesión; no los subas.
