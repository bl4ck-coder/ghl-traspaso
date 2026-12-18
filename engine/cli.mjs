#!/usr/bin/env node
/**
 * Unified CLI for ghl-traspaso v2:
 *   node engine/cli.mjs compile <input.html> --out <dir> [--root <dir>] [--assets map.json]
 *       [--slugs map.json] [--base draft.json] [--custom-fonts fonts.json]
 *       [--faq-mode canonical|native] [--offline-dom]
 *   node engine/cli.mjs verify <pageData.json> [--ir ir.v2.json]
 *   node engine/cli.mjs extract <input.html> --out <ir.v2.json> [--root <dir>] [--offline-dom]
 */
import fs from 'node:fs';
import path from 'node:path';
import { extractHtmlToIR } from './extract/extract_html.mjs';
import { compileIRToGhl } from './compile/compile_ir.mjs';
import { runOfflineGates } from './verify/gate_offline.mjs';

function parseArgs(argv) {
  const args = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    const tok = argv[i];
    if (tok.startsWith('--')) {
      const k = tok.slice(2);
      const next = argv[i + 1];
      if (!next || next.startsWith('--')) {
        args[k] = true;
      } else {
        args[k] = next;
        i++;
      }
    } else {
      args._.push(tok);
    }
  }
  return args;
}

function readJsonIf(p) {
  if (!p) return null;
  return JSON.parse(fs.readFileSync(path.resolve(p), 'utf8'));
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const cmd = args._[0];

  if (!cmd || cmd === '--help' || args.help) {
    console.log(`Usage:
  node engine/cli.mjs extract <input.html> --out <ir.v2.json> [--root <dir>] [--offline-dom]
  node engine/cli.mjs compile <input.html> --out <dir> [--root <dir>] [--assets map.json] [--slugs map.json] [--base draft.json] [--custom-fonts fonts.json] [--faq-mode canonical|native] [--offline-dom]
  node engine/cli.mjs verify <pageData.json> [--ir ir.v2.json]`);
    process.exit(0);
  }

  if (cmd === 'extract') {
    const input = args._[1];
    if (!input) throw new Error('Missing <input.html>');
    const outPath = args.out ? path.resolve(args.out) : path.resolve('ir.v2.json');
    const postersDir = path.join(path.dirname(outPath), 'posters');
    const ir = await extractHtmlToIR(input, { rootDir: args.root, offlineDom: Boolean(args['offline-dom']), postersDir });
    fs.mkdirSync(path.dirname(outPath), { recursive: true });
    fs.writeFileSync(outPath, JSON.stringify(ir, null, 2), 'utf8');
    console.log(JSON.stringify({ ok: true, outPath, sections: ir.sections.length, census: ir.evidence.census.length }, null, 2));
    return;
  }

  if (cmd === 'compile') {
    const input = args._[1];
    if (!input) throw new Error('Missing <input.html>');
    const outDir = path.resolve(args.out || 'out');
    fs.mkdirSync(outDir, { recursive: true });

    const postersDir = path.join(outDir, 'posters');
    const ir = await extractHtmlToIR(input, { rootDir: args.root, offlineDom: Boolean(args['offline-dom']), postersDir });
    const baseObj = readJsonIf(args.base);
    const baseDraft = baseObj?.pageData || baseObj || null;
    const assetsMap = readJsonIf(args.assets) || {};
    const slugMap = readJsonIf(args.slugs) || {};
    const customFonts = readJsonIf(args['custom-fonts']) || [];

    const { pageData, certificate } = compileIRToGhl(ir, {
      assetsMap,
      slugMap,
      customFonts,
      baseDraft,
      faqMode: args['faq-mode'] || 'canonical',
    });

    const gateRes = runOfflineGates(pageData, ir.evidence.census);
    certificate.offlineGates = gateRes;

    fs.writeFileSync(path.join(outDir, 'ir.v2.json'), JSON.stringify(ir, null, 2), 'utf8');
    fs.writeFileSync(path.join(outDir, 'pageData.json'), JSON.stringify(pageData, null, 2), 'utf8');
    fs.writeFileSync(path.join(outDir, 'pageStyles.css'), pageData.general.general.pageStyles, 'utf8');
    fs.writeFileSync(path.join(outDir, 'certificate.json'), JSON.stringify(certificate, null, 2), 'utf8');

    console.log(
      JSON.stringify(
        {
          ok: gateRes.ok,
          outDir,
          extractionMode: ir.extractionMode,
          sections: certificate.sectionsCount,
          elements: certificate.elementsCount,
          pageStylesBytes: certificate.pageStylesBytes,
          emittedTexts: certificate.emittedTextUnitsCount,
          gates: gateRes.gates.map((g) => ({ gate: g.gate, ok: g.ok, errors: g.errors.length, warnings: (g.warnings || []).length })),
        },
        null,
        2,
      ),
    );
    if (!gateRes.ok) {
      for (const g of gateRes.gates) {
        for (const e of g.errors) console.error(`[FAIL ${g.gate}] ${e}`);
      }
      process.exit(1);
    }
    return;
  }

  if (cmd === 'verify') {
    const pdPath = args._[1];
    if (!pdPath) throw new Error('Missing <pageData.json>');
    const raw = readJsonIf(pdPath);
    const pageData = raw?.pageData || raw;
    const ir = readJsonIf(args.ir);
    const gateRes = runOfflineGates(pageData, ir?.evidence?.census || null);
    console.log(JSON.stringify(gateRes, null, 2));
    process.exit(gateRes.ok ? 0 : 1);
  }

  throw new Error(`Unknown command: ${cmd}`);
}

main().catch((err) => {
  console.error(err.stack || err.message);
  process.exit(1);
});
