// Datos del caso para la ruta FIEL (versión Node de comun/caso.py): nada de ids ni rutas en el código.
// Lee paginas.json de la raíz de trabajo (o FIEL_PAGINAS) y variables de entorno:
//   FIEL_RAIZ, FIEL_PAGINAS, FIEL_SCRATCH, FIEL_ORQ, FIEL_ORQ_LIENZO,
//   GHL_LOCATION_ID (pisa «location_id»), GHL_SITE_ID (pisa «site_id», el funnelId del sitio),
//   GHL_APP (pisa «app»: dominio de la app, p. ej. el de tu marca blanca), CDP_URL (Chromium con sesión).
const fs = require('node:fs'), path = require('node:path'), os = require('node:os');

const RAIZ = process.env.FIEL_RAIZ || path.resolve(__dirname, '..');
const ARCHIVO_CFG = process.env.FIEL_PAGINAS || path.join(RAIZ, 'paginas.json');
const CFG = fs.existsSync(ARCHIVO_CFG) ? JSON.parse(fs.readFileSync(ARCHIVO_CFG, 'utf8')) : {};
const IDS = Object.fromEntries(Object.entries(CFG.paginas || {}).map(([k, v]) => [k, v.pageId]));
const ORQ = process.env.FIEL_ORQ || CFG.orq || '';

module.exports = {
  RAIZ, ARCHIVO_CFG, CFG, IDS, ORQ,
  ORQ_LIENZO: process.env.FIEL_ORQ_LIENZO || CFG.orq_lienzo || ORQ,
  PROTEGIDAS: new Set(CFG.protegidas || []),
  LOC: process.env.GHL_LOCATION_ID || CFG.location_id || '',
  FUNNEL: process.env.GHL_SITE_ID || CFG.site_id || '',
  APP: (process.env.GHL_APP || CFG.app || 'https://app.gohighlevel.com').replace(/\/$/, ''),
  CDP: process.env.CDP_URL || 'http://127.0.0.1:9333',
  SCRATCH: process.env.FIEL_SCRATCH || path.join(os.tmpdir(), 'fiel'),
};
