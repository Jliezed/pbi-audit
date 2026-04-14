#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HTML report generator for DAX Measures Audit."""


def _esc(s):
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def generate_html(results, project_name='DAX Measures Audit'):
    """Generate HTML audit report from results list. Returns HTML string."""
    unused_count    = sum(1 for r in results if r['status'] == 'UNUSED')
    dax_only_count  = sum(1 for r in results if r['status'] == 'USED (DAX only)')
    visual_only_count = sum(1 for r in results if r['status'] == 'USED (Visual only)')
    both_count      = sum(1 for r in results if r['status'] == 'USED (Visual + DAX)')

    tables = sorted(set(r['table'] for r in results))

    status_class = {
        'UNUSED': 'unused',
        'USED (DAX only)': 'daxonly',
        'USED (Visual only)': 'visualonly',
        'USED (Visual + DAX)': 'both',
    }

    title = _esc(project_name)
    html = f'<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="UTF-8">\n<title>DAX Measures Audit - {title}</title>\n'
    html += '''<style>
  body { font-family: Calibri, Arial, sans-serif; font-size: 12px; margin: 20px; }
  h1 { font-size: 18px; }
  .summary { background: #f0f0f0; padding: 10px; border-radius: 4px; margin-bottom: 15px; display: flex; gap: 15px; flex-wrap: wrap; }
  .badge { padding: 4px 10px; border-radius: 12px; font-weight: bold; font-size: 12px; }
  .badge-unused { background: #ffcccc; }
  .badge-dax { background: #fff3cd; }
  .badge-visual { background: #d4edda; }
  .badge-both { background: #cce5ff; }
  table { border-collapse: collapse; width: 100%; }
  th { background: #2c3e50; color: white; padding: 6px 8px; text-align: left; position: sticky; top: 0; z-index: 10; }
  td { padding: 4px 8px; border-bottom: 1px solid #ddd; vertical-align: top; max-width: 300px; }
  tr:hover td { background: rgba(0,0,0,0.04); }
  .unused { background-color: #ffcccc; }
  .daxonly { background-color: #fff3cd; }
  .visualonly { background-color: #d4edda; }
  .both { background-color: #cce5ff; }
  .formula-cell { font-family: Consolas, monospace; font-size: 10px; max-width: 350px; word-break: break-word; }
  .filter-row { margin-bottom: 10px; display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
  .filter-row label { font-weight: bold; }
  select, input { padding: 4px; font-size: 12px; }
  .pages-cell { font-size: 10px; color: #555; }
  .callers-cell { font-size: 10px; color: #333; }
  #count { font-weight: bold; }
</style>
<script>
function filterTable() {
  var statusFilter = document.getElementById('statusFilter').value;
  var tableFilter = document.getElementById('tableFilter').value.toLowerCase();
  var searchFilter = document.getElementById('searchFilter').value.toLowerCase();
  var rows = document.querySelectorAll('tbody tr');
  var visible = 0;
  rows.forEach(function(row) {
    var status = row.getAttribute('data-status');
    var table = row.getAttribute('data-table').toLowerCase();
    var name = row.getAttribute('data-name').toLowerCase();
    var formula = row.getAttribute('data-formula').toLowerCase();
    var show = true;
    if (statusFilter && status !== statusFilter) show = false;
    if (tableFilter && !table.includes(tableFilter)) show = false;
    if (searchFilter && !name.includes(searchFilter) && !formula.includes(searchFilter)) show = false;
    row.style.display = show ? '' : 'none';
    if (show) visible++;
  });
  document.getElementById('count').textContent = visible + ' measures shown';
}
</script>
</head>
<body>
'''
    html += f'<h1>DAX Measures Audit \u2014 {title}</h1>\n'

    html += f'''<div class="summary">
  <span class="badge badge-unused">UNUSED: {unused_count}</span>
  <span class="badge badge-dax">DAX only (helper): {dax_only_count}</span>
  <span class="badge badge-visual">Visual only: {visual_only_count}</span>
  <span class="badge badge-both">Visual + DAX: {both_count}</span>
  <span class="badge" style="background:#eee">Total: {len(results)}</span>
</div>
'''

    html += '''<div class="filter-row">
  <label>Status:</label>
  <select id="statusFilter" onchange="filterTable()">
    <option value="">All</option>
    <option value="UNUSED">UNUSED</option>
    <option value="USED (DAX only)">USED (DAX only)</option>
    <option value="USED (Visual only)">USED (Visual only)</option>
    <option value="USED (Visual + DAX)">USED (Visual + DAX)</option>
  </select>
  <label>Table:</label>
  <select id="tableFilter" onchange="filterTable()">
    <option value="">All</option>
'''
    for t in tables:
        html += f'    <option value="{_esc(t)}">{_esc(t)}</option>\n'

    html += f'''  </select>
  <label>Search:</label>
  <input type="text" id="searchFilter" oninput="filterTable()" placeholder="measure name or formula...">
  <span id="count">{len(results)} measures shown</span>
</div>
'''

    html += '''<table>
<thead>
<tr>
  <th>#</th>
  <th>Status</th>
  <th>Measure Name</th>
  <th>Table</th>
  <th>Display Folder</th>
  <th>DAX Formula</th>
  <th>Pages Used In</th>
  <th>Referenced By (other DAX)</th>
  <th>Calls These Measures</th>
</tr>
</thead>
<tbody>
'''

    for idx, r in enumerate(results, 1):
        cls = status_class.get(r['status'], '')
        formula_short = r['formula'][:300] if r['formula'] else ''
        formula_full = r['formula']

        html += f'''<tr class="{cls}" data-status="{_esc(r['status'])}" data-table="{_esc(r['table'])}" data-name="{_esc(r['name'].lower())}" data-formula="{_esc(r['formula'].lower()[:200])}">
  <td>{idx}</td>
  <td><b>{_esc(r['status'])}</b></td>
  <td><b>{_esc(r['name'])}</b></td>
  <td>{_esc(r['table'])}</td>
  <td>{_esc(r['folder'])}</td>
  <td class="formula-cell"><span title="{_esc(formula_full)}">{_esc(formula_short)}{"…" if len(formula_full) > 300 else ""}</span></td>
  <td class="pages-cell">{_esc(r['pages'])}</td>
  <td class="callers-cell">{_esc(r['callers'])}</td>
  <td class="callers-cell">{_esc(r['calls_others'])}</td>
</tr>
'''

    html += '''</tbody>
</table>
<br>
<footer style="margin-top:16px; font-size:11px; color:#888; border-top:1px solid #ddd; padding-top:8px;">
  Generated by <a href="https://github.com/jliezed/pbi-audit" target="_blank" style="color:#2c3e50;">pbi-audit</a>
  &mdash; &copy; <a href="https://github.com/jliezed" target="_blank" style="color:#2c3e50;">jliezed</a>
  &mdash; MIT License &mdash; hover formula cells to see full DAX
</footer>
</body>
</html>'''

    return html
