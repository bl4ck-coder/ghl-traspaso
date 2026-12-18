/**
 * Unit & regression test suite for ghl-traspaso v2 (positive + negative known-truth tests).
 * Run: node tests/test_v2.mjs
 */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {
  makeSection,
  makeRow,
  makeColumn,
  makeHeading,
  makeSubHeading,
  makeParagraph,
  makeBulletList,
  makeRichText,
  makeButton,
  makeSvg,
  sanitizeSvg,
} from '../catalog/kinds.mjs';
import { createPageShell } from '../catalog/page_shell.mjs';
import { canon, isFixedPoint, simulateDestructiveEdits } from '../engine/tiptap/canon.mjs';
import { convertViewportWidthUnitsAst, emitResponsivePair } from '../engine/compile/css_emit.mjs';
import { extractHtmlToIR } from '../engine/extract/extract_html.mjs';
import { compileIRToGhl } from '../engine/compile/compile_ir.mjs';
import { gateO1Schema, gateO2Census, gateO3TipTap, gateO4Css, gateO5SaveDrift, runOfflineGates } from '../engine/verify/gate_offline.mjs';
import { validatePreflight, scrubShareableReport } from '../engine/transport/ghl_client.mjs';

let passed = 0;
let failed = 0;

async function test(name, fn) {
  try {
    await fn();
    passed++;
    console.log(`PASS  ${name}`);
  } catch (err) {
    failed++;
    console.error(`FAIL  ${name}: ${err.message}`);
  }
}

await test('1. TipTap real oracle: c-heading keeps <h1>, c-sub-heading keeps <h2> (never rogue H1), c-bullet-list requires bulletList id', () => {
  assert.equal(canon('<h1>Hola</h1>', 'c-heading'), '<h1>Hola</h1>');
  assert.equal(canon('<h3>Tarjeta</h3>', 'c-sub-heading'), '<h3>Tarjeta</h3>');

  // Ctrl+A on c-sub-heading falls back to <h2>, NEVER <h1> or <p>
  const subEl = makeSubHeading({ seed: 't1', level: 3, html: '<h3>Tarjeta</h3>' });
  const simSub = simulateDestructiveEdits('<h3>Tarjeta</h3>', subEl);
  assert.equal(simSub.every((r) => !r.unsolicitedH1 && r.idempotent), true);
  assert.match(simSub[0].edited, /^<h2>/);

  // Ctrl+A on c-heading holding an <h2> would create rogue <h1> (proves why H2-H6 MUST NOT use c-heading!)
  const badH2 = makeHeading({ seed: 'bad', html: '<h2>Trap</h2>' });
  const simBad = simulateDestructiveEdits('<h2>Trap</h2>', badH2);
  assert.equal(simBad[0].h1Count, 1);

  // c-bullet-list camelCase id check
  const bl = makeBulletList({ seed: 'list1', html: '<ul><li><p>Uno</p></li><li><p>Dos</p></li></ul>' });
  assert.ok(bl.id.includes('bulletList'));
  assert.equal(isFixedPoint(bl.extra.text.value, bl.id).ok, true);
  // Lowercase bullet-list id strips <ul> in TipTap!
  assert.equal(isFixedPoint('<ul><li><p>Uno</p></li></ul>', 'bullet-list-broken').ok, false);
});

await test('2. R5 regression fixtures MUST FAIL O3 (fz-atomo CTA + <details> FAQ inside c-rich-text)', () => {
  const atomCta = makeRichText({
    seed: 'r5-cta',
    html: '<div class="botones"><a class="cta" href="/comprar"><svg viewBox="0 0 24 24"></svg><b>Comprar</b><small>Envio gratis</small></a></div>',
    customClass: ['fz-atomo'],
  });
  const atomFaq = makeRichText({
    seed: 'r5-faq',
    html: '<details><summary><h3>Pregunta?</h3></summary><p>Respuesta</p></details>',
  });
  const col = makeColumn({ seed: 'c', child: [atomCta.id, atomFaq.id] });
  const row = makeRow({ seed: 'r', child: [col.id] });
  const sec = makeSection({ id: 'section-r5', child: [row.id], elements: [row, col, atomCta, atomFaq] });
  const pd = createPageShell({ sections: [sec] });

  const o1 = gateO1Schema(pd);
  const o3 = gateO3TipTap(pd);
  assert.equal(o1.ok, false, 'O1 must reject legacy fz-atomo');
  assert.equal(o3.ok, false, 'O3 must reject non-TipTap tags/classes inside text');
  assert.ok(o3.errors.some((e) => e.includes('forbidden non-TipTap HTML tag')));
});

await test('3. O1 presence gate catches HTTP 500 & spinner triggers (fontsToLoad, background, nodeId on container, inlineColors)', () => {
  const p = makeParagraph({ seed: 'p1', html: '<p>Hola</p>' });
  const col = makeColumn({ seed: 'c1', child: [p.id] });
  const row = makeRow({ seed: 'r1', child: [col.id] });
  const sec = makeSection({ id: 'section-s1', child: [row.id], elements: [row, col, p] });
  const pd = createPageShell({ sections: [sec] });
  assert.equal(gateO1Schema(pd).ok, true);

  // Break 6 invariants deliberately (incl. settings.typography.colors & section.general.rootVars Save crashes)
  const broken = structuredClone(pd);
  delete broken.general.general.fontsToLoad;
  delete broken.settings.settings.background;
  delete broken.settings.settings.typography.colors;
  broken.sections[0].general.rootVars = [];
  broken.sections[0].elements[1].extra.nodeId = 'c' + broken.sections[0].elements[1].id; // nodeId on col!
  broken.sections[0].elements[2].styles.inlineColors = { value: '' }; // string instead of array!
  const res = gateO1Schema(broken);
  assert.equal(res.ok, false);
  assert.ok(res.errors.length >= 6);
});

await test('4. O4 CSS AST gate rejects @media (min-width), interior .tiptap positional rules, and preserves vh/dvh during vw->cqw', () => {
  const converted = convertViewportWidthUnitsAst('.hero{font-size:clamp(1.5rem, 4vw, 3rem);min-height:80vh;height:100dvh}');
  assert.ok(converted.includes('4cqw'));
  assert.ok(converted.includes('80vh'));
  assert.ok(converted.includes('100dvh'));

  const pair = emitResponsivePair(767, '.box{width:90vw;min-height:50vh}');
  assert.ok(pair.includes('@media (max-width:767px)'));
  assert.ok(pair.includes('@container gt-canvas (max-width:767px)'));
  assert.ok(pair.includes('90cqw'));

  const badPd = createPageShell({
    customCss: '@media (min-width: 768px) { .x { color: red; } }\n#previewer .c1>div>.tiptap>ul>li{margin:0}',
  });
  const o4 = gateO4Css(badPd);
  assert.equal(o4.ok, false);
  assert.ok(o4.errors.some((e) => e.includes('min-width')));
  assert.ok(o4.errors.some((e) => e.includes('positional interior TipTap')));
});

await test('5. O5 Save Drift gate detects button borderRadius mismatch & unregistered color var', () => {
  const btn = makeButton({ seed: 'b1', text: 'Go', borderRadius: 12 });
  btn.class.borderRadius = { value: 'radius0' }; // mismatch -> builder Save drift!
  btn.styles.backgroundColor = { value: 'var(--missing-brand)' };
  const col = makeColumn({ seed: 'c', child: [btn.id] });
  const row = makeRow({ seed: 'r', child: [col.id] });
  const sec = makeSection({ id: 'section-b', child: [row.id], elements: [row, col, btn] });
  const pd = createPageShell({ sections: [sec] });
  const o5 = gateO5SaveDrift(pd);
  assert.equal(o5.ok, false);
  assert.ok(o5.errors.some((e) => e.includes('borderRadius')));
  assert.ok(o5.errors.some((e) => e.includes('missing-brand')));
});

await test('6. SVG sanitizer strips scripts, event handlers, and foreignObject', () => {
  const dirty = '<svg viewBox="0 0 24 24" onload="alert(1)"><script>evil()</script><foreignObject>hi</foreignObject><path d="M0 0h24" onclick="x()"/></svg>';
  const clean = sanitizeSvg(dirty);
  assert.ok(!/<script|onload|onclick|foreignObject/i.test(clean));
  assert.ok(clean.includes('xmlns="http://www.w3.org/2000/svg"'));
});

await test('7. Transport preflight blocks missing ToS, in-repo backups, denied IDs, and scrubs secrets/signed URLs', () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'ghl-v2-test-'));
  try {
    const fail1 = validatePreflight({ tosFilePath: path.join(tmp, 'none.json'), pageId: 'p1' });
    assert.equal(fail1.ok, false);

    const tosPath = path.join(tmp, '.tos-accepted.json');
    fs.writeFileSync(tosPath, JSON.stringify({ accepted: true, acceptedBy: 'user', whiteLabelHost: 'app.example.com', locationId: 'LOC', funnelId: 'FUN' }));

    const failDeny = validatePreflight({
      tosFilePath: tosPath,
      repoRoot: path.join(tmp, 'repo'),
      backupDir: path.join(tmp, 'backups'),
      host: 'app.example.com',
      locationId: 'LOC',
      funnelId: 'FUN',
      pageId: 'protected-page',
      denyPageIds: ['protected-page'],
    });
    assert.equal(failDeny.ok, false);

    const okPre = validatePreflight({
      tosFilePath: tosPath,
      repoRoot: path.join(tmp, 'repo'),
      backupDir: path.join(tmp, 'backups'),
      host: 'app.example.com',
      locationId: 'LOC',
      funnelId: 'FUN',
      pageId: 'draft-page',
      denyPageIds: ['protected-page'],
    });
    assert.equal(okPre.ok, true);

    const fakeId = 'Ab12Cd34Ef' + '56Gh78Ij90';
    const scrubbed = scrubShareableReport('url=https://cdn.example.com/pageDataDownload?sig=abc id=' + fakeId);
    assert.ok(scrubbed.includes('<REDACTED_SIGNED_URL>'));
    assert.ok(scrubbed.includes('<GHL_ID>'));
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

await test('8. End-to-end compile + O1-O5 gates + byte-for-byte determinism on anonymous vibe-coded fixture', async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'ghl-v2-e2e-'));
  try {
    const htmlPath = path.join(tmp, 'index.html');
    fs.writeFileSync(
      htmlPath,
      `<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Demo Marca</title>
      <link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@600;700&family=Plus+Jakarta+Sans:wght@400;600&display=swap" rel="stylesheet">
      <style>@keyframes floaty{0%,100%{transform:translateY(0)}50%{transform:translateY(-8px)}}</style></head>
      <body>
        <header><a href="#inicio">Marca Demo</a><nav><a href="#beneficios">Beneficios</a><a href="#faq">Preguntas</a></nav></header>
        <main>
          <section id="inicio"><h1>Aislamiento acustico medible</h1><p>Texto introductorio editable.</p>
            <a class="cta" href="#faq"><b>Ver preguntas</b><small>Respuesta en 24 h</small><svg viewBox="0 0 24 24"><path d="M5 12h14"/></svg></a>
          </section>
          <section id="beneficios"><h2>Beneficios clave</h2>
            <div class="grid"><article><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/></svg><h3>Instalacion rapida</h3><p>Sin obra humeda.</p><ul><li>Medicion previa</li><li>Garantia escrita</li></ul></article></div>
          </section>
          <section id="faq"><h2>Preguntas frecuentes</h2>
            <details><summary><h3>Cuanto demora?</h3></summary><p>Entre 48 y 72 horas.</p></details>
          </section>
        </main>
        <footer><p>Copyright Marca Demo</p></footer>
      </body></html>`,
      'utf8',
    );

    const ir1 = await extractHtmlToIR(htmlPath, { offlineDom: true });
    const res1 = compileIRToGhl(ir1);
    const res2 = compileIRToGhl(ir1);
    assert.equal(JSON.stringify(res1.pageData), JSON.stringify(res2.pageData), 'Compiler must be byte-for-byte deterministic');

    const gates = runOfflineGates(res1.pageData, ir1.evidence.census);
    assert.equal(gates.ok, true, `Offline gates failed: ${JSON.stringify(gates.gates.filter((g) => !g.ok))}`);
    assert.ok(res1.certificate.pageStylesBytes < 20000, 'pageStyles must stay compact (<20 KB)');

    // Verify native kinds emitted (c-heading, c-sub-heading, c-paragraph, c-bullet-list, c-button, c-svg)
    const tags = new Set(res1.pageData.sections.flatMap((s) => s.elements.map((e) => e.tagName)));
    for (const expected of ['c-heading', 'c-sub-heading', 'c-paragraph', 'c-bullet-list', 'c-button', 'c-svg']) {
      assert.ok(tags.has(expected), `Expected native tag ${expected} in compiled pageData`);
    }
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

await test('9. v2.1 visual fidelity: transparent nav links stay var(--transparent), card-links keep CTA & media, form editorial notes rescued', () => {
  const ir = {
    schemaVersion: 2,
    sourceFile: 'v21-test.html',
    extractionMode: 'jsdom-offline',
    tokens: { headlineFont: 'Inter', contentFont: 'Inter', googleFonts: ['Inter'], colors: [], pageBgColor: '#ffffff', pageTextColor: '#111827', keyframes: [] },
    sections: [
      {
        id: 'hdr',
        kind: 'header',
        styles: { backgroundColor: 'rgba(0, 0, 0, 0)', color: '#111827' },
        barStyles: { backgroundColor: '#ffffff', borderRadius: 999, paddingTop: 10, paddingLeft: 20 },
        logo: null,
        brandText: 'Marca',
        brandHref: '#',
        links: [
          { role: 'button', label: 'Servicios', href: '#sec', styles: { backgroundColor: 'rgba(0, 0, 0, 0)', color: '#111827', borderWidth: 0, fontSize: 15 } },
          { role: 'button', label: 'Comprar', href: '#sec', styles: { backgroundColor: '#005eb8', color: '#ffffff', borderRadius: 999, borderWidth: 0, fontSize: 15 } },
        ],
      },
      {
        id: 'sec',
        kind: 'section',
        styles: { backgroundColor: '#ffffff' },
        content: {
          role: 'stack',
          styles: {},
          children: [
            { role: 'heading', level: 1, text: 'Titulo', html: 'Titulo', styles: { fontSize: 44, color: '#111827' } },
            {
              role: 'card',
              hasStretchedCta: true,
              styles: { backgroundColor: '#ffffff', borderRadius: 16, paddingTop: 20, paddingLeft: 20 },
              children: [
                { role: 'image', src: 'https://cdn.example.com/prod.webp', alt: 'Producto', styles: { width: 200, height: 150, borderRadius: 12 } },
                { role: 'paragraph', subRole: 'body', text: 'Nombre producto', html: '<strong>Nombre producto</strong>', styles: { fontSize: 18, color: '#111827' } },
                { role: 'button', label: 'Ver producto', href: '/producto', isCardCta: true, isStretched: true, styles: { backgroundColor: 'transparent', color: '#005eb8', borderWidth: 0 } },
              ],
            },
            { role: 'form-slot', id: 'f1', styles: {} },
            { role: 'paragraph', subRole: 'body', text: 'Nota editorial debajo del formulario', html: 'Nota editorial debajo del formulario', styles: { fontSize: 14, color: '#4b5563' } },
          ],
        },
      },
    ],
    evidence: { census: [{ text: 'Servicios', tag: 'a', source: 'dom' }, { text: 'Ver producto', tag: 'span', source: 'dom' }, { text: 'Nota editorial debajo del formulario', tag: 'p', source: 'dom' }] },
  };
  const { pageData } = compileIRToGhl(ir);
  const allEls = pageData.sections.flatMap((s) => s.elements);
  const navBtn = allEls.find((e) => e.tagName === 'c-button' && e.extra.text.value === 'Servicios');
  assert.equal(navBtn.styles.backgroundColor.value, 'var(--transparent)', 'Transparent nav link must stay var(--transparent), never cobalt');
  assert.ok(navBtn.extra.customClass.value.includes('gt-btn-link'));
  const cardCta = allEls.find((e) => e.tagName === 'c-button' && e.extra.text.value === 'Ver producto');
  assert.ok(cardCta, 'Card-link trailing CTA must emit as native c-button');
  const gates = runOfflineGates(pageData, ir.evidence.census);
  assert.equal(gates.ok, true, `O1-O5 must pass: ${JSON.stringify(gates.gates.filter((g) => !g.ok))}`);
});

await test('10. v2.1 Tier-4 visual-stage emits editable foreground c-image poster and section background bgImage', () => {
  const ir = {
    schemaVersion: 2,
    sourceFile: 'tier4.html',
    extractionMode: 'playwright-isolated',
    tokens: { headlineFont: 'Inter', contentFont: 'Inter', googleFonts: ['Inter'], colors: [], pageBgColor: '#ffffff', pageTextColor: '#111827', keyframes: [] },
    sections: [
      {
        id: 'hero-3d',
        kind: 'section',
        styles: { backgroundColor: '#eef6ff' },
        content: {
          role: 'stack',
          styles: {},
          children: [
            { role: 'heading', level: 1, text: 'Escena 3D', html: 'Escena 3D', styles: { fontSize: 44, color: '#111827' } },
            { role: 'visual-stage', stageId: 'stage-1', stageKind: 'canvas', stageRole: 'foreground', width: 640, height: 420, capturedPosterFile: 'posters/stage-1.png', styles: {} },
          ],
        },
      },
      {
        id: 'waves-bg',
        kind: 'section',
        styles: { backgroundColor: '#ffffff' },
        content: {
          role: 'stack',
          styles: {},
          children: [
            { role: 'visual-stage', stageId: 'stage-2', stageKind: 'canvas', stageRole: 'background', width: 1440, height: 800, capturedPosterFile: 'posters/stage-2.png', styles: {} },
            { role: 'paragraph', subRole: 'body', text: 'Texto sobre fondo de ondas', html: 'Texto sobre fondo de ondas', styles: { fontSize: 16, color: '#111827' } },
          ],
        },
      },
    ],
    evidence: { census: [{ text: 'Escena 3D', tag: 'h1', source: 'dom' }, { text: 'Texto sobre fondo de ondas', tag: 'p', source: 'dom' }] },
  };
  const { pageData, certificate } = compileIRToGhl(ir, {
    assetsMap: {
      'posters/stage-1.png': 'https://cdn.example.com/bag-poster.png',
      'posters/stage-2.png': 'https://cdn.example.com/waves-bg.png',
    },
  });
  const posterImg = pageData.sections[0].elements.find((e) => e.tagName === 'c-image' && e.extra.customClass.value.includes('gt-stage-poster'));
  assert.ok(posterImg, 'Foreground Tier-4 canvas must emit native editable c-image poster');
  assert.equal(posterImg.extra.imageProperties.value.url, 'https://cdn.example.com/bag-poster.png');
  assert.equal(pageData.sections[1].metaData.extra.bgImage.value.url, 'https://cdn.example.com/waves-bg.png', 'Background Tier-4 canvas must wire into section bgImage');
  assert.equal(certificate.posterAssetsNeeded.length, 0);
  assert.equal(runOfflineGates(pageData, ir.evidence.census).ok, true);
});

console.log(`\nSUMMARY: ${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
