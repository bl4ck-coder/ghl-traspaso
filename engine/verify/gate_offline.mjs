/**
 * Complete Offline Verification Gate (O1-O5) for ghl-traspaso v2.
 * Blocks any API upload if any structural, TipTap, CSS-boundary, or Save-Drift check fails.
 */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import * as csstree from 'css-tree';
import { canon, componentFor, isFixedPoint, simulateDestructiveEdits } from '../tiptap/canon.mjs';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const LOCK = JSON.parse(fs.readFileSync(path.resolve(__dirname, '../../catalog/bundle.lock.json'), 'utf8'));

const TEXT_TAGS = new Set(['c-heading', 'c-sub-heading', 'c-paragraph', 'c-bullet-list', 'c-rich-text']);
const FORBIDDEN_TEXT_HTML_TAGS = /<(?:div|svg|nav|details|summary|small|input|table|button|iframe|script|form)\b/i;
const FORBIDDEN_INTERIOR_ATTRS = /\b(?:id|data-(?!graphic|dtr-token|type|id|label)|aria-[a-z-]+)\s*=/i;

/** O1 — Tree integrity & complete GHL presence contract (prevents HTTP 500 & infinite spinner). */
export function gateO1Schema(pageData) {
  const errors = [];
  for (const k of LOCK.requiredRootKeys) {
    if (!(k in (pageData || {}))) errors.push(`Missing root key: ${k}`);
  }
  const gen = pageData?.general?.general;
  if (!Array.isArray(gen?.fontsToLoad)) errors.push('Missing general.general.fontsToLoad array (HTTP 500 risk)');
  if (!Array.isArray(gen?.colors)) errors.push('Missing general.general.colors array (HTTP 500 risk)');
  const set = pageData?.settings?.settings;
  if (!set?.background?.backgroundColor?.value) {
    errors.push('Missing settings.settings.background.backgroundColor.value (infinite editor spinner / Save crash risk)');
  }
  const typo = set?.typography;
  if (!typo?.fonts?.headlineFont?.id || typeof typo?.fonts?.headlineFont?.value?.text !== 'string') {
    errors.push('settings.settings.typography.fonts.headlineFont must have { id, text, value: { text, value } } (Save crash risk)');
  }
  if (!typo?.fonts?.contentFont?.id || typeof typo?.fonts?.contentFont?.value?.text !== 'string') {
    errors.push('settings.settings.typography.fonts.contentFont must have { id, text, value: { text, value } } (Save crash risk)');
  }
  if (!typo?.colors?.textColor?.value?.value || !typo?.colors?.linkColor?.value?.value) {
    errors.push('settings.settings.typography.colors.{textColor,linkColor}.value.value required (Save rootVars crash risk)');
  }
  if (!Array.isArray(set?.percentWidth) || !Array.isArray(set?.offsetColor) || !Array.isArray(set?.progressBarSize)) {
    errors.push('settings.settings.{percentWidth,offsetColor,progressBarSize} must be arrays');
  }

  const customCss = gen?.pageStyles || '';
  if (typeof pageData?.pageStyles !== 'string' || !pageData.pageStyles.endsWith(customCss)) {
    errors.push('pageData.pageStyles is out of sync with general.general.pageStyles');
  }
  if (/@import\b/i.test(pageData?.pageStyles || '')) {
    errors.push('@import found in pageStyles (use fontsToLoad / customFonts)');
  }

  const seenIds = new Set();
  for (const sec of pageData?.sections || []) {
    const md = sec.metaData;
    if (!md?.id) {
      errors.push('Section missing metaData.id');
      continue;
    }
    if (seenIds.has(md.id)) errors.push(`Duplicate id: ${md.id}`);
    seenIds.add(md.id);
    if (md.extra?.nodeId !== undefined) errors.push(`Container ${md.id} must NOT carry extra.nodeId`);
    if (typeof md.extra?.sticky?.value !== 'string') errors.push(`Section ${md.id} extra.sticky.value must be a string (e.g. "noneSticky")`);
    if (!Array.isArray(md.extra?.elementScreenshot?.value)) errors.push(`Section ${md.id} extra.elementScreenshot.value must be an Array`);
    if (!sec.general?.rootVars || Array.isArray(sec.general.rootVars) || typeof sec.general.rootVars !== 'object') {
      errors.push(`Section ${md.id} general.rootVars must be an Object (not Array)`);
    }

    const elMap = new Map();
    for (const el of sec.elements || []) {
      if (!el?.id) {
        errors.push(`Element missing id in ${md.id}`);
        continue;
      }
      if (seenIds.has(el.id)) errors.push(`Duplicate id: ${el.id}`);
      seenIds.add(el.id);
      elMap.set(el.id, el);

      // Required extra props check against bundle.lock.json
      const req = LOCK.requiredExtraProps[el.tagName];
      if (req) {
        for (const prop of req) {
          if (!(prop in (el.extra || {}))) {
            errors.push(`${el.id} (${el.tagName}) missing required extra.${prop}`);
          }
        }
      }
      if (el.type === 'element') {
        if (el.extra?.nodeId !== 'c' + el.id) {
          errors.push(`Leaf ${el.id} must have extra.nodeId === "c${el.id}"`);
        }
      } else if (el.extra?.nodeId !== undefined) {
        errors.push(`Container ${el.id} (${el.type}) must NOT carry extra.nodeId`);
      }

      if (el.tagName === 'c-column') {
        if (!el.extra?.bgImage || typeof el.extra.bgImage !== 'object') {
          errors.push(`Column ${el.id} missing object extra.bgImage (HTTP 500 risk)`);
        }
      }
      if (el.tagName === 'c-bullet-list' && !el.id.includes('bulletList')) {
        errors.push(`Bullet list ${el.id} must include camelCase "bulletList" in id`);
      }
      if (el.styles?.inlineColors && !Array.isArray(el.styles.inlineColors.value)) {
        errors.push(`${el.id} styles.inlineColors.value must be an Array (Save crash risk)`);
      }
      // Check customClass for banned R5 atoms
      const clsList = el.extra?.customClass?.value || [];
      if (clsList.includes('fz-atomo')) {
        errors.push(`Forbidden legacy fz-atomo class on ${el.id}`);
      }
    }

    // Verify child links resolve (no dangling references)
    for (const cid of md.child || []) {
      if (!elMap.has(cid)) errors.push(`Section ${md.id} references missing child ${cid}`);
    }
    for (const el of sec.elements || []) {
      for (const cid of el.child || []) {
        if (!elMap.has(cid)) errors.push(`Node ${el.id} references missing child ${cid}`);
      }
    }
  }
  return { gate: 'O1', ok: errors.length === 0, errors };
}

/** O2 — Text coverage census & clean decorative code blocks (zero hidden text in custom-code). */
export function gateO2Census(pageData, sourceCensus = null) {
  const errors = [];
  const warnings = [];
  const emittedTexts = [];

  for (const sec of pageData?.sections || []) {
    for (const el of sec.elements || []) {
      if (el.tagName === 'c-custom-code') {
        const raw = el.extra?.customCode?.value?.rawCustomCode || '';
        const noScript = raw.replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, '').replace(/<style\b[^>]*>[\s\S]*?<\/style>/gi, '');
        const txt = noScript.replace(/<[^>]+>/g, '').trim();
        if (txt) {
          errors.push(`c-custom-code ${el.id} contains non-editable visible text: "${txt.slice(0, 50)}"`);
        }
      }
      if (el.tagName === 'c-svg') {
        const code = el.extra?.svgProperties?.value?.svgCode || '';
        if (/<script\b|\son[a-z]+\s*=|<foreignObject\b/i.test(code)) {
          errors.push(`Unsanitized SVG in ${el.id}`);
        }
      }
      if (TEXT_TAGS.has(el.tagName)) {
        const txt = String(el.extra?.text?.value || '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
        if (txt) emittedTexts.push(txt);
      } else if (el.tagName === 'c-button') {
        if (el.extra?.text?.value) emittedTexts.push(String(el.extra.text.value).trim());
        if (el.extra?.subText?.value) emittedTexts.push(String(el.extra.subText.value).trim());
      } else if (el.tagName === 'c-faq') {
        for (const item of el.extra?.faqList?.value || []) {
          const h = String(item.heading || '').replace(/<[^>]+>/g, ' ').trim();
          const t = String(item.text || '').replace(/<[^>]+>/g, ' ').trim();
          if (h) emittedTexts.push(h);
          if (t) emittedTexts.push(t);
        }
      }
    }
  }

  let coverage = 1;
  const missing = [];
  let formControlUnits = 0;
  if (Array.isArray(sourceCensus) && sourceCensus.length) {
    const corpus = emittedTexts.join(' ').toLowerCase().replace(/\s+/g, ' ');
    const pageUnits = sourceCensus.filter((item) => item.source !== 'form-control');
    formControlUnits = sourceCensus.length - pageUnits.length;
    let matched = 0;
    for (const item of pageUnits) {
      const needle = String(item.text || '').toLowerCase().replace(/\s+/g, ' ').trim();
      if (!needle) continue;
      if (corpus.includes(needle)) {
        matched++;
      } else {
        missing.push(item.text);
      }
    }
    coverage = pageUnits.length ? matched / pageUnits.length : 1;
    if (missing.length) {
      warnings.push(`Census coverage ${(coverage * 100).toFixed(1)}% (${missing.length} unmatched units; e.g. "${missing[0].slice(0, 40)}")`);
    }
  }
  return { gate: 'O2', ok: errors.length === 0, errors, warnings, emittedCount: emittedTexts.length, coverage, formControlUnits };
}

/** O3 — Real TipTap/ProseMirror fixed-point & destructive edit stress test on 100% of text nodes. */
export function gateO3TipTap(pageData) {
  const errors = [];
  let h1Total = 0;
  let checkedNodes = 0;

  for (const sec of pageData?.sections || []) {
    for (const el of sec.elements || []) {
      if (!TEXT_TAGS.has(el.tagName)) continue;
      checkedNodes++;
      const html = String(el.extra?.text?.value || '');
      const comp = componentFor(el);

      if (FORBIDDEN_TEXT_HTML_TAGS.test(html)) {
        errors.push(`${el.id} (${el.tagName}) contains forbidden non-TipTap HTML tag`);
      }
      if (FORBIDDEN_INTERIOR_ATTRS.test(html)) {
        errors.push(`${el.id} (${el.tagName}) contains forbidden interior id/data-*/aria-* attribute`);
      }
      if (/\bclass\s*=\s*"(?!list-disc")[^"]+"/i.test(html)) {
        errors.push(`${el.id} (${el.tagName}) contains custom class inside TipTap HTML`);
      }
      if (/style\s*=\s*"[^"]*text-align/i.test(html)) {
        errors.push(`${el.id} (${el.tagName}) contains inline text-align (stripped by editorType=simple)`);
      }
      if (el.tagName !== 'c-heading' && /<h1\b/i.test(html)) {
        errors.push(`${el.id} (${el.tagName}) must not contain <h1> (reserve <h1> for unique c-heading)`);
      }
      h1Total += (html.match(/<h1\b/gi) || []).length;

      // Real TipTap fixed-point check
      const fp = isFixedPoint(html, comp);
      if (!fp.ok) {
        errors.push(`${el.id} (${el.tagName}) is NOT TipTap fixed-point:\n  in : ${fp.input.slice(0, 120)}\n  out: ${fp.output.slice(0, 120)}`);
      }

      // Real ProseMirror destructive edit stress check
      const sim = simulateDestructiveEdits(html, el);
      for (const r of sim) {
        if (!r.idempotent) errors.push(`${el.id} failed edit idempotency on case=${r.case}`);
        if (r.unsolicitedH1) errors.push(`${el.id} (${el.tagName}) created unsolicited <h1> on Ctrl+A case=${r.case}`);
        if (!r.textPreserved) errors.push(`${el.id} lost typed text on case=${r.case}`);
      }
    }
  }

  if (h1Total > 1) errors.push(`Multiple <h1> elements detected (${h1Total}; must be <= 1)`);
  return { gate: 'O3', ok: errors.length === 0, errors, checkedNodes, h1Total };
}

/** O4 — CSS AST interior-independence & desktop-first @media/@container mirror check. */
export function gateO4Css(pageData) {
  const errors = [];
  const warnings = [];
  const css = String(pageData?.general?.general?.pageStyles || '');
  const bytes = Buffer.byteLength(css, 'utf8');
  if (bytes > 60 * 1024) {
    warnings.push(`pageStyles is ${(bytes / 1024).toFixed(1)} KB (> 60 KB advisory target)`);
  }

  let mediaMaxWidths = [];
  let containerMaxWidths = [];

  try {
    const ast = csstree.parse(css, { parseAtrulePrelude: false, parseValue: false });
    csstree.walk(ast, {
      visit: 'Atrule',
      enter(node) {
        const name = node.name.toLowerCase();
        const prelude = node.prelude ? csstree.generate(node.prelude) : '';
        if (name === 'media') {
          if (/min-width\s*:/i.test(prelude)) {
            errors.push(`Forbidden @media (min-width) width rule (leaks 1920px editor iframe into 810/390): @media ${prelude}`);
          }
          const m = prelude.match(/max-width\s*:\s*(\d+)px/i);
          if (m) mediaMaxWidths.push(Number(m[1]));
        }
        if (name === 'container') {
          const m = prelude.match(/max-width\s*:\s*(\d+)px/i);
          if (m) containerMaxWidths.push(Number(m[1]));
        }
      },
    });
    csstree.walk(ast, {
      visit: 'Rule',
      enter(node) {
        const sel = csstree.generate(node.prelude);
        if (/\.fz-atomo\b/.test(sel)) {
          errors.push(`Forbidden legacy .fz-atomo selector: ${sel}`);
        }
        if (/\.tiptap\s*>\s*(?:p|ul|ol|li|h[1-6]|div|a)\b|\.(?:text-output)\s*>.*:nth-/i.test(sel)) {
          errors.push(`Forbidden positional interior TipTap selector: ${sel}`);
        }
      },
    });
  } catch (err) {
    errors.push(`CSS parse error: ${err.message}`);
  }

  const mSet = [...new Set(mediaMaxWidths)].sort((a, b) => a - b);
  const cSet = [...new Set(containerMaxWidths)].sort((a, b) => a - b);
  if (JSON.stringify(mSet) !== JSON.stringify(cSet)) {
    errors.push(`@media max-width breakpoints [${mSet}] do not mirror @container gt-canvas [${cSet}] 1:1`);
  }
  return { gate: 'O4', ok: errors.length === 0, errors, warnings, bytes };
}

/** O5 — Advisory offline Builder Save Drift projection (validated differentially in live L2). */
export function gateO5SaveDrift(pageData) {
  const errors = [];
  const warnings = [];
  const colorSet = new Set((pageData?.general?.general?.colors || []).map((c) => c.label));
  const fontsLoaded = new Set((pageData?.general?.general?.fontsToLoad || []).map((f) => f.toLowerCase()));

  for (const sec of pageData?.sections || []) {
    for (const el of sec.elements || []) {
      if (['c-button', 'c-image'].includes(el.tagName)) {
        const sr = el.styles?.borderRadius?.value;
        const cr = el.class?.borderRadius?.value;
        if (sr !== undefined && sr !== '' && cr && cr !== `radius${Math.round(Number(sr))}`) {
          errors.push(`Save drift risk on ${el.id}: styles.borderRadius=${sr}px != class.borderRadius=${cr}`);
        }
      }
      const bg = el.styles?.backgroundColor?.value || '';
      const vm = bg.match(/^var\(--([a-z0-9-]+)\)$/i);
      if (vm && !colorSet.has(vm[1])) {
        errors.push(`Unregistered color var ${bg} on ${el.id} (missing from general.colors)`);
      }
    }
  }
  const hl = pageData?.settings?.settings?.typography?.fonts?.headlineFont?.value?.text || '';
  const ct = pageData?.settings?.settings?.typography?.fonts?.contentFont?.value?.text || '';
  if (hl && !hl.startsWith('customhl-') && !fontsLoaded.has(hl.toLowerCase())) {
    warnings.push(`headlineFont "${hl}" not in general.general.fontsToLoad`);
  }
  if (ct && !ct.startsWith('customhl-') && !fontsLoaded.has(ct.toLowerCase())) {
    warnings.push(`contentFont "${ct}" not in general.general.fontsToLoad`);
  }
  return { gate: 'O5', ok: errors.length === 0, errors, warnings };
}

/** Runs all offline gates O1-O5 and returns a unified pass/fail report. */
export function runOfflineGates(pageData, sourceCensus = null) {
  const gates = [
    gateO1Schema(pageData),
    gateO2Census(pageData, sourceCensus),
    gateO3TipTap(pageData),
    gateO4Css(pageData),
    gateO5SaveDrift(pageData),
  ];
  const ok = gates.every((g) => g.ok);
  return { ok, gates };
}
