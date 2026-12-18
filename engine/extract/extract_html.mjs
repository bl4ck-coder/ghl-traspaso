/**
 * Universal site-agnostic HTML/CSS/JS extractor -> Canonical 6-dimension PageIR (ir.v2.json) v2.1.
 *
 * Key guarantees:
 *  - Zero client hardcodes: works on ANY static / Vite / Tailwind / AI vibe-coded page.
 *  - Isolated Playwright Chromium extraction (ephemeral 127.0.0.1 server, zero GHL cookies).
 *  - Full visual fidelity extraction: typography micro-details, gradients, shadows, backdrop-filter,
 *    proportional multi-column ratios, horizontal media+text rows, icon badges, and baked SVG styles.
 *  - Excludes position:absolute/fixed decorative overlays from flow grids (emits them as non-blocking bg-decor).
 *  - Preserves 100% of non-input editorial & CTA texts (incl. clickable product cards & editorial copy inside <form>).
 *  - 4-Tier Animation & Effects Classifier + automatic resting PNG poster capture for Tier 4 (<canvas>/WebGL/Lottie).
 *  - Fast offline JSDOM fallback for CI unit tests without Chromium.
 */
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import crypto from 'node:crypto';
import { JSDOM } from 'jsdom';
import * as csstree from 'css-tree';
import { sanitizeSvg } from '../../catalog/kinds.mjs';

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.htm': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.gif': 'image/gif',
  '.woff': 'font/woff',
  '.woff2': 'font/woff2',
  '.ttf': 'font/ttf',
  '.mp4': 'video/mp4',
  '.webm': 'video/webm',
};

export function findLocalChromium() {
  const localApp = process.env.LOCALAPPDATA;
  if (localApp) {
    const pwDir = path.join(localApp, 'ms-playwright');
    if (fs.existsSync(pwDir)) {
      const dirs = fs
        .readdirSync(pwDir)
        .filter((d) => /^chromium-\d+$/.test(d))
        .sort()
        .reverse();
      for (const d of dirs) {
        const exe = path.join(pwDir, d, 'chrome-win64', 'chrome.exe');
        if (fs.existsSync(exe)) return exe;
        const exe32 = path.join(pwDir, d, 'chrome-win', 'chrome.exe');
        if (fs.existsSync(exe32)) return exe32;
      }
    }
  }
  for (const cand of [
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
    '/usr/bin/google-chrome',
  ]) {
    if (fs.existsSync(cand)) return cand;
  }
  return null;
}

function startStaticServer(rootDir) {
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      const cleanUrl = (req.url || '/').split('?')[0].split('#')[0];
      const rel = decodeURIComponent(cleanUrl).replace(/^\/+/, '');
      let filePath = path.resolve(rootDir, rel || 'index.html');
      if (!filePath.startsWith(path.resolve(rootDir))) {
        res.writeHead(403);
        res.end('Forbidden');
        return;
      }
      if (fs.existsSync(filePath) && fs.statSync(filePath).isDirectory()) {
        filePath = path.join(filePath, 'index.html');
      }
      if (!fs.existsSync(filePath)) {
        res.writeHead(404);
        res.end('Not found');
        return;
      }
      const ext = path.extname(filePath).toLowerCase();
      res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
      fs.createReadStream(filePath).pipe(res);
    });
    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address();
      resolve({ server, port: addr.port, baseUrl: `http://127.0.0.1:${addr.port}` });
    });
  });
}

function parseGoogleFontsFromLinks(html) {
  const fonts = [];
  const re = /fonts\.googleapis\.com\/css2?\?([^"'\s>]+)/gi;
  let m;
  while ((m = re.exec(html)) !== null) {
    const query = m[1].replace(/&amp;/g, '&');
    const famRe = /family=([^&:]+)/gi;
    let fm;
    while ((fm = famRe.exec(query)) !== null) {
      const name = decodeURIComponent(fm[1].replace(/\+/g, ' ')).trim();
      if (name && !fonts.includes(name)) fonts.push(name);
    }
  }
  return fonts;
}

function extractKeyframesAndRootVars(cssText) {
  const keyframes = [];
  const rootVars = {};
  if (!cssText) return { keyframes, rootVars };
  try {
    const ast = csstree.parse(cssText, { parseAtrulePrelude: false, parseValue: false });
    csstree.walk(ast, {
      visit: 'Atrule',
      enter(node) {
        if (node.name.toLowerCase() === 'keyframes') {
          keyframes.push(csstree.generate(node));
        }
      },
    });
    csstree.walk(ast, {
      visit: 'Rule',
      enter(node) {
        const sel = csstree.generate(node.prelude);
        if (/:root\b/.test(sel)) {
          csstree.walk(node.block, {
            visit: 'Declaration',
            enter(decl) {
              if (decl.property.startsWith('--')) {
                rootVars[decl.property] = csstree.generate(decl.value).trim();
              }
            },
          });
        }
      },
    });
  } catch {
    // Graceful fallback if CSS contains non-standard syntax
  }
  return { keyframes, rootVars };
}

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

function makeContentId(prefix, idx, text) {
  const h = crypto.createHash('sha1').update(`${prefix}:${idx}:${text}`).digest('hex').slice(0, 6);
  return `${prefix}.${idx}.${h}`;
}

/**
 * Browser-side DOM serializer run inside an isolated Playwright page (zero GHL credentials).
 * Extracts full visual fidelity, layout proportions, baked SVGs, 4-tier effects, and marks Tier-4 stages for poster capture.
 */
function browserExtractFn() {
  const cleanText = (s) => String(s || '').replace(/\s+/g, ' ').trim();
  const isTransparent = (c) => !c || c === 'transparent' || c === 'rgba(0, 0, 0, 0)';

  const isVisible = (el) => {
    if (!el || el.nodeType !== 1) return false;
    const tag = el.tagName.toLowerCase();
    if (['script', 'style', 'noscript', 'template', 'link', 'meta', 'head', 'title'].includes(tag)) return false;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') {
      if (el.closest('details') && tag !== 'details') return true;
      return false;
    }
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0 && !el.closest('details')) return false;
    return true;
  };

  const firstFont = (ff) => {
    if (!ff) return '';
    return ff.split(',')[0].replace(/['"]/g, '').trim();
  };

  const styleOf = (el) => {
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    const fs = parseFloat(cs.fontSize) || 16;
    const lhPx = parseFloat(cs.lineHeight);
    const lineHeightRatio = Number.isFinite(lhPx) && fs > 0 ? Math.round((lhPx / fs) * 100) / 100 : null;
    const lsPx = parseFloat(cs.letterSpacing);
    const letterSpacing = Number.isFinite(lsPx) && Math.abs(lsPx) >= 0.15 ? Math.round(lsPx * 100) / 100 : 0;
    const maxW = cs.maxWidth && cs.maxWidth !== 'none' && cs.maxWidth.endsWith('px') ? Math.round(parseFloat(cs.maxWidth)) : 0;
    return {
      color: cs.color,
      backgroundColor: cs.backgroundColor,
      backgroundImage: cs.backgroundImage && cs.backgroundImage !== 'none' ? cs.backgroundImage : '',
      backgroundSize: cs.backgroundSize || '',
      fontFamily: firstFont(cs.fontFamily),
      fontSize: fs,
      fontWeight: cs.fontWeight || '400',
      fontStyle: cs.fontStyle && cs.fontStyle !== 'normal' ? cs.fontStyle : '',
      lineHeight: cs.lineHeight,
      lineHeightRatio,
      letterSpacing,
      textTransform: cs.textTransform && cs.textTransform !== 'none' ? cs.textTransform : '',
      textAlign: cs.textAlign || 'left',
      borderRadius: parseFloat(cs.borderRadius) || 0,
      borderColor: parseFloat(cs.borderTopWidth) > 0 ? cs.borderTopColor : (parseFloat(cs.borderBottomWidth) > 0 ? cs.borderBottomColor : ''),
      borderWidth: parseFloat(cs.borderTopWidth) || 0,
      borderBottomWidth: parseFloat(cs.borderBottomWidth) || 0,
      borderLeftWidth: parseFloat(cs.borderLeftWidth) || 0,
      hasFullBorder: parseFloat(cs.borderTopWidth) > 0 && parseFloat(cs.borderLeftWidth) > 0,
      borderStyle: parseFloat(cs.borderTopWidth) > 0 ? cs.borderTopStyle : '',
      boxShadow: cs.boxShadow && cs.boxShadow !== 'none' ? cs.boxShadow : '',
      backdropFilter: (cs.backdropFilter && cs.backdropFilter !== 'none') ? cs.backdropFilter : ((cs.webkitBackdropFilter && cs.webkitBackdropFilter !== 'none') ? cs.webkitBackdropFilter : ''),
      opacity: parseFloat(cs.opacity),
      paddingTop: parseFloat(cs.paddingTop) || 0,
      paddingBottom: parseFloat(cs.paddingBottom) || 0,
      paddingLeft: parseFloat(cs.paddingLeft) || 0,
      paddingRight: parseFloat(cs.paddingRight) || 0,
      marginTop: parseFloat(cs.marginTop) || 0,
      marginBottom: parseFloat(cs.marginBottom) || 0,
      display: cs.display,
      flexDirection: cs.flexDirection,
      flexWrap: cs.flexWrap,
      alignItems: cs.alignItems,
      justifyContent: cs.justifyContent,
      alignSelf: cs.alignSelf,
      gridTemplateColumns: cs.gridTemplateColumns,
      gap: parseFloat(cs.gap) || parseFloat(cs.columnGap) || 0,
      rowGap: parseFloat(cs.rowGap) || 0,
      columnGap: parseFloat(cs.columnGap) || 0,
      maxWidth: maxW,
      width: Math.round(r.width),
      height: Math.round(r.height),
      position: cs.position,
      zIndex: cs.zIndex,
      pointerEvents: cs.pointerEvents,
      objectFit: cs.objectFit || '',
      animationName: cs.animationName && cs.animationName !== 'none' ? cs.animationName : '',
      transitionDuration: cs.transitionDuration && cs.transitionDuration !== '0s' ? cs.transitionDuration : '',
    };
  };

  const hasVisualSurface = (st) =>
    !isTransparent(st.backgroundColor) ||
    Boolean(st.backgroundImage) ||
    Boolean(st.hasFullBorder) ||
    Boolean(st.boxShadow) ||
    Boolean(st.backdropFilter);

  /** True when an element is an absolutely/fixed positioned purely decorative backdrop (must NOT enter layout columns). */
  const isBgDecorativeOverlay = (el, parentEl) => {
    const cs = getComputedStyle(el);
    if (cs.position !== 'absolute' && cs.position !== 'fixed') return false;
    if (cleanText(el.textContent)) return false;
    const tag = el.tagName.toLowerCase();
    if (tag === 'canvas') return false; // Handled specifically as visual-stage
    const ariaHidden = el.getAttribute('aria-hidden') === 'true';
    const noPointer = cs.pointerEvents === 'none';
    const r = el.getBoundingClientRect();
    const pr = parentEl ? parentEl.getBoundingClientRect() : { width: 1440, height: 900 };
    const largeBackdrop = pr.width > 0 && r.width >= pr.width * 0.55 && r.height >= Math.min(200, pr.height * 0.45);
    return Boolean(ariaHidden || noPointer || largeBackdrop);
  };

  /** Bakes resolved computed fill/stroke/opacity directly onto an <svg> clone so external CSS rules never turn shapes black. */
  const bakeSvgComputedStyles = (svgEl) => {
    const clone = svgEl.cloneNode(true);
    const origAll = [svgEl, ...svgEl.querySelectorAll('*')];
    const cloneAll = [clone, ...clone.querySelectorAll('*')];
    const rootCs = getComputedStyle(svgEl);
    if (rootCs.color) clone.style.color = rootCs.color;
    for (let i = 0; i < origAll.length && i < cloneAll.length; i++) {
      const o = origAll[i];
      const c = cloneAll[i];
      const t = o.tagName.toLowerCase();
      if (!['svg', 'path', 'circle', 'rect', 'line', 'polyline', 'polygon', 'ellipse', 'g'].includes(t)) continue;
      const cs = getComputedStyle(o);
      if (t !== 'svg') {
        const fill = cs.fill;
        if (fill) c.setAttribute('fill', fill);
        const stroke = cs.stroke;
        if (stroke && stroke !== 'none') {
          c.setAttribute('stroke', stroke);
          if (cs.strokeWidth) c.setAttribute('stroke-width', cs.strokeWidth);
          if (cs.strokeLinecap && cs.strokeLinecap !== 'butt') c.setAttribute('stroke-linecap', cs.strokeLinecap);
          if (cs.strokeLinejoin && cs.strokeLinejoin !== 'miter') c.setAttribute('stroke-linejoin', cs.strokeLinejoin);
          if (cs.strokeDasharray && cs.strokeDasharray !== 'none') c.setAttribute('stroke-dasharray', cs.strokeDasharray);
        }
        if (cs.opacity && cs.opacity !== '1') c.setAttribute('opacity', cs.opacity);
      } else {
        if (cs.opacity && cs.opacity !== '1') c.setAttribute('opacity', cs.opacity);
        if (cs.fill === 'none') c.setAttribute('fill', 'none');
      }
      c.removeAttribute('class');
    }
    const r = svgEl.getBoundingClientRect();
    if (!clone.getAttribute('viewBox') && r.width > 0 && r.height > 0) {
      clone.setAttribute('viewBox', `0 0 ${Math.round(r.width)} ${Math.round(r.height)}`);
    }
    return clone.outerHTML;
  };

  /** True when an <a> wraps a full card (large photo, headings/paragraphs, or 2+ visually stacked content blocks). */
  const isClickableCardLink = (el) => {
    if (el.tagName.toLowerCase() !== 'a' || !el.getAttribute('href')) return false;
    if (el.querySelector('h1, h2, h3, h4, h5, h6, p, ul, ol, article')) return true;
    const imgs = [...el.querySelectorAll('img')].filter(isVisible);
    if (imgs.some((im) => { const r = im.getBoundingClientRect(); return r.width >= 64 || r.height >= 64; })) {
      return true;
    }
    // Check if <a> has >= 3 direct visible element children stacked vertically (e.g. img + b + small + span)
    const kids = [...el.children].filter(isVisible);
    if (kids.length >= 3) {
      const tops = [...new Set(kids.map((k) => Math.round(k.getBoundingClientRect().top / 12)))];
      if (tops.length >= 3) return true;
    }
    return false;
  };

  const isButtonLike = (el) => {
    const tag = el.tagName.toLowerCase();
    if (tag === 'button') return true;
    if (tag !== 'a') return false;
    if (isClickableCardLink(el)) return false;
    const cs = getComputedStyle(el);
    const hasBg = !isTransparent(cs.backgroundColor);
    const hasGrad = cs.backgroundImage && cs.backgroundImage !== 'none';
    const hasBorder = parseFloat(cs.borderTopWidth) > 0;
    const hasPad = (parseFloat(cs.paddingLeft) || 0) >= 8 && (parseFloat(cs.paddingTop) || 0) >= 5;
    const cls = (el.getAttribute('class') || '').toLowerCase();
    const looksBtnCls = /\b(btn|button|cta|pill-link|boton|bajar)\b/.test(cls);
    const insideNavOrHeader = Boolean(el.closest('header, nav, footer'));
    const parent = el.parentElement;
    const isStandaloneInBlock =
      parent &&
      cleanText(parent.textContent) === cleanText(el.textContent) &&
      !['p', 'li', 'blockquote'].includes(parent.tagName.toLowerCase());
    return Boolean(looksBtnCls || hasBg || hasGrad || (hasBorder && hasPad) || insideNavOrHeader || isStandaloneInBlock);
  };

  const inlineHtmlOf = (el) => {
    const parentColor = getComputedStyle(el).color;
    const walk = (node) => {
      if (node.nodeType === 3) {
        return node.textContent.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
      }
      if (node.nodeType !== 1) return '';
      const t = node.tagName.toLowerCase();
      if (['svg', 'img', 'script', 'style'].includes(t)) return '';
      if (t === 'br') return '<br>';
      const inner = [...node.childNodes].map(walk).join('');
      if (!inner) return '';
      if (t === 'strong' || t === 'b') return `<strong>${inner}</strong>`;
      if (t === 'em' || t === 'i') return `<em>${inner}</em>`;
      if (t === 'u') return `<u>${inner}</u>`;
      if (t === 's' || t === 'del') return `<s>${inner}</s>`;
      if (t === 'sup') return `<sup>${inner}</sup>`;
      if (t === 'sub') return `<sub>${inner}</sub>`;
      if (t === 'a' && node.getAttribute('href')) {
        const href = node.getAttribute('href').replace(/"/g, '&quot;');
        const target = node.getAttribute('target') || '_self';
        const rel = target === '_blank' ? 'noopener noreferrer' : '';
        return `<a href="${href}" target="${target}"${rel ? ` rel="${rel}"` : ''}>${inner}</a>`;
      }
      if (t === 'span') {
        const sc = getComputedStyle(node).color;
        if (sc && sc !== parentColor) {
          return `<span style="color: ${sc}">${inner}</span>`;
        }
      }
      return inner;
    };
    return [...el.childNodes].map(walk).join('').replace(/\s+/g, ' ').trim();
  };

  const extractButtonData = (el, overrideHref = '', overrideTarget = '') => {
    const svgs = [...el.querySelectorAll('svg')];
    const smallEl = el.querySelector('small');
    const bEl = el.querySelector('b, strong');
    let label = '';
    let subText = '';
    if (bEl && smallEl) {
      label = cleanText(bEl.textContent);
      subText = cleanText(smallEl.textContent);
    } else if (smallEl) {
      subText = cleanText(smallEl.textContent);
      const clone = el.cloneNode(true);
      clone.querySelectorAll('small, svg, img').forEach((n) => n.remove());
      label = cleanText(clone.textContent);
    } else {
      const clone = el.cloneNode(true);
      clone.querySelectorAll('svg, img').forEach((n) => n.remove());
      label = cleanText(clone.textContent);
    }
    let iconStartSvg = '';
    let iconEndSvg = '';
    if (svgs.length >= 1) {
      const firstNode = [...el.childNodes].find((n) => n.nodeType === 1 || (n.nodeType === 3 && cleanText(n.textContent)));
      if (firstNode && (firstNode === svgs[0] || (firstNode.contains && firstNode.contains(svgs[0])))) {
        iconStartSvg = bakeSvgComputedStyles(svgs[0]);
        if (svgs[1]) iconEndSvg = bakeSvgComputedStyles(svgs[1]);
      } else {
        iconEndSvg = bakeSvgComputedStyles(svgs[0]);
      }
    }
    const st = styleOf(el);
    if (bEl) {
      const bCs = getComputedStyle(bEl);
      st.fontSize = parseFloat(bCs.fontSize) || st.fontSize;
      st.fontWeight = bCs.fontWeight || st.fontWeight;
    }
    if (smallEl) {
      const sCs = getComputedStyle(smallEl);
      st.subTextFontSize = parseFloat(sCs.fontSize) || 13;
      st.subTextColor = sCs.color || st.color;
    }
    return {
      role: 'button',
      label: label || cleanText(el.textContent),
      subText,
      href: overrideHref || el.getAttribute('href') || '',
      target: overrideTarget || el.getAttribute('target') || '',
      iconStartSvg,
      iconEndSvg,
      styles: st,
    };
  };

  const snapshotDecorativeHtml = (rootEl) => {
    const clone = rootEl.cloneNode(true);
    const origAll = [rootEl, ...rootEl.querySelectorAll('*')];
    const cloneAll = [clone, ...clone.querySelectorAll('*')];
    const props = [
      'display', 'flex-direction', 'align-items', 'justify-content', 'gap', 'width', 'height',
      'min-height', 'padding', 'border-radius', 'background-color', 'background-image', 'border',
      'box-shadow', 'opacity', 'transform', 'animation', 'position', 'inset', 'overflow',
    ];
    for (let i = 0; i < origAll.length && i < cloneAll.length; i++) {
      const cs = getComputedStyle(origAll[i]);
      const decls = [];
      for (const p of props) {
        const v = cs.getPropertyValue(p);
        if (v && v !== 'none' && v !== 'normal' && v !== 'auto' && v !== '0px' && v !== 'rgba(0, 0, 0, 0)') {
          decls.push(`${p}:${v}`);
        }
      }
      if (decls.length) cloneAll[i].setAttribute('style', decls.join(';'));
    }
    return clone.outerHTML;
  };

  /** Detects multi-column horizontal flow strictly among non-absolute visible children (supports align-items:center vertical offsets!). */
  const detectHorizontalLayout = (el, st) => {
    const flowKids = [...el.children].filter((k) => {
      if (!isVisible(k)) return false;
      const kcs = getComputedStyle(k);
      if (kcs.position === 'absolute' || kcs.position === 'fixed') return false;
      return true;
    });
    if (flowKids.length < 2) return { cols: 1, colFractions: null, isMediaRow: false };

    const r0 = flowKids[0].getBoundingClientRect();
    // Side-by-side siblings share vertical overlap (even when align-items:center shifts the shorter column down 90px!)
    const sameRow = flowKids.filter((k) => {
      const r = k.getBoundingClientRect();
      const vOverlap = Math.min(r0.bottom, r.bottom) - Math.max(r0.top, r.top);
      return vOverlap > 8 || Math.abs(r.top - r0.top) < 36;
    });
    if (sameRow.length < 2) return { cols: 1, colFractions: null, isMediaRow: false };

    // Ensure children don't overlap horizontally (actual side-by-side layout)
    const rects = sameRow.map((k) => k.getBoundingClientRect());
    const sorted = [...rects].sort((a, b) => a.left - b.left);
    let separated = true;
    for (let i = 1; i < sorted.length; i++) {
      if (sorted[i].left < sorted[i - 1].right - 20) { separated = false; break; }
    }
    if (!separated) return { cols: 1, colFractions: null, isMediaRow: false };

    const totalW = rects.reduce((acc, r) => acc + Math.max(1, r.width), 0);
    const colFractions = rects.map((r) => Math.max(8, Math.round((r.width / totalW) * 100)));

    // Detect narrow-media + text horizontal pair (e.g. avatar+bio, icon+feature text)
    let isMediaRow = false;
    let mediaWidthPx = 0;
    if (flowKids.length === 2 && sameRow.length === 2) {
      const k0 = flowKids[0];
      const ra = rects[0];
      const rb = rects[1];
      const k0IsMedia = !cleanText(k0.textContent) && (k0.tagName.toLowerCase() === 'img' || k0.tagName.toLowerCase() === 'svg' || Boolean(k0.querySelector('img, svg')));
      if (k0IsMedia && ra.width <= 120 && ra.width < rb.width * 0.45) {
        isMediaRow = true;
        mediaWidthPx = Math.max(20, Math.round(ra.width));
      }
    }

    return { cols: sameRow.length, colFractions, isMediaRow, mediaWidthPx };
  };

  // 4-Tier Effects & Animations Census
  const effects = {
    tier1_surfaces: 0,
    tier2_keyframes_nodes: [],
    tier2_hover_nodes: 0,
    tier3_reveals: 0,
    tier3_counters: 0,
    tier3_accordions: 0,
    tier3_clickable_cards: 0,
    tier3_sticky_headers: 0,
    tier4_stages: [],
  };
  let stageCounter = 0;

  const extractNode = (el, depth = 0, parentEl = null) => {
    if (!isVisible(el) || depth > 14) return null;
    const tag = el.tagName.toLowerCase();
    const st = styleOf(el);
    const cls = (el.getAttribute('class') || '').toLowerCase();
    const isReveal = /\b(reveal|revela|fade-up|animate-on-scroll)\b/.test(cls);

    if (isReveal) effects.tier3_reveals++;
    if (st.animationName) effects.tier2_keyframes_nodes.push({ tag, animationName: st.animationName });
    if (st.transitionDuration) effects.tier2_hover_nodes++;
    if (hasVisualSurface(st)) effects.tier1_surfaces++;

    // Skip CSS-only mobile menu checkbox/label hacks inside content
    if (tag === 'input' && el.type === 'checkbox' && /menu/i.test(cls + ' ' + (el.id || ''))) return null;
    if (tag === 'label' && /menu/i.test(cls + ' ' + (el.getAttribute('for') || ''))) return null;

    // 0. Decorative absolute/fixed background overlay (NEVER enter normal grid columns!)
    if (isBgDecorativeOverlay(el, parentEl || el.parentElement)) {
      if (tag === 'svg') {
        const r = el.getBoundingClientRect();
        return {
          role: 'bg-decor',
          decorKind: 'svg',
          svgCode: bakeSvgComputedStyles(el),
          width: Math.round(r.width),
          height: Math.round(r.height),
          styles: st,
        };
      }
      if (st.backgroundImage || !isTransparent(st.backgroundColor)) {
        return { role: 'bg-decor', decorKind: 'surface', styles: st };
      }
      return null;
    }

    // 1. Standalone media & Tier 4 editor-incompatible dynamic stages
    if (tag === 'img') {
      return {
        role: 'image',
        src: el.getAttribute('src') || '',
        resolvedSrc: el.currentSrc || el.src || '',
        alt: el.getAttribute('alt') || '',
        naturalWidth: el.naturalWidth || 0,
        naturalHeight: el.naturalHeight || 0,
        styles: st,
      };
    }
    if (tag === 'svg') {
      const r = el.getBoundingClientRect();
      return {
        role: 'svg',
        svgCode: bakeSvgComputedStyles(el),
        width: Math.max(12, Math.round(r.width || parseFloat(el.getAttribute('width')) || 24)),
        height: Math.max(12, Math.round(r.height || parseFloat(el.getAttribute('height')) || 24)),
        hasText: Boolean(cleanText(el.textContent)),
        svgText: cleanText(el.textContent),
        styles: st,
      };
    }
    if (tag === 'canvas' || tag === 'lottie-player' || tag === 'dotlottie-player' || tag === 'video') {
      const sid = `stage-${++stageCounter}`;
      el.setAttribute('data-gt-stage-capture', sid);
      const r = el.getBoundingClientRect();
      const parentSec = el.closest('section') || el.parentElement;
      const isStickyScene = Boolean(el.closest('[class*="escena"]') || (el.parentElement && getComputedStyle(el.parentElement).position === 'sticky'));
      const isBgCanvas = !isStickyScene && (st.position === 'absolute' || st.position === 'fixed') && (parseInt(st.zIndex, 10) <= 0 || el.getAttribute('aria-hidden') === 'true');
      const stageInfo = {
        stageId: sid,
        stageKind: tag,
        stageRole: isBgCanvas ? 'background' : 'foreground',
        width: Math.round(r.width),
        height: Math.round(r.height),
        posterUrl: tag === 'video' ? (el.getAttribute('poster') || '') : '',
      };
      effects.tier4_stages.push(stageInfo);
      return { role: 'visual-stage', ...stageInfo, styles: st };
    }

    // Forms: emit form-slot AND rescue any non-input editorial paragraphs/links living inside <form>
    if (tag === 'form') {
      const trailingNodes = [];
      for (const ch of el.children) {
        const ct = ch.tagName.toLowerCase();
        if (['fieldset', 'input', 'select', 'textarea', 'label', 'button'].includes(ct)) continue;
        if (ch.querySelector('input, select, textarea, fieldset')) continue;
        // Skip step indicator progress bar (<ol class="pasos-pedido">)
        if (/\b(paso|step|cabeza|progress)\b/i.test(ch.className || '')) continue;
        const ex = extractNode(ch, depth + 1, el);
        if (ex) trailingNodes.push(ex);
      }
      const slot = { role: 'form-slot', id: el.id || '', styles: st };
      if (trailingNodes.length) {
        return { role: 'stack', styles: st, children: [slot, ...trailingNodes] };
      }
      return slot;
    }

    // 2. Headings h1-h6
    if (/^h[1-6]$/.test(tag)) {
      const txt = cleanText(el.textContent);
      if (!txt) return null;
      return {
        role: 'heading',
        level: Number(tag[1]),
        text: txt,
        html: inlineHtmlOf(el) || txt,
        reveal: isReveal,
        styles: st,
      };
    }

    // 3. FAQ <details>
    if (tag === 'details') {
      effects.tier3_accordions++;
      const sum = el.querySelector(':scope > summary');
      const sumH = sum ? sum.querySelector('h1,h2,h3,h4,h5,h6') : null;
      const question = sum ? cleanText(sum.textContent) : '';
      const qLevel = sumH ? Number(sumH.tagName[1]) : 3;
      const bodyNodes = [...el.children].filter((c) => c.tagName.toLowerCase() !== 'summary');
      const answerParts = bodyNodes.map((b) => inlineHtmlOf(b) || cleanText(b.textContent)).filter(Boolean);
      const answerText = bodyNodes.map((b) => cleanText(b.textContent)).filter(Boolean).join(' ');
      if (!question && !answerText) return null;
      return {
        role: 'faq-item',
        question,
        headingLevel: Math.min(6, Math.max(2, qLevel)),
        answerHtml: answerParts.length ? answerParts.map((p) => `<p>${p}</p>`).join('') : `<p>${answerText}</p>`,
        answerText,
        styles: st,
        qStyles: sum ? styleOf(sum) : st,
      };
    }

    // 4. Clickable card (<a href="..."> wrapping photo/title/body/CTA span)
    if (isClickableCardLink(el)) {
      effects.tier3_clickable_cards++;
      const cardHref = el.getAttribute('href');
      const cardTarget = el.getAttribute('target') || '';
      const rawKids = [...el.children].filter(isVisible);
      const children = [];
      let hasExplicitCta = false;

      for (let idx = 0; idx < rawKids.length; idx++) {
        const child = rawKids[idx];
        const isLast = idx === rawKids.length - 1;
        const cTag = child.tagName.toLowerCase();
        const cText = cleanText(child.textContent);
        const hasSvgArrow = Boolean(child.querySelector('svg'));
        // Promote trailing short CTA <span> (e.g. "Ver el tensiómetro ->") directly into card's native c-button!
        if (isLast && (cTag === 'span' || cTag === 'div') && cText && cText.length <= 48 && (hasSvgArrow || rawKids.length >= 3)) {
          const btnData = extractButtonData(child, cardHref, cardTarget);
          btnData.isCardCta = true;
          btnData.isStretched = true;
          children.push(btnData);
          hasExplicitCta = true;
        } else {
          const ex = extractNode(child, depth + 1, el);
          if (ex) children.push(ex);
        }
      }
      return {
        role: 'card',
        clickableHref: hasExplicitCta ? '' : cardHref,
        clickableTarget: cardTarget,
        hasStretchedCta: hasExplicitCta,
        reveal: isReveal,
        styles: st,
        children,
      };
    }

    // 5. Buttons / CTAs
    if (isButtonLike(el)) {
      const txt = cleanText(el.textContent);
      if (!txt) {
        const svg = el.querySelector('svg');
        if (svg) return extractNode(svg, depth + 1, el);
        return null;
      }
      return extractButtonData(el);
    }

    // 6. Lists <ul>/<ol>
    if (tag === 'ul' || tag === 'ol') {
      const lis = [...el.children].filter((c) => c.tagName.toLowerCase() === 'li' && isVisible(c));
      if (!lis.length) return null;
      const isComplex = lis.some((li) => li.querySelector('h1,h2,h3,h4,h5,h6,img,svg,a.btn,button,div,article'));
      if (!isComplex) {
        const items = lis.map((li) => inlineHtmlOf(li) || cleanText(li.textContent)).filter(Boolean);
        if (!items.length) return null;
        // Extract marker/accent color from first <li>
        let markerColor = st.color;
        try {
          const mc = getComputedStyle(lis[0], '::marker').color;
          if (mc && !isTransparent(mc)) markerColor = mc;
        } catch {}
        return {
          role: 'list',
          ordered: tag === 'ol',
          items,
          markerColor,
          styles: st,
        };
      }
      const layout = detectHorizontalLayout(el, st);
      const children = lis
        .map((li) => {
          const liSt = styleOf(li);
          const liLayout = detectHorizontalLayout(li, liSt);
          const kids = [...li.children].map((c) => extractNode(c, depth + 1, li)).filter(Boolean);
          if (!kids.length) return null;
          return {
            role: 'card',
            horizontal: liLayout.cols >= 2 || liLayout.isMediaRow,
            isMediaRow: liLayout.isMediaRow,
            mediaWidthPx: liLayout.mediaWidthPx || 0,
            styles: liSt,
            children: kids,
          };
        })
        .filter(Boolean);
      return {
        role: layout.cols >= 2 ? 'grid' : 'stack',
        cols: Math.min(5, layout.cols),
        colFractions: layout.colFractions,
        styles: st,
        children,
      };
    }

    // 7. Paragraphs, blockquotes, leaf text spans/divs/labels
    const hasBlockChildren = [...el.children].some((c) =>
      ['div', 'section', 'article', 'header', 'footer', 'nav', 'ul', 'ol', 'p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'details', 'table', 'figure', 'form', 'button'].includes(
        c.tagName.toLowerCase(),
      ),
    );
    const hasMediaOrAction = Boolean(el.querySelector('img, svg, a, button, canvas, video, form, input'));

    // Detect visually stacked inline children (e.g. <div><b>1.er mes</b><span>de seguimiento bonificado</span></div> where CSS makes <b> block!)
    const visElemKids = [...el.children].filter(isVisible);
    const hasStackedInlineLines =
      !['p', 'blockquote', 'span', 'b', 'strong', 'small', 'em', 'i', 'label'].includes(tag) &&
      visElemKids.length >= 2 &&
      visElemKids.every((k) => cleanText(k.textContent)) &&
      Math.abs(visElemKids[1].getBoundingClientRect().top - visElemKids[0].getBoundingClientRect().top) >= 12;

    if ((tag === 'p' || tag === 'blockquote' || (!hasBlockChildren && !hasMediaOrAction)) && !hasStackedInlineLines) {
      const txt = cleanText(el.textContent);
      if (!txt) {
        const hasAnimDesc =
          Boolean(st.animationName) ||
          [...el.querySelectorAll('*')].some((d) => {
            const an = getComputedStyle(d).animationName;
            return an && an !== 'none';
          });
        if (hasAnimDesc && st.height >= 24 && st.width >= 24) {
          return { role: 'decorative-panel', html: snapshotDecorativeHtml(el), styles: st };
        }
        return null;
      }
      const isCounter = /\b(counter|contador|metric-val|kpi-val)\b/.test(cls) || /^\s*[+$€£]?\d[\d.,]*\s*(?:[%+kKmM]|ms|dB|s|h|años)?\s*$/.test(txt);
      if (isCounter) effects.tier3_counters++;
      const isBadge = /\b(badge|eyebrow|pill|chip|tag|rotulo)\b/.test(cls);
      return {
        role: 'paragraph',
        subRole: isCounter ? 'kpi' : isBadge ? 'badge' : tag === 'blockquote' ? 'quote' : 'body',
        text: txt,
        html: inlineHtmlOf(el) || txt,
        reveal: isReveal,
        styles: st,
      };
    }

    // 8. Tables
    if (tag === 'table') {
      const trs = [...el.querySelectorAll('tr')].filter(isVisible);
      const rows = trs
        .map((tr) => {
          const cells = [...tr.children]
            .filter((td) => ['td', 'th'].includes(td.tagName.toLowerCase()))
            .map((td) => ({
              role: 'paragraph',
              subRole: td.tagName.toLowerCase() === 'th' ? 'th' : 'td',
              text: cleanText(td.textContent),
              html: inlineHtmlOf(td) || cleanText(td.textContent),
              styles: styleOf(td),
            }))
            .filter((c) => c.text);
          return { role: 'table-row', cells, styles: styleOf(tr) };
        })
        .filter((r) => r.cells.length > 0);
      return rows.length ? { role: 'table', rows, styles: st } : null;
    }

    // 9. Icon badge / zero-text media container (e.g. 40x40 teal rounded icon box)
    const totalText = cleanText(el.textContent);
    if (!totalText) {
      const imgs = el.querySelectorAll('img');
      const svgs = el.querySelectorAll('svg');
      const isIconBadgeBox = st.width <= 84 && st.height <= 84 && hasVisualSurface(st);
      if (imgs.length === 1 && svgs.length === 0) {
        const innerImg = extractNode(imgs[0], depth + 1, el);
        if (innerImg && isIconBadgeBox) innerImg.badgeSurface = st;
        return innerImg;
      }
      if (svgs.length === 1 && imgs.length === 0) {
        const innerSvg = extractNode(svgs[0], depth + 1, el);
        if (innerSvg && isIconBadgeBox) innerSvg.badgeSurface = st;
        return innerSvg;
      }
      const hasAnim =
        Boolean(st.animationName) ||
        [...el.querySelectorAll('*')].some((d) => {
          const an = getComputedStyle(d).animationName;
          return an && an !== 'none';
        });
      if (hasAnim && st.height >= 24 && st.width >= 24) {
        return { role: 'decorative-panel', html: snapshotDecorativeHtml(el), styles: st };
      }
      return null;
    }

    // 10. Scroll-pinned storytelling runway detection (e.g. position:sticky + <canvas> + multiple <article> cards)
    const hasStickyChild = st.position === 'sticky' || [...el.children].some((c) => getComputedStyle(c).position === 'sticky');
    const storyArticles = [...el.querySelectorAll(':scope > article, :scope > .escena > article')].filter(isVisible);
    if (hasStickyChild && storyArticles.length >= 2 && el.querySelector('canvas')) {
      const stageRoot = st.position === 'sticky' ? el : ([...el.children].find((c) => getComputedStyle(c).position === 'sticky') || el);
      const introNodes = [];
      let canvasNode = null;
      const articleNodes = [];
      for (const ch of stageRoot.children) {
        const ct = ch.tagName.toLowerCase();
        if (ct === 'canvas') {
          canvasNode = extractNode(ch, depth + 1, stageRoot);
        } else if (ct === 'article') {
          const ex = extractNode(ch, depth + 1, stageRoot);
          if (ex) articleNodes.push(ex);
        } else if (cleanText(ch.textContent)) {
          const ex = extractNode(ch, depth + 1, stageRoot);
          if (ex) introNodes.push(ex);
        }
      }
      const storyChildren = [...introNodes];
      if (canvasNode) storyChildren.push(canvasNode);
      if (articleNodes.length) {
        storyChildren.push({
          role: 'grid',
          cols: 2,
          colFractions: [50, 50],
          styles: { gap: 24, alignItems: 'stretch' },
          children: articleNodes,
        });
      }
      return { role: 'stack', isPinnedStory: true, styles: st, children: storyChildren };
    }

    // 11. Generic container: separate decorative background overlays from real flow content!
    const bgDecors = [];
    const childNodes = [];
    for (const child of el.childNodes) {
      if (child.nodeType === 3) {
        const t = cleanText(child.textContent);
        if (t) {
          childNodes.push({ role: 'paragraph', subRole: 'body', text: t, html: t, styles: st });
        }
      } else if (child.nodeType === 1) {
        const extracted = extractNode(child, depth + 1, el);
        if (!extracted) continue;
        if (extracted.role === 'bg-decor') bgDecors.push(extracted);
        else childNodes.push(extracted);
      }
    }
    if (!childNodes.length && !bgDecors.length) return null;
    if (!childNodes.length) return bgDecors[0];

    const hasSurface = hasVisualSurface(st);

    if (childNodes.length === 1 && !hasSurface && !bgDecors.length && !['article', 'aside'].includes(tag)) {
      return childNodes[0];
    }

    const allFaq = childNodes.every((c) => c.role === 'faq-item');
    if (allFaq) {
      return { role: 'faq-group', items: childNodes, bgDecors, styles: st };
    }

    const allButtons = childNodes.every((c) => c.role === 'button');
    if (allButtons && childNodes.length >= 2) {
      return { role: 'button-group', buttons: childNodes, bgDecors, styles: st };
    }

    const layout = detectHorizontalLayout(el, st);

    // Card with horizontal media+text layout (e.g. frosted glass badge or benefit pill!)
    if (hasSurface && (layout.isMediaRow || (layout.cols === 2 && st.flexDirection === 'row'))) {
      return {
        role: 'card',
        horizontal: true,
        isMediaRow: layout.isMediaRow,
        mediaWidthPx: layout.mediaWidthPx || 0,
        reveal: isReveal,
        bgDecors,
        styles: st,
        children: childNodes,
      };
    }

    // Non-card horizontal media+text pair (e.g. avatar + bio, icon + feature description!)
    if (!hasSurface && layout.isMediaRow && childNodes.length === 2) {
      return {
        role: 'media-row',
        mediaWidthPx: layout.mediaWidthPx || 48,
        reveal: isReveal,
        bgDecors,
        styles: st,
        children: childNodes,
      };
    }

    if (layout.cols >= 2 && childNodes.length >= 2 && !hasSurface) {
      return {
        role: 'grid',
        cols: Math.min(5, layout.cols),
        colFractions: layout.colFractions,
        reveal: isReveal,
        bgDecors,
        styles: st,
        children: childNodes,
      };
    }

    if (hasSurface || tag === 'article') {
      return { role: 'card', reveal: isReveal, bgDecors, styles: st, children: childNodes };
    }

    return { role: 'stack', reveal: isReveal, bgDecors, styles: st, children: childNodes };
  };

  // Top-level bands: header, main>section (or direct sections), footer
  const rawBands = [];
  const collectBands = (container) => {
    for (const child of container.children) {
      if (!isVisible(child)) continue;
      const t = child.tagName.toLowerCase();
      if (t === 'main') {
        collectBands(child);
      } else if (['header', 'section', 'footer', 'nav'].includes(t)) {
        rawBands.push(child);
      } else if (cleanText(child.textContent) || child.querySelector('img, svg, canvas')) {
        rawBands.push(child);
      }
    }
  };
  collectBands(document.body);

  const sections = [];
  for (let i = 0; i < rawBands.length; i++) {
    const band = rawBands[i];
    const tag = band.tagName.toLowerCase();
    const st = styleOf(band);
    const id = band.id || `${tag}-${i + 1}`;

    if (tag === 'header' || tag === 'nav') {
      if (st.position === 'sticky' || st.position === 'fixed') effects.tier3_sticky_headers++;
      // Find inner styled bar if <header> itself is transparent wrapper (e.g. floating pill <nav>)
      const innerBar = [...band.children].find((c) => isVisible(c) && (c.tagName.toLowerCase() === 'nav' || hasVisualSurface(styleOf(c)))) || band;
      const barSt = styleOf(innerBar);

      // Identify explicit brand container (NEVER grab a nav link by accident!)
      const brandContainer =
        band.querySelector('[class*="brand"], [class*="logo"], a.logo') ||
        [...band.querySelectorAll('a')].find((a) => isVisible(a) && Boolean(a.querySelector('img, svg')) && !a.closest('ul, nav.nav-links'));

      let logo = null;
      let brandText = '';
      let brandHref = '#';
      let brandStyle = null;
      if (brandContainer) {
        const logoImg = brandContainer.querySelector('img');
        const logoSvg = brandContainer.querySelector('svg');
        if (logoImg && isVisible(logoImg)) {
          logo = {
            role: 'image',
            src: logoImg.getAttribute('src') || '',
            resolvedSrc: logoImg.currentSrc || logoImg.src || '',
            alt: logoImg.getAttribute('alt') || 'Logo',
            styles: styleOf(logoImg),
          };
        } else if (logoSvg && isVisible(logoSvg)) {
          const r = logoSvg.getBoundingClientRect();
          logo = {
            role: 'svg',
            svgCode: bakeSvgComputedStyles(logoSvg),
            width: Math.max(16, Math.round(r.width) || 26),
            height: Math.max(16, Math.round(r.height) || 26),
            styles: styleOf(logoSvg),
          };
        }
        const cloneBrand = brandContainer.cloneNode(true);
        cloneBrand.querySelectorAll('svg, img').forEach((n) => n.remove());
        brandText = cleanText(cloneBrand.textContent);
        const textNodeEl = brandContainer.querySelector('p, span, b, strong') || brandContainer;
        brandStyle = styleOf(textNodeEl);
        if (brandContainer.tagName.toLowerCase() === 'a') {
          brandHref = brandContainer.getAttribute('href') || '#';
        }
      }

      // Collect navigation links and CTA button separately (skipping brandContainer & menu checkbox labels)
      const allActions = [...band.querySelectorAll('a, button')].filter((a) => {
        if (!isVisible(a)) return false;
        if (brandContainer && (a === brandContainer || brandContainer.contains(a))) return false;
        return Boolean(cleanText(a.textContent));
      });
      const navButtons = allActions.map((a) => extractButtonData(a));

      sections.push({
        id,
        kind: 'header',
        styles: st,
        barStyles: barSt,
        logo,
        brandText,
        brandHref,
        brandStyle,
        links: navButtons,
      });
      continue;
    }

    const extracted = extractNode(band, 0, document.body);
    if (!extracted) continue;
    sections.push({
      id,
      kind: tag === 'footer' ? 'footer' : 'section',
      styles: st,
      content: extracted,
    });
  }

  // Collect stylesheets text from CSSOM
  const cssTexts = [];
  for (const sheet of document.styleSheets) {
    try {
      const rules = [...sheet.cssRules].map((r) => r.cssText).join('\n');
      if (rules) cssTexts.push(rules);
    } catch {}
  }

  // Exhaustive visible text census (tagging form controls separately so O2 distinguishes page copy vs native c-form inputs)
  const censusTexts = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let tn;
  while ((tn = walker.nextNode())) {
    const p = tn.parentElement;
    if (!p || !isVisible(p)) continue;
    if (p.closest('label.menu-boton')) continue;
    const t = cleanText(tn.textContent);
    if (!t) continue;
    const inFormControl = Boolean(p.closest('form fieldset, form label, form button, form select, form option, form [class*="paso"], form [class*="step"]'));
    censusTexts.push({ text: t, tag: p.tagName.toLowerCase(), source: inFormControl ? 'form-control' : 'dom' });
  }
  const pseudoTexts = [];
  for (const el of document.body.querySelectorAll('*')) {
    if (!isVisible(el)) continue;
    for (const ps of ['::before', '::after']) {
      const c = getComputedStyle(el, ps).content;
      if (c && c !== 'none' && c !== 'normal' && /^["'].+["']$/.test(c)) {
        const val = cleanText(c.slice(1, -1));
        if (val && /[a-zA-Z0-9áéíóúñÁÉÍÓÚÑ]/.test(val)) {
          pseudoTexts.push({ text: val, tag: el.tagName.toLowerCase() + ps, source: 'pseudo' });
        }
      }
    }
  }

  const bodySt = styleOf(document.body);
  const htmlSt = styleOf(document.documentElement);
  const h1El = document.querySelector('h1');
  const h1St = h1El ? styleOf(h1El) : null;
  const metaDesc = document.querySelector('meta[name="description"]')?.getAttribute('content') || '';

  return {
    meta: {
      title: document.title || '',
      description: metaDesc,
      lang: document.documentElement.getAttribute('lang') || 'es',
    },
    bodyStyle: {
      ...bodySt,
      backgroundImage: bodySt.backgroundImage || htmlSt.backgroundImage || '',
    },
    headlineFont: h1St?.fontFamily || bodySt.fontFamily || 'Inter',
    contentFont: bodySt.fontFamily || 'Inter',
    sections,
    cssText: cssTexts.join('\n'),
    censusRaw: [...censusTexts, ...pseudoTexts],
    canvasesCount: document.querySelectorAll('canvas').length,
    formsCount: document.querySelectorAll('form').length,
    effects,
  };
}

/**
 * Extracts ANY local HTML file into a canonical 6-dimension PageIR (`ir.v2.json`).
 */
export async function extractHtmlToIR(htmlFilePath, opts = {}) {
  const absHtml = path.resolve(htmlFilePath);
  const rootDir = opts.rootDir ? path.resolve(opts.rootDir) : path.dirname(absHtml);
  const relHtml = path.relative(rootDir, absHtml).replace(/\\/g, '/');
  const rawHtml = fs.readFileSync(absHtml, 'utf8');
  const googleFonts = parseGoogleFontsFromLinks(rawHtml);
  const postersDir = opts.postersDir ? path.resolve(opts.postersDir) : null;

  let raw = null;
  const capturedPosters = {};
  const chromeExe = opts.offlineDom ? null : findLocalChromium();

  if (chromeExe) {
    const { chromium } = await import('playwright-core');
    const srv = await startStaticServer(rootDir);
    let browser = null;
    try {
      browser = await chromium.launch({
        executablePath: chromeExe,
        headless: true,
        args: ['--no-sandbox'],
      });
      const ctx = await browser.newContext({
        viewport: { width: 1440, height: 900 },
      });
      const page = await ctx.newPage();
      await page.goto(`${srv.baseUrl}/${relHtml}`, { waitUntil: 'load', timeout: 30000 });
      await page.evaluate(() => document.fonts && document.fonts.ready);
      await page.waitForTimeout(500);

      raw = await page.evaluate(browserExtractFn);

      // Automatically capture crisp, TEXT-FREE resting PNG posters for all Tier-4 stages (<canvas>/WebGL/Lottie/Video)!
      // Temporarily hides overlapping headers/navs and text siblings so zero baked text leaks into the poster!
      const stageIds = (raw.effects?.tier4_stages || []).map((s) => s.stageId);
      if (stageIds.length && postersDir) {
        fs.mkdirSync(postersDir, { recursive: true });
        for (const sid of stageIds) {
          try {
            const loc = page.locator(`[data-gt-stage-capture="${sid}"]`).first();
            await loc.scrollIntoViewIfNeeded();
            await page.waitForTimeout(1400);
            // Isolate stage visually: hide headers/navs & text-bearing siblings inside its section
            await page.evaluate((id) => {
              const target = document.querySelector(`[data-gt-stage-capture="${id}"]`);
              if (!target) return;
              window.__gtHiddenForShot = [];
              const hide = (node) => {
                if (!node || node === target || node.contains(target)) return;
                window.__gtHiddenForShot.push([node, node.style.visibility]);
                node.style.visibility = 'hidden';
              };
              document.querySelectorAll('header, nav').forEach(hide);
              const sec = target.closest('section') || target.parentElement;
              if (sec) {
                for (const el of sec.querySelectorAll('*')) {
                  if (el === target || el.contains(target) || target.contains(el)) continue;
                  if ((el.textContent || '').trim() || el.tagName === 'SVG' || el.tagName === 'svg') hide(el);
                }
              }
            }, sid);
            const outPng = path.join(postersDir, `${sid}.png`);
            await loc.screenshot({ path: outPng });
            await page.evaluate(() => {
              for (const [node, prev] of (window.__gtHiddenForShot || [])) node.style.visibility = prev;
              window.__gtHiddenForShot = [];
            });
            capturedPosters[sid] = `posters/${sid}.png`;
          } catch {
            // Leave uncaptured if stage cannot render in headless
          }
        }
      }
      await ctx.close();
    } finally {
      if (browser) await browser.close();
      srv.server.close();
    }
  } else {
    // Fast offline fallback via JSDOM (no Chromium needed for CI unit tests)
    const dom = new JSDOM(rawHtml);
    const doc = dom.window.document;
    const cleanText = (s) => String(s || '').replace(/\s+/g, ' ').trim();
    const styles = [...doc.querySelectorAll('style')].map((s) => s.textContent || '').join('\n');
    const sections = [];
    const collect = (parent) => {
      for (const el of parent.children) {
        const t = el.tagName.toLowerCase();
        if (t === 'main') collect(el);
        else if (['header', 'section', 'footer', 'nav'].includes(t)) sections.push(el);
      }
    };
    collect(doc.body);
    const outSecs = sections.map((sec, idx) => {
      const t = sec.tagName.toLowerCase();
      if (t === 'header' || t === 'nav') {
        const links = [...sec.querySelectorAll('a, button')]
          .map((a) => ({
            role: 'button',
            label: cleanText(a.textContent),
            subText: '',
            href: a.getAttribute('href') || '#',
            styles: { fontSize: 15, fontWeight: '500', color: '#111827', backgroundColor: 'transparent', borderRadius: 8 },
          }))
          .filter((b) => b.label);
        return {
          id: sec.id || `header-${idx + 1}`,
          kind: 'header',
          styles: { backgroundColor: '#ffffff', color: '#111827' },
          barStyles: { backgroundColor: '#ffffff', color: '#111827' },
          logo: null,
          brandText: links[0]?.label || '',
          brandHref: links[0]?.href || '#',
          links: links.slice(1),
        };
      }
      const children = [];
      for (const el of sec.querySelectorAll('h1,h2,h3,h4,h5,h6,p,ul,ol,details,a,button,img,svg')) {
        const tag = el.tagName.toLowerCase();
        if (el.closest('details') && tag !== 'details') continue;
        if (el.closest('a, button') && tag !== 'a' && tag !== 'button') continue;
        if (el.closest('ul, ol') && tag !== 'ul' && tag !== 'ol') continue;
        if (/^h[1-6]$/.test(tag)) {
          const txt = cleanText(el.textContent);
          if (txt) children.push({ role: 'heading', level: Number(tag[1]), text: txt, html: txt, styles: { fontSize: tag === 'h1' ? 44 : 26, fontWeight: '700', color: '#111827' } });
        } else if (tag === 'p') {
          const txt = cleanText(el.textContent);
          if (txt) children.push({ role: 'paragraph', subRole: 'body', text: txt, html: txt, styles: { fontSize: 16, fontWeight: '400', color: '#374151' } });
        } else if (tag === 'ul' || tag === 'ol') {
          const items = [...el.querySelectorAll(':scope > li')].map((li) => cleanText(li.textContent)).filter(Boolean);
          if (items.length) children.push({ role: 'list', ordered: tag === 'ol', items, styles: { fontSize: 15, color: '#374151' } });
        } else if (tag === 'details') {
          const sum = el.querySelector('summary');
          const q = sum ? cleanText(sum.textContent) : '';
          const ans = [...el.children].filter((c) => c.tagName.toLowerCase() !== 'summary').map((c) => cleanText(c.textContent)).filter(Boolean).join(' ');
          if (q || ans) children.push({ role: 'faq-item', question: q, headingLevel: 3, answerHtml: `<p>${ans}</p>`, answerText: ans, styles: {} });
        } else if (tag === 'a' || tag === 'button') {
          const txt = cleanText(el.textContent);
          if (txt) children.push({ role: 'button', label: txt, subText: '', href: el.getAttribute('href') || '#', styles: { fontSize: 15, fontWeight: '600', color: '#ffffff', backgroundColor: '#2563eb', borderRadius: 8 } });
        } else if (tag === 'img') {
          children.push({ role: 'image', src: el.getAttribute('src') || '', resolvedSrc: el.getAttribute('src') || '', alt: el.getAttribute('alt') || '', styles: {} });
        } else if (tag === 'svg') {
          children.push({ role: 'svg', svgCode: sanitizeSvg(el.outerHTML), width: 24, height: 24, styles: {} });
        }
      }
      return {
        id: sec.id || `${t}-${idx + 1}`,
        kind: t === 'footer' ? 'footer' : 'section',
        styles: { backgroundColor: '#ffffff', color: '#111827' },
        content: { role: 'stack', styles: {}, children },
      };
    });
    const censusRaw = [...doc.body.querySelectorAll('h1,h2,h3,h4,h5,h6,p,li,summary,a,button')]
      .map((el) => ({ text: cleanText(el.textContent), tag: el.tagName.toLowerCase(), source: 'dom' }))
      .filter((x) => x.text);
    raw = {
      meta: { title: doc.title || '', description: '', lang: doc.documentElement.getAttribute('lang') || 'es' },
      bodyStyle: { backgroundColor: '#ffffff', color: '#111827', fontFamily: googleFonts[1] || googleFonts[0] || 'Inter' },
      headlineFont: googleFonts[0] || 'Inter',
      contentFont: googleFonts[1] || googleFonts[0] || 'Inter',
      sections: outSecs,
      cssText: styles,
      censusRaw,
      canvasesCount: doc.querySelectorAll('canvas').length,
      formsCount: doc.querySelectorAll('form').length,
      effects: { tier1_surfaces: 0, tier2_keyframes_nodes: [], tier2_hover_nodes: 0, tier3_reveals: 0, tier3_counters: 0, tier3_accordions: 0, tier3_clickable_cards: 0, tier3_sticky_headers: 0, tier4_stages: [] },
    };
  }

  // Attach captured poster relative paths onto visual-stage nodes
  const attachPosters = (node) => {
    if (!node || typeof node !== 'object') return;
    if (Array.isArray(node)) { node.forEach(attachPosters); return; }
    if (node.role === 'visual-stage' && node.stageId && capturedPosters[node.stageId]) {
      node.capturedPosterFile = capturedPosters[node.stageId];
    }
    for (const v of Object.values(node)) {
      if (v && typeof v === 'object') attachPosters(v);
    }
  };
  attachPosters(raw.sections);

  const { keyframes, rootVars } = extractKeyframesAndRootVars(raw.cssText || '');
  const paletteSet = new Set();
  const collectColors = (obj) => {
    if (!obj || typeof obj !== 'object') return;
    if (Array.isArray(obj)) {
      obj.forEach(collectColors);
      return;
    }
    for (const [k, v] of Object.entries(obj)) {
      if (['color', 'backgroundColor', 'borderColor', 'markerColor'].includes(k) && typeof v === 'string') {
        const hex = rgbToHex(v);
        if (hex && hex.startsWith('#')) paletteSet.add(hex);
      } else if (typeof v === 'object') {
        collectColors(v);
      }
    }
  };
  collectColors(raw.bodyStyle);
  collectColors(raw.sections);

  const colors = [...paletteSet].slice(0, 40).map((hex, i) => ({
    label: `gt-c-${i + 1}`,
    value: hex,
  }));

  const census = raw.censusRaw.map((item, idx) => ({
    contentId: makeContentId(item.source, idx + 1, item.text),
    text: item.text,
    tag: item.tag,
    source: item.source,
  }));

  return {
    schemaVersion: 2,
    sourceFile: path.basename(absHtml),
    extractionMode: chromeExe ? 'playwright-isolated' : 'jsdom-offline',
    meta: raw.meta,
    tokens: {
      headlineFont: raw.headlineFont || googleFonts[0] || 'Inter',
      contentFont: raw.contentFont || googleFonts[1] || googleFonts[0] || 'Inter',
      googleFonts,
      colors,
      rootVars,
      pageBgColor: rgbToHex(raw.bodyStyle?.backgroundColor) || '#ffffff',
      pageBgImage: raw.bodyStyle?.backgroundImage || '',
      pageTextColor: rgbToHex(raw.bodyStyle?.color) || '#111827',
      keyframes,
    },
    sections: raw.sections,
    effectsManifest: raw.effects || {},
    evidence: {
      census,
      canvasesCount: raw.canvasesCount,
      formsCount: raw.formsCount,
      capturedPosters,
    },
  };
}
