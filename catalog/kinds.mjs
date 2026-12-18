/**
 * Self-contained native GHL node factory (v2 — zero client hardcodes).
 * Every node satisfies live Dec 2026 Page Builder presence & TipTap invariants:
 *  - extra.nodeId = "c" + id ONLY on type === "element" (NEVER on section/row/col).
 *  - c-bullet-list ids MUST contain camelCase "bulletList" for createEditorConfig.
 *  - styles.inlineColors = { value: [] } (never "" -> prevents Save crash).
 *  - col.extra.bgImage is always an object (prevents silent HTTP 500).
 *  - c-custom-code visibility defaults to visible on all 3 devices.
 */
import crypto from 'node:crypto';

export function makeId(prefix, seed) {
  const h = crypto.createHash('sha1').update(String(seed)).digest('hex').slice(0, 10);
  return `${prefix}-${h}`;
}

export function slugifyFont(name) {
  return String(name || '')
    .trim()
    .replace(/['"]/g, '')
    .toLowerCase()
    .replace(/\s+/g, '-')
    .replace(/[^a-z0-9-]+/g, '') || 'inter';
}

export function sanitizeSvg(svgCode) {
  if (!svgCode || typeof svgCode !== 'string') return '';
  let s = svgCode.trim();
  s = s.replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, '');
  s = s.replace(/<foreignObject\b[^>]*>[\s\S]*?<\/foreignObject>/gi, '');
  s = s.replace(/\son[a-z]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/gi, '');
  s = s.replace(/javascript\s*:/gi, '');
  if (!/^<svg\b/i.test(s)) return '';
  if (!/xmlns=/i.test(s)) {
    s = s.replace(/^<svg\b/i, '<svg xmlns="http://www.w3.org/2000/svg"');
  }
  return s;
}

export function svgToButtonIcon(name, svgCode) {
  const clean = sanitizeSvg(svgCode);
  if (!clean) {
    return { name: '', unicode: '', fontFamily: '' };
  }
  return {
    name: name || 'custom-icon',
    unicode: '',
    fontFamily: '',
    size: '',
    svg: 'data:image/svg+xml,' + encodeURIComponent(clean),
  };
}

function emptyUnit() {
  return { value: '', unit: '' };
}

function pxVal(n, fallback = '') {
  if (n === null || n === undefined || n === '') {
    return fallback === '' ? emptyUnit() : { value: Number(fallback), unit: 'px' };
  }
  const num = Number(String(n).replace(/px$/i, '').trim());
  if (!Number.isFinite(num)) return fallback === '' ? emptyUnit() : { value: Number(fallback), unit: 'px' };
  return { value: Math.round(num * 100) / 100, unit: 'px' };
}

function defaultVisibility(vis = {}) {
  return {
    value: {
      hideDesktop: Boolean(vis.hideDesktop),
      hideTablet: Boolean(vis.hideTablet),
      hideMobile: Boolean(vis.hideMobile),
    },
  };
}

function defaultBgImage(url = '', options = 'bgCover') {
  return {
    value: {
      mediaType: 'image',
      url: url || '',
      opacity: '1',
      options,
      svgCode: '',
      videoUrl: '',
      videoThumbnail: '',
      videoLoop: true,
    },
  };
}

function defaultAnimClass() {
  return {
    entranceAnimation: { value: null },
    animationScale: { value: 1 },
    animationDuration: { value: 1 },
    animationDelay: { value: 0 },
    animationEasing: { value: 'linear' },
    disableAnimationsOnMobile: { value: false },
  };
}

function cleanClasses(list) {
  if (!Array.isArray(list)) return [];
  return [...new Set(list.map((c) => String(c || '').trim()).filter(Boolean))];
}

function defaultWrapper(pad = {}) {
  return {
    marginTop: pxVal(pad.marginTop, 0),
    marginBottom: pxVal(pad.marginBottom, 0),
    marginLeft: pxVal(pad.marginLeft, 0),
    marginRight: pxVal(pad.marginRight, 0),
    paddingTop: pxVal(pad.paddingTop, 0),
    paddingBottom: pxVal(pad.paddingBottom, 0),
    paddingLeft: pxVal(pad.paddingLeft, 0),
    paddingRight: pxVal(pad.paddingRight, 0),
  };
}

function baseTextStyles(opts = {}) {
  const fw = opts.fontWeight ? String(opts.fontWeight) : '400';
  return {
    backgroundColor: { value: opts.backgroundColor || 'var(--transparent)' },
    color: { value: opts.color || 'var(--text-color)' },
    inlineColors: { value: [] },
    boldTextColor: { value: opts.boldTextColor || opts.color || 'var(--text-color)' },
    italicTextColor: { value: opts.italicTextColor || opts.color || 'var(--text-color)' },
    underlineTextColor: { value: opts.underlineTextColor || opts.color || 'var(--text-color)' },
    linkTextColor: { value: opts.linkTextColor || 'var(--link-color)' },
    iconColor: { value: opts.iconColor || opts.color || 'var(--text-color)' },
    fontFamily: { value: opts.fontFamily || 'var(--contentfont)' },
    fontWeight: { value: '', desktop: fw },
    boxShadow: { value: 'none' },
    paddingLeft: emptyUnit(),
    paddingRight: emptyUnit(),
    paddingTop: emptyUnit(),
    paddingBottom: emptyUnit(),
    opacity: emptyUnit(),
    textShadow: emptyUnit(),
    borderColor: { value: 'var(--black)' },
    borderWidth: emptyUnit(),
    borderStyle: emptyUnit(),
    borderRadius: emptyUnit(),
    lineHeight: opts.lineHeight ? { value: opts.lineHeight, unit: 'em' } : emptyUnit(),
    textTransform: emptyUnit(),
    letterSpacing: opts.letterSpacing ? pxVal(opts.letterSpacing) : emptyUnit(),
    textAlign: { value: opts.textAlign || 'left' },
    typography: emptyUnit(),
  };
}

export function makeSection({
  id,
  seed = 'sec',
  title = 'Section',
  customClass = [],
  backgroundColor = 'var(--transparent)',
  bgImageUrl = '',
  sticky = false,
  wrapper = {},
  child = [],
  elements = [],
  general = {},
}) {
  const sid = id || makeId('section', seed);
  const classes = cleanClasses(customClass);
  return {
    id: sid,
    elements,
    general: {
      colors: Array.isArray(general.colors) ? general.colors : [],
      customFonts: Array.isArray(general.customFonts) ? general.customFonts : [],
      fontsForPreview: Array.isArray(general.fontsForPreview) ? general.fontsForPreview : [],
      rootVars: general.rootVars && !Array.isArray(general.rootVars) && typeof general.rootVars === 'object'
        ? general.rootVars
        : {},
      sectionStyles: general.sectionStyles || '',
    },
    metaData: {
      _id: sid,
      id: sid,
      type: 'section',
      tagName: 'c-section',
      meta: 'section',
      title,
      child,
      class: {
        width: { value: 'fullSection' },
        ...defaultAnimClass(),
      },
      classStr: ['fullSection', 'c-section', ...classes].join(' '),
      styles: {
        boxShadow: emptyUnit(),
        paddingLeft: emptyUnit(),
        paddingRight: emptyUnit(),
        paddingBottom: emptyUnit(),
        paddingTop: emptyUnit(),
        marginTop: emptyUnit(),
        marginBottom: emptyUnit(),
        marginLeft: emptyUnit(),
        marginRight: emptyUnit(),
        backgroundColor: { value: backgroundColor },
        background: emptyUnit(),
        backdropFilter: emptyUnit(),
        borderColor: emptyUnit(),
        borderWidth: emptyUnit(),
        borderStyle: emptyUnit(),
        borderRadius: emptyUnit(),
        overflowX: emptyUnit(),
      },
      tabletStyles: {},
      mobileStyles: {},
      wrapper: defaultWrapper(wrapper),
      tabletWrapper: {},
      mobileWrapper: {},
      extra: {
        sticky: { value: sticky ? 'top' : 'noneSticky' },
        visibility: defaultVisibility(),
        bgImage: defaultBgImage(bgImageUrl, 'bgCover'),
        allowRowMaxWidth: { value: true },
        customClass: { value: classes },
        elementScreenshot: { value: [] },
      },
      mobileExtra: {},
    },
  };
}

export function makeRow({
  id,
  seed = 'row',
  title = 'Row',
  customClass = [],
  backgroundColor = 'var(--transparent)',
  wrapper = {},
  child = [],
}) {
  const rid = id || makeId('row', seed);
  const classes = cleanClasses(customClass);
  return {
    id: rid,
    type: 'row',
    tagName: 'c-row',
    meta: 'row',
    title,
    child,
    class: {
      alignRow: { value: 'row-align-center' },
      ...defaultAnimClass(),
    },
    classStr: ['c-row', 'row-align-center', ...classes].join(' '),
    styles: {
      boxShadow: emptyUnit(),
      paddingLeft: emptyUnit(),
      paddingRight: emptyUnit(),
      paddingTop: emptyUnit(),
      paddingBottom: emptyUnit(),
      backgroundColor: { value: backgroundColor },
      background: emptyUnit(),
      backdropFilter: emptyUnit(),
      borderColor: emptyUnit(),
      borderWidth: emptyUnit(),
      borderStyle: emptyUnit(),
      borderRadius: emptyUnit(),
    },
    tabletStyles: {},
    mobileStyles: {},
    wrapper: defaultWrapper(wrapper),
    tabletWrapper: {},
    mobileWrapper: {},
    extra: {
      visibility: defaultVisibility(),
      bgImage: defaultBgImage('', 'full-center'),
      rowWidth: { value: 100, unit: '%' },
      customClass: { value: classes },
      name: String(title || 'row'),
      marginTop: '0px',
      row: { value: { width: '100%' } },
    },
    mobileExtra: {},
  };
}

export function makeColumn({
  id,
  seed = 'col',
  title = 'Column',
  widthPct = 100,
  noOfColumns = 1,
  customClass = [],
  backgroundColor = 'var(--transparent)',
  wrapper = {},
  child = [],
  borderRadius = null,
}) {
  const cid = id || makeId('col', seed);
  const classes = cleanClasses(customClass);
  const styles = {
    boxShadow: emptyUnit(),
    paddingLeft: emptyUnit(),
    paddingRight: emptyUnit(),
    paddingTop: emptyUnit(),
    paddingBottom: emptyUnit(),
    backgroundColor: { value: backgroundColor },
    background: emptyUnit(),
    backdropFilter: emptyUnit(),
    width: { value: Number(widthPct) || 100, unit: '%' },
    borderColor: emptyUnit(),
    borderWidth: emptyUnit(),
    borderStyle: emptyUnit(),
    borderRadius: borderRadius !== null && borderRadius !== undefined ? pxVal(borderRadius, 0) : emptyUnit(),
  };
  return {
    id: cid,
    type: 'col',
    tagName: 'c-column',
    meta: 'col',
    title,
    noOfColumns,
    child,
    class: {
      ...defaultAnimClass(),
      nestedColumn: { value: '' },
    },
    classStr: ['c-column', ...classes].join(' '),
    styles,
    tabletStyles: {},
    mobileStyles: {},
    wrapper: defaultWrapper(wrapper),
    tabletWrapper: {},
    mobileWrapper: {},
    extra: {
      visibility: defaultVisibility(),
      bgImage: defaultBgImage('', 'full-center'),
      columnLayout: { value: 'column' },
      justifyContentColumnLayout: { value: 'flex-start' },
      alignContentColumnLayout: { value: 'flex-start' },
      forceColumnLayoutForMobile: { value: false },
      customClass: { value: classes },
      elementVersion: { value: 2 },
      name: String(title || 'Column'),
    },
    mobileExtra: {},
  };
}

export function makeHeading({
  id,
  seed = 'h1',
  html = '<h1>Heading</h1>',
  customClass = [],
  desktopFontSize = 48,
  mobileFontSize = 34,
  fontFamily = 'var(--headlinefont)',
  fontWeight = '700',
  color = 'var(--text-color)',
  textAlign = 'left',
  lineHeight = '',
  wrapper = {},
}) {
  const eid = id || makeId('heading', seed);
  const classes = cleanClasses(customClass);
  return {
    id: eid,
    type: 'element',
    tagName: 'c-heading',
    tag: 'h1',
    meta: 'heading',
    title: 'Headline',
    child: [],
    class: defaultAnimClass(),
    customCss: [],
    styles: baseTextStyles({ fontFamily, fontWeight, color, textAlign, lineHeight }),
    tabletStyles: {},
    mobileStyles: {},
    wrapper: defaultWrapper(wrapper),
    tabletWrapper: {},
    mobileWrapper: {},
    extra: {
      nodeId: 'c' + eid,
      visibility: defaultVisibility(),
      text: { value: html },
      desktopFontSize: pxVal(desktopFontSize, 48),
      mobileFontSize: pxVal(mobileFontSize, 34),
      typography: { value: fontFamily },
      inlineTypographies: { value: [] },
      icon: { value: { name: '', unicode: '', fontFamily: '', color: 'var(--black)' } },
      customClass: { value: classes },
      elementVersion: { value: 2 },
      name: 'headline',
    },
    mobileExtra: {},
  };
}

export function makeSubHeading({
  id,
  seed = 'h2',
  level = 2,
  html = '<h2>Subheading</h2>',
  customClass = [],
  desktopFontSize = 28,
  mobileFontSize = 22,
  fontFamily = 'var(--headlinefont)',
  fontWeight = '700',
  color = 'var(--text-color)',
  textAlign = 'left',
  lineHeight = '',
  wrapper = {},
}) {
  const eid = id || makeId('sub-heading', seed);
  const classes = cleanClasses(customClass);
  const lv = Math.min(6, Math.max(2, Number(level) || 2));
  return {
    id: eid,
    type: 'element',
    tagName: 'c-sub-heading',
    tag: `h${lv}`,
    meta: 'sub-heading',
    title: 'Sub-Headline',
    child: [],
    class: defaultAnimClass(),
    customCss: [],
    styles: baseTextStyles({ fontFamily, fontWeight, color, textAlign, lineHeight }),
    tabletStyles: {},
    mobileStyles: {},
    wrapper: defaultWrapper(wrapper),
    tabletWrapper: {},
    mobileWrapper: {},
    extra: {
      nodeId: 'c' + eid,
      visibility: defaultVisibility(),
      text: { value: html },
      desktopFontSize: pxVal(desktopFontSize, 28),
      mobileFontSize: pxVal(mobileFontSize, 22),
      typography: { value: fontFamily },
      inlineTypographies: { value: [] },
      icon: { value: { name: '', unicode: '', fontFamily: '', color: 'var(--black)' } },
      customClass: { value: classes },
      elementVersion: { value: 2 },
      name: 'sub-heading',
    },
    mobileExtra: {},
  };
}

export function makeParagraph({
  id,
  seed = 'p',
  html = '<p>Paragraph</p>',
  customClass = [],
  desktopFontSize = 16,
  mobileFontSize = 15,
  fontFamily = 'var(--contentfont)',
  fontWeight = '400',
  color = 'var(--text-color)',
  backgroundColor = 'var(--transparent)',
  textAlign = 'left',
  lineHeight = '',
  wrapper = {},
}) {
  const eid = id || makeId('paragraph', seed);
  const classes = cleanClasses(customClass);
  return {
    id: eid,
    type: 'element',
    tagName: 'c-paragraph',
    tag: 'p',
    meta: 'paragraph',
    title: 'Paragraph',
    child: [],
    class: defaultAnimClass(),
    customCss: [],
    styles: baseTextStyles({ fontFamily, fontWeight, color, backgroundColor, textAlign, lineHeight }),
    tabletStyles: {},
    mobileStyles: {},
    wrapper: defaultWrapper(wrapper),
    tabletWrapper: {},
    mobileWrapper: {},
    extra: {
      nodeId: 'c' + eid,
      visibility: defaultVisibility(),
      text: { value: html },
      desktopFontSize: pxVal(desktopFontSize, 16),
      mobileFontSize: pxVal(mobileFontSize, 15),
      typography: { value: fontFamily },
      inlineTypographies: { value: [] },
      icon: { value: { name: '', unicode: '', fontFamily: '', color: 'var(--black)' } },
      customClass: { value: classes },
      elementVersion: { value: 2 },
      name: 'paragraph',
    },
    mobileExtra: {},
  };
}

export function makeBulletList({
  id,
  seed = 'list',
  html = '<ul><li><p>Item</p></li></ul>',
  customClass = [],
  desktopFontSize = 16,
  mobileFontSize = 15,
  fontFamily = 'var(--contentfont)',
  fontWeight = '400',
  color = 'var(--text-color)',
  iconColor = 'var(--cobalt)',
  itemSpacing = 6,
  wrapper = {},
}) {
  // CRITICAL: id MUST contain camelCase "bulletList" so TipTap createEditorConfig activates lists.
  const eid = id && id.includes('bulletList') ? id : makeId('bulletList', seed);
  const classes = cleanClasses(customClass);
  return {
    id: eid,
    type: 'element',
    tagName: 'c-bullet-list',
    tag: 'ul',
    meta: 'bulletList',
    title: 'Bullet List',
    child: [],
    class: defaultAnimClass(),
    customCss: [],
    styles: baseTextStyles({ fontFamily, fontWeight, color, iconColor }),
    tabletStyles: {},
    mobileStyles: {},
    wrapper: defaultWrapper(wrapper),
    tabletWrapper: {},
    mobileWrapper: {},
    extra: {
      nodeId: 'c' + eid,
      visibility: defaultVisibility(),
      text: { value: html },
      itemSpacing: pxVal(itemSpacing, 0),
      desktopFontSize: pxVal(desktopFontSize, 16),
      mobileFontSize: pxVal(mobileFontSize, 15),
      typography: { value: fontFamily },
      inlineTypographies: { value: [] },
      icon: { value: { unicode: 'f058', name: 'check-circle', fontFamily: 'Font Awesome 5 Free', color: 'var(--cobalt)' } },
      customClass: { value: classes },
      elementVersion: { value: 2 },
      name: 'bulletList',
    },
    mobileExtra: {},
  };
}

export function makeRichText({
  id,
  seed = 'rt',
  html = '<p>Text</p>',
  customClass = [],
  desktopFontSize = 16,
  mobileFontSize = 15,
  fontFamily = 'var(--contentfont)',
  fontWeight = '400',
  color = 'var(--text-color)',
  textAlign = 'left',
  wrapper = {},
}) {
  const eid = id && id.includes('rich-text') ? id : makeId('rich-text', seed);
  const classes = cleanClasses(customClass);
  return {
    id: eid,
    type: 'element',
    tagName: 'c-rich-text',
    tag: 'div',
    meta: 'rich-text',
    title: 'Rich Text',
    child: [],
    class: defaultAnimClass(),
    customCss: [],
    styles: baseTextStyles({ fontFamily, fontWeight, color, textAlign }),
    tabletStyles: {},
    mobileStyles: {},
    wrapper: defaultWrapper(wrapper),
    tabletWrapper: {},
    mobileWrapper: {},
    extra: {
      nodeId: 'c' + eid,
      visibility: defaultVisibility(),
      text: { value: html },
      itemSpacing: pxVal(0, 0),
      desktopFontSize: pxVal(desktopFontSize, 16),
      mobileFontSize: pxVal(mobileFontSize, 15),
      typography: { value: fontFamily },
      inlineTypographies: { value: [] },
      customClass: { value: classes },
      elementVersion: { value: 2 },
      name: 'rich-text',
    },
    mobileExtra: {},
  };
}

export function makeButton({
  id,
  seed = 'btn',
  text = 'Button',
  subText = '',
  action = 'url',
  url = '',
  newTab = false,
  stepPath = '',
  scrollToElement = '',
  phoneNumber = '',
  emailAddress = '',
  iconStart = null,
  iconEnd = null,
  customClass = [],
  backgroundColor = 'var(--cobalt)',
  color = 'var(--white)',
  secondaryColor = '',
  borderColor = 'var(--transparent)',
  borderRadius = 8,
  desktopFontSize = 16,
  mobileFontSize = 15,
  subTextDesktopFontSize = 13,
  subTextMobileFontSize = 12,
  fontFamily = 'var(--headlinefont)',
  fontWeight = '600',
  fontWeightSub = '400',
  paddingTop = 12,
  paddingBottom = 12,
  paddingLeft = 20,
  paddingRight = 20,
  wrapper = {},
}) {
  const eid = id || makeId('button', seed);
  const classes = cleanClasses(customClass);
  const rad = Number.isFinite(Number(borderRadius)) ? Math.round(Number(borderRadius)) : 8;
  return {
    id: eid,
    type: 'element',
    tagName: 'c-button',
    tag: 'button',
    meta: 'button',
    title: 'Button',
    child: [],
    class: {
      buttonBgStyle: { value: 'custom' },
      buttonVp: { value: 'btn-vp' },
      buttonHp: { value: 'btn-hp' },
      borderRadius: { value: `radius${rad}` },
      hoverAnimation: { value: null },
      hoverDuration: { value: 0.3 },
      hoverDelay: { value: 0 },
      hoverEasing: { value: 'ease-in-out' },
      hoverScale: { value: 1.05 },
      hoverAngle: { value: 5 },
      hoverDistance: { value: 5 },
      hoverFillColor: { value: '#188BF6' },
      hoverBorderColor: { value: '#188BF6' },
      hoverBorderThickness: { value: 2 },
      hoverShadowColor: { value: 'rgba(24, 139, 246, 0.55)' },
      hoverBlur: { value: 10 },
      hoverSpread: { value: 5 },
      ...defaultAnimClass(),
    },
    customCss: [],
    styles: {
      backgroundColor: { value: backgroundColor },
      color: { value: color },
      secondaryColor: { value: secondaryColor || color },
      iconColor: { value: color },
      borderColor: { value: borderColor },
      borderWidth: { value: borderColor !== 'var(--transparent)' ? '1px' : '0px' },
      borderStyle: { value: 'solid' },
      borderRadius: pxVal(rad, 8),
      fontFamily: { value: fontFamily },
      fontWeight: { value: '', desktop: String(fontWeight) },
      fontWeightSub: { value: '', desktop: String(fontWeightSub) },
      letterSpacing: { value: '0', unit: 'px' },
      textTransform: { value: 'none' },
      width: { value: 'auto', unit: '%' },
      boxShadow: { value: 'none' },
      textShadow: { value: 'none' },
      paddingTop: pxVal(paddingTop, 12),
      paddingBottom: pxVal(paddingBottom, 12),
      paddingLeft: pxVal(paddingLeft, 20),
      paddingRight: pxVal(paddingRight, 20),
    },
    tabletStyles: {},
    mobileStyles: {},
    wrapper: defaultWrapper(wrapper),
    tabletWrapper: {},
    mobileWrapper: {},
    extra: {
      nodeId: 'c' + eid,
      visibility: defaultVisibility(),
      text: { value: String(text || '') },
      subText: { value: String(subText || '') },
      desktopFontSize: pxVal(desktopFontSize, 16),
      mobileFontSize: pxVal(mobileFontSize, 15),
      subTextDesktopFontSize: pxVal(subTextDesktopFontSize, 13),
      subTextMobileFontSize: pxVal(subTextMobileFontSize, 12),
      typography: { value: fontFamily },
      iconStart: { value: iconStart || { name: '', unicode: '', fontFamily: '' } },
      iconEnd: { value: iconEnd || { name: '', unicode: '', fontFamily: '' } },
      action: { value: action || 'none' },
      visitWebsite: { value: { url: url || '', newTab: Boolean(newTab) } },
      downloadFile: { value: { fileUrl: '', fileName: '' } },
      hideElements: { value: [] },
      showElements: { value: [] },
      scrollToElement: { value: scrollToElement || '' },
      phoneNumber: { value: phoneNumber || '' },
      emailAddress: { value: emailAddress || '' },
      productId: { value: '' },
      storeProductId: { value: '' },
      storeProductPriceId: { value: 'all' },
      storeCollectionId: { value: '' },
      stepPath: { value: stepPath || '' },
      saleAction: { value: 'go-to-next-funnel-step' },
      popupId: { value: '' },
      theme: { value: 'none' },
      customClass: { value: classes },
    },
    mobileExtra: {},
  };
}

export function makeImage({
  id,
  seed = 'img',
  url = '',
  alt = '',
  width = '',
  height = '',
  borderRadius = 0,
  customClass = [],
  action = 'none',
  visitUrl = '',
  newTab = false,
  wrapper = {},
}) {
  const eid = id || makeId('image', seed);
  const classes = cleanClasses(customClass);
  const rad = Number.isFinite(Number(borderRadius)) ? Math.round(Number(borderRadius)) : 0;
  return {
    id: eid,
    type: 'element',
    tagName: 'c-image',
    tag: 'img',
    meta: 'image',
    title: 'Image',
    child: [],
    class: {
      imageEffects: { value: 'img-effects-none' },
      borderRadius: { value: `radius${rad}` },
      ...defaultAnimClass(),
    },
    customCss: [],
    styles: {
      paddingLeft: emptyUnit(),
      paddingRight: emptyUnit(),
      paddingTop: emptyUnit(),
      paddingBottom: emptyUnit(),
      backgroundColor: { value: 'var(--transparent)' },
      opacity: emptyUnit(),
      textAlign: emptyUnit(),
      boxShadow: { value: 'none' },
      width: { value: 'auto', unit: '' },
      borderColor: { value: 'var(--black)' },
      borderWidth: { value: '0px' },
      borderStyle: { value: 'none' },
      borderRadius: pxVal(rad, 0),
    },
    tabletStyles: {},
    mobileStyles: {},
    wrapper: defaultWrapper(wrapper),
    tabletWrapper: {},
    mobileWrapper: {},
    extra: {
      nodeId: 'c' + eid,
      visibility: defaultVisibility(),
      imageActions: { value: action || 'none' },
      visitWebsite: { value: { url: visitUrl || '', newTab: Boolean(newTab) } },
      downloadFile: { value: { fileUrl: '', fileName: '' } },
      imageProperties: {
        value: {
          url: url || '',
          altText: alt || '',
          width: width ? String(width) : '',
          height: height ? String(height) : '',
          align: 'center',
          compression: false,
          placeholderBase64: '',
          servingUrl: '',
          imageMeta: '',
        },
      },
      hideElements: { value: [] },
      showElements: { value: [] },
      scrollToElement: { value: '' },
      phoneNumber: { value: '' },
      emailAddress: { value: '' },
      stepPath: { value: '' },
      popupId: { value: '' },
      theme: { value: 'none' },
      customClass: { value: classes },
      elementVersion: { value: 2 },
    },
    mobileExtra: {},
  };
}

export function makeSvg({
  id,
  seed = 'svg',
  svgCode = '',
  width = 24,
  height = 24,
  customClass = [],
  action = 'none',
  visitUrl = '',
  newTab = false,
  wrapper = {},
}) {
  const eid = id || makeId('svg', seed);
  const classes = cleanClasses(customClass);
  const clean = sanitizeSvg(svgCode);
  return {
    id: eid,
    type: 'element',
    tagName: 'c-svg',
    tag: 'svg',
    meta: 'svg',
    title: 'SVG',
    child: [],
    class: defaultAnimClass(),
    customCss: [],
    styles: {
      textAlign: emptyUnit(),
      marginTop: emptyUnit(),
      marginBottom: emptyUnit(),
      marginRight: emptyUnit(),
      marginLeft: emptyUnit(),
      paddingBottom: emptyUnit(),
      paddingLeft: emptyUnit(),
      paddingRight: emptyUnit(),
      paddingTop: emptyUnit(),
    },
    tabletStyles: {},
    mobileStyles: {},
    wrapper: defaultWrapper(wrapper),
    tabletWrapper: {},
    mobileWrapper: {},
    extra: {
      nodeId: 'c' + eid,
      visibility: defaultVisibility(),
      svgProperties: {
        value: {
          url: '',
          width: Number(width) || 24,
          height: Number(height) || 24,
          svgCode: clean,
        },
      },
      svgImageActions: { value: action || 'none' },
      visitWebsite: { value: { url: visitUrl || '', newTab: Boolean(newTab) } },
      downloadFile: { value: { fileUrl: '', fileName: '' } },
      popupId: { value: '' },
      customClass: { value: classes },
      name: 'svg',
    },
    mobileExtra: {},
  };
}

export function makeFaq({
  id,
  seed = 'faq',
  items = [],
  customClass = [],
  fontFamily = 'var(--contentfont)',
  wrapper = {},
}) {
  const eid = id || makeId('faq', seed);
  const classes = cleanClasses(customClass);
  const faqList = items.map((it, idx) => ({
    id: idx + 1,
    heading: it.heading && /^<h[1-6]\b/i.test(it.heading.trim()) ? it.heading.trim() : `<h4>${it.question || ''}</h4>`,
    text: it.text && /^<p\b/i.test(it.text.trim()) ? it.text.trim() : `<p>${it.answer || ''}</p>`,
    showImage: false,
    image: '',
    active: idx === 0,
    compression: true,
  }));
  return {
    id: eid,
    type: 'element',
    tagName: 'c-faq',
    tag: 'div',
    meta: 'faq',
    title: 'FAQ',
    child: [],
    class: { disableAnimationsOnMobile: { value: false } },
    customCss: [],
    styles: {
      faqOpenTitleTextColor: { value: 'var(--black)' },
      faqOpenTitleBackgroundColor: { value: 'var(--smoke)' },
      faqDividerColor: { value: 'var(--smoke)' },
      faqContentTextColor: { value: 'var(--black)' },
      faqOpenBackgroundColor: { value: 'var(--white)' },
      faqClosedTitleTextColor: { value: 'var(--black)' },
      faqClosedTitleBackgroundColor: { value: 'var(--smoke)' },
      faqExpandAllButtonTextColor: { value: 'var(--cobalt)' },
      faqExpandAllButtonBorderColor: { value: 'var(--cobalt)' },
      faqExpandAllButtonBackgroundColor: { value: 'var(--white)' },
      linkTextColor: { value: 'var(--cobalt)' },
      boxShadow: { value: 'none' },
      fontWeight: { desktop: '500' },
      fontWeightSub: { desktop: '400' },
      borderColor: { value: 'var(--black)' },
      inlineColors: { value: [] },
    },
    tabletStyles: {},
    mobileStyles: {},
    wrapper: defaultWrapper(wrapper),
    tabletWrapper: {},
    mobileWrapper: {},
    extra: {
      nodeId: 'c' + eid,
      visibility: defaultVisibility(),
      faqType: { value: 'separated' },
      faqList: { value: faqList },
      typography: { value: fontFamily },
      inlineTypographies: { value: [] },
      faqCustomOptions: {
        value: {
          openIcon: { color: 'var(--black)', fontFamily: 'Font Awesome 5 Free', name: 'chevron-down', unicode: 'f078' },
          closeIcon: { color: 'var(--black)', fontFamily: 'Font Awesome 5 Free', name: 'chevron-up', unicode: 'f077' },
          iconPosition: 'right',
          lineHeight: '1.5',
          showImagePopup: true,
          expandAllToggle: false,
          expandAll: true,
          firstItemOpen: true,
        },
      },
      featureHeadlineDesktopFontSize: pxVal(18, 18),
      featureHeadlineMobileFontSize: pxVal(16, 16),
      featureHeadlineTabletFontSize: pxVal(17, 17),
      desktopFontSize: pxVal(15, 15),
      mobileFontSize: pxVal(14, 14),
      customClass: { value: classes },
      elementVersion: { value: 2 },
    },
    mobileExtra: {},
  };
}

export function makeCustomCode({
  id,
  seed = 'code',
  rawCustomCode = '',
  customClass = [],
  wrapper = {},
}) {
  const eid = id || makeId('custom-code', seed);
  const classes = cleanClasses(customClass);
  return {
    id: eid,
    type: 'element',
    tagName: 'c-custom-code',
    tag: 'div',
    meta: 'custom-code',
    title: 'Custom Code',
    child: [],
    class: {},
    customCss: [],
    styles: {},
    tabletStyles: {},
    mobileStyles: {},
    wrapper: {
      ...defaultWrapper(wrapper),
      width: { value: 'auto', unit: '' },
      height: { value: 'auto', unit: '' },
    },
    tabletWrapper: {},
    mobileWrapper: {},
    extra: {
      nodeId: 'c' + eid,
      visibility: defaultVisibility({ hideDesktop: false, hideTablet: false, hideMobile: false }),
      customCode: {
        value: {
          rawCustomCode: String(rawCustomCode || ''),
          customCode: String(rawCustomCode || ''),
        },
      },
      customClass: { value: classes },
    },
    mobileExtra: {},
  };
}
