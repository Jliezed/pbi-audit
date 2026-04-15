#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Parse DAX measures from TMDL files."""

import re
import os
import glob


def parse_tmdl_measures(filepath):
    """Parse measures from a TMDL file. Returns list of measure dicts."""
    with open(filepath, encoding='utf-8') as f:
        content = f.read()

    table_name_m = re.match(r"table '([^']+)'", content)
    if not table_name_m:
        table_name_m = re.match(r'table ([^\n]+)', content)
    table_name = (
        table_name_m.group(1).strip("'")
        if table_name_m
        else os.path.basename(filepath).replace('.tmdl', '')
    )

    measures = []
    lines = content.split('\n')
    i = 0

    while i < len(lines):
        line = lines[i]
        m = re.match(r"\tmeasure (?:'([^']+)'|(\S+?))\s*=\s*(.*)", line)
        if m:
            name = m.group(1) if m.group(1) is not None else m.group(2)
            formula_parts = [m.group(3)]

            j = i + 1
            while j < len(lines):
                next_line = lines[j]
                if re.match(
                    r'\t\t(displayFolder|lineageTag|formatString|annotation|changedProperty|isHidden|description)\s*[=:]',
                    next_line,
                ):
                    break
                if re.match(r'\tmeasure ', next_line):
                    break
                if re.match(r'^[^\t]', next_line) and next_line.strip():
                    break
                formula_parts.append(next_line)
                j += 1

            formula = '\n'.join(formula_parts).strip()

            folder = ''
            for k in range(i + 1, min(i + 15, len(lines))):
                fm = re.match(r'\t\tdisplayFolder:\s*(.*)', lines[k])
                if fm:
                    folder = fm.group(1).strip()
                    break
                if re.match(r'\tmeasure ', lines[k]):
                    break

            measures.append({
                'name': name,
                'table': table_name,
                'formula': formula,
                'folder': folder,
            })
        i += 1

    return measures


def load_all_measures(semantic_tables_path):
    """Load all measures from all TMDL files in the given directory."""
    all_measures = []
    for tmdl_file in glob.glob(os.path.join(semantic_tables_path, '*.tmdl')):
        all_measures.extend(parse_tmdl_measures(tmdl_file))
    return all_measures
