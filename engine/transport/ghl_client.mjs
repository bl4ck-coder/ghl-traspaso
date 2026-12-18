/**
 * Safe Draft-Only GHL Internal Editor Transport (v2).
 *
 * Security & safety invariants enforced in code:
 *  - NO publish endpoint exists in this client (NEVER_PUBLISH by construction).
 *  - Mandatory preflight before any write:
 *      (1) Out-of-repo ToS acceptance file present & matching project/host/location/funnel.
 *      (2) Target pageId and funnelId not in deny-list.
 *      (3) Target backup saved outside repo + SHA-256 hash recorded.
 *  - Configurable CDP URL (GHL_CDP_URL / --cdp-url) — zero hardcoded port.
 *  - Firebase token lives strictly in browser memory (never printed or written to disk).
 *  - Signed download URLs and 20-char GHL IDs scrubbed from shareable reports.
 */
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

export const ALLOWED_ENDPOINTS = Object.freeze({
  draftReadMeta: 'GET /funnels/page/{pageId}',
  draftAutosave: 'POST /funnels/builder/autosave/{pageId}',
  draftCreateStep: 'POST /funnels/funnel/create-step',
  draftUpdateMeta: 'POST /funnels/funnel/funnel-page/{pageId}',
  accountCustomFonts: 'GET /funnels/custom-fonts',
  accountMediaUpload: 'POST /medias/upload-file',
});

export function scrubShareableReport(text) {
  return String(text || '')
    .replace(/eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}\.?[A-Za-z0-9_-]*/g, '<REDACTED_JWT>')
    .replace(/https?:\/\/[^\s"'<>]*pageDataDownload[^\s"'<>]*/gi, '<REDACTED_SIGNED_URL>')
    .replace(/(?<![A-Za-z0-9_-])(?=[A-Za-z0-9]*\d)(?=[A-Za-z0-9]*[A-Z])(?=[A-Za-z0-9]*[a-z])[A-Za-z0-9]{20}(?![A-Za-z0-9_-])/g, '<GHL_ID>');
}

export function validatePreflight({
  tosFilePath,
  repoRoot,
  backupDir,
  host,
  locationId,
  funnelId,
  pageId,
  denyPageIds = [],
  denyFunnelIds = [],
  editorOpenOnPage = false,
}) {
  const errors = [];
  if (!tosFilePath || !fs.existsSync(tosFilePath)) {
    errors.push('Missing explicit out-of-repo ToS acceptance file (.tos-accepted.json).');
  } else {
    try {
      const tos = JSON.parse(fs.readFileSync(tosFilePath, 'utf8'));
      if (!tos.accepted || !tos.acceptedBy) errors.push('ToS file missing accepted=true and acceptedBy.');
      if (tos.whiteLabelHost && host && tos.whiteLabelHost !== host) {
        errors.push(`Host mismatch: expected ${tos.whiteLabelHost}, got ${host}.`);
      }
      if (tos.locationId && locationId && tos.locationId !== locationId) {
        errors.push('LocationId mismatch against authorized project ToS.');
      }
      if (tos.funnelId && funnelId && tos.funnelId !== funnelId) {
        errors.push('FunnelId mismatch against authorized project ToS.');
      }
    } catch (e) {
      errors.push(`Invalid ToS acceptance JSON: ${e.message}`);
    }
  }

  if (repoRoot && backupDir) {
    const rel = path.relative(path.resolve(repoRoot), path.resolve(backupDir));
    if (rel && !rel.startsWith('..') && !path.isAbsolute(rel)) {
      errors.push('Backup directory MUST live outside the git repository.');
    }
  }
  if (!pageId) errors.push('Missing target pageId.');
  if (denyPageIds.includes(pageId)) errors.push('Target pageId is in hard deny-list (PROTEGIDAS).');
  if (funnelId && denyFunnelIds.includes(funnelId)) errors.push('Target funnelId is in hard deny-list (live site protected).');
  if (editorOpenOnPage) errors.push('Close the builder tab on this page before API autosave to avoid overwrite.');

  return { ok: errors.length === 0, errors };
}

export function saveBackupSnapshot(backupDir, pageId, payload) {
  fs.mkdirSync(backupDir, { recursive: true });
  const raw = JSON.stringify(payload, null, 2);
  const sha256 = crypto.createHash('sha256').update(raw).digest('hex');
  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  const filePath = path.join(backupDir, `backup-${pageId}-${stamp}.json`);
  fs.writeFileSync(filePath, raw, 'utf8');
  return { filePath, sha256, bytes: Buffer.byteLength(raw, 'utf8') };
}

/**
 * Generates an in-page JS snippet for browse MCP / CDP execution that reads or saves
 * a draft safely without ever exposing the Firebase token outside page memory.
 */
export function buildBrowserAutosaveSnippet({ locationId, funnelId, pageId }) {
  return `async (pageDataObj) => {
    const getToken = () => new Promise((resolve, reject) => {
      const req = indexedDB.open('firebaseLocalStorageDb');
      req.onerror = () => reject(req.error);
      req.onsuccess = () => {
        const tx = req.result.transaction('firebaseLocalStorage', 'readonly');
        const g = tx.objectStore('firebaseLocalStorage').getAll();
        g.onsuccess = () => {
          for (const item of g.result || []) {
            const t = item?.value?.stsTokenManager?.accessToken;
            if (t) return resolve(t);
          }
          reject(new Error('No Firebase accessToken in browser session'));
        };
        g.onerror = () => reject(g.error);
      };
    });
    const token = await getToken();
    const headers = {
      'content-type': 'application/json',
      'token-id': token,
      'version': '2021-07-28',
      'channel': 'APP',
      'source': 'WEB_USER'
    };
    const B = 'https://backend.leadconnectorhq.com';
    const doc = await (await fetch(B + '/funnels/page/${pageId}?locationId=${locationId}', { headers })).json();
    const page = doc.page || doc;
    const v = doc.pageVersion || page.pageVersion || 1;
    const hist = (page.versionHistory || []).filter(x => x && x.schemaMarkupId)
      .sort((a, b) => String(b.updatedAt || '').localeCompare(String(a.updatedAt || '')));
    const schemaMarkupId = hist.length ? hist[0].schemaMarkupId : undefined;
    const body = {
      funnelId: '${funnelId}',
      pageData: pageDataObj,
      pageVersion: v + 1,
      pageType: 'draft',
      manualSave: true,
      ...(schemaMarkupId ? { schemaMarkupId } : {}),
      integrations: { videoBackground: false, blogMeta: { selectedBlogCategories: [], categoryNavigationList: [] }, heading: 1, popup: false }
    };
    const r = await fetch(B + '/funnels/builder/autosave/${pageId}', {
      method: 'POST',
      headers,
      body: JSON.stringify(body)
    });
    return { status: r.status, ok: r.ok, versionBefore: v, versionAfter: v + 1 };
  }`;
}
