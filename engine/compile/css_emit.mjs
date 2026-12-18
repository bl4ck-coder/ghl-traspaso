/**
 * Compact container-scoped CSS & desktop-first max-width @media/@container emitter (v2).
 *
 * Invariants:
 *  - ZERO interior TipTap class/positional selectors.
 *  - ZERO @media (min-width: ...) width rules (prevents 1920px editor iframe leak into 810/390 canvas).
 *  - 1:1 desktop-first @media (max-width: Npx) + @container gt-canvas (max-width: Npx) mirror.
 *  - AST-based vw -> cqw conversion inside @container, keeping vh/dvh untouched.
 *  - Zero-specificity :where() fallbacks so GHL native panel edits always win.
 *  - Enforces all 8 Geometric Anti-Break Laws (height:auto, min-width:0, overflow-wrap:anywhere, no nowrap).
 */
import * as csstree from 'css-tree';

export const NATIVE_BREAKPOINTS = Object.freeze({
  tabletMax: 1024,
  mobileMax: 767,
});

/**
 * Converts `vw` / `vmin` / `vmax` dimensions to `cqw` / `cqmin` / `cqmax` via css-tree AST,
 * leaving `vh`, `dvh`, `svh`, `lvh` strictly untouched.
 */
export function convertViewportWidthUnitsAst(cssText) {
  try {
    const ast = csstree.parse(cssText, { parseValue: true });
    csstree.walk(ast, (node) => {
      if (node.type === 'Dimension') {
        const u = node.unit.toLowerCase();
        if (u === 'vw') node.unit = 'cqw';
        else if (u === 'vmin') node.unit = 'cqmin';
        else if (u === 'vmax') node.unit = 'cqmax';
      }
    });
    return csstree.generate(ast);
  } catch {
    return cssText;
  }
}

/**
 * Emits a matched 1:1 pair of `@media (max-width: Npx)` (preview) and
 * `@container gt-canvas (max-width: Npx)` (editor canvas), never emitting `min-width`.
 */
export function emitResponsivePair(maxWidthPx, bodyCss) {
  const clean = String(bodyCss || '').trim();
  if (!clean) return '';
  const px = Math.round(Number(maxWidthPx));
  const canvasBody = convertViewportWidthUnitsAst(clean);
  return `@media (max-width:${px}px){\n${clean}\n}\n@container gt-canvas (max-width:${px}px){\n${canvasBody}\n}`;
}

/** Universal v2 base CSS (~3.5 KB) enforcing geometric anti-break laws & clean canvas parity. */
export function buildBaseCss() {
  return `/* ghl-traspaso v2 base — TipTap-canonical, zero interior dependencies */
#previewer{container:gt-canvas/inline-size}
#previewer :where(.c-section,.c-row,.c-column,.c-wrapper,.inner){container-type:normal}
#previewer :is(.gt-grid,.gt-flex,.gt-nav-row).c-row>.ui.ui-row{position:absolute!important;inset:auto 0 0 0;margin:0!important}
#previewer .image-container{margin-top:0!important}
#previewer .image-container>img{width:100%;height:auto;display:block}
#previewer .tiptap,#previewer .tiptap *{transition:none!important}
#preview-container,#previewer{box-sizing:border-box}
:is(#preview-container,#previewer) .gt-section>.inner{max-width:var(--gt-container,1180px)!important;margin-inline:auto!important;width:100%!important;padding-inline:24px}
:is(#preview-container,#previewer) .gt-section.gt-fullbleed>.inner{max-width:100%!important;padding-inline:0}
:is(#preview-container,#previewer) .gt-row{width:100%!important;padding:0!important}
:is(#preview-container,#previewer) .gt-row>.inner{width:100%!important;margin:0!important}
:is(#preview-container,#previewer) .gt-grid>.inner{display:grid!important;align-items:stretch;gap:var(--gt-gap,24px);grid-template-columns:repeat(var(--gt-cols,3),minmax(0,1fr))}
:is(#preview-container,#previewer) .gt-grid-2>.inner{display:grid!important;align-items:stretch;gap:var(--gt-gap,32px);grid-template-columns:var(--gt-cols-2,repeat(2,minmax(0,1fr)))}
:is(#preview-container,#previewer) .gt-flex>.inner{display:flex!important;flex-wrap:wrap;align-items:center;gap:var(--gt-gap,16px)}
:is(#preview-container,#previewer) .gt-nav-row>.inner{display:flex!important;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:16px}
:is(#preview-container,#previewer) .gt-col{min-width:0!important;max-width:100%!important;width:auto!important;height:auto!important;padding:0!important;flex:1 1 0%}
:is(#preview-container,#previewer) .gt-col>.inner{min-width:0!important;max-width:100%!important;width:100%!important;height:auto!important;display:flex!important;flex-direction:column;gap:var(--gt-stack-gap,14px)}
:is(#preview-container,#previewer) .gt-card{min-width:0!important;height:auto!important}
:is(#preview-container,#previewer) .gt-card>.inner{height:100%!important;display:flex!important;flex-direction:column;gap:12px}
:is(#preview-container,#previewer) .gt-card-cta{margin-top:auto}
:is(#preview-container,#previewer) .gt-col-grid>.inner>*{grid-column:1/-1}
:is(#preview-container,#previewer) :where(.gt-text,.gt-heading,.gt-sub-heading,.gt-badge){min-width:0;max-width:100%;height:auto;overflow-wrap:anywhere;white-space:normal}
:is(#preview-container,#previewer) :where(.gt-h-2) :is(h1,h2,h3,h4,h5,h6){margin:0;line-height:1.18}
:is(#preview-container,#previewer) :where(.gt-h-3) :is(h1,h2,h3,h4,h5,h6){margin:0;line-height:1.25}
:is(#preview-container,#previewer) :where(.c-button .sub-heading-group,.c-button .sub-heading-button){font-family:var(--contentfont);display:block;opacity:.88;margin-top:2px}
:is(#preview-container,#previewer) .c-button .button-icon-end::after{content:none!important}
:is(#preview-container,#previewer) .gt-btn-group>.inner{display:flex!important;flex-direction:row!important;flex-wrap:wrap;align-items:center;gap:12px}
:is(#preview-container,#previewer) .gt-btn-link a,:is(#preview-container,#previewer) .gt-btn-link button{background:transparent;border:0;box-shadow:none;padding:6px 10px}
:is(#preview-container,#previewer) .gt-badge{width:fit-content;max-width:100%;display:inline-flex;align-items:center}
:is(#preview-container,#previewer) .gt-faq-list>.inner{display:flex!important;flex-direction:column!important;gap:12px}
:is(#preview-container,#previewer) .gt-faq-item{width:100%!important;flex:0 0 auto!important;box-sizing:border-box;border-radius:14px;border:1px solid rgba(148,163,184,.25);padding:18px 20px!important}
:is(#preview-container,#previewer) .gt-faq-trigger{all:unset;cursor:pointer;display:flex;align-items:center;justify-content:space-between;gap:12px;width:100%;font:inherit;color:inherit}
:is(#preview-container,#previewer) .gt-faq-trigger:focus-visible{outline:2px solid currentColor;outline-offset:3px;border-radius:6px}
:is(#preview-container,#previewer) .gt-faq-chevron{font-size:1.2em;line-height:1;flex-shrink:0}
:is(#preview-container,#previewer) .gt-bg-stage{position:absolute;inset:0;z-index:0;pointer-events:none;overflow:hidden}
:is(#preview-container,#previewer) .gt-fg-content{position:relative;z-index:2}
#preview-container .gt-card-link{position:relative}
#preview-container .gt-card-link .gt-stretched-cta a::after{content:"";position:absolute;inset:0;z-index:1}
#preview-container .gt-reveal-pending{opacity:0;transform:translateY(18px)}
#preview-container .gt-reveal{transition:opacity .55s ease,transform .55s ease}
#preview-container .gt-reveal-in{opacity:1;transform:none}
#preview-container .gt-nav-toggle{display:none;background:transparent;border:1px solid currentColor;border-radius:8px;padding:6px 10px;color:inherit;cursor:pointer;font-size:18px}
${emitResponsivePair(
  NATIVE_BREAKPOINTS.tabletMax,
  `:is(#preview-container,#previewer) .gt-grid>.inner{grid-template-columns:repeat(var(--gt-cols-tablet,2),minmax(0,1fr))!important}
:is(#preview-container,#previewer) .gt-grid-2>.inner{grid-template-columns:minmax(0,1fr)!important}`,
)}
${emitResponsivePair(
  NATIVE_BREAKPOINTS.mobileMax,
  `:is(#preview-container,#previewer) .gt-section>.inner{padding-inline:16px}
:is(#preview-container,#previewer) .gt-grid>.inner,:is(#preview-container,#previewer) .gt-grid-2>.inner{grid-template-columns:minmax(0,1fr)!important}
#preview-container .gt-header.gt-nav-ready .gt-nav-toggle{display:inline-flex;align-items:center;justify-content:center}
#preview-container .gt-header.gt-nav-ready:not(.gt-nav-open) .gt-nav-links{display:none!important}
#preview-container .gt-header.gt-nav-ready.gt-nav-open .gt-nav-links>.inner{flex-direction:column;align-items:stretch;width:100%}`,
)}
@media (prefers-reduced-motion:reduce){#preview-container .gt-reveal-pending{opacity:1;transform:none}#preview-container *{animation-duration:.01ms!important;transition-duration:.01ms!important}}`;
}

/**
 * Precompiles clean section.general.sectionStyles strictly from native node fields,
 * matching GHL's builder Save compiler to minimize pre-Save vs post-Save drift.
 */
export function compileSectionStyles(section) {
  const rules = [];
  const sec = section.metaData;
  if (sec?.styles?.backgroundColor?.value && sec.styles.backgroundColor.value !== 'var(--transparent)') {
    rules.push(`#${sec.id}{background-color:${sec.styles.backgroundColor.value}}`);
  }
  for (const el of section.elements || []) {
    const id = el.id;
    const st = el.styles || {};
    const ex = el.extra || {};
    const decls = [];
    if (st.backgroundColor?.value && st.backgroundColor.value !== 'var(--transparent)') {
      decls.push(`background-color:${st.backgroundColor.value}`);
    }
    if (st.color?.value) decls.push(`color:${st.color.value}`);
    if (st.fontFamily?.value) decls.push(`font-family:${st.fontFamily.value}`);
    if (st.textAlign?.value) decls.push(`text-align:${st.textAlign.value}`);
    if (st.borderRadius?.value !== '' && st.borderRadius?.value !== undefined) {
      decls.push(`border-radius:${st.borderRadius.value}${st.borderRadius.unit || 'px'}`);
    }
    if (st.borderColor?.value && el.tagName === 'c-button' && st.borderColor.value !== 'var(--transparent)') {
      decls.push(`border:1px solid ${st.borderColor.value}`);
    }
    if (el.tagName === 'c-button') {
      const pt = st.paddingTop?.value ?? 12;
      const pb = st.paddingBottom?.value ?? 12;
      const pl = st.paddingLeft?.value ?? 20;
      const pr = st.paddingRight?.value ?? 20;
      rules.push(
        `#${id} .main-heading-button{font-size:${ex.desktopFontSize?.value || 16}px;font-weight:${st.fontWeight?.desktop || 600}}`,
      );
      if (ex.subText?.value) {
        rules.push(
          `#${id} .sub-heading-button{font-size:${ex.subTextDesktopFontSize?.value || 13}px;color:${st.secondaryColor?.value || st.color?.value || 'inherit'};font-weight:${st.fontWeightSub?.desktop || 400}}`,
        );
      }
      if (decls.length) {
        rules.push(`#${id} a,#${id} button{${decls.join(';')};padding:${pt}px ${pr}px ${pb}px ${pl}px}`);
      }
    } else if (['c-heading', 'c-sub-heading', 'c-paragraph', 'c-bullet-list', 'c-rich-text'].includes(el.tagName)) {
      if (decls.length) rules.push(`.${id}{${decls.join(';')}}`);
      const dfs = ex.desktopFontSize?.value;
      const mfs = ex.mobileFontSize?.value;
      const fw = st.fontWeight?.desktop;
      if (dfs) {
        rules.push(
          `.${id} .text-output,.${id} .text-output :is(h1,h2,h3,h4,h5,h6,p,li){font-size:${dfs}px${fw ? `;font-weight:${fw}` : ''}${st.lineHeight?.value ? `;line-height:${st.lineHeight.value}${st.lineHeight.unit || ''}` : ''}}`,
        );
      }
      if (mfs && mfs !== dfs) {
        rules.push(
          `@media (max-width:767px){.${id} .text-output,.${id} .text-output :is(h1,h2,h3,h4,h5,h6,p,li){font-size:${mfs}px}}`,
        );
      }
    } else if (decls.length) {
      rules.push(`#${id}{${decls.join(';')}}`);
    }
  }
  return rules.join('\n');
}
