/**
 * Deterministic PageIR -> 100% TipTap-canonical High-Fidelity Native GHL pageData Compiler (v2.1).
 *
 * Guarantees:
 *  - ZERO fz-atomo blocks, ZERO non-editable text inside c-custom-code.
 *  - EVERY text node passes real TipTap canon(html, component) before emission.
 *  - Strictly max 1 H1 (c-heading); all H2-H6 emitted as c-sub-heading.
 *  - All CTAs, nav links, footer links, and card CTAs emitted as native c-button (transparent stays transparent!).
 *  - High visual fidelity: preserves computed card padding/shadows/gradients/glass, proportional grids,
 *    horizontal media+text rows, exact logo/avatar/photo dimensions, icon badges, typography micro-details,
 *    and non-blocking background SVG layers.
 *  - 4-Tier Dual-Mode Effects: Tier 4 (<canvas>/WebGL/Lottie) renders as editable native c-image poster
 *    in #previewer while reserving .gt-stage-host for optional #preview-container progressive adapters.
 *  - Compact container-scoped pageStyles + deterministic sectionStyles (0 Save Drift).
 */
import crypto from 'node:crypto';
import {
  makeSection,
  makeRow,
  makeColumn,
  makeHeading,
  makeSubHeading,
  makeParagraph,
  makeBulletList,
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

function isTransparentRaw(val) {
  if (!val) return true;
  const s = String(val).trim().toLowerCase();
  return s === '' || s === 'transparent' || s === 'rgba(0, 0, 0, 0)' || s === 'rgba(0,0,0,0)';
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
      if (k.endsWith('/' + norm) || norm.endsWith('/' + k) || k === norm || (base && (k === base || k.endsWith('/' + base)))) {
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
    return { action: 'url', url: raw, newTab: target === '_blank', scrollToElement: '', stepPath: '', phoneNumber: '', emailAddress: '' };
  };

  // Deduplicated CSS mold cache (keeps pageStyles compact & deterministic!)
  const extraCssRules = [];
  const moldCssCache = new Map();
  const registerMoldCss = (prefix, cssDecl, subSelector = '') => {
    if (!cssDecl) return null;
    const key = `${prefix}|${subSelector}|${cssDecl}`;
    if (moldCssCache.has(key)) return moldCssCache.get(key);
    const h = crypto.createHash('sha1').update(key).digest('hex').slice(0, 6);
    const cls = `${prefix}-${h}`;
    moldCssCache.set(key, cls);
    if (subSelector === 'img-both') {
      extraCssRules.push(`:is(#preview-container,#previewer) :is(.${cls} img,img.${cls}){${cssDecl}}`);
    } else if (subSelector === 'btn-both') {
      extraCssRules.push(`:is(#preview-container,#previewer) :is(a.${cls},button.${cls},.${cls} a,.${cls} button){${cssDecl}}`);
    } else {
      extraCssRules.push(`:is(#preview-container,#previewer) .${cls}${subSelector}{${cssDecl}}`);
    }
    return cls;
  };

  /** Builds outer-wrapper typography micro-detail mold CSS (TipTap-safe: survives Ctrl+A!). */
  const registerTypoMold = (st) => {
    const parts = [];
    if (st.textTransform) parts.push(`text-transform:${st.textTransform}`);
    if (st.letterSpacing) parts.push(`letter-spacing:${st.letterSpacing}px`);
    if (st.fontStyle === 'italic') parts.push(`font-style:italic`);
    if (st.lineHeightRatio && st.lineHeightRatio >= 0.9 && st.lineHeightRatio <= 2.4) {
      parts.push(`line-height:${st.lineHeightRatio}`);
    }
    if (st.maxWidth && st.maxWidth >= 180 && st.maxWidth <= 920) {
      parts.push(`max-width:${st.maxWidth}px`);
    }
    if (!parts.length) return null;
    return registerMoldCss('gt-ty', parts.join(';'));
  };

  /** Builds compact surface CSS for cards, header pills, and icon badges. */
  const surfaceDeclOf = (st, { includePadding = true, defaultPadY = 0, defaultPadX = 0, includeSize = false } = {}) => {
    const parts = [];
    if (!isTransparentRaw(st.backgroundColor)) {
      const c = rgbToHex(st.backgroundColor);
      if (c && c !== 'transparent') parts.push(`background-color:${c}`);
    }
    if (st.backgroundImage && st.backgroundImage !== 'none') parts.push(`background-image:${st.backgroundImage}`);
    if (st.borderRadius) parts.push(`border-radius:${Math.round(st.borderRadius)}px`);
    if (st.hasFullBorder && st.borderWidth > 0 && st.borderColor) {
      parts.push(`border:${Math.max(1, Math.round(st.borderWidth))}px ${st.borderStyle || 'solid'} ${rgbToHex(st.borderColor)}`);
    } else if (st.borderBottomWidth > 0 && st.borderColor) {
      parts.push(`border-bottom:${Math.max(1, Math.round(st.borderBottomWidth))}px solid ${rgbToHex(st.borderColor)}`);
    }
    if (st.boxShadow) parts.push(`box-shadow:${st.boxShadow}`);
    if (st.backdropFilter) {
      parts.push(`backdrop-filter:${st.backdropFilter};-webkit-backdrop-filter:${st.backdropFilter}`);
    }
    if (includePadding) {
      const pt = Math.round(st.paddingTop || defaultPadY);
      const pr = Math.round(st.paddingRight || st.paddingLeft || defaultPadX);
      const pb = Math.round(st.paddingBottom || st.paddingTop || defaultPadY);
      const pl = Math.round(st.paddingLeft || defaultPadX);
      if (pt || pr || pb || pl) parts.push(`padding:${pt}px ${pr}px ${pb}px ${pl}px`);
    }
    if (includeSize && st.width && st.height) {
      parts.push(`width:${Math.round(st.width)}px;height:${Math.round(st.height)}px;display:inline-flex;align-items:center;justify-content:center;flex-shrink:0`);
    }
    return parts.join(';');
  };

  let h1Used = false;
  let nodeSeq = 0;
  const nextSeed = (tag) => `${ir.sourceFile || 'page'}:${tag}:${++nodeSeq}`;
  const linkLedger = [];
  const warnings = [];
  const incompatibilities = [];
  const emittedTextUnits = [];
  const posterAssetsNeeded = [];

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
    if (st?.borderWidth > 0 && st?.borderColor) {
      parts.push(`border-bottom:${Math.round(st.borderWidth)}px solid ${rgbToHex(st.borderColor)}`);
    }
    if (parts.length) {
      extraCssRules.push(`:is(#preview-container,#previewer) #${secId}{${parts.join(';')}}`);
    }
  };

  const emitBgDecors = (bgDecors, elementsOut, bgIdsOut) => {
    for (const d of bgDecors || []) {
      if (d.decorKind === 'svg' && d.svgCode) {
        const clean = sanitizeSvg(d.svgCode);
        if (!clean) continue;
        const el = makeCustomCode({
          seed: nextSeed('bg-svg'),
          rawCustomCode: clean,
          customClass: ['gt-bg-stage'],
        });
        elementsOut.push(el);
        bgIdsOut.push(el.id);
      }
    }
  };

  const buildElementListForNode = (node, elementsOut, sectionMeta, sectionBgIds) => {
    if (!node) return [];
    const role = node.role;
    const st = node.styles || {};
    const revealCls = node.reveal ? ['gt-reveal'] : [];

    if (node.bgDecors?.length && sectionBgIds) {
      emitBgDecors(node.bgDecors, elementsOut, sectionBgIds);
    }

    if (role === 'bg-decor') {
      if (sectionBgIds) emitBgDecors([node], elementsOut, sectionBgIds);
      return [];
    }

    // Heading -> c-heading (unique H1) or c-sub-heading (H2-H6)
    if (role === 'heading') {
      const fsD = Math.max(16, Math.round(st.fontSize || (node.level === 1 ? 46 : 28)));
      const fsM = Math.max(16, Math.round(fsD * 0.74));
      const colRef = colorRef(st.color, 'var(--text-color)');
      const fam = fontVarFor(st.fontFamily || ir.tokens?.headlineFont);
      const rawInner = node.html || escapeHtml(node.text);
      const tyCls = registerTypoMold(st);
      const cls = [...revealCls];
      if (tyCls) cls.push(tyCls);

      if (node.level === 1 && !h1Used) {
        h1Used = true;
        const el = makeHeading({
          seed: nextSeed('h1'),
          html: `<h1>${rawInner}</h1>`,
          customClass: ['gt-heading', ...cls],
          desktopFontSize: fsD,
          mobileFontSize: fsM,
          fontFamily: fam,
          fontWeight: st.fontWeight || '700',
          color: colRef,
          textAlign: st.textAlign === 'start' ? 'left' : (st.textAlign || 'left'),
          lineHeight: st.lineHeightRatio || '',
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
        customClass: ['gt-sub-heading', `gt-h-${lv}`, ...cls],
        desktopFontSize: fsD,
        mobileFontSize: fsM,
        fontFamily: fam,
        fontWeight: st.fontWeight || '700',
        color: colRef,
        textAlign: st.textAlign === 'start' ? 'left' : (st.textAlign || 'left'),
        lineHeight: st.lineHeightRatio || '',
      });
      el.extra.text.value = canon(el.extra.text.value, componentFor(el));
      elementsOut.push(el);
      emittedTextUnits.push({ id: el.id, tagName: el.tagName, text: node.text });
      return [el.id];
    }

    // Paragraph / Badge / Eyebrow / KPI / Quote -> c-paragraph
    if (role === 'paragraph') {
      const fsD = Math.max(11, Math.round(st.fontSize || 16));
      const fsM = Math.max(11, Math.round(Math.min(fsD, fsD * 0.92)));
      const colRef = colorRef(st.color, 'var(--text-color)');
      const bgRef = isTransparentRaw(st.backgroundColor) ? 'var(--transparent)' : colorRef(st.backgroundColor, 'var(--transparent)');
      const fam = fontVarFor(st.fontFamily);
      const rawInner = node.html || escapeHtml(node.text);
      const extraCls = ['gt-text', ...revealCls];
      if (node.subRole === 'kpi') extraCls.push('gt-counter');
      if (node.subRole === 'badge') extraCls.push('gt-badge');
      const tyCls = registerTypoMold(st);
      if (tyCls) extraCls.push(tyCls);

      if (node.subRole === 'badge' || bgRef !== 'var(--transparent)' || st.borderWidth > 0) {
        const surf = surfaceDeclOf(st, { includePadding: true, defaultPadY: 4, defaultPadX: 12 });
        const mCls = registerMoldCss('gt-pill', surf);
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
        textAlign: st.textAlign === 'start' ? 'left' : (st.textAlign || 'left'),
        lineHeight: st.lineHeightRatio || '',
      });
      el.extra.text.value = canon(el.extra.text.value, componentFor(el));
      if (/<a\b/i.test(el.extra.text.value)) {
        const hrefs = [...el.extra.text.value.matchAll(/href="([^"]+)"/gi)].map((m) => m[1]);
        linkLedger.push({ id: el.id, kind: 'inline-prose', hrefs, note: 'Inline link inside paragraph' });
      }
      elementsOut.push(el);
      emittedTextUnits.push({ id: el.id, tagName: el.tagName, text: node.text });
      return [el.id];
    }

    // List -> c-bullet-list (id MUST contain camelCase "bulletList")
    if (role === 'list') {
      const tag = node.ordered ? 'ol' : 'ul';
      const liHtml = (node.items || []).map((it) => `<li><p>${it}</p></li>`).join('');
      const txtCol = colorRef(st.color, 'var(--text-color)');
      const iconCol = colorRef(node.markerColor || st.color, txtCol);
      const el = makeBulletList({
        seed: nextSeed('list'),
        html: `<${tag}>${liHtml}</${tag}>`,
        customClass: ['gt-list', ...revealCls],
        desktopFontSize: Math.max(13, Math.round(st.fontSize || 15)),
        mobileFontSize: Math.max(13, Math.round(st.fontSize || 14)),
        fontFamily: fontVarFor(st.fontFamily),
        color: txtCol,
        iconColor: iconCol,
      });
      el.extra.text.value = canon(el.extra.text.value, componentFor(el));
      elementsOut.push(el);
      for (const it of node.items || []) {
        emittedTextUnits.push({ id: el.id, tagName: el.tagName, text: it.replace(/<[^>]+>/g, '') });
      }
      return [el.id];
    }

    // Button / CTA / Nav Link -> native c-button (NEVER turns transparent nav links blue!)
    if (role === 'button') {
      const act = resolveButtonAction(node.href, node.target);
      const hasBg = !isTransparentRaw(st.backgroundColor);
      const hasGrad = Boolean(st.backgroundImage && st.backgroundImage !== 'none');
      const bg = hasBg ? colorRef(st.backgroundColor, 'var(--transparent)') : 'var(--transparent)';
      const col = colorRef(st.color, 'var(--text-color)');
      const subCol = st.subTextColor ? colorRef(st.subTextColor, col) : col;
      const bdr = st.borderWidth > 0 ? colorRef(st.borderColor, 'var(--transparent)') : 'var(--transparent)';
      const isLinkLike = !hasBg && !hasGrad && st.borderWidth === 0;
      const extraCls = ['gt-cta'];
      if (isLinkLike) extraCls.push('gt-btn-link');
      if (node.isCardCta) extraCls.push('gt-card-cta');
      if (node.isStretched) extraCls.push('gt-stretched-cta');

      const btnExtraDecl = [];
      if (hasGrad) btnExtraDecl.push(`background-image:${st.backgroundImage}!important`);
      if (hasBg) btnExtraDecl.push(`background-color:${bg}!important`);
      if (st.boxShadow) btnExtraDecl.push(`box-shadow:${st.boxShadow}!important`);
      if (st.borderWidth > 0 && bdr !== 'var(--transparent)') {
        btnExtraDecl.push(`border:${Math.max(1, Math.round(st.borderWidth))}px solid ${bdr}!important`);
      } else if (!isLinkLike) {
        btnExtraDecl.push('border:0!important');
      }
      if (btnExtraDecl.length) {
        const gCls = registerMoldCss('gt-btn-s', btnExtraDecl.join(';'), 'btn-both');
        if (gCls) extraCls.push(gCls);
      }

      const padT = isLinkLike ? Math.round(st.paddingTop || 6) : Math.max(6, Math.round(st.paddingTop || 11));
      const padB = isLinkLike ? Math.round(st.paddingBottom || 6) : Math.max(6, Math.round(st.paddingBottom || 11));
      const padL = isLinkLike ? Math.round(st.paddingLeft || 10) : Math.max(12, Math.round(st.paddingLeft || 20));
      const padR = isLinkLike ? Math.round(st.paddingRight || 10) : Math.max(12, Math.round(st.paddingRight || 20));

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
        secondaryColor: subCol,
        borderColor: bdr,
        borderRadius: Math.round(st.borderRadius || (isLinkLike ? 6 : 10)),
        desktopFontSize: Math.max(12, Math.round(st.fontSize || 15)),
        mobileFontSize: Math.max(12, Math.round(st.fontSize || 14)),
        subTextDesktopFontSize: Math.max(11, Math.round(st.subTextFontSize || 13)),
        subTextMobileFontSize: Math.max(11, Math.round(st.subTextFontSize || 12)),
        fontFamily: fontVarFor(st.fontFamily || ir.tokens?.headlineFont),
        fontWeight: st.fontWeight || '600',
        paddingTop: padT,
        paddingBottom: padB,
        paddingLeft: padL,
        paddingRight: padR,
      });
      elementsOut.push(el);
      emittedTextUnits.push({ id: el.id, tagName: el.tagName, text: node.label });
      if (node.subText) emittedTextUnits.push({ id: el.id, tagName: el.tagName, text: node.subText });
      if (node.href) linkLedger.push({ id: el.id, kind: 'c-button', href: node.href, action: act.action });
      return [el.id];
    }

    // Button group -> horizontal c-row (gt-btn-group) containing native c-buttons
    if (role === 'button-group') {
      const btnIds = [];
      for (const b of node.buttons || []) {
        btnIds.push(...buildElementListForNode(b, elementsOut, sectionMeta, sectionBgIds));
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

    // Image -> native c-image with exact computed width / circular avatar / shadow / icon badge preservation!
    if (role === 'image') {
      const url = resolveAssetUrl(node.src, assetsMap) || resolveAssetUrl(node.resolvedSrc, assetsMap);
      if (!url) {
        warnings.push(`Unmapped local image (provide --assets): "${node.src}"`);
      }
      const cls = ['gt-img', ...revealCls];
      const imgDecls = [];
      const rw = Math.round(st.width || 0);
      const rh = Math.round(st.height || 0);
      const rad = Math.round(st.borderRadius || 0);
      if (rw > 0) {
        imgDecls.push(`width:${rw}px!important;max-width:100%!important`);
        // Circular avatar or cropped fixed aspect box
        if (rh > 0 && (st.objectFit === 'cover' || (Math.abs(rw - rh) <= 4 && rad >= rw * 0.4))) {
          imgDecls.push(`height:${rh}px!important;object-fit:cover!important`);
        } else {
          imgDecls.push('height:auto!important');
        }
      }
      if (rad > 0) imgDecls.push(`border-radius:${rad}px!important`);
      if (st.boxShadow) imgDecls.push(`box-shadow:${st.boxShadow}!important`);
      if (st.borderWidth > 0 && st.borderColor) {
        imgDecls.push(`border:${Math.round(st.borderWidth)}px solid ${rgbToHex(st.borderColor)}!important`);
      }
      const imCls = registerMoldCss('gt-im', imgDecls.join(';'), 'img-both');
      if (imCls) cls.push(imCls);

      if (node.badgeSurface) {
        const bSurf = surfaceDeclOf(node.badgeSurface, { includePadding: false, includeSize: true });
        const bCls = registerMoldCss('gt-ib', bSurf);
        if (bCls) cls.push(bCls);
      }

      const el = makeImage({
        seed: nextSeed('img'),
        url: url || '',
        alt: node.alt || '',
        width: rw || '',
        borderRadius: rad,
        customClass: cls,
      });
      elementsOut.push(el);
      return [el.id];
    }

    // Inline SVG -> native c-svg (sanitized + baked colors + exact dimensions + optional icon badge surface!)
    if (role === 'svg') {
      if (node.hasText) {
        incompatibilities.push({
          status: 'needs-adapter',
          reason: `Inline SVG contains <text>: "${node.svgText}"`,
        });
      }
      const clean = sanitizeSvg(node.svgCode);
      if (!clean) return [];
      const cls = ['gt-svg', ...revealCls];
      if (node.badgeSurface) {
        const bSurf = surfaceDeclOf(node.badgeSurface, { includePadding: false, includeSize: true });
        const bCls = registerMoldCss('gt-ib', bSurf);
        if (bCls) cls.push(bCls);
      }
      const el = makeSvg({
        seed: nextSeed('svg'),
        svgCode: clean,
        width: Math.min(360, node.width || 24),
        height: Math.min(360, node.height || 24),
        customClass: cls,
      });
      elementsOut.push(el);
      return [el.id];
    }

    // Tier-4 Visual Stage (<canvas> / WebGL / Lottie / <video>) -> Emit editable native c-image Poster or Section Background!
    if (role === 'visual-stage') {
      const posterKey = node.capturedPosterFile || node.posterUrl || '';
      const resolvedPoster = resolveAssetUrl(posterKey, assetsMap);
      incompatibilities.push({
        status: 'needs-adapter',
        tier: 'tier4-editor-incompatible',
        stageId: node.stageId,
        stageKind: node.stageKind || 'canvas',
        stageRole: node.stageRole || 'foreground',
        capturedPosterFile: node.capturedPosterFile || '',
        resolvedPosterUrl: resolvedPoster || '',
        reason: `Tier-4 ${node.stageKind || 'canvas'} (${node.stageRole || 'foreground'}) rendered as static ${node.stageRole === 'background' ? 'section bgImage' : 'editable c-image poster'} in #previewer (optional #preview-container adapter via .gt-stage-host).`,
      });
      if (node.capturedPosterFile && !resolvedPoster) {
        posterAssetsNeeded.push({ stageId: node.stageId, file: node.capturedPosterFile, stageRole: node.stageRole || 'foreground' });
      }
      if (resolvedPoster) {
        if (node.stageRole === 'background' && sectionMeta) {
          sectionMeta._resolvedBgPosterUrl = resolvedPoster;
          return [];
        }
        const el = makeImage({
          seed: nextSeed('stage-poster'),
          url: resolvedPoster,
          alt: `Visualización en reposo (${node.stageKind || 'escena'})`,
          width: Math.min(760, Math.round(node.width || 620)),
          borderRadius: 20,
          customClass: ['gt-img', 'gt-stage-poster', 'gt-stage-host'],
        });
        elementsOut.push(el);
        return [el.id];
      }
      return [];
    }

    // Form slot -> preserve native c-form from --base draft if present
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

        const faqSurf = surfaceDeclOf(it.styles || {}, { includePadding: false });
        const faqMCls = registerMoldCss('gt-faq-s', faqSurf);
        const faqColCls = ['gt-col', 'gt-faq-item'];
        if (faqMCls) faqColCls.push(faqMCls);

        const faqCol = makeColumn({
          seed: nextSeed('faq-col'),
          title: 'FAQ Item',
          widthPct: 100,
          customClass: faqColCls,
          backgroundColor: isTransparentRaw(it.styles?.backgroundColor) ? 'var(--transparent)' : colorRef(it.styles?.backgroundColor, 'var(--transparent)'),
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
      warnings.push(`Table (${totalCells} cells) compiled as native grid rows of c-paragraph.`);
      for (const r of node.rows || []) {
        const colIds = [];
        const pct = Math.floor(100 / Math.max(1, r.cells.length));
        for (const cell of r.cells) {
          const ids = buildElementListForNode(cell, elementsOut, sectionMeta, sectionBgIds);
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

    // Horizontal Media + Text Row (avatar+bio, icon+feature text — NEVER 50/50!)
    if (role === 'media-row') {
      const [mediaChild, textChild] = node.children || [];
      const mIds = buildElementListForNode(mediaChild, elementsOut, sectionMeta, sectionBgIds);
      const tIds = buildElementListForNode(textChild, elementsOut, sectionMeta, sectionBgIds);
      if (!mIds.length && !tIds.length) return [];
      const mCol = makeColumn({
        seed: nextSeed('mr-media'),
        title: 'Media Slot',
        widthPct: 20,
        noOfColumns: 2,
        customClass: ['gt-col', 'gt-media-slot'],
        child: mIds,
      });
      const tCol = makeColumn({
        seed: nextSeed('mr-body'),
        title: 'Content Slot',
        widthPct: 80,
        noOfColumns: 2,
        customClass: ['gt-col', 'gt-media-body'],
        child: tIds,
      });
      const row = makeRow({
        seed: nextSeed('mr-row'),
        title: 'Media + Text Row',
        customClass: ['gt-row', 'gt-media-row', ...revealCls],
        child: [mCol.id, tCol.id],
      });
      const mrW = Math.max(24, Math.min(130, Math.round(node.mediaWidthPx || 56)));
      const mrGap = Math.max(10, Math.round(st.gap || 14));
      const mrAlign = st.alignItems === 'flex-start' || st.alignItems === 'start' ? 'flex-start' : 'center';
      extraCssRules.push(`:is(#preview-container,#previewer) #${row.id}>.inner{--gt-mr-w:${mrW}px;--gt-mr-gap:${mrGap}px;--gt-mr-align:${mrAlign}}`);
      elementsOut.push(row, mCol, tCol);
      return [row.id];
    }

    // Card -> c-column carrying exact surface styles (bg, gradient, border, radius, padding, shadow, glass)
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
      if (node.horizontal && node.isMediaRow && kids.length === 2) {
        // Horizontal card with narrow icon + text (e.g. benefit pill or glass badge!)
        const mIds = buildElementListForNode(kids[0], elementsOut, sectionMeta, sectionBgIds);
        const tIds = buildElementListForNode(kids[1], elementsOut, sectionMeta, sectionBgIds);
        const mCol = makeColumn({ seed: nextSeed('hc-m'), title: 'Card Icon', widthPct: 20, noOfColumns: 2, customClass: ['gt-col', 'gt-media-slot'], child: mIds });
        const tCol = makeColumn({ seed: nextSeed('hc-t'), title: 'Card Copy', widthPct: 80, noOfColumns: 2, customClass: ['gt-col', 'gt-media-body'], child: tIds });
        const hRow = makeRow({ seed: nextSeed('hc-r'), title: 'Card Row', customClass: ['gt-row', 'gt-media-row'], child: [mCol.id, tCol.id] });
        const mrW = Math.max(24, Math.min(96, Math.round(node.mediaWidthPx || 36)));
        extraCssRules.push(`:is(#preview-container,#previewer) #${hRow.id}>.inner{--gt-mr-w:${mrW}px;--gt-mr-gap:${Math.max(10, Math.round(st.gap || 14))}px;--gt-mr-align:center}`);
        elementsOut.push(hRow, mCol, tCol);
        cardChildrenIds.push(hRow.id);
      } else {
        for (const ch of kids) {
          cardChildrenIds.push(...buildElementListForNode(ch, elementsOut, sectionMeta, sectionBgIds));
        }
      }

      const surf = surfaceDeclOf(st, { includePadding: true, defaultPadY: 20, defaultPadX: 20 });
      const mCls = registerMoldCss('gt-card-s', surf);
      const cardCls = ['gt-col', 'gt-card', ...revealCls];
      if (node.horizontal && !node.isMediaRow) cardCls.push('gt-card-h');
      if (mCls) cardCls.push(mCls);
      if (node.clickableHref || node.hasStretchedCta) cardCls.push('gt-card-link');

      const col = makeColumn({
        seed: nextSeed('card'),
        title: 'Card',
        widthPct: 100,
        customClass: cardCls,
        backgroundColor: isTransparentRaw(st.backgroundColor) ? 'var(--transparent)' : colorRef(st.backgroundColor, 'var(--transparent)'),
        borderRadius: Math.round(st.borderRadius || 0),
        child: cardChildrenIds,
      });
      elementsOut.push(col);
      return [col.id];
    }

    // Grid -> c-row with proportional CSS Grid on > .inner + 1 c-column per item
    if (role === 'grid') {
      const items = node.children || [];
      const colsCount = Math.min(5, Math.max(2, node.cols || items.length));
      const fracs = Array.isArray(node.colFractions) && node.colFractions.length === colsCount ? node.colFractions : null;
      const colIds = [];

      for (let idx = 0; idx < items.length; idx++) {
        const ch = items[idx];
        const pct = fracs ? fracs[idx % colsCount] : Math.floor(100 / colsCount);
        if (ch.role === 'card') {
          const ids = buildElementListForNode(ch, elementsOut, sectionMeta, sectionBgIds);
          const colNode = elementsOut.find((e) => e.id === ids[0]);
          if (colNode && colNode.tagName === 'c-column') {
            colNode.styles.width = { value: pct, unit: '%' };
            colNode.noOfColumns = colsCount;
          }
          colIds.push(...ids);
        } else {
          const childIds = buildElementListForNode(ch, elementsOut, sectionMeta, sectionBgIds);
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
      const rowVars = [];
      if (gapPx !== 24) rowVars.push(`--gt-gap:${gapPx}px`);
      if (colsCount === 2 && fracs && Math.abs(fracs[0] - fracs[1]) >= 6) {
        rowVars.push(`--gt-cols-2:minmax(0,${fracs[0]}fr) minmax(0,${fracs[1]}fr)`);
      } else if (colsCount !== 3 && colsCount !== 2) {
        rowVars.push(`--gt-cols:${colsCount}`);
      }
      if (st.alignItems && ['center', 'flex-start', 'start', 'stretch'].includes(st.alignItems)) {
        const al = st.alignItems === 'start' ? 'flex-start' : st.alignItems;
        rowVars.push(`--gt-align:${al}`);
      }
      if (rowVars.length) {
        extraCssRules.push(`:is(#preview-container,#previewer) #${row.id}>.inner{${rowVars.join(';')}}`);
      }
      elementsOut.push(row);
      return [row.id];
    }

    // Stack -> recurse children
    if (role === 'stack') {
      const outIds = [];
      for (const ch of node.children || []) {
        outIds.push(...buildElementListForNode(ch, elementsOut, sectionMeta, sectionBgIds));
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
    const sectionBgIds = [];
    const bgRef = isTransparentRaw(sec.styles?.backgroundColor) ? 'var(--transparent)' : colorRef(sec.styles?.backgroundColor, 'var(--transparent)');
    emitSectionBgCss(sid, sec.styles);

    if (sec.kind === 'header') {
      const brandEls = [];
      if (sec.logo) brandEls.push(...buildElementListForNode(sec.logo, secEls, sec, sectionBgIds));
      if (sec.brandText) {
        const bst = sec.brandStyle || {};
        const brandBtn = makeButton({
          seed: nextSeed('brand'),
          text: sec.brandText,
          action: sec.brandHref && sec.brandHref !== '#' ? resolveButtonAction(sec.brandHref, '').action : 'none',
          url: sec.brandHref && sec.brandHref !== '#' ? resolveButtonAction(sec.brandHref, '').url : '',
          customClass: ['gt-cta', 'gt-btn-link', 'gt-brand'],
          backgroundColor: 'var(--transparent)',
          color: colorRef(bst.color || sec.styles?.color || ir.tokens?.pageTextColor, 'var(--text-color)'),
          borderColor: 'var(--transparent)',
          borderRadius: 6,
          desktopFontSize: Math.max(15, Math.round(bst.fontSize || 18)),
          mobileFontSize: 16,
          fontFamily: fontVarFor(bst.fontFamily || ir.tokens?.headlineFont),
          fontWeight: bst.fontWeight || '700',
          paddingTop: 4,
          paddingBottom: 4,
          paddingLeft: 6,
          paddingRight: 6,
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
        customClass: ['gt-col', 'gt-brand-col'],
        child: brandEls,
      });

      const navIds = [];
      for (const lnk of sec.links || []) {
        navIds.push(...buildElementListForNode(lnk, secEls, sec, sectionBgIds));
      }
      const navCol = makeColumn({
        seed: nextSeed('hdr-nav'),
        title: 'Header Navigation',
        widthPct: 70,
        noOfColumns: 2,
        customClass: ['gt-col', 'gt-nav-links'],
        child: navIds,
      });

      const hdrRowCls = ['gt-row', 'gt-nav-row'];
      if (sec.barStyles) {
        const barSurf = surfaceDeclOf(sec.barStyles, { includePadding: true, defaultPadY: 10, defaultPadX: 20 });
        const barCls = registerMoldCss('gt-hdr-bar', barSurf);
        if (barCls) hdrRowCls.push(barCls);
      }

      const hdrRow = makeRow({
        seed: nextSeed('hdr-row'),
        title: 'Header Row',
        customClass: hdrRowCls,
        child: [brandCol.id, navCol.id],
      });
      secEls.push(hdrRow, brandCol, navCol);
      topRows.push(hdrRow.id);

      const isStickyHdr = sec.styles?.position === 'sticky' || sec.styles?.position === 'fixed';
      const ghlSec = makeSection({
        id: sid,
        title: 'Header',
        customClass: ['gt-section', 'gt-header', ...(isStickyHdr ? ['gt-header-sticky'] : [])],
        backgroundColor: bgRef,
        child: topRows,
        elements: secEls,
      });
      ghlSec.general.sectionStyles = compileSectionStyles(ghlSec);
      ghlSections.push(ghlSec);
      continue;
    }

    // Standard section / footer
    const topIds = buildElementListForNode(sec.content, secEls, sec, sectionBgIds);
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

    // Mount non-blocking section decorative background layers cleanly (never in content grid!)
    if (sectionBgIds.length) {
      const bgCol = makeColumn({
        seed: nextSeed('bg-col'),
        title: 'Background Stage',
        widthPct: 100,
        customClass: ['gt-col', 'gt-bg-stage'],
        child: sectionBgIds,
      });
      const bgRow = makeRow({
        seed: nextSeed('bg-row'),
        title: 'Background Stage Row',
        customClass: ['gt-row', 'gt-bg-stage'],
        child: [bgCol.id],
      });
      secEls.push(bgRow, bgCol);
      topRows.unshift(bgRow.id);
    }

    if (!topRows.length) continue;

    const ghlSec = makeSection({
      id: sid,
      title: sec.kind === 'footer' ? 'Footer' : `Section ${i + 1}`,
      customClass: ['gt-section', sec.kind === 'footer' ? 'gt-footer' : 'gt-band'],
      backgroundColor: bgRef,
      bgImageUrl: sec._resolvedBgPosterUrl || '',
      child: topRows,
      elements: secEls,
    });
    if (sec._resolvedBgPosterUrl) {
      extraCssRules.push(`:is(#preview-container,#previewer) #${sid}{background-image:url("${sec._resolvedBgPosterUrl}");background-size:cover;background-position:center}`);
    }
    ghlSec.general.sectionStyles = compileSectionStyles(ghlSec);
    ghlSections.push(ghlSec);
  }

  // Build compact pageStyles (base + page root bg/gradient/color + extracted @keyframes + shared mold rules)
  const kfCss = sanitizeKeyframesCss(ir.tokens?.keyframes || []);
  const rootBgImg = ir.tokens?.pageBgImage && ir.tokens.pageBgImage !== 'none' ? `;background-image:${ir.tokens.pageBgImage}` : '';
  const rootSurfaceCss = `:is(#preview-container,#previewer){background-color:${ir.tokens?.pageBgColor || '#ffffff'}${rootBgImg};color:${ir.tokens?.pageTextColor || '#111827'};font-family:var(--contentfont)}`;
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
    engineVersion: '2.1',
    sourceFile: ir.sourceFile,
    extractionMode: ir.extractionMode,
    sectionsCount: ghlSections.length,
    elementsCount: ghlSections.reduce((a, s) => a + (s.elements?.length || 0), 0),
    pageStylesBytes: Buffer.byteLength(pageData.general.general.pageStyles || '', 'utf8'),
    emittedTextUnitsCount: emittedTextUnits.length,
    sourceCensusCount: ir.evidence?.census?.length || 0,
    effectsManifest: ir.effectsManifest || {},
    posterAssetsNeeded,
    linkLedger,
    warnings,
    incompatibilities,
    deliberateCanvasDifferences: [
      'FAQs stay expanded and 1-click editable inside the GHL canvas (progressive accordion activates only in #preview-container).',
      'Mobile navigation links stay visible and editable inside the 390px canvas (drawer collapses only in #preview-container).',
      'Scroll-reveals, stretched card overlays, sticky headers, and decorative CSS animations pause or flatten in #previewer so every element is steady and clickable.',
      'Tier-4 editor-incompatible dynamic stages (<canvas>/WebGL/Lottie/pinned storytelling) render as static editable c-image posters + unrolled cards in #previewer.',
    ],
  };

  return { pageData, certificate, emittedTextUnits };
}
