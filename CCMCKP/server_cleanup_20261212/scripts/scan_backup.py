from pathlib import Path
import tarfile,zipfile,io,re,json,hashlib
W=Path(__file__).resolve().parent;v=json.loads((W/'CODE_BACKUP_VERIFIED.json').read_text());archive=W/v['archive'];assert hashlib.sha256(archive.read_bytes()).hexdigest()==v['sha256'];flags=[];count=0
rx=re.compile(rb'(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[0-9A-Z]{16}|sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{40,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|(?:WLSACCESSID|WLSSECRET|AWS_SECRET_ACCESS_KEY|OPENAI_API_KEY|ANTHROPIC_API_KEY)[\x22\x27]?\s*[:=]\s*[\x22\x27][A-Za-z0-9_/-]{16,}[\x22\x27])')
def scan(b,n,depth=0):
 global count
 count+=1
 if rx.search(b):flags.append(n)
 if depth>=2 or len(b)>50_000_000:return
 if n.endswith(('.tar.gz','.tgz','.tar')):
  with tarfile.open(fileobj=io.BytesIO(b)) as z:
   for m in z:
    if m.isfile():scan(z.extractfile(m).read(),n+'::'+m.name,depth+1)
 elif n.endswith('.zip'):
  with zipfile.ZipFile(io.BytesIO(b)) as z:
   for m in z.infolist():
    if not m.is_dir():scan(z.read(m),n+'::'+m.filename,depth+1)
with tarfile.open(archive) as z:
 for m in z:
  if m.isfile():scan(z.extractfile(m).read(),m.name)
result=dict(status='PASS_NO_HIGH_CONFIDENCE_CREDENTIAL_MATERIAL' if not flags else 'BLOCKED_CREDENTIAL_SCAN',archive_sha256=v['sha256'],files_and_nested_members_scanned=count,flagged_paths=flags)
(W/'CODE_BACKUP_PUBLICATION_SCAN.json').write_text(json.dumps(result,ensure_ascii=True,indent=2)+'\n');print(json.dumps(result));assert not flags
