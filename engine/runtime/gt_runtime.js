/**
 * Universal site-agnostic progressive runtime for ghl-traspaso v2.
 *  - Zero client hardcodes.
 *  - Zero monkey-patching of parentElement, getBoundingClientRect, or IntersectionObserver.
 *  - Zero ScrollTrigger.pin reparenting of native nodes.
 *  - Immediately exits inside GHL Page Builder (#previewer / page-builder).
 *  - All animations & widgets bind strictly by external customClass hooks (.gt-*).
 *  - Counters and split-text always read live DOM textContent (edit-proof).
 *  - Lazy hydration resilience via WeakMap + scoped MutationObserver (mount/refresh/destroy).
 */
export const GT_RUNTIME_SOURCE = `(() => {
  if (window.__gtRuntimeV2) return;
  if (document.getElementById('previewer') || /page-builder|\\/builder\\//i.test(location.href)) return;
  window.__gtRuntimeV2 = true;

  const REDUCED = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const mounted = new WeakMap();

  function parseCounterValue(raw) {
    const text = String(raw || '').trim();
    const m = text.match(/^([^0-9-]*)(-?\\d[\\d.,]*)(.*)$/);
    if (!m) return null;
    const prefix = m[1];
    const numStr = m[2];
    const suffix = m[3];
    let normalized = numStr;
    let sep = '';
    let dec = '';
    let decimals = 0;
    const lastDot = numStr.lastIndexOf('.');
    const lastComma = numStr.lastIndexOf(',');
    if (lastComma > lastDot && numStr.length - lastComma - 1 <= 2) {
      dec = ',';
      sep = numStr.includes('.') ? '.' : '';
      decimals = numStr.length - lastComma - 1;
      normalized = numStr.replace(/\\./g, '').replace(',', '.');
    } else if (lastDot > lastComma && numStr.length - lastDot - 1 <= 2) {
      dec = '.';
      sep = numStr.includes(',') ? ',' : '';
      decimals = numStr.length - lastDot - 1;
      normalized = numStr.replace(/,/g, '');
    } else {
      sep = numStr.includes('.') ? '.' : numStr.includes(',') ? ',' : '';
      normalized = numStr.replace(/[.,]/g, '');
    }
    const target = Number(normalized);
    if (!Number.isFinite(target)) return null;
    return { prefix, suffix, target, sep, dec, decimals, raw: text };
  }

  function formatCounter(val, info) {
    const fixed = info.decimals > 0 ? val.toFixed(info.decimals) : String(Math.round(val));
    const parts = fixed.split('.');
    let intPart = parts[0];
    if (info.sep) {
      intPart = intPart.replace(/\\B(?=(\\d{3})+(?!\\d))/g, info.sep);
    }
    return info.prefix + (parts[1] !== undefined ? intPart + info.dec + parts[1] : intPart) + info.suffix;
  }

  function mountReveal(el) {
    if (REDUCED || mounted.has(el)) return;
    mounted.set(el, { type: 'reveal' });
    const rect = el.getBoundingClientRect();
    if (rect.top < window.innerHeight * 0.96) return;
    el.classList.add('gt-reveal-pending');
    const io = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          el.classList.remove('gt-reveal-pending');
          el.classList.add('gt-reveal-in');
          io.disconnect();
        }
      }
    }, { threshold: 0.08, rootMargin: '0px 0px -24px 0px' });
    io.observe(el);
    // Fail-safe: never leave content invisible
    setTimeout(() => {
      if (el.classList.contains('gt-reveal-pending')) {
        el.classList.remove('gt-reveal-pending');
        el.classList.add('gt-reveal-in');
        io.disconnect();
      }
    }, 3500);
  }

  function mountCounter(el) {
    if (REDUCED || mounted.has(el)) return;
    const textEl = el.querySelector('p, h1, h2, h3, h4, h5, h6') || el;
    const info = parseCounterValue(textEl.textContent);
    if (!info) return;
    mounted.set(el, { type: 'counter' });
    const run = () => {
      const start = performance.now();
      const dur = 900;
      const tick = (now) => {
        const t = Math.min(1, (now - start) / dur);
        const eased = 1 - Math.pow(1 - t, 3);
        textEl.textContent = t >= 1 ? info.raw : formatCounter(info.target * eased, info);
        if (t < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    };
    const io = new IntersectionObserver((entries) => {
      for (const e of entries) {
        if (e.isIntersecting) {
          run();
          io.disconnect();
        }
      }
    }, { threshold: 0.2 });
    io.observe(el);
  }

  function mountFaq(item) {
    if (mounted.has(item)) return;
    const qBox = item.querySelector('.gt-faq-q');
    const aBox = item.querySelector('.gt-faq-a');
    if (!qBox || !aBox) return;
    const heading = qBox.querySelector('h1, h2, h3, h4, h5, h6') || qBox;
    const ansId = aBox.id || ('gt-faq-ans-' + Math.random().toString(36).slice(2, 8));
    aBox.id = ansId;

    // Preserve heading semantics: place accessible button INSIDE heading (never role=button ON h3)
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'gt-faq-trigger';
    btn.setAttribute('aria-expanded', 'false');
    btn.setAttribute('aria-controls', ansId);
    while (heading.firstChild) btn.appendChild(heading.firstChild);
    const icon = document.createElement('span');
    icon.className = 'gt-faq-chevron';
    icon.setAttribute('aria-hidden', 'true');
    icon.textContent = '+';
    btn.appendChild(icon);
    heading.appendChild(btn);

    item.classList.add('gt-faq-ready');
    aBox.hidden = true;
    const toggle = () => {
      const open = btn.getAttribute('aria-expanded') === 'true';
      btn.setAttribute('aria-expanded', String(!open));
      item.classList.toggle('is-open', !open);
      aBox.hidden = open;
      icon.textContent = open ? '+' : '−';
    };
    btn.addEventListener('click', toggle);
    mounted.set(item, { type: 'faq', btn });
  }

  function mountNavDrawer(navSection) {
    if (mounted.has(navSection)) return;
    const row = navSection.querySelector('.gt-nav-links');
    if (!row) return;
    let toggleBtn = navSection.querySelector('.gt-nav-toggle');
    if (!toggleBtn) {
      toggleBtn = document.createElement('button');
      toggleBtn.type = 'button';
      toggleBtn.className = 'gt-nav-toggle';
      toggleBtn.setAttribute('aria-label', 'Abrir menu');
      toggleBtn.setAttribute('aria-expanded', 'false');
      toggleBtn.textContent = '☰';
      const headerInner = navSection.querySelector('.c-row > .inner');
      if (headerInner) headerInner.appendChild(toggleBtn);
    }
    navSection.classList.add('gt-nav-ready');
    const setOpen = (open) => {
      navSection.classList.toggle('gt-nav-open', open);
      toggleBtn.setAttribute('aria-expanded', String(open));
      if (!open) toggleBtn.focus();
    };
    toggleBtn.addEventListener('click', () => setOpen(!navSection.classList.contains('gt-nav-open')));
    row.addEventListener('click', (ev) => {
      if (ev.target.closest('a, button')) setOpen(false);
    });
    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape' && navSection.classList.contains('gt-nav-open')) setOpen(false);
    });
    mounted.set(navSection, { type: 'nav' });
  }

  function scan(root) {
    const scope = root && root.querySelectorAll ? root : document;
    scope.querySelectorAll('.gt-reveal').forEach(mountReveal);
    scope.querySelectorAll('.gt-counter').forEach(mountCounter);
    scope.querySelectorAll('.gt-faq-item').forEach(mountFaq);
    scope.querySelectorAll('.gt-header').forEach(mountNavDrawer);
  }

  function boot() {
    scan(document);
    const mo = new MutationObserver((muts) => {
      let needsScan = false;
      for (const m of muts) {
        if (m.addedNodes && m.addedNodes.length) {
          needsScan = true;
          break;
        }
      }
      if (needsScan) scan(document);
    });
    if (document.body) mo.observe(document.body, { childList: true, subtree: true });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot, { once: true });
  } else {
    boot();
  }
  document.addEventListener('hydrationDone', () => scan(document));
})();`;

export function buildRuntimeFooterCode(extraScripts = []) {
  const parts = [`<script id="gt-runtime-v2">${GT_RUNTIME_SOURCE}</script>`];
  for (const s of extraScripts) {
    if (s && s.src) {
      parts.push(`<script src="${s.src}" defer></script>`);
    } else if (s && s.inline) {
      parts.push(`<script>${s.inline}</script>`);
    }
  }
  return parts.join('\n');
}
