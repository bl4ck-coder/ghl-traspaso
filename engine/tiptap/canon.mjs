/**
 * Real TipTap 2.27.3 / ProseMirror headless oracle matching live GHL Page Builder
 * (index.efd2ab4b.js, verified 2026-12-18).
 *
 * Covers ALL editable text kinds including SubHeadingNode (c-sub-heading) and FAQ heading rule.
 */
import { JSDOM } from 'jsdom';
import { Editor, Mark, Node as TNode, Extension, mergeAttributes } from '@tiptap/core';
import StarterKit from '@tiptap/starter-kit';
import Link from '@tiptap/extension-link';
import Underline from '@tiptap/extension-underline';
import Superscript from '@tiptap/extension-superscript';
import Subscript from '@tiptap/extension-subscript';
import Highlight from '@tiptap/extension-highlight';
import FontFamily from '@tiptap/extension-font-family';
import BulletList from '@tiptap/extension-bullet-list';
import ListItem from '@tiptap/extension-list-item';
import Code from '@tiptap/extension-code';

let domReady = false;
function ensureDom() {
  if (domReady) return;
  const dom = new JSDOM('<!doctype html><html><body></body></html>');
  for (const k of [
    'window',
    'document',
    'navigator',
    'Node',
    'HTMLElement',
    'Element',
    'DOMParser',
    'getComputedStyle',
    'MutationObserver',
  ]) {
    Object.defineProperty(globalThis, k, {
      value: dom.window[k],
      configurable: true,
      writable: true,
    });
  }
  globalThis.requestAnimationFrame = (fn) => setTimeout(fn, 0);
  domReady = true;
}

const TextStyle = Mark.create({
  name: 'textStyle',
  addOptions() {
    return { HTMLAttributes: {} };
  },
  parseHTML() {
    return [{ tag: 'span', getAttrs: (e) => (e.hasAttribute('style') ? {} : false) }];
  },
  renderHTML({ HTMLAttributes }) {
    return ['span', mergeAttributes(this.options.HTMLAttributes, HTMLAttributes), 0];
  },
});

const Color = Extension.create({
  name: 'color',
  addOptions() {
    return { types: ['textStyle'] };
  },
  addGlobalAttributes() {
    return [
      {
        types: this.options.types,
        attributes: {
          color: {
            default: null,
            parseHTML: (e) => (e.style.color || '').replace(/['"]+/g, '') || null,
            renderHTML: (a) => (a.color ? { style: `color: ${a.color}` } : {}),
          },
        },
      },
    ];
  },
});

function parsePx(v) {
  if (v == null || v === '') return null;
  const m = /(-?\d*\.?\d+)/.exec(String(v));
  if (!m) return null;
  const n = Number(m[1]);
  return Number.isFinite(n) ? n : null;
}

const FontSize = Extension.create({
  name: 'fontSize',
  addOptions() {
    return { types: ['textStyle'] };
  },
  addGlobalAttributes() {
    return [
      {
        types: this.options.types,
        attributes: {
          fontSize: {
            default: null,
            parseHTML: (e) => {
              const t = e.style.fontSize || null;
              if (!t) return null;
              const n = parsePx(t);
              return n === null || n <= 0 ? null : t;
            },
            renderHTML: (a) => (a.fontSize ? { style: `font-size: ${a.fontSize}` } : {}),
          },
        },
      },
    ];
  },
});

const ExtendedLink = Link.extend({
  parseHTML() {
    return [{ tag: 'a[href]:not([href *= "javascript:" i])' }];
  },
  addAttributes() {
    return {
      href: { default: null },
      target: { default: this.options.HTMLAttributes.target },
      rel: { default: this.options.HTMLAttributes.rel },
    };
  },
  renderHTML({ HTMLAttributes }) {
    return ['a', mergeAttributes(this.options.HTMLAttributes, HTMLAttributes), 0];
  },
}).configure({
  openOnClick: false,
  autolink: false,
  HTMLAttributes: {
    target: '_blank',
    rel: 'noopener noreferrer nofollow',
    class: null,
  },
});

const Mention = TNode.create({
  name: 'mention',
  priority: 101,
  group: 'inline',
  inline: true,
  selectable: false,
  atom: true,
  addAttributes() {
    return {
      id: {
        default: null,
        parseHTML: (e) => e.getAttribute('data-id'),
        renderHTML: (a) => (a.id ? { 'data-id': a.id } : {}),
      },
      label: {
        default: null,
        parseHTML: (e) => e.getAttribute('data-label'),
        renderHTML: (a) => (a.label ? { 'data-label': a.label } : {}),
      },
    };
  },
  parseHTML() {
    return [{ tag: 'span[data-type="mention"]' }];
  },
  renderHTML({ node, HTMLAttributes }) {
    return [
      'span',
      mergeAttributes({ 'data-type': 'mention', class: 'mention' }, HTMLAttributes),
      '{' + (node.attrs.label ?? node.attrs.id),
    ];
  },
});

const DtrTokenNode = TNode.create({
  name: 'dtrToken',
  group: 'inline',
  inline: true,
  atom: true,
  addAttributes() {
    return {
      param: {
        default: '',
        parseHTML: (e) => e.getAttribute('data-dtr-token') || '',
        renderHTML: (a) => ({ 'data-dtr-token': a.param }),
      },
    };
  },
  parseHTML() {
    return [
      {
        tag: 'span[data-dtr-token]',
        getAttrs: (e) => (/^[A-Za-z_][\w.-]*$/.test(e.getAttribute('data-dtr-token') || '') ? null : false),
      },
    ];
  },
  renderHTML({ HTMLAttributes, node }) {
    return [
      'span',
      mergeAttributes(HTMLAttributes, { class: 'dtr-token' }),
      `{{ query_param.${node.attrs.param} }}`,
    ];
  },
});

const isValidGraphic = (s) =>
  s.startsWith('data:image/') || (/^https?:\/\//.test(s) && s.includes('/graphic-library/'));

const GraphicNode = TNode.create({
  name: 'graphic',
  group: 'inline',
  inline: true,
  atom: true,
  addAttributes() {
    return {
      src: {
        default: '',
        parseHTML: (e) => e.getAttribute('src') || e.getAttribute('data-src') || '',
        renderHTML: (a) => (a.src ? { src: a.src } : {}),
      },
    };
  },
  parseHTML() {
    return [
      {
        tag: 'span[data-graphic]',
        priority: 100,
        getAttrs: (e) => (isValidGraphic(e.getAttribute('data-src') || '') ? {} : false),
      },
      {
        tag: 'img[data-graphic]',
        getAttrs: (e) => (isValidGraphic(e.getAttribute('src') || '') ? null : false),
      },
    ];
  },
  renderHTML({ HTMLAttributes }) {
    return [
      'img',
      mergeAttributes(
        { style: 'height:1em;width:auto;display:inline-block;vertical-align:-0.125em', 'data-graphic': '' },
        HTMLAttributes,
      ),
    ];
  },
});

// Exact SubHeadingNode from index.efd2ab4b.js @16739401
const BaseHeadingExt = StarterKit.configure({}).extensions
  ? null
  : null;

const SubHeadingNode = TNode.create({
  name: 'heading',
  priority: 1000,
  content: 'inline*',
  group: 'block',
  defining: true,
  addOptions() {
    return { levels: [1, 2, 3, 4, 5, 6], HTMLAttributes: {} };
  },
  addAttributes() {
    return {
      level: {
        default: 2,
        rendered: false,
      },
    };
  },
  parseHTML() {
    return [1, 2, 3, 4, 5, 6].map((level) => ({
      tag: `h${level}`,
      attrs: { level },
    }));
  },
  renderHTML({ node, HTMLAttributes }) {
    const level = this.options.levels.includes(node.attrs.level) ? node.attrs.level : 2;
    return [`h${level}`, mergeAttributes(this.options.HTMLAttributes, HTMLAttributes), 0];
  },
  addCommands() {
    return {
      setHeading:
        (attributes) =>
        ({ commands }) => {
          if (!this.options.levels.includes(attributes.level)) return false;
          return commands.setNode(this.name, attributes);
        },
      toggleHeading:
        (attributes) =>
        ({ commands }) => {
          if (!this.options.levels.includes(attributes.level)) return false;
          return commands.toggleNode(this.name, 'heading', attributes);
        },
    };
  },
  addKeyboardShortcuts() {
    return {};
  },
});

const BulletGHL = BulletList.extend({
  addAttributes() {
    return { class: { default: 'list-disc' } };
  },
});

/** Exact component string passed to createEditorConfig in live GHL TextEditor. */
export function componentFor(el) {
  if (typeof el === 'string') return el;
  return ['c-heading', 'c-sub-heading'].includes(el.tagName) ? el.tagName : el.id || el.tagName;
}

export function extensionsFor(component) {
  const c = String(component || '');
  const isHeading = c.includes('heading');
  const isHeadingTag = c === 'c-heading' || c === 'c-sub-heading';
  const isSubHeading = c.includes('sub-heading');
  const isBulletList = c.includes('bulletList');
  const isRichText = c.includes('rich-text');

  const headingKit = {
    code: false,
    codeBlock: false,
    blockquote: false,
    bulletList: false,
    orderedList: false,
    listItem: false,
    ...(isHeadingTag ? { paragraph: false } : {}),
    heading: isSubHeading ? false : { levels: [1, 2, 3, 4, 5, 6] },
  };
  const paragraphKit = {
    code: false,
    codeBlock: false,
    blockquote: false,
    bulletList: false,
    orderedList: false,
    listItem: false,
    heading: false,
  };
  const bulletKit = {
    code: false,
    codeBlock: false,
    blockquote: false,
    heading: false,
  };

  const kit = isHeading ? headingKit : isBulletList ? bulletKit : isRichText ? {} : paragraphKit;

  const ex = [
    StarterKit.configure(kit),
    ...(isSubHeading ? [SubHeadingNode] : []),
    TextStyle,
    Color,
    ExtendedLink,
    Underline,
    Superscript,
    Subscript,
    FontFamily.configure({ types: ['textStyle'] }),
    FontSize,
    Mention,
    DtrTokenNode,
    GraphicNode,
  ];
  if (isRichText) {
    ex.push(Highlight.extend({ priority: 1000 }).configure({ multicolor: true }), Code, BulletGHL, ListItem);
  }
  return ex;
}

function silenceWarn(fn) {
  const orig = console.warn;
  console.warn = () => {};
  try {
    return fn();
  } finally {
    console.warn = orig;
  }
}

export function mountEditor(html, component) {
  ensureDom();
  const el = document.createElement('div');
  document.body.appendChild(el);
  const ed = silenceWarn(
    () =>
      new Editor({
        element: el,
        content: String(html || ''),
        extensions: extensionsFor(component),
      }),
  );
  const origDestroy = ed.destroy.bind(ed);
  ed.destroy = () => {
    origDestroy();
    el.remove();
  };
  return ed;
}

/** Canonical TipTap HTML as persisted by GHL on update (editor.getHTML()). */
export function canon(html, component) {
  const ed = mountEditor(html, component);
  const out = ed.getHTML();
  ed.destroy();
  return out;
}

export function isFixedPoint(html, component) {
  const input = String(html || '');
  const output = canon(input, component);
  return { ok: output === input, input, output };
}

/**
 * Runs destructive edit stress simulations through real ProseMirror/TipTap:
 *  - Ctrl+A + short text
 *  - Ctrl+A + 2x / 4x text
 *  - Ctrl+A + 80-char unbreakable token
 *  - Clear all + retype
 *  - Emoji & Spanish diacritics
 */
export function simulateDestructiveEdits(html, elOrComponent) {
  const comp = componentFor(elOrComponent);
  const tagName = typeof elOrComponent === 'object' ? elOrComponent.tagName : comp;
  const plainText = String(html || '').replace(/<[^>]+>/g, '').trim() || 'Texto';
  const cases = [
    { name: 'short', text: 'Nuevo texto' },
    { name: 'double', text: `${plainText} ${plainText}`.slice(0, 240).trim() },
    { name: 'quad', text: `${plainText} ${plainText} ${plainText} ${plainText}`.slice(0, 480).trim() },
    { name: 'longword80', text: 'Supercalifragilisticoespialidosoextraordinariamentelarguisimopalabra80caracteres' },
    { name: 'emoji', text: 'Plan Ágil 🚀 — $49.900/mes (100 % editable)' },
  ];

  const results = [];
  for (const tc of cases) {
    const ed = mountEditor(html, comp);
    ed.commands.selectAll();
    ed.commands.deleteSelection();
    ed.commands.insertContent(tc.text);
    const edited = ed.getHTML();
    ed.destroy();

    const reCanon = canon(edited, comp);
    const h1Matches = (edited.match(/<h1\b/gi) || []).length;
    results.push({
      case: tc.name,
      edited,
      idempotent: reCanon === edited,
      h1Count: h1Matches,
      unsolicitedH1: tagName !== 'c-heading' && h1Matches > 0,
      textPreserved: edited.includes(tc.text.slice(0, 12)),
    });
  }
  return results;
}
