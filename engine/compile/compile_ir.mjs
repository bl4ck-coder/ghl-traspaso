/**
 * Deterministic PageIR -> 100% TipTap-canonical Native GHL pageData Compiler (v2).
 *
 * Guarantees:
 *  - ZERO fz-atomo blocks.
 *  - EVERY text node passes real TipTap canon(html, component) before emission.
 *  - Strictly max 1 H1 (c-heading); all H2-H6 emitted as c-sub-heading.
 *  - All CTAs, nav links, footer links, and standalone links emitted as native c-button.
 *  - Inline SVGs emitted as native c-svg (sanitized).
 *  - FAQs emitted as canonical editable pairs (Mode A default) or native c-faq (--faq-mode native).
 *  - 2-pass link/anchor resolution (scroll-to-element, go-to-funnel-step, url, tel, mailto).
 *  - Compact container-scoped pageStyles + deterministic sectionStyles (0 Save Drift).
 */
import crypto from 'node:crypto';
import {
  makeId,
  makeSection,
  makeRow,
  makeColumn,
  makeHeading,
  makeSubHeading,
  makeParagraph,
  makeBulletList,
  makeRichText,
  makeButton,
  makeImage,
  makeSvg,
  makeFaq,
  makeCustomCode,
  sanitizeSvg,
  svgToButtonIcon,
  slugifyFont,
} from '../../catalog/kinds.mjs';
import { createPageShell } from '../../catalog/page_shell.mjs';
import { canon, componentFor } from '../tiptap/canon.mjs';
import { buildBaseCss, compileSectionStyles } from './css_emit.mjs';
import { buildRuntimeFooterCode } from '../runtime/gt_runtime.js';

function rgbToHex(val) {
  if (!val || typeof val !== 'string') return '';
  const s = val.trim();
  if (/^#[0-9a-f]{3,8}$/i.test(s)) return s.toLowerCase();
  const m = s.match(/^rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)(?:\s*,\s*([\d.]+))?\s*\)$/i);
  if (!m) return s;
  const a = m[4] !== undefined ? Number(m[4]) : 1;
  if (a === 0) return 'transparent';
  if (a < 0.99) return s;
  const hex = (n) => Number(n).toString(16).padStart(2, '0');
  return `#${hex(m[1])}${hex(m[2])}${hex(m[3])}`;
}

function escapeHtml(s) {
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function resolveAssetUrl(src, assetsMap) {
  if (!src) return '';
  let clean = String(src).trim();
  const isLocalHost = /^https?:\/\/(?:127\.0\.0\.1|localhost)(?::\d+)?\//i.test(clean);
  if (isLocalHost) {
    clean = clean.replace(/^https?:\/\/(?:127\.0\.0\.1|localhost)(?::\d+)?\//i, '');
  }
  if (/^(https?:|data:image\/)/i.test(clean)) return clean;
  if (assetsMap && typeof assetsMap === 'object') {
    const norm = clean.replace(/^\.\//, '').replace(/^(\.\.\/)+/, '').replace(/^\/+/, '');
    const base = norm.split('/').pop();
    if (assetsMap[clean]) return typeof assetsMap[clean] === 'string' ? assetsMap[clean] : assetsMap[clean].url || '';
    if (assetsMap[norm]) return typeof assetsMap[norm] === 'string' ? assetsMap[norm] : assetsMap[norm].url || '';
    for (const [k, v] of Object.entries(assetsMap)) {
      if (k.endsWith('/' + norm) || norm.endsWith('/' + k) || k === norm || (base && k.endsWith('/' + base))) {
        return typeof v === 'string' ? v : v?.url || '';
      }
    }
  }
  return '';
}

function sanitizeKeyframesCss(keyframesList) {
  return (keyframesList || [])
    .map((k) => String(k || '').trim())
    .filter((k) => /^@keyframes\b/i.test(k) && !/@import\b/i.test(k))
    .join('\n');
}

/**
 * Compiles a canonical PageIR into a complete native GHL pageData object + audit certificate.
 */
export function compileIRToGhl(ir, opts = {}) {
  const faqMode = opts.faqMode || 'canonical';
  const assetsMap = opts.assetsMap || {};
  const slugMap = opts.slugMap || {};
  const customFonts = opts.customFonts || [];
  const baseDraft = opts.baseDraft || null;

  // Color registry (hex -> var(--gt-c-N))
  const hexToVar = new Map();
  const colors = [...(ir.tokens?.colors || [])];
  for (const c of colors) {
    hexToVar.set(c.value.toLowerCase(), `var(--${c.label})`);
  }
  const colorRef = (raw, fallback = 'var(--text-color)') => {
    const h = rgbToHex(raw);
    if (!h || h === 'transparent') return fallback;
    if (h.startsWith('#')) {
      if (!hexToVar.has(h)) {
        const lbl = `gt-c-${colors.length + 1}`;
        colors.push({ label: lbl, value: h });
        hexToVar.set(h, `var(--${lbl})`);
      }
      return hexToVar.get(h);
    }
    return h;
  };

  // Preserve connected native c-form widgets from base draft if present
  const baseForms = [];
  if (baseDraft?.sections) {
    for (const s of baseDraft.sections) {
      for (const e of s.elements || []) {
        if (e.tagName === 'c-form' && e.extra?.formId?.value) {
          baseForms.push(structuredClone(e));
        }
      }
    }
  }

  // Pass 1: assign deterministic section IDs so local #anchors resolve to native scroll-to-element
  const anchorToSectionId = new Map();
  const sectionIds = (ir.sections || []).map((sec, i) => {
    const slug = String(sec.id || `sec-${i + 1}`)
      .toLowerCase()
      .replace(/[^a-z0-9-]+/g, '-')
      .replace(/^-+|-+$/g, '') || `sec-${i + 1}`;
    const sid = `section-${slug}`;
    if (sec.id) anchorToSectionId.set('#' + sec.id, sid);
    anchorToSectionId.set('#' + slug, sid);
    return sid;
  });

  const resolveButtonAction = (href, target) => {
    const raw = String(href || '').trim();
    if (!raw || raw === '#') return { action: 'none', url: '', scrollToElement: '', stepPath: '', phoneNumber: '', emailAddress: '' };
    if (raw.startsWith('#')) {
      const targetSec = anchorToSectionId.get(raw);
      if (targetSec) return { action: 'scroll-to-element', scrollToElement: targetSec, url: '', stepPath: '', phoneNumber: '', emailAddress: '' };
      return { action: 'url', url: raw, newTab: false, scrollToElement: '', stepPath: '', phoneNumber: '', emailAddress: '' };
    }
    if (raw.startsWith('tel:')) {
      return { action: 'click-to-call', phoneNumber: raw.slice(4), url: '', scrollToElement: '', stepPath: '', emailAddress: '' };
    }
    if (raw.startsWith('mailto:')) {
      return { action: 'click-to-mail', emailAddress: raw.slice(7), url: '', scrollToElement: '', stepPath: '', emailAddress: '' };
    }
    const [route, frag] = raw.split('#');
    if (slugMap[route]) {
      const mapped = slugMap[route];
      if (!frag && mapped.stepId) {
        return { action: 'go-to-funnel-step', stepPath: mapped.stepId, url: '', scrollToElement: '', phoneNumber: '', emailAddress: '' };
      }
      if (mapped.url) {
        return { action: 'url', url: frag ? `${mapped.url}#${frag}` : mapped.url, newTab: target === '_blank', scrollToElement: '', stepPath: '', phoneNumber: '', emailAddress: '' };
      }
    }
    if (/^https?:\/\//i.test(raw)) {
      return { action: 'url', url: raw, newTab: target === '_blank', scrollToElement: '', stepPath: '', phoneNumber: '', emailAddress: '' };
    }
    return { action: 'url', url: raw, newTab: target === '_blank', scrollToElement: '', stepPath: '', phoneNumber: '', emailAddress: '' };
  };

  // Track emitted CSS mold classes (shared by signature to keep CSS compact!)
  const extraCssRules = [];
  const moldCssCache = new Map();
  const registerMoldCss = (prefix, cssDecl) => {
    if (!cssDecl) return null;
    if (moldCssCache.has(cssDecl)) return moldCssCache.get(cssDecl);
    const h = crypto.createHash('sha1').update(cssDecl).digest('hex').slice(0, 6);
    const cls = `${prefix}-${h}`;
    moldCssCache.set(cssDecl, cls);
    extraCssRules.push(`:is(#preview-container,#previewer) .${cls}{${cssDecl}}`);
    return cls;
  };

  let h1Used = false;
  let nodeSeq = 0;
  const nextSeed = (tag) => `${ir.sourceFile || 'page'}:${tag}:${++nodeSeq}`;
  const linkLedger = [];
  const warnings = [];
  const incompatibilities = [];
  const emittedTextUnits = [];

  const headlineVar = 'var(--headlinefont)';
  const contentVar = 'var(--contentfont)';
  const fontVarFor = (fam) => {
    if (!fam) return contentVar;
    const slug = slugifyFont(fam);
    if (slug === slugifyFont(ir.tokens?.headlineFont)) return headlineVar;
    if (slug === slugifyFont(ir.tokens?.contentFont)) return contentVar;
    for (const cf of customFonts) {
      if (cf?.name && slugifyFont(cf.name) === slug) return `'customhl-${cf.id}-${cf.name}'`;
    }
    return contentVar;
  };

  const emitSectionBgCss = (secId, st) => {
    const parts = [];
    if (st?.backgroundImage && st.backgroundImage !== 'none') parts.push(`background-image:${st.backgroundImage}`);
    const pt = Math.max(0, Math.round(st?.paddingTop || 0));
    const pb = Math.max(0, Math.round(st?.paddingBottom || 0));
    if (pt) parts.push(`padding-top:${pt}px`);
    if (pb) parts.push(`padding-bottom:${pb}px`);
    if (parts.length) {
      extraCssRules.push(`:is(#preview-container,#previewer) #${secId}{${parts.join(';')}}`);
    }
  };

  const buildElementListForNode = (node, elementsOut, sectionMeta) => {
    if (!node) return [];
    const role = node.role;
    const st = node.styles || {};
    const revealCls = node.reveal ? ['gt-reveal'] : [];

    // Heading -> c-heading (unique H1) or c-sub-heading (H2-H6)
    if (role === 'heading') {
      const fsD = Math.max(16, Math.round(st.fontSize || (node.level === 1 ? 46 : 28)));
      const fsM = Math.max(16, Math.round(fsD * 0.78));
      const colRef = colorRef(st.color, 'var(--text-color)');
      const fam = fontVarFor(st.fontFamily || ir.tokens?.headlineFont);
      const rawInner = node.html || escapeHtml(node.text);

      if (node.level === 1 && !h1Used) {
        h1Used = true;
        const el = makeHeading({
          seed: nextSeed('h1'),
          html: `<h1>${rawInner}</h1>`,
          customClass: ['gt-heading', ...revealCls],
          desktopFontSize: fsD,
          mobileFontSize: fsM,
          fontFamily: fam,
          fontWeight: st.fontWeight || '700',
          color: colRef,
          textAlign: st.textAlign || 'left',
        });
        el.extra.text.value = canon(el.extra.text.value, componentFor(el));
        elementsOut.push(el);
        emittedTextUnits.push({ id: el.id, tagName: el.tagName, text: node.text });
        return [el.id];
      }

      const lv = node.level === 1 ? 2 : Math.min(6, Math.max(2, node.level || 2));
      if (node.level === 1) warnings.push(`Extra <h1> demoted to <h2> in c-sub-heading: "${node.text.slice(0, 40)}"`);
      const el = makeSubHeading({
        seed: nextSeed(`h${lv}`),
        level: lv,
        html: `<h${lv}>${rawInner}</h${lv}>`,
        customClass: ['gt-sub-heading', `gt-h-${lv}`, ...revealCls],
        desktopFontSize: fsD,
        mobileFontSize: fsM,
        fontFamily: fam,
        fontWeight: st.fontWeight || '700',
        color: colRef,
        textAlign: st.textAlign || 'left',
      });
      el.extra.text.value = canon(el.extra.text.value, componentFor(el));
      elementsOut.push(el);
      emittedTextUnits.push({ id: el.id, tagName: el.tagName, text: node.text });
      return [el.id];
    }

    // Paragraph / Badge / Eyebrow / KPI / Quote -> c-paragraph
    if (role === 'paragraph') {
      const fsD = Math.max(12, Math.round(st.fontSize || 16));
      const fsM = Math.max(12, Math.round(Math.min(fsD, fsD * 0.92)));
      const colRef = colorRef(st.color, 'var(--text-color)');
      const bgRef = colorRef(st.backgroundColor, 'var(--transparent)');
      const fam = fontVarFor(st.fontFamily);
      const rawInner = node.html || escapeHtml(node.text);
      const extraCls = ['gt-text', ...revealCls];
      if (node.subRole === 'kpi') extraCls.push('gt-counter');
      if (node.subRole === 'badge') extraCls.push('gt-badge');
      if (node.subRole === 'badge' || bgRef !== 'var(--transparent)' || st.borderWidth > 0) {
        const surfParts = [];
        if (st.borderRadius) surfParts.push(`border-radius:${Math.round(st.borderRadius)}px`);
        if (st.borderWidth > 0 && st.borderColor) surfParts.push(`border:${Math.round(st.borderWidth)}px solid ${rgbToHex(st.borderColor)}`);
        if (st.paddingLeft || st.paddingTop) {
          surfParts.push(`padding:${Math.round(st.paddingTop || 4)}px ${Math.round(st.paddingLeft || 12)}px`);
        }
        const mCls = registerMoldCss('gt-pill', surfParts.join(';'));
        if (mCls) extraCls.push(mCls);
      }

      const el = makeParagraph({
        seed: nextSeed('p'),
        html: `<p>${rawInner}</p>`,
        customClass: extraCls,
        desktopFontSize: fsD,
        mobileFontSize: fsM,
        fontFamily: fam,
        fontWeight: st.fontWeight || '400',
        color: colRef,
        backgroundColor: bgRef,
        textAlign: st.textAlign || 'left',
      });
      el.extra.text.value = canon(el.extra.text.value, componentFor(el));
      if (/<a\b/i.test(el.extra.text.value)) {
        const hrefs = [...el.extra.text.value.matchAll(/href="([^"]+)"/gi)].map((m) => m[1]);
        linkLedger.push({ id: el.id, kind: 'inline-prose', hrefs, note: 'Inline link inside paragraph (D7.1)' });
      }
      elementsOut.push(el);
      emittedTextUnits.push({ id: el.id, tagName: el.tagName, text: node.text });
      return [el.id];
    }

    // List -> c-bullet-list (id MUST contain camelCase "bulletList")
    if (role === 'list') {
      const tag = node.ordered ? 'ol' : 'ul';
      const liHtml = (node.items || []).map((it) => `<li><p>${it}</p></li>`).join('');
      const el = makeBulletList({
        seed: nextSeed('list'),
        html: `<${tag}>${liHtml}</${tag}>`,
        customClass: ['gt-list', ...revealCls],
        desktopFontSize: Math.max(13, Math.round(st.fontSize || 15)),
        mobileFontSize: Math.max(13, Math.round(st.fontSize || 14)),
        fontFamily: fontVarFor(st.fontFamily),
        color: colorRef(st.color, 'var(--text-color)'),
      });
      el.extra.text.value = canon(el.extra.text.value, componentFor(el));
      elementsOut.push(el);
      for (const it of node.items || []) {
        emittedTextUnits.push({ id: el.id, tagName: el.tagName, text: it.replace(/<[^>]+>/g, '') });
      }
      return [el.id];
    }

    // Button / CTA -> native c-button
    if (role === 'button') {
      const act = resolveButtonAction(node.href, node.target);
      const bg = colorRef(st.backgroundColor, 'var(--cobalt)');
      const col = colorRef(st.color, 'var(--white)');
      const bdr = st.borderWidth > 0 ? colorRef(st.borderColor, 'var(--transparent)') : 'var(--transparent)';
      const isTransparent = bg === 'var(--transparent)';
      const extraCls = ['gt-cta'];
      if (isTransparent && st.borderWidth === 0) extraCls.push('gt-btn-link');
      if (node.isCardCta) extraCls.push('gt-card-cta');
      if (node.isStretched) extraCls.push('gt-stretched-cta');
      if (st.backgroundImage && st.backgroundImage !== 'none') {
        const gCls = registerMoldCss('gt-btn-bg', `background-image:${st.backgroundImage}`);
        if (gCls) extraCls.push(gCls);
      }

      const el = makeButton({
        seed: nextSeed('btn'),
        text: node.label,
        subText: node.subText || '',
        action: act.action,
        url: act.url,
        newTab: act.newTab,
        stepPath: act.stepPath,
        scrollToElement: act.scrollToElement,
        phoneNumber: act.phoneNumber,
        emailAddress: act.emailAddress,
        iconStart: node.iconStartSvg ? svgToButtonIcon('start', node.iconStartSvg) : null,
        iconEnd: node.iconEndSvg ? svgToButtonIcon('end', node.iconEndSvg) : null,
        customClass: extraCls,
        backgroundColor: bg,
        color: col,
        secondaryColor: col,
        borderColor: bdr,
        borderRadius: Math.round(st.borderRadius || 10),
        desktopFontSize: Math.max(13, Math.round(st.fontSize || 15)),
        mobileFontSize: Math.max(13, Math.round(st.fontSize || 14)),
        fontFamily: fontVarFor(st.fontFamily || ir.tokens?.headlineFont),
        fontWeight: st.fontWeight || '600',
        paddingTop: Math.max(6, Math.round(st.paddingTop || 12)),
        paddingBottom: Math.max(6, Math.round(st.paddingBottom || 12)),
        paddingLeft: Math.max(10, Math.round(st.paddingLeft || 20)),
        paddingRight: Math.max(10, Math.round(st.paddingRight || 20)),
      });
      elementsOut.push(el);
      emittedTextUnits.push({ id: el.id, tagName: el.tagName, text: node.label });
      if (node.subText) emittedTextUnits.push({ id: el.id, tagName: el.tagName, text: node.subText });
      if (node.href) linkLedger.push({ id: el.id, kind: 'c-button', href: node.href, action: act.action });
      return [el.id];
    }

    // Button group -> nested c-row (gt-btn-group) containing native c-buttons
    if (role === 'button-group') {
      const btnIds = [];
      for (const b of node.buttons || []) {
        btnIds.push(...buildElementListForNode(b, elementsOut, sectionMeta));
      }
      if (!btnIds.length) return [];
      const col = makeColumn({
        seed: nextSeed('btngrp-col'),
        title: 'Button Group Column',
        widthPct: 100,
        customClass: ['gt-col', 'gt-btn-group'],
        child: btnIds,
      });
      const row = makeRow({
        seed: nextSeed('btngrp-row'),
        title: 'Button Group Row',
        customClass: ['gt-row', 'gt-flex'],
        child: [col.id],
      });
      elementsOut.push(row, col);
      return [row.id];
    }

    // Image -> native c-image
    if (role === 'image') {
      const url = resolveAssetUrl(node.src, assetsMap) || resolveAssetUrl(node.resolvedSrc, assetsMap);
      if (!url) {
        warnings.push(`Unmapped local image (provide --assets): "${node.src}"`);
      }
      const el = makeImage({
        seed: nextSeed('img'),
        url: url || '',
        alt: node.alt || '',
        borderRadius: Math.round(st.borderRadius || 0),
        customClass: ['gt-img', ...revealCls],
      });
      elementsOut.push(el);
      return [el.id];
    }

    // Inline SVG -> native c-svg (sanitized)
    if (role === 'svg') {
      if (node.hasText) {
        incompatibilities.push({
          status: 'needs-adapter',
          reason: `Inline SVG contains <text>: "${node.svgText}"`,
        });
      }
      const clean = sanitizeSvg(node.svgCode);
      if (!clean) return [];
      const el = makeSvg({
        seed: nextSeed('svg'),
        svgCode: clean,
        width: node.width || 24,
        height: node.height || 24,
        customClass: ['gt-svg', ...revealCls],
      });
      elementsOut.push(el);
      return [el.id];
    }

    // FAQ Group -> Mode A default: canonical editable pairs; Mode B opt-in: native c-faq
    if (role === 'faq-group' || role === 'faq-item') {
      const items = role === 'faq-group' ? node.items || [] : [node];
      if (faqMode === 'native') {
        const el = makeFaq({
          seed: nextSeed('faq'),
          items: items.map((it) => ({
            heading: `<h4>${escapeHtml(it.question)}</h4>`,
            text: canon(it.answerHtml || `<p>${escapeHtml(it.answerText)}</p>`, 'paragraph-faq'),
          })),
          customClass: ['gt-faq-native'],
          fontFamily: contentVar,
        });
        elementsOut.push(el);
        for (const it of items) {
          emittedTextUnits.push({ id: el.id, tagName: el.tagName, text: it.question });
          emittedTextUnits.push({ id: el.id, tagName: el.tagName, text: it.answerText });
        }
        return [el.id];
      }

      // Canonical pair per FAQ item (c-column.gt-faq-item -> c-sub-heading.gt-faq-q + c-paragraph.gt-faq-a)
      const colIds = [];
      for (const it of items) {
        const lv = Math.min(6, Math.max(2, it.headingLevel || 3));
        const qEl = makeSubHeading({
          seed: nextSeed('faq-q'),
          level: lv,
          html: `<h${lv}>${escapeHtml(it.question)}</h${lv}>`,
          customClass: ['gt-sub-heading', 'gt-faq-q', `gt-h-${lv}`],
          desktopFontSize: Math.max(15, Math.round(it.qStyles?.fontSize || 18)),
          mobileFontSize: Math.max(15, Math.round(it.qStyles?.fontSize || 16)),
          fontFamily: headlineVar,
          fontWeight: it.qStyles?.fontWeight || '600',
          color: colorRef(it.qStyles?.color || ir.tokens?.pageTextColor, 'var(--text-color)'),
        });
        qEl.extra.text.value = canon(qEl.extra.text.value, componentFor(qEl));

        const aEl = makeParagraph({
          seed: nextSeed('faq-a'),
          html: it.answerHtml || `<p>${escapeHtml(it.answerText)}</p>`,
          customClass: ['gt-text', 'gt-faq-a'],
          desktopFontSize: 15,
          mobileFontSize: 15,
          fontFamily: contentVar,
          color: colorRef(it.styles?.color || ir.tokens?.pageTextColor, 'var(--text-color)'),
        });
        aEl.extra.text.value = canon(aEl.extra.text.value, componentFor(aEl));

        const faqCol = makeColumn({
          seed: nextSeed('faq-col'),
          title: 'FAQ Item',
          widthPct: 100,
          customClass: ['gt-col', 'gt-faq-item'],
          backgroundColor: colorRef(it.styles?.backgroundColor, 'var(--transparent)'),
          child: [qEl.id, aEl.id],
        });
        elementsOut.push(faqCol, qEl, aEl);
        colIds.push(faqCol.id);
        emittedTextUnits.push({ id: qEl.id, tagName: qEl.tagName, text: it.question });
        emittedTextUnits.push({ id: aEl.id, tagName: aEl.tagName, text: it.answerText });
      }
      const faqRow = makeRow({
        seed: nextSeed('faq-row'),
        title: 'FAQ List',
        customClass: ['gt-row', 'gt-faq-list'],
        child: colIds,
      });
      elementsOut.push(faqRow);
      return [faqRow.id];
    }

    // Table -> native rows of paragraph cells
    if (role === 'table') {
      const rowIds = [];
      const totalCells = (node.rows || []).reduce((acc, r) => acc + (r.cells || []).length, 0);
      warnings.push(
        `Table (${totalCells} cells) compiled as native grid rows of c-paragraph (visual parity; HTML <table> accessibility semantics are not native in GHL).`,
      );
      for (const r of node.rows || []) {
        const colIds = [];
        const pct = Math.floor(100 / Math.max(1, r.cells.length));
        for (const cell of r.cells) {
          const ids = buildElementListForNode(cell, elementsOut, sectionMeta);
          const col = makeColumn({
            seed: nextSeed('tcell'),
            title: 'Table Cell',
            widthPct: pct,
            noOfColumns: r.cells.length,
            customClass: ['gt-col', 'gt-table-cell'],
            child: ids,
          });
          elementsOut.push(col);
          colIds.push(col.id);
        }
        const row = makeRow({
          seed: nextSeed('trow'),
          title: 'Table Row',
          customClass: ['gt-row', 'gt-grid'],
          child: colIds,
        });
        extraCssRules.push(`:is(#preview-container,#previewer) #${row.id}>.inner{--gt-cols:${r.cells.length}}`);
        elementsOut.push(row);
        rowIds.push(row.id);
      }
      return rowIds;
    }

    // Pure decorative non-text animated panel -> isolated c-custom-code (STRICTLY 0 textContent!)
    if (role === 'decorative-panel') {
      const strippedText = String(node.html || '').replace(/<[^>]+>/g, '').trim();
      if (strippedText) {
        incompatibilities.push({ status: 'incompatible', reason: `Decorative panel contained non-empty text: "${strippedText.slice(0, 40)}"` });
        return [];
      }
      const el = makeCustomCode({
        seed: nextSeed('deco'),
        rawCustomCode: node.html || '',
        customClass: ['gt-deco-panel'],
      });
      elementsOut.push(el);
      return [el.id];
    }

    if (role === 'visual-stage') {
      incompatibilities.push({
        status: 'needs-adapter',
        reason: `Interactive ${node.stageKind || 'canvas'} stage requires dedicated mount/refresh/destroy adapter with native poster background.`,
      });
      return [];
    }

    if (role === 'form-slot') {
      if (baseForms.length) {
        const reused = baseForms.shift();
        elementsOut.push(reused);
        return [reused.id];
      }
      incompatibilities.push({
        status: 'needs-adapter',
        reason: 'Source contains <form>; connect an existing native GHL c-form formId via --base draft.',
      });
      return [];
    }

    // Card -> c-column carrying surface styles (bg, border, radius, padding, shadow)
    if (role === 'card') {
      const cardChildrenIds = [];
      const kids = [...(node.children || [])];
      if (node.clickableHref) {
        kids.push({
          role: 'button',
          label: 'Ver más',
          href: node.clickableHref,
          target: node.clickableTarget || '',
          isCardCta: true,
          isStretched: true,
          styles: { fontSize: 14, fontWeight: '600', color: st.color, backgroundColor: 'transparent', borderWidth: 0 },
        });
      }
      for (const ch of kids) {
        cardChildrenIds.push(...buildElementListForNode(ch, elementsOut, sectionMeta));
      }
      const surfParts = [];
      if (st.backgroundImage && st.backgroundImage !== 'none') surfParts.push(`background-image:${st.backgroundImage}`);
      if (st.borderRadius) surfParts.push(`border-radius:${Math.round(st.borderRadius)}px`);
      if (st.borderWidth > 0 && st.borderColor) surfParts.push(`border:${Math.round(st.borderWidth)}px solid ${rgbToHex(st.borderColor)}`);
      if (st.boxShadow) surfParts.push(`box-shadow:${st.boxShadow}`);
      const padT = Math.max(12, Math.round(st.paddingTop || 20));
      const padL = Math.max(12, Math.round(st.paddingLeft || 20));
      surfParts.push(`padding:${padT}px ${padL}px`);
      const mCls = registerMoldCss('gt-card-s', surfParts.join(';'));
      const cardCls = ['gt-col', 'gt-card', ...revealCls];
      if (mCls) cardCls.push(mCls);
      if (node.clickableHref) cardCls.push('gt-card-link');

      const col = makeColumn({
        seed: nextSeed('card'),
        title: 'Card',
        widthPct: 100,
        customClass: cardCls,
        backgroundColor: colorRef(st.backgroundColor, 'var(--transparent)'),
        borderRadius: Math.round(st.borderRadius || 0),
        child: cardChildrenIds,
      });
      elementsOut.push(col);
      return [col.id];
    }

    // Grid -> c-row with CSS Grid on > .inner + 1 c-column per item
    if (role === 'grid') {
      const items = node.children || [];
      const colsCount = Math.min(4, Math.max(2, node.cols || items.length));
      const pct = Math.floor(100 / colsCount);
      const colIds = [];
      for (const ch of items) {
        if (ch.role === 'card') {
          const ids = buildElementListForNode(ch, elementsOut, sectionMeta);
          const colNode = elementsOut.find((e) => e.id === ids[0]);
          if (colNode && colNode.tagName === 'c-column') {
            colNode.styles.width = { value: pct, unit: '%' };
            colNode.noOfColumns = colsCount;
          }
          colIds.push(...ids);
        } else {
          const childIds = buildElementListForNode(ch, elementsOut, sectionMeta);
          if (!childIds.length) continue;
          const col = makeColumn({
            seed: nextSeed('gcol'),
            title: 'Grid Cell',
            widthPct: pct,
            noOfColumns: colsCount,
            customClass: ['gt-col'],
            child: childIds,
          });
          elementsOut.push(col);
          colIds.push(col.id);
        }
      }
      if (!colIds.length) return [];
      const row = makeRow({
        seed: nextSeed('grid'),
        title: `Grid (${colsCount} cols)`,
        customClass: ['gt-row', colsCount === 2 ? 'gt-grid-2' : 'gt-grid', ...revealCls],
        child: colIds,
      });
      const gapPx = Math.max(12, Math.round(st.gap || 24));
      if (colsCount !== 3 && colsCount !== 2) {
        extraCssRules.push(`:is(#preview-container,#previewer) #${row.id}>.inner{--gt-cols:${colsCount};--gt-gap:${gapPx}px}`);
      } else if (gapPx !== 24) {
        extraCssRules.push(`:is(#preview-container,#previewer) #${row.id}>.inner{--gt-gap:${gapPx}px}`);
      }
      elementsOut.push(row);
      return [row.id];
    }

    // Stack -> recurse children
    if (role === 'stack') {
      const outIds = [];
      for (const ch of node.children || []) {
        outIds.push(...buildElementListForNode(ch, elementsOut, sectionMeta));
      }
      return outIds;
    }

    return [];
  };

  // Pass 2: compile every top-level section into native GHL sections
  const ghlSections = [];
  for (let i = 0; i < (ir.sections || []).length; i++) {
    const sec = ir.sections[i];
    const sid = sectionIds[i];
    const secEls = [];
    const topRows = [];
    const bgRef = colorRef(sec.styles?.backgroundColor, 'var(--transparent)');
    emitSectionBgCss(sid, sec.styles);

    if (sec.kind === 'header') {
      const brandEls = [];
      if (sec.logo) brandEls.push(...buildElementListForNode(sec.logo, secEls, sec));
      if (sec.brandText) {
        const brandBtn = makeButton({
          seed: nextSeed('brand'),
          text: sec.brandText,
          action: 'url',
          url: sec.brandHref || '/',
          customClass: ['gt-cta', 'gt-btn-link', 'gt-brand'],
          backgroundColor: 'var(--transparent)',
          color: colorRef(sec.styles?.color || ir.tokens?.pageTextColor, 'var(--text-color)'),
          borderColor: 'var(--transparent)',
          borderRadius: 6,
          desktopFontSize: 18,
          mobileFontSize: 16,
          fontFamily: headlineVar,
          fontWeight: '700',
          paddingTop: 6,
          paddingBottom: 6,
          paddingLeft: 8,
          paddingRight: 8,
        });
        secEls.push(brandBtn);
        brandEls.push(brandBtn.id);
        emittedTextUnits.push({ id: brandBtn.id, tagName: brandBtn.tagName, text: sec.brandText });
      }

      const brandCol = makeColumn({
        seed: nextSeed('hdr-brand'),
        title: 'Header Brand',
        widthPct: 30,
        noOfColumns: 2,
        customClass: ['gt-col', 'gt-flex'],
        child: brandEls,
      });

      const navIds = [];
      for (const lnk of sec.links || []) {
        navIds.push(...buildElementListForNode(lnk, secEls, sec));
      }
      const navCol = makeColumn({
        seed: nextSeed('hdr-nav'),
        title: 'Header Navigation',
        widthPct: 70,
        noOfColumns: 2,
        customClass: ['gt-col', 'gt-nav-links', 'gt-btn-group'],
        child: navIds,
      });

      const hdrRow = makeRow({
        seed: nextSeed('hdr-row'),
        title: 'Header Row',
        customClass: ['gt-row', 'gt-nav-row'],
        child: [brandCol.id, navCol.id],
      });
      secEls.push(hdrRow, brandCol, navCol);
      topRows.push(hdrRow.id);

      const ghlSec = makeSection({
        id: sid,
        title: 'Header',
        customClass: ['gt-section', 'gt-header'],
        backgroundColor: bgRef,
        child: topRows,
        elements: secEls,
      });
      ghlSec.general.sectionStyles = compileSectionStyles(ghlSec);
      ghlSections.push(ghlSec);
      continue;
    }

    // Standard section / footer
    const topIds = buildElementListForNode(sec.content, secEls, sec);
    // Group loose leaf/col elements into rows cleanly so section.metaData.child ALWAYS points to c-row
    let looseLeaves = [];
    const flushLeaves = () => {
      if (!looseLeaves.length) return;
      const col = makeColumn({
        seed: nextSeed('sec-col'),
        title: 'Content Column',
        widthPct: 100,
        customClass: ['gt-col'],
        child: looseLeaves,
      });
      const row = makeRow({
        seed: nextSeed('sec-row'),
        title: 'Content Row',
        customClass: ['gt-row'],
        child: [col.id],
      });
      secEls.push(row, col);
      topRows.push(row.id);
      looseLeaves = [];
    };

    for (const id of topIds) {
      const nodeObj = secEls.find((e) => e.id === id);
      if (nodeObj?.tagName === 'c-row') {
        flushLeaves();
        topRows.push(id);
      } else if (nodeObj?.tagName === 'c-column') {
        flushLeaves();
        const row = makeRow({
          seed: nextSeed('wrap-row'),
          title: 'Card Row',
          customClass: ['gt-row'],
          child: [id],
        });
        secEls.push(row);
        topRows.push(row.id);
      } else {
        looseLeaves.push(id);
      }
    }
    flushLeaves();

    if (!topRows.length) continue;

    const ghlSec = makeSection({
      id: sid,
      title: sec.kind === 'footer' ? 'Footer' : `Section ${i + 1}`,
      customClass: ['gt-section', sec.kind === 'footer' ? 'gt-footer' : 'gt-band'],
      backgroundColor: bgRef,
      child: topRows,
      elements: secEls,
    });
    ghlSec.general.sectionStyles = compileSectionStyles(ghlSec);
    ghlSections.push(ghlSec);
  }

  // Build compact pageStyles (base + page root bg/color + extracted @keyframes + shared mold rules)
  const kfCss = sanitizeKeyframesCss(ir.tokens?.keyframes || []);
  const rootSurfaceCss = `:is(#preview-container,#previewer){background-color:${ir.tokens?.pageBgColor || '#ffffff'};color:${ir.tokens?.pageTextColor || '#111827'};font-family:var(--contentfont)}`;
  const customCss = [buildBaseCss(), rootSurfaceCss, kfCss, extraCssRules.join('\n')].filter(Boolean).join('\n\n');
  const footerCode = buildRuntimeFooterCode();

  const pageData = createPageShell({
    headlineFont: ir.tokens?.headlineFont || 'Inter',
    contentFont: ir.tokens?.contentFont || 'Inter',
    googleFonts: ir.tokens?.googleFonts || [],
    customFonts,
    colors,
    pageBgColor: ir.tokens?.pageBgColor || '#ffffff',
    pageTextColor: ir.tokens?.pageTextColor || '',
    customCss,
    headerCode: '',
    footerCode,
    sections: ghlSections,
  });

  const certificate = {
    schemaVersion: 2,
    sourceFile: ir.sourceFile,
    extractionMode: ir.extractionMode,
    sectionsCount: ghlSections.length,
    elementsCount: ghlSections.reduce((a, s) => a + (s.elements?.length || 0), 0),
    pageStylesBytes: Buffer.byteLength(pageData.general.general.pageStyles || '', 'utf8'),
    emittedTextUnitsCount: emittedTextUnits.length,
    sourceCensusCount: ir.evidence?.census?.length || 0,
    linkLedger,
    warnings,
    incompatibilities,
    deliberateCanvasDifferences: [
      'FAQs stay expanded and 1-click editable inside the GHL canvas (progressive accordion activates in preview).',
      'Mobile navigation links stay visible and editable inside the 390px canvas (drawer collapses only in preview).',
    ],
  };

  return { pageData, certificate, emittedTextUnits };
}
