from pathlib import Path
import json,subprocess,sys,hashlib,base64,zlib
W=Path(__file__).resolve().parents[1]
code='''from pathlib import Path
import json,base64,zlib
C=Path('/home/junhao/quan/parallel_test_solver/CCMKCP/work/us_bts_sfe_20261211/campaign_final_30seeds')
j=dict(protocol=json.loads((C/'CAMPAIGN_PROTOCOL.json').read_text()),state=json.loads((C/'STATE.json').read_text()))
if (C/'FINAL_RESULTS.json').exists():j['final']=json.loads((C/'FINAL_RESULTS.json').read_text())
if %r:j['outcomes']=[json.loads(x.read_text()) for x in sorted((C/'outcomes').glob('*.json'))]
print(base64.b64encode(zlib.compress(json.dumps(j).encode(),6)).decode())
'''%('--full' in sys.argv)
p=W/'scripts/_collect_campaign_remote.py';p.write_text(code,encoding='utf-8',newline='\n')
r=subprocess.run([sys.executable,'-X','utf8',str(W/'scripts/remote.py'),str(p)],capture_output=True,check=True,timeout=180)
j=json.loads(zlib.decompress(base64.b64decode(r.stdout)))
(W/'metadata'/('CAMPAIGN_RESULTS.json' if '--full' in sys.argv else 'CAMPAIGN_STATE.json')).write_text(json.dumps(j,indent=2),encoding='utf-8',newline='\n')
s=j['state'];print(json.dumps(dict(final=j.get('final'),registered=s['registered'],terminal=s['terminal'],pending=s['pending'],running=len(s['running']),longest_running_seconds=max([x['elapsed'] for x in s['running']]or[0]),summary=s['summary'],disk_free_gb=s['disk_free_gb'],load=s['load']),ensure_ascii=False))
