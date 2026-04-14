#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Analyze visual references, DAX dependencies, and usage status."""

import re
import json
import os
import glob
from collections import defaultdict


# ── Visual references ─────────────────────────────────────────────────────────

def _extract_refs_from_visual(visual_data):
    refs = set()

    def recurse(obj):
        if isinstance(obj, dict):
            if 'Measure' in obj and isinstance(obj['Measure'], dict):
                prop = obj['Measure'].get('Property', '')
                if prop:
                    refs.add(prop)
            if 'queryRef' in obj and isinstance(obj['queryRef'], str):
                qr = obj['queryRef']
                refs.add(qr.split('.', 1)[1] if '.' in qr else qr)
            for v in obj.values():
                recurse(v)
        elif isinstance(obj, list):
            for item in obj:
                recurse(item)

    recurse(visual_data)
    return refs


def load_visual_refs(report_pages_path):
    """Return measure_to_pages dict: measure_name -> set of page display names."""
    page_names = {}
    for page_json in glob.glob(os.path.join(report_pages_path, '*', 'page.json')):
        page_id = os.path.basename(os.path.dirname(page_json))
        try:
            with open(page_json, encoding='utf-8') as f:
                pdata = json.load(f)
            page_names[page_id] = pdata.get('displayName', page_id)
        except Exception:
            page_names[page_id] = page_id

    measure_to_pages = defaultdict(set)
    for visual_json in glob.glob(
        os.path.join(report_pages_path, '*', 'visuals', '*', 'visual.json')
    ):
        page_id = visual_json.split(os.sep)[-4]
        page_name = page_names.get(page_id, page_id)
        try:
            with open(visual_json, encoding='utf-8') as f:
                vdata = json.load(f)
            for ref in _extract_refs_from_visual(vdata):
                measure_to_pages[ref].add(page_name)
        except Exception:
            pass

    return measure_to_pages


# ── DAX dependencies ──────────────────────────────────────────────────────────

def _find_dax_refs(formula, all_measure_names):
    refs = set()
    for ref in re.findall(r'\[([^\]]+)\]', formula):
        if ref in all_measure_names:
            refs.add(ref)
    return refs


def build_dax_dependencies(all_measures):
    """Return (dax_dependencies, called_by) dicts."""
    name_set = set(m['name'] for m in all_measures)
    dax_dependencies = {m['name']: _find_dax_refs(m['formula'], name_set) for m in all_measures}

    called_by = defaultdict(set)
    for measure_name, deps in dax_dependencies.items():
        for dep in deps:
            called_by[dep].add(measure_name)

    return dax_dependencies, called_by


# ── Usage status ──────────────────────────────────────────────────────────────

def compute_results(all_measures, measure_to_pages, dax_dependencies, called_by):
    """Build the results list with usage status for each measure."""
    results = []
    for m in all_measures:
        name = m['name']
        used_in_visuals = name in measure_to_pages
        pages_used = sorted(measure_to_pages.get(name, set()))
        referenced_in_dax = name in called_by
        callers = sorted(called_by.get(name, set()))
        calls_others = sorted(dax_dependencies.get(name, set()))

        if used_in_visuals and referenced_in_dax:
            status = 'USED (Visual + DAX)'
        elif used_in_visuals:
            status = 'USED (Visual only)'
        elif referenced_in_dax:
            status = 'USED (DAX only)'
        else:
            status = 'UNUSED'

        results.append({
            'name': name,
            'table': m['table'],
            'folder': m['folder'],
            'formula': m['formula'],
            'status': status,
            'used_in_visuals': used_in_visuals,
            'pages': ', '.join(pages_used),
            'referenced_in_dax': referenced_in_dax,
            'callers': ', '.join(callers[:5]) + ('...' if len(callers) > 5 else ''),
            'calls_others': ', '.join(calls_others[:5]) + ('...' if len(calls_others) > 5 else ''),
        })

    status_order = {
        'UNUSED': 0,
        'USED (DAX only)': 1,
        'USED (Visual only)': 2,
        'USED (Visual + DAX)': 3,
    }
    results.sort(key=lambda x: (status_order.get(x['status'], 4), x['table'], x['name']))
    return results
