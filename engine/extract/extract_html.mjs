/**
 * Universal site-agnostic HTML/CSS/JS extractor -> Canonical 6-dimension PageIR (ir.v2.json).
 *
 * Supports two modes:
 *  1. Isolated Playwright Chromium extraction (default when Chromium binary is found):
 *     serves local folder on 127.0.0.1 ephemeral port (zero shared cookies/profile with GHL),
 *     reads real computed styles, Google/custom fonts, @keyframes, hover states, and multi-viewport census.
 *  2. Fast offline JSDOM + css-tree AST fallback (for unit tests / CI without Chromium).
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
 * Produces raw semantic sections + computed styles + text census + keyframes/fonts.
 */
function browserExtractFn() {
  const cleanText = (s) => String(s || '').replace(/\s+/g, ' ').trim();
  const isVisible = (el) => {
    if (!el || el.nodeType !== 1) return false;
    const tag = el.tagName.toLowerCase();
    if (['script', 'style', 'noscript', 'template', 'link', 'meta', 'head', 'title'].includes(tag)) return false;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') {
      // Still include closed <details> answers!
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
    return {
      color: cs.color,
      backgroundColor: cs.backgroundColor,
      backgroundImage: cs.backgroundImage !== 'none' ? cs.backgroundImage : '',
      fontFamily: firstFont(cs.fontFamily),
      fontSize: parseFloat(cs.fontSize) || 16,
      fontWeight: cs.fontWeight || '400',
      lineHeight: cs.lineHeight,
      textAlign: cs.textAlign || 'left',
      borderRadius: parseFloat(cs.borderRadius) || 0,
      borderColor: cs.borderTopWidth !== '0px' ? cs.borderTopColor : '',
      borderWidth: parseFloat(cs.borderTopWidth) || 0,
      boxShadow: cs.boxShadow !== 'none' ? cs.boxShadow : '',
      paddingTop: parseFloat(cs.paddingTop) || 0,
      paddingBottom: parseFloat(cs.paddingBottom) || 0,
      paddingLeft: parseFloat(cs.paddingLeft) || 0,
      paddingRight: parseFloat(cs.paddingRight) || 0,
      display: cs.display,
      flexDirection: cs.flexDirection,
      gridTemplateColumns: cs.gridTemplateColumns,
      gap: parseFloat(cs.gap) || parseFloat(cs.columnGap) || 0,
      width: Math.round(r.width),
      height: Math.round(r.height),
      animationName: cs.animationName && cs.animationName !== 'none' ? cs.animationName : '',
    };
  };

  const isButtonLike = (el) => {
    const tag = el.tagName.toLowerCase();
    if (tag === 'button') return true;
    if (tag !== 'a') return false;
    const cs = getComputedStyle(el);
    const hasBg = cs.backgroundColor && cs.backgroundColor !== 'rgba(0, 0, 0, 0)' && cs.backgroundColor !== 'transparent';
    const hasGrad = cs.backgroundImage && cs.backgroundImage !== 'none';
    const hasBorder = parseFloat(cs.borderTopWidth) > 0;
    const hasPad = (parseFloat(cs.paddingLeft) || 0) >= 10 && (parseFloat(cs.paddingTop) || 0) >= 6;
    const cls = (el.getAttribute('class') || '').toLowerCase();
    const looksBtnCls = /\b(btn|button|cta|pill-link)\b/.test(cls);
    const insideNavOrHeader = Boolean(el.closest('header, nav, footer'));
    const parent = el.parentElement;
    const isStandaloneInBlock =
      parent &&
      cleanText(parent.textContent) === cleanText(el.textContent) &&
      !['p', 'li', 'blockquote'].includes(parent.tagName.toLowerCase());
    // Exclude full cards wrapped in <a> (handled as clickable card!)
    if (el.querySelector('h1, h2, h3, h4, h5, h6, p, ul, ol')) return false;
    return Boolean(looksBtnCls || hasBg || hasGrad || (hasBorder && hasPad) || insideNavOrHeader || isStandaloneInBlock);
  };

  const inlineHtmlOf = (el) => {
    // Keep only TipTap-safe inline tags (strong, b, em, i, u, s, sup, sub, br, a[href], span[style])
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
      return inner;
    };
    return [...el.childNodes].map(walk).join('').replace(/\s+/g, ' ').trim();
  };

  const extractButtonData = (el) => {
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
      clone.querySelectorAll('small, svg').forEach((n) => n.remove());
      label = cleanText(clone.textContent);
    } else {
      const clone = el.cloneNode(true);
      clone.querySelectorAll('svg').forEach((n) => n.remove());
      label = cleanText(clone.textContent);
    }
    let iconStartSvg = '';
    let iconEndSvg = '';
    if (svgs.length >= 1) {
      const firstNode = [...el.childNodes].find((n) => n.nodeType === 1 || (n.nodeType === 3 && cleanText(n.textContent)));
      if (firstNode && (firstNode === svgs[0] || (firstNode.contains && firstNode.contains(svgs[0])))) {
        iconStartSvg = svgs[0].outerHTML;
        if (svgs[1]) iconEndSvg = svgs[1].outerHTML;
      } else {
        iconEndSvg = svgs[0].outerHTML;
      }
    }
    return {
      role: 'button',
      label: label || cleanText(el.textContent),
      subText,
      href: el.getAttribute('href') || '',
      target: el.getAttribute('target') || '',
      iconStartSvg,
      iconEndSvg,
      styles: styleOf(el),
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

  const detectGridCols = (el, st) => {
    if (st.display && st.display.includes('grid') && st.gridTemplateColumns && st.gridTemplateColumns !== 'none') {
      const cols = st.gridTemplateColumns.trim().split(/\s+/).filter((t) => /^\d/.test(t));
      if (cols.length >= 2) return cols.length;
    }
    const kids = [...el.children].filter(isVisible);
    if (kids.length >= 2) {
      const y0 = Math.round(kids[0].getBoundingClientRect().top);
      const sameRow = kids.filter((k) => Math.abs(k.getBoundingClientRect().top - y0) < 24);
      if (sameRow.length >= 2) return sameRow.length;
    }
    return 1;
  };

  const extractNode = (el, depth = 0) => {
    if (!isVisible(el) || depth > 14) return null;
    const tag = el.tagName.toLowerCase();
    const st = styleOf(el);
    const cls = (el.getAttribute('class') || '').toLowerCase();
    const isReveal = /\b(reveal|revela|fade-up|animate-on-scroll)\b/.test(cls);

    // 1. Standalone media
    if (tag === 'img') {
      return {
        role: 'image',
        src: el.getAttribute('src') || '',
        resolvedSrc: el.currentSrc || el.src || '',
        alt: el.getAttribute('alt') || '',
        styles: st,
      };
    }
    if (tag === 'svg') {
      const r = el.getBoundingClientRect();
      return {
        role: 'svg',
        svgCode: el.outerHTML,
        width: Math.max(12, Math.round(r.width || parseFloat(el.getAttribute('width')) || 24)),
        height: Math.max(12, Math.round(r.height || parseFloat(el.getAttribute('height')) || 24)),
        hasText: Boolean(cleanText(el.textContent)),
        svgText: cleanText(el.textContent),
        styles: st,
      };
    }
    if (tag === 'canvas') {
      return { role: 'visual-stage', stageKind: 'canvas', styles: st };
    }
    if (tag === 'form') {
      return { role: 'form-slot', id: el.id || '', styles: st };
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

    // 4. Buttons / CTAs
    if (isButtonLike(el)) {
      const txt = cleanText(el.textContent);
      if (!txt) {
        const svg = el.querySelector('svg');
        if (svg) return extractNode(svg, depth + 1);
        return null;
      }
      return extractButtonData(el);
    }

    // 5. Clickable card (<a href="..."> containing headings/paragraphs)
    if (tag === 'a' && el.getAttribute('href') && el.querySelector('h1,h2,h3,h4,h5,h6,p')) {
      const children = [...el.children].map((c) => extractNode(c, depth + 1)).filter(Boolean);
      return {
        role: 'card',
        clickableHref: el.getAttribute('href'),
        clickableTarget: el.getAttribute('target') || '',
        reveal: isReveal,
        styles: st,
        children,
      };
    }

    // 6. Simple text lists <ul>/<ol> vs complex card lists
    if (tag === 'ul' || tag === 'ol') {
      const lis = [...el.children].filter((c) => c.tagName.toLowerCase() === 'li' && isVisible(c));
      if (!lis.length) return null;
      const isComplex = lis.some((li) => li.querySelector('h1,h2,h3,h4,h5,h6,img,svg,a.btn,button,div,article'));
      if (!isComplex) {
        const items = lis.map((li) => inlineHtmlOf(li) || cleanText(li.textContent)).filter(Boolean);
        if (!items.length) return null;
        return {
          role: 'list',
          ordered: tag === 'ol',
          items,
          styles: st,
        };
      }
      // Complex card list -> Grid/Stack of cards!
      const cols = detectGridCols(el, st);
      const children = lis.map((li) => ({
        role: 'card',
        styles: styleOf(li),
        children: [...li.children].map((c) => extractNode(c, depth + 1)).filter(Boolean),
      })).filter((c) => c.children.length > 0);
      return { role: cols >= 2 ? 'grid' : 'stack', cols, styles: st, children };
    }

    // 7. Paragraphs, blockquotes, leaf text spans/divs/labels
    const hasBlockChildren = [...el.children].some((c) =>
      ['div', 'section', 'article', 'header', 'footer', 'nav', 'ul', 'ol', 'p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'details', 'table', 'figure', 'form', 'button'].includes(
        c.tagName.toLowerCase(),
      ),
    );
    const hasMediaOrAction = Boolean(el.querySelector('img, svg, a, button, canvas, video, form, input'));

    if (tag === 'p' || tag === 'blockquote' || (!hasBlockChildren && !hasMediaOrAction)) {
      const txt = cleanText(el.textContent);
      if (!txt) {
        // Check pure decorative animated panel (e.g. wave bars / shimmer box with 0 text!)
        const hasAnimDesc =
          Boolean(st.animationName) ||
          [...el.querySelectorAll('*')].some((d) => {
            const an = getComputedStyle(d).animationName;
            return an && an !== 'none';
          });
        if (hasAnimDesc && st.height >= 24 && st.width >= 24) {
          return {
            role: 'decorative-panel',
            html: snapshotDecorativeHtml(el),
            styles: st,
          };
        }
        return null;
      }
      const isCounter = /\b(counter|contador|metric-val|kpi-val)\b/.test(cls) || /^\s*[+$€£]?\d[\d.,]*\s*(?:[%+kKmM]|ms|dB|s|h|años)?\s*$/.test(txt);
      const isBadge = /\b(badge|eyebrow|pill|chip|tag)\b/.test(cls);
      return {
        role: 'paragraph',
        subRole: isCounter ? 'kpi' : isBadge ? 'badge' : tag === 'blockquote' ? 'quote' : 'body',
        text: txt,
        html: inlineHtmlOf(el) || txt,
        reveal: isReveal,
        styles: st,
      };
    }

    // 8. Tables -> grid of rows/cells
    if (tag === 'table') {
      const trs = [...el.querySelectorAll('tr')].filter(isVisible);
      const rows = trs.map((tr) => {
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
      }).filter((r) => r.cells.length > 0);
      return rows.length ? { role: 'table', rows, styles: st } : null;
    }

    // 9. Generic container -> check if pure decorative animated visual (0 text anywhere inside!)
    const totalText = cleanText(el.textContent);
    if (!totalText) {
      const imgs = el.querySelectorAll('img');
      const svgs = el.querySelectorAll('svg');
      if (imgs.length === 1 && svgs.length === 0) return extractNode(imgs[0], depth + 1);
      if (svgs.length === 1 && imgs.length === 0) return extractNode(svgs[0], depth + 1);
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

    // Recurse on visible children
    const childNodes = [];
    for (const child of el.childNodes) {
      if (child.nodeType === 3) {
        const t = cleanText(child.textContent);
        if (t) {
          childNodes.push({ role: 'paragraph', subRole: 'body', text: t, html: t, styles: st });
        }
      } else if (child.nodeType === 1) {
        const extracted = extractNode(child, depth + 1);
        if (extracted) childNodes.push(extracted);
      }
    }
    if (!childNodes.length) return null;

    // Flatten transparent single-child wrappers unless they carry visual surface or semantic role
    const hasSurface =
      (st.backgroundColor && st.backgroundColor !== 'rgba(0, 0, 0, 0)' && st.backgroundColor !== 'transparent') ||
      Boolean(st.backgroundImage) ||
      st.borderWidth > 0 ||
      Boolean(st.boxShadow);

    if (childNodes.length === 1 && !hasSurface && !['article', 'aside'].includes(tag)) {
      return childNodes[0];
    }

    const allFaq = childNodes.every((c) => c.role === 'faq-item');
    if (allFaq) {
      return { role: 'faq-group', items: childNodes, styles: st };
    }

    const allButtons = childNodes.every((c) => c.role === 'button');
    if (allButtons && childNodes.length >= 2) {
      return { role: 'button-group', buttons: childNodes, styles: st };
    }

    const cols = detectGridCols(el, st);
    if (cols >= 2 && childNodes.length >= 2) {
      return {
        role: 'grid',
        cols: Math.min(4, cols),
        reveal: isReveal,
        styles: st,
        children: childNodes,
      };
    }

    if (hasSurface || tag === 'article') {
      return { role: 'card', reveal: isReveal, styles: st, children: childNodes };
    }

    return { role: 'stack', reveal: isReveal, styles: st, children: childNodes };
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
      const logoImg = band.querySelector('img');
      const logoSvg = band.querySelector('svg');
      const brandLink = band.querySelector('a');
      const brandText = brandLink ? cleanText(brandLink.textContent) : '';
      const allLinks = [...band.querySelectorAll('a, button')].filter(isVisible);
      const navButtons = [];
      for (const a of allLinks) {
        if (brandLink && a === brandLink && (logoSvg || logoImg)) continue;
        const txt = cleanText(a.textContent);
        if (!txt) continue;
        navButtons.push(extractButtonData(a));
      }
      sections.push({
        id,
        kind: 'header',
        styles: st,
        logo: logoImg
          ? { role: 'image', src: logoImg.getAttribute('src') || '', resolvedSrc: logoImg.currentSrc || logoImg.src || '', alt: logoImg.getAttribute('alt') || 'Logo', styles: styleOf(logoImg) }
          : logoSvg
            ? { role: 'svg', svgCode: logoSvg.outerHTML, width: Math.round(logoSvg.getBoundingClientRect().width) || 28, height: Math.round(logoSvg.getBoundingClientRect().height) || 28, styles: styleOf(logoSvg) }
            : null,
        brandText,
        brandHref: brandLink ? brandLink.getAttribute('href') || '#' : '#',
        links: navButtons,
      });
      continue;
    }

    const extracted = extractNode(band, 0);
    if (!extracted) continue;
    sections.push({
      id,
      kind: tag === 'footer' ? 'footer' : 'section',
      styles: st,
      content: extracted,
    });
  }

  // Collect stylesheets text from CSSOM (works for linked + inline + Tailwind CDN!)
  const cssTexts = [];
  for (const sheet of document.styleSheets) {
    try {
      const rules = [...sheet.cssRules].map((r) => r.cssText).join('\n');
      if (rules) cssTexts.push(rules);
    } catch {
      // Cross-origin sheet (e.g. Google Fonts)
    }
  }

  // Exhaustive visible text census (including pseudo-elements & SVG <text>)
  const censusTexts = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let tn;
  while ((tn = walker.nextNode())) {
    const p = tn.parentElement;
    if (!p || !isVisible(p)) continue;
    const t = cleanText(tn.textContent);
    if (t) censusTexts.push({ text: t, tag: p.tagName.toLowerCase(), source: 'dom' });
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
  const h1El = document.querySelector('h1');
  const h1St = h1El ? styleOf(h1El) : null;
  const metaDesc = document.querySelector('meta[name="description"]')?.getAttribute('content') || '';

  return {
    meta: {
      title: document.title || '',
      description: metaDesc,
      lang: document.documentElement.getAttribute('lang') || 'es',
    },
    bodyStyle: bodySt,
    headlineFont: h1St?.fontFamily || bodySt.fontFamily || 'Inter',
    contentFont: bodySt.fontFamily || 'Inter',
    sections,
    cssText: cssTexts.join('\n'),
    censusRaw: [...censusTexts, ...pseudoTexts],
    canvasesCount: document.querySelectorAll('canvas').length,
    formsCount: document.querySelectorAll('form').length,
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

  let raw = null;
  const chromeExe = opts.offlineDom ? null : findLocalChromium();

  if (chromeExe) {
    const { chromium } = await import('playwright-core');
    const srv = await startStaticServer(rootDir);
    let browser = null;
    try {
      browser = await chromium.launch({
        executablePath: chromeExe,
        headless: true,
        args: ['--no-sandbox', '--disable-gpu'],
      });
      // Completely isolated browser context (zero cookies/tokens shared with GHL)
      const ctx = await browser.newContext({
        viewport: { width: 1440, height: 900 },
        reducedMotion: 'reduce',
      });
      const page = await ctx.newPage();
      await page.goto(`${srv.baseUrl}/${relHtml}`, { waitUntil: 'load', timeout: 30000 });
      await page.evaluate(() => document.fonts && document.fonts.ready);
      await page.waitForTimeout(250);
      raw = await page.evaluate(browserExtractFn);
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
    };
  }

  const { keyframes, rootVars } = extractKeyframesAndRootVars(raw.cssText || '');
  const paletteSet = new Set();
  const collectColors = (obj) => {
    if (!obj || typeof obj !== 'object') return;
    if (Array.isArray(obj)) {
      obj.forEach(collectColors);
      return;
    }
    for (const [k, v] of Object.entries(obj)) {
      if (['color', 'backgroundColor', 'borderColor'].includes(k) && typeof v === 'string') {
        const hex = rgbToHex(v);
        if (hex && hex.startsWith('#')) paletteSet.add(hex);
      } else if (typeof v === 'object') {
        collectColors(v);
      }
    }
  };
  collectColors(raw.bodyStyle);
  collectColors(raw.sections);

  const colors = [...paletteSet].slice(0, 32).map((hex, i) => ({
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
      pageTextColor: rgbToHex(raw.bodyStyle?.color) || '#111827',
      keyframes,
    },
    sections: raw.sections,
    evidence: {
      census,
      canvasesCount: raw.canvasesCount,
      formsCount: raw.formsCount,
    },
  };
}
