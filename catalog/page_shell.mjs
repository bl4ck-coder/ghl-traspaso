/**
 * Builds a complete, HTTP-500-proof and spinner-proof root GHL pageData document.
 * Registers fonts natively (fontsToLoad + typography.fonts + :root vars) and colors in general.colors.
 */
import { slugifyFont } from './kinds.mjs';

const BASE_COLORS = [
  { label: 'transparent', value: 'transparent' },
  { label: 'white', value: '#ffffff' },
  { label: 'black', value: '#000000' },
  { label: 'text-color', value: '#111827' },
  { label: 'link-color', value: '#2563eb' },
  { label: 'cobalt', value: '#2563eb' },
  { label: 'smoke', value: '#f3f4f6' },
];

export function buildRootVarsCss({ headlineFont, contentFont, colors, googleFonts, customFonts }) {
  const lines = [];
  for (const c of colors) {
    lines.push(`--${c.label}:${c.value};`);
  }
  lines.push(`--headlinefont:"${headlineFont}",sans-serif;`);
  lines.push(`--contentfont:"${contentFont}",sans-serif;`);
  for (const f of googleFonts) {
    lines.push(`--${slugifyFont(f)}:"${f}",sans-serif;`);
  }
  for (const cf of customFonts) {
    if (cf?.id && cf?.name) {
      const slug = slugifyFont(cf.name);
      lines.push(`--${slug}:'customhl-${cf.id}-${cf.name}',sans-serif;`);
    }
  }
  return `:root{${lines.join('')}}`;
}

const DEFAULT_PERCENT_WIDTH = [
  { text: '0%', value: 'progress0' },
  { text: '10%', value: 'progress10' },
  { text: '20%', value: 'progress20' },
  { text: '30%', value: 'progress30' },
  { text: '40%', value: 'progress40' },
  { text: '50%', value: 'progress50' },
  { text: '60%', value: 'progress60' },
  { text: '70%', value: 'progress70' },
  { text: '80%', value: 'progress80' },
  { text: '90%', value: 'progress90' },
  { text: '100%', value: 'progress100' },
];

const DEFAULT_OFFSET_COLOR = [
  { text: 'White', value: 'progressbarOffsetWhite' },
  { text: 'Transparent White', value: 'progressbarOffsetTransparentWhite' },
  { text: 'Black', value: 'progressbarOffsetBlack' },
  { text: 'Transparent Black', value: 'progressbarOffsetTransparentBlack' },
];

const DEFAULT_PROGRESS_BAR_SIZE = [
  { text: 'Small', value: 'progressbarSmall' },
  { text: 'Medium', value: 'progressbarMedium' },
  { text: 'Large', value: 'progressbarLarge' },
];

export function createPageShell({
  headlineFont = 'Inter',
  contentFont = 'Inter',
  googleFonts = [],
  customFonts = [],
  colors = [],
  pageBgColor = '#ffffff',
  pageTextColor = '',
  linkColor = '',
  customCss = '',
  headerCode = '',
  footerCode = '',
  sections = [],
}) {
  const colorMap = new Map();
  for (const c of BASE_COLORS) colorMap.set(c.label, c.value);
  for (const c of colors) {
    if (c?.label && c?.value) {
      colorMap.set(String(c.label).toLowerCase().replace(/[^a-z0-9-]/g, '-'), String(c.value));
    }
  }
  if (pageTextColor) colorMap.set('text-color', String(pageTextColor));
  if (linkColor) colorMap.set('link-color', String(linkColor));
  const mergedColors = [...colorMap.entries()].map(([label, value]) => ({ label, value }));

  const resolvedTextColor = colorMap.get('text-color') || '#111827';
  const resolvedLinkColor = colorMap.get('link-color') || '#2563eb';

  const fontSet = new Set();
  const isCustomName = (f) => String(f || '').startsWith('customhl-');
  if (headlineFont && !isCustomName(headlineFont)) fontSet.add(headlineFont);
  if (contentFont && !isCustomName(contentFont)) fontSet.add(contentFont);
  for (const f of googleFonts) {
    if (f && !isCustomName(f)) fontSet.add(f);
  }
  const fontsToLoad = [...fontSet];

  const rootVars = buildRootVarsCss({
    headlineFont,
    contentFont,
    colors: mergedColors,
    googleFonts: fontsToLoad,
    customFonts,
  });

  const cleanCustomCss = String(customCss || '');
  const fullPageStyles = rootVars + (cleanCustomCss ? '\n' + cleanCustomCss : '');

  return {
    sections,
    fontsForPreview: [...fontsToLoad],
    pageStyles: fullPageStyles,
    popups: [],
    popupsList: [],
    trackingCode: {
      headerCode: String(headerCode || ''),
      footerCode: String(footerCode || ''),
    },
    general: {
      general: {
        colors: mergedColors,
        customFonts: Array.isArray(customFonts) ? customFonts : [],
        fontsToLoad,
        fontsToLoadForPreview: [...fontsToLoad],
        pageStyles: cleanCustomCss,
      },
    },
    settings: {
      settings: {
        typography: {
          fonts: {
            headlineFont: {
              id: 'headlinefont',
              text: 'Headline Font',
              value: {
                text: headlineFont,
                value: `var(--${slugifyFont(headlineFont)})`,
              },
            },
            contentFont: {
              id: 'contentfont',
              text: 'Content Font',
              value: {
                text: contentFont,
                value: `var(--${slugifyFont(contentFont)})`,
              },
            },
          },
          colors: {
            textColor: {
              value: {
                label: 'var(--text-color)',
                value: resolvedTextColor,
              },
            },
            linkColor: {
              value: {
                label: 'var(--link-color)',
                value: resolvedLinkColor,
              },
            },
          },
        },
        background: {
          bgImage: { value: { url: '', options: 'bgCover' } },
          backgroundColor: { value: pageBgColor || 'var(--white)' },
        },
        percentWidth: DEFAULT_PERCENT_WIDTH,
        offsetColor: DEFAULT_OFFSET_COLOR,
        progressBarSize: DEFAULT_PROGRESS_BAR_SIZE,
      },
    },
  };
}
