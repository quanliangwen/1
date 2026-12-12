from pathlib import Path,PurePosixPath
import os,stat,json,gzip,base64,hashlib,subprocess,concurrent.futures,time
from datetime import datetime,timezone
R=Path('/home/junhao/quan/parallel_test_solver');assert R.is_absolute() and R.resolve()==R and R.is_dir()
packet=json.loads(gzip.decompress(base64.b64decode('__PAYLOAD__')));D=packet['delete'];K=packet['keep'];B=packet['backup'];S=packet['summary'];codehash=packet['code_hashes'];start=datetime.now(timezone.utc).isoformat()
excluded=S.get('excluded_active_project_prefixes',[])
assert excluded and all(x.startswith('CCMKCP/work/paper_dro_') and '..' not in PurePosixPath(x).parts for x in excluded)
def excluded_path(rel):return any(rel==x or rel.startswith(x+'/') for x in excluded)
assert S['scope']==B['scope']==str(R) and B['status']=='PASS_REMOTE_CODE_BACKUP_FULL_PUBLIC_DOWNLOAD_SHA256' and B['public_full_download_verified']
assert len(D)==S['delete_files'] and len(K)==S['preserve_files'] and len(D)+len(K)==S['inventory_files']
deleted_paths={x['path'] for x in D};kept_paths={x['path'] for x in K};assert len(deleted_paths)==len(D) and not deleted_paths&kept_paths
assert not any(excluded_path(x) for x in deleted_paths)
assert {x['path'] for x in codehash['files']}<=kept_paths
def path(x,symlink_ok=False):
 rel=PurePosixPath(x['path']);assert not rel.is_absolute() and '..' not in rel.parts and rel.parts and rel.parts[0]!='.cleanup_20261212'
 p=R/str(rel);assert R in p.parent.resolve().parents or p.parent.resolve()==R
 if not symlink_ok:assert not p.is_symlink() and R in p.resolve().parents
 return p
def check(x):
 p=path(x,stat.S_ISLNK(x['mode']));s=p.lstat();assert (s.st_size,s.st_mode,s.st_mtime_ns,s.st_dev,s.st_ino)==(x['size'],x['mode'],x['mtime_ns'],x['dev'],x['ino']),x['path'];return p
def busy():
 found=[]
 for p in Path('/proc').iterdir():
  if not p.name.isdigit() or int(p.name)==os.getpid():continue
  try:
   if p.stat().st_uid!=os.getuid():continue
   for n in ['cwd','exe']:
    try:
     s=os.readlink(p/n)
     if s==str(R) or (s.startswith(str(R)+'/') and not excluded_path(s[len(str(R))+1:])):found.append((p.name,n,s))
    except OSError:pass
   try:
    for f in (p/'fd').iterdir():
     try:
      s=os.readlink(f)
      if s.startswith(str(R)+'/') and s[len(str(R))+1:] in deleted_paths:found.append((p.name,'open_result',s));break
     except OSError:pass
   except OSError:pass
  except OSError:pass
 return found
assert not busy(),'Active project process found'
before_du=int(subprocess.check_output(['du','-sx','-B1',str(R)]).split()[0]);before_df=os.statvfs(R);before_available=before_df.f_bavail*before_df.f_frsize
print('PREDELETE_VALIDATE_ALL_TARGETS',len(D),flush=True)
for x in D:
 p=check(x);assert stat.S_ISREG(x['mode']) and not x['mode']&0o111
 assert p.suffix.lower() not in {'.py','.cpp','.hpp','.h','.cc','.c','.cxx','.sh','.js','.ts','.mjs','.ps1','.patch','.diff','.cmake','.pt','.pth','.onnx','.h5','.keras','.ckpt'}
 with p.open('rb') as f:b=f.read(4)
 assert b!=b'\x7fELF' and b[:2] not in [b'#!',b'MZ'],'Unexpected executable content: '+x['path']
print('HASH_ALL_PRESERVED_BEFORE',len(K),flush=True)
def fingerprint(x):
 p=check(x)
 if stat.S_ISLNK(x['mode']):return x['path'],hashlib.sha256(os.readlink(p).encode(errors='surrogateescape')).hexdigest()
 assert stat.S_ISREG(x['mode']);h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return x['path'],h.hexdigest()
hashes={}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
 for i,(name,h) in enumerate(ex.map(fingerprint,K),1):
  hashes[name]=h
  if i%100000==0:print('PRESERVED_HASHED_BEFORE',i,flush=True)
for x in codehash['files']:assert hashes[x['path']]==x['sha256'],'Code differs from published backup: '+x['path']
current=set()
for root,dirs,files in os.walk(R,followlinks=False):
 for n in dirs[:]:
  p=Path(root)/n
  if p.is_symlink():current.add(str(p.relative_to(R)));dirs.remove(n)
 for n in files:current.add(str((Path(root)/n).relative_to(R)))
assert (deleted_paths|kept_paths)<=current and all(excluded_path(x) for x in current-(deleted_paths|kept_paths)),'Workspace changed outside excluded active projects'
excluded_added_count=len(current-(deleted_paths|kept_paths))
assert not busy(),'Active project process appeared'
A=R/'.cleanup_20261212';assert not A.exists();A.mkdir()
def save(n,z):
 b=(json.dumps(z,ensure_ascii=True,separators=(',',':'))+'\n').encode()
 if n.endswith('.gz'):
  with gzip.open(A/n,'wb') as f:f.write(b)
 else:(A/n).write_bytes(b)
save('DELETE_PLAN.json.gz',D);save('PRESERVE_PLAN.json.gz',K);save('PRESERVED_HASHES_BEFORE.json.gz',hashes);save('REMOTE_BACKUP_VERIFIED.json',B);save('PLAN_SUMMARY.json',S)
print('ALL_PREFLIGHT_CHECKS_PASSED_BEGIN_AUTHORIZED_DELETE',flush=True)
parents=set()
for i,x in enumerate(D,1):
 p=check(x);p.unlink()
 q=p.parent
 while q!=R:parents.add(q);q=q.parent
 if i%30000==0:
  save('DELETION_PROGRESS.json',dict(deleted=i,total=len(D)));print('DELETED',i,flush=True)
removed_dirs=0
for p in sorted(parents,key=lambda p:len(p.parts),reverse=True):
 assert R in p.resolve().parents and not p.is_symlink()
 try:p.rmdir();removed_dirs+=1
 except OSError:pass
assert not any((R/x).exists() or (R/x).is_symlink() for x in deleted_paths)
print('HASH_ALL_PRESERVED_AFTER',len(K),flush=True)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
 for i,(name,h) in enumerate(ex.map(fingerprint,K),1):
  assert h==hashes[name],'Preserved file changed: '+name
  if i%100000==0:print('PRESERVED_HASHED_AFTER',i,flush=True)
v=(R/'CCMKCP/work/alibaba_L_only_ablation_20261212/build/ccmckp_s10');assert hashlib.sha256(v.read_bytes()).hexdigest()=='2eafaec77d9aa2374e10efbd9e20097693d970f0ce3df23a961ee0eea5f87f1f'
after_du=int(subprocess.check_output(['du','-sx','-B1',str(R)]).split()[0]);after_df=os.statvfs(R);after_available=after_df.f_bavail*after_df.f_frsize
report=dict(status='PASS_SCOPED_RESULT_CLEANUP_ALL_PRESERVED_FILES_HASH_IDENTICAL',scope=str(R),started_utc=start,completed_utc=datetime.now(timezone.utc).isoformat(),deleted_files=len(D),removed_empty_directories=removed_dirs,preserved_files=len(K),preserved_files_all_content_hashes_identical=True,code_backup_files=len(codehash['files']),all_code_matches_public_backup=True,code_backup_receipt=B,project_allocated_before=before_du,project_allocated_after=after_du,project_reduction_bytes=before_du-after_du,filesystem_available_before=before_available,filesystem_available_after=after_available,filesystem_available_change_bytes=after_available-before_available,filesystem_used_percent_after=100*(after_df.f_blocks-after_df.f_bfree)/(after_df.f_blocks-after_df.f_bfree+after_df.f_bavail),protected_source_inputs_configs_and_environments=True,deleted_manifest_sha256=S['delete_manifest_sha256'],preserved_manifest_sha256=S['preserve_manifest_sha256'],outside_scope_untouched=True,no_processes_killed=True,no_memory_cache_flush=True,preserved_hashes_sha256=hashlib.sha256((A/'PRESERVED_HASHES_BEFORE.json.gz').read_bytes()).hexdigest(),excluded_active_project_prefixes=excluded,new_files_in_excluded_projects_at_preflight=excluded_added_count,exclusion_reason=S['exclusion_reason'],hash_validation_scope='All originally inventoried preserved files; newly created active Paper DRO directory excluded from cleanup and from immutable-file hash assertions.')
save('CLEANUP_COMPLETED.json',report);print('CLEANUP_REPORT_JSON',json.dumps(report),flush=True)
