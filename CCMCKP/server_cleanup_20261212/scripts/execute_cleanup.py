from pathlib import Path
import subprocess,json,base64,gzip,hashlib
W=Path(__file__).resolve().parent
names={'delete':'DELETE_PLAN.json','keep':'PRESERVE_PLAN.json','summary':'PLAN_SUMMARY.json','backup':'REMOTE_BACKUP_VERIFIED.json','code_hashes':'CODE_BACKUP_SHA256.json'}
packet={k:json.loads((W/n).read_text(encoding='utf-8')) for k,n in names.items()};assert packet['backup']['status']=='PASS_REMOTE_CODE_BACKUP_FULL_PUBLIC_DOWNLOAD_SHA256';assert packet['backup']['public_full_download_verified']
assert hashlib.sha256((W/'DELETE_PLAN.json').read_bytes()).hexdigest()==packet['summary']['delete_manifest_sha256'];assert hashlib.sha256((W/'PRESERVE_PLAN.json').read_bytes()).hexdigest()==packet['summary']['preserve_manifest_sha256']
payload=base64.b64encode(gzip.compress(json.dumps(packet,ensure_ascii=True,separators=(',',':')).encode())).decode();code=(W/'CLEANUP_REMOTE.py').read_text(encoding='utf-8').replace('__PAYLOAD__',payload)
logname='CLEANUP_EXECUTION_02.log'
with (W/logname).open('x',encoding='utf-8') as log:
 q=subprocess.Popen(['ssh','-o','BatchMode=yes','junhao@10.112.162.60','python3 -'],stdin=subprocess.PIPE,stdout=log,stderr=subprocess.STDOUT)
 q.communicate(code.encode(),timeout=900);assert q.returncode==0,'See CLEANUP_EXECUTION.log; no automatic retries'
text=(W/logname).read_text(encoding='utf-8');line=next(x for x in text.splitlines() if x.startswith('CLEANUP_REPORT_JSON '));report=json.loads(line[len('CLEANUP_REPORT_JSON '):]);assert report['status'].startswith('PASS_');(W/'CLEANUP_COMPLETED.json').write_text(json.dumps(report,ensure_ascii=True,indent=2)+'\n',encoding='utf-8');print(json.dumps(report),flush=True)
