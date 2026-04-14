#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CLI entry point for pbi-audit."""

import argparse
import glob
import os
import sys

from pbi_audit import __version__
from pbi_audit.parser import load_all_measures
from pbi_audit.analyzer import load_visual_refs, build_dax_dependencies, compute_results
from pbi_audit.report_html import generate_html
from pbi_audit.report_excel import generate_excel

# ── Terminal helpers ──────────────────────────────────────────────────────────

WIDTH = 54

def _box(lines):
    """Print a bordered box around a list of strings."""
    print('╔' + '═' * WIDTH + '╗')
    for line in lines:
        print('║  ' + line.ljust(WIDTH - 2) + '║')
    print('╚' + '═' * WIDTH + '╝')

def _rule(label=''):
    if label:
        print(f'\n  {label}')
    print('  ' + '─' * (WIDTH - 2))

def _ok(msg):
    print(f'  ✓ {msg}')

def _err(msg):
    print(f'  ✗ {msg}', file=sys.stderr)


# ── Folder picker ─────────────────────────────────────────────────────────────

def _pick_folder(title='Select your PBIP project folder'):
    """Open a native folder picker dialog. Returns selected path or None."""
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.wm_attributes('-topmost', True)
        folder = filedialog.askdirectory(title=title)
        root.destroy()
        return folder or None
    except Exception:
        return None


# ── PBIP structure detection ──────────────────────────────────────────────────

def _find_subfolders(base):
    """Locate SemanticModel and Report folders inside the PBIP root."""
    semantic_glob = glob.glob(os.path.join(base, '*.SemanticModel'))
    report_glob   = glob.glob(os.path.join(base, '*.Report'))

    if not semantic_glob:
        raise FileNotFoundError(f'No *.SemanticModel folder found in: {base}')
    if not report_glob:
        raise FileNotFoundError(f'No *.Report folder found in: {base}')

    project_name    = os.path.basename(semantic_glob[0]).replace('.SemanticModel', '')
    semantic_tables = os.path.join(semantic_glob[0], 'definition', 'tables')
    report_pages    = os.path.join(report_glob[0],   'definition', 'pages')
    return semantic_tables, report_pages, project_name


# ── Core audit pipeline ───────────────────────────────────────────────────────

def run_audit(base, output_dir, fmt):
    """Run the full audit pipeline and write reports."""
    semantic_tables, report_pages, project_name = _find_subfolders(base)

    all_measures = load_all_measures(semantic_tables)
    _ok(f'{len(all_measures)} measures found')

    measure_to_pages            = load_visual_refs(report_pages)
    dax_dependencies, called_by = build_dax_dependencies(all_measures)
    _ok(f'{len(measure_to_pages)} measures referenced in visuals')

    results = compute_results(all_measures, measure_to_pages, dax_dependencies, called_by)
    _ok('Usage status computed')

    unused      = sum(1 for r in results if r['status'] == 'UNUSED')
    dax_only    = sum(1 for r in results if r['status'] == 'USED (DAX only)')
    visual_only = sum(1 for r in results if r['status'] == 'USED (Visual only)')
    both        = sum(1 for r in results if r['status'] == 'USED (Visual + DAX)')

    _rule('Results')
    print(f'    UNUSED          {unused}')
    print(f'    USED (DAX only) {dax_only}')
    print(f'    USED (Visual)   {visual_only}')
    print(f'    USED (Both)     {both}')
    print(f'    {"─"*16}')
    print(f'    Total           {len(results)}')

    os.makedirs(output_dir, exist_ok=True)
    _rule('Saving reports')

    if fmt in ('html', 'both'):
        out_html = os.path.join(output_dir, 'DAX_Measures_Audit.html')
        with open(out_html, 'w', encoding='utf-8') as f:
            f.write(generate_html(results, project_name))
        _ok(f'HTML  → {out_html}')

    if fmt in ('excel', 'both'):
        out_xlsx = os.path.join(output_dir, 'DAX_Measures_Audit.xlsx')
        try:
            generate_excel(results, out_xlsx)
            _ok(f'Excel → {out_xlsx}')
        except PermissionError:
            _err(f'Cannot write Excel report — is the file already open?')
            _err(f'  Close it and re-run, or use -f html to skip Excel.')

    print()
    return results


# ── Interactive wizard ────────────────────────────────────────────────────────

def _welcome():
    _box([
        f'pbi-audit  v{__version__}',
        '',
        'Audit DAX measures in a Power BI PBIP project.',
        'Scans your semantic model and report pages to',
        'classify every measure as:',
        '',
        '  UNUSED          — safe to delete',
        '  USED (DAX only) — helper/intermediate measure',
        '  USED (Visual)   — directly used in a report',
        '  USED (Both)     — used in visuals and DAX',
        '',
        'Outputs an HTML and/or Excel report.',
    ])


FORMAT_CHOICES = {'1': 'both', '2': 'html', '3': 'excel', '': 'both'}

def _wizard():
    """Guided step-by-step mode."""
    _welcome()

    # ── Step 1: PBIP folder ───────────────────────────────────────────────────
    _rule('Step 1/3 — PBIP Project Folder')
    print('  Type a path, or press Enter to open the folder browser:\n')
    raw = input('  > ').strip().strip('"')

    if not raw:
        print()
        base = _pick_folder('Select your PBIP project folder')
        if not base:
            _err('No folder selected. Exiting.')
            sys.exit(1)
    else:
        base = raw

    if not os.path.isdir(base):
        _err(f'Folder not found: {base}')
        sys.exit(1)
    _ok(f'Folder: {base}')

    # ── Step 2: Output folder ─────────────────────────────────────────────────
    _rule('Step 2/3 — Output Folder')
    print('  Where should reports be saved?')
    print('  Press Enter to save in the PBIP folder, type a path, or type "o" to browse:\n')
    raw = input('  > ').strip().strip('"')

    if not raw:
        output_dir = base
    elif raw.lower() == 'o':
        print()
        output_dir = _pick_folder('Select output folder for reports')
        if not output_dir:
            _err('No folder selected. Using PBIP folder as output.')
            output_dir = base
    else:
        output_dir = raw

    _ok(f'Output: {output_dir}')

    # ── Step 3: Format ────────────────────────────────────────────────────────
    _rule('Step 3/3 — Report Format')
    print('  [1] HTML + Excel  (default)')
    print('  [2] HTML only')
    print('  [3] Excel only\n')
    raw = input('  > ').strip()

    if raw not in FORMAT_CHOICES:
        _err(f'Invalid choice "{raw}". Using default (both).')
        raw = ''
    fmt = FORMAT_CHOICES[raw]
    _ok(f'Format: {fmt}')

    # ── Run ───────────────────────────────────────────────────────────────────
    _rule('Running audit')
    try:
        run_audit(base, output_dir, fmt)
    except FileNotFoundError as e:
        _err(str(e))
        sys.exit(1)

    print('  Done! Open the report(s) above to explore your measures.')
    print()


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        prog='pbi-audit',
        description='Audit DAX measures in a Power BI PBIP project.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  pbi-audit                              opens the guided wizard
  pbi-audit "C:\\path\\to\\pbip folder"   audit a specific folder
  pbi-audit "C:\\path" --format html     HTML report only
  pbi-audit "C:\\path" -o "C:\\reports"  custom output folder
        """,
    )
    parser.add_argument(
        'path',
        nargs='?',
        help='Path to the PBIP project root (omit to launch the guided wizard)',
    )
    parser.add_argument(
        '--output', '-o',
        help='Output folder for reports (default: same as PBIP folder)',
    )
    parser.add_argument(
        '--format', '-f',
        choices=['html', 'excel', 'both'],
        default='both',
        help='Report format to generate (default: both)',
    )

    args = parser.parse_args()

    # No path → guided wizard
    if not args.path:
        _wizard()
        return

    # Path provided → direct run
    base = args.path
    if not os.path.isdir(base):
        _err(f'Folder not found: {base}')
        sys.exit(1)

    _welcome()
    _rule('Running audit')
    try:
        run_audit(base, args.output or base, args.format)
    except FileNotFoundError as e:
        _err(str(e))
        sys.exit(1)

    print('  Done!')
    print()
