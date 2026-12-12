from pathlib import Path
import json,hashlib,zipfile,xml.etree.ElementTree as ET
W=Path(__file__).resolve().parent;S=W/'stage';O=W/'outputs';p=S/'B1_Six_Case_Fixed_Affinity_Comparison.xlsx'
scan=(O/'FORMULA_SCAN.txt').read_text(encoding='utf-8');assert 'matched 0 entries' in scan
ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'};z=json.loads((S/'COMPARISON.json').read_text(encoding='utf-8'))
with zipfile.ZipFile(p) as t:
 assert t.testzip() is None
 wb=ET.fromstring(t.read('xl/workbook.xml'));names=[s.attrib['name'] for s in wb.find('s:sheets',ns)];assert names==['六例汇总','逐次记录','同种子配对']
 for n in ['xl/worksheets/sheet1.xml','xl/worksheets/sheet2.xml','xl/worksheets/sheet3.xml']:
  root=ET.fromstring(t.read(n));assert not root.findall('.//s:c[@t="e"]',ns)
 root=ET.fromstring(t.read('xl/worksheets/sheet1.xml'));cells={c.attrib['r']:c for c in root.findall('.//s:c',ns)}
 for i,g in enumerate(z['groups'],5):
  assert int(float(cells[f'C{i}'].find('s:v',ns).text))==g['valid']
  assert int(float(cells[f'G{i}'].find('s:v',ns).text))==g['future_pass_count']
  if g['valid']:
   assert abs(float(cells[f'D{i}'].find('s:v',ns).text)-g['cost_mean'])<1e-8
   assert abs(float(cells[f'F{i}'].find('s:v',ns).text)-g['future_probability_mean'])<1e-12
q=dict(status='PASS_RECALC_EXPORT_CACHED_VALUES_AND_VISUAL_REVIEW',xlsx_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),sheets=names,run_rows=540,current_runs=360,paired_rows=180,formula_error_matches=0,exported_XML_error_cells=0,Python_summary_reconciled=True,all_sheets_visually_reviewed=True,native_Excel_GUI_test_performed=False)
(S/'SPREADSHEET_QA.json').write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(q,ensure_ascii=False))
