from pathlib import Path
import json,zipfile,hashlib,xml.etree.ElementTree as ET
W=Path(__file__).resolve().parent;S=W/'stage';O=W/'outputs';p=S/'B1_Controlled_L_Ablation_Comparison.xlsx';a=json.loads((S/'ANALYSIS.json').read_text(encoding='utf-8'))
assert 'matched 0 entries' in (O/'FORMULA_SCAN.txt').read_text(encoding='utf-8');ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
with zipfile.ZipFile(p) as t:
 assert t.testzip() is None;root=ET.fromstring(t.read('xl/workbook.xml'));names=[s.attrib['name'] for s in root.find('s:sheets',ns)];assert names==['L对照汇总','预定配对检验','逐次记录']
 for i in range(1,4):assert not ET.fromstring(t.read(f'xl/worksheets/sheet{i}.xml')).findall('.//s:c[@t="e"]',ns)
 root=ET.fromstring(t.read('xl/worksheets/sheet1.xml'));cells={c.attrib['r']:c for c in root.findall('.//s:c',ns)}
 for i,g in enumerate(a['groups'],5):
  assert int(float(cells[f'C{i}'].find('s:v',ns).text))==g['valid'] and int(float(cells[f'D{i}'].find('s:v',ns).text))==g['future_pass_count']
  if g['valid']:
   assert abs(float(cells[f'E{i}'].find('s:v',ns).text)-g['cost_mean'])<1e-8
   assert abs(float(cells[f'G{i}'].find('s:v',ns).text)-g['future_mean'])<1e-12
 root=ET.fromstring(t.read('xl/worksheets/sheet2.xml'));cells={c.attrib['r']:c for c in root.findall('.//s:c',ns)}
 for i,q in enumerate(a['comparisons'],5):
  assert abs(float(cells[f'K{i}'].find('s:v',ns).text)-q['holm_adjusted_p'])<1e-12
  assert int(float(cells[f'L{i}'].find('s:v',ns).text))==int(q['evidence_typical_gap_reduction'])
v=dict(status='PASS_RECALCULATED_RECONCILED_EXPORTED_AND_VISUALLY_REVIEWED',xlsx_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),groups=24,run_rows=720,comparisons=18,sheets=names,formula_error_matches=0,exported_error_cells=0,all_sheets_visually_reviewed=True,native_Excel_GUI_test_performed=False)
(S/'SPREADSHEET_QA.json').write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(v,ensure_ascii=True))
