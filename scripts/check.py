#!/usr/bin/env python3
"""Single repo verification entrypoint for ghl-traspaso v2.
Runs:
  1. tools/chequear_repo.py (secrets, personal paths, real GHL IDs, syntax, links, revisar_forma_ghl, anti-legacy)
  2. SKILL.md frontmatter lint (name == gohighlevel-pages, description <= 60 chars)
  3. node tests/test_v2.mjs (real TipTap/ProseMirror oracle, O1-O5 gates, E2E compile)
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def lint_skill():
    p = ROOT / 'SKILL.md'
    if not p.exists():
        return False, 'Missing SKILL.md'
    txt = p.read_text(encoding='utf-8')
    if not txt.startswith('---\n') and not txt.startswith('---\r\n'):
        return False, 'SKILL.md must start with YAML frontmatter at byte 0'
    end = txt.find('\n---', 3)
    if end < 0:
        return False, 'SKILL.md frontmatter unclosed'
    fm = txt[4:end]
    m_name = re.search(r'(?m)^name:\s*(.+?)\s*$', fm)
    m_desc = re.search(r'(?m)^description:\s*(.+?)\s*$', fm)
    if not m_name or not m_desc:
        return False, 'SKILL.md missing name or description'
    name = m_name.group(1).strip().strip('"\'')
    desc = m_desc.group(1).strip().strip('"\'')
    if name != 'gohighlevel-pages':
        return False, f'SKILL.md name must be gohighlevel-pages, got {name!r}'
    if len(desc) > 60:
        return False, f'SKILL.md description is {len(desc)} chars (> 60 limit)'
    return True, f'name={name}, desc={len(desc)}/60 chars'


def run_step(label, cmd):
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, encoding='utf-8', errors='replace')
    return {
        'step': label,
        'ok': r.returncode == 0,
        'returncode': r.returncode,
        'tail': ((r.stdout or '') + '\n' + (r.stderr or '')).strip().splitlines()[-12:],
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--profile', choices=['quick', 'full'], default='full')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()

    results = []
    ok_fm, msg_fm = lint_skill()
    results.append({'step': 'skill_frontmatter', 'ok': ok_fm, 'returncode': 0 if ok_fm else 1, 'tail': [msg_fm]})
    results.append(run_step('chequear_repo', [sys.executable, 'tools/chequear_repo.py']))
    results.append(run_step('test_v2', ['node', 'tests/test_v2.mjs']))
    results.append(run_step('contar_titulos_help', [sys.executable, 'scripts/contar_titulos.py', '--help']))

    all_ok = all(r['ok'] for r in results)
    if args.json:
        print(json.dumps({'ok': all_ok, 'profile': args.profile, 'results': results}, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print(f"[{'OK' if r['ok'] else 'FAIL'}] {r['step']}")
            if not r['ok']:
                for ln in r['tail']:
                    print('  ', ln)
        print('RESULT:', 'PASS' if all_ok else 'FAIL')
    return 0 if all_ok else 1


if __name__ == '__main__':
    sys.exit(main())
