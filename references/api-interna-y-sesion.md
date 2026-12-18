# API interna del editor, sesión Chrome flexible y límites de ToS

## 1. Advertencia de ToS y consentimiento explícito por proyecto
GoHighLevel no ofrece a diciembre de 2026 una API pública ni un importador JSON oficial para el árbol del Page Builder. Escribir `pageData` mediante la API interna del editor (`POST /funnels/builder/autosave/{pageId}`) reutilizando la sesión autenticada del navegador **contraviene los Términos de Servicio** de la plataforma (cláusulas de ingeniería inversa y automatización/robots; una subcuenta de prueba no aísla el riesgo a nivel de cuenta de plataforma).

Por ello, `engine/transport/ghl_client.mjs` exige antes de cualquier escritura:
1. Archivo local **fuera del repositorio** (`.tos-accepted.json`, en `.gitignore`) con aceptación explícita del dueño de la cuenta (`accepted: true`, `acceptedBy`, `whiteLabelHost`, `locationId`, `funnelId`).
2. Verificación de coincidencia de host de marca blanca, `locationId`, `funnelId` y `pageId` fuera de la lista de denegación dura (páginas y sitios en vivo protegidos).
3. Verificación de que **no haya una pestaña del editor abierta sobre esa misma página** (el autosave del editor sobreescribe lo enviado por API).
4. Backup previo **fuera del repositorio** con hash SHA-256 anti-concurrencia.
5. **Ausencia total de método de publicación en el cliente (`NEVER_PUBLISH` por construcción):** solo se permiten operaciones `pageType: "draft"`.

## 2. Endpoints permitidos y lectura honesta
- **Borradores de página:**
  - `GET /funnels/page/{pageId}?locationId={locationId}` → devuelve `pageVersion`, `versionHistory` (para preservar `schemaMarkupId` del registro más reciente por fecha) y `pageDataDownloadUrl`.
  - `GET <pageDataDownloadUrl>?c=<timestamp>` → **fuente real de lectura de `pageData`** (no usar `/funnels/builder/page/data?pageId=`). Releer con backoff breve tras cada escritura.
  - `POST /funnels/builder/autosave/{pageId}` → requiere `{ funnelId, pageData, pageVersion: v + 1, pageType: "draft", manualSave: true, schemaMarkupId?, integrations }` con cabeceras `token-id`, `version: "2021-07-28"`, `channel: "APP"`, `source: "WEB_USER"`.
  - `POST /funnels/funnel/create-step` → crear un paso borrador en blanco.
  - `POST /funnels/funnel/funnel-page/{pageId}` → metadatos SEO (verificar siempre contra el HTML real de preview, no solo contra la respuesta del `GET`).
- **Activos de cuenta (requieren manifiesto `sha256`):**
  - `POST /medias/upload-file?locationId={locationId}` (Media Library).
  - `GET /funnels/custom-fonts` (fuentes personalizadas `customhl-<id>-<name>`).

## 3. Transporte de sesión flexible (sin puerto fijo)
- El token de Firebase se lee en memoria desde IndexedDB (`firebaseLocalStorageDb` → `stsTokenManager.accessToken`) dentro de la pestaña autenticada; **jamás se imprime ni se escribe en disco**.
- Compatible con cualquier conexión CDP configurable (`GHL_CDP_URL` / `--cdp-url`) o ejecución directa vía `browse` MCP en la pestaña abierta de Chrome.
- `scrubShareableReport()` depura JWTs, URLs firmadas (`pageDataDownloadUrl`) e IDs reales de 20 caracteres antes de generar informes compartibles.
- URL directa del Page Builder en marcas blancas: `https://<host>/location/<locationId>/page-builder/<pageId>?source=website`.
