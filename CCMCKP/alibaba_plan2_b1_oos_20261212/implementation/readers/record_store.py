"""Completed-record writer; never runs before observed solver process exit."""
from pathlib import Path
import tarfile,shutil,os
from record_reader import ArchiveRecord,record_root,safe_name,sha

def archive_run(campaign,root,identity,expected):
 campaign=Path(campaign).resolve();root=Path(root).resolve()
 assert root.parent==campaign/'runs' and root.name==identity and root.is_dir() and not root.is_symlink()
 actual={p.relative_to(root).as_posix():p for p in root.rglob('*') if p.is_file()}
 assert set(actual)==set(expected)
 for n,p in actual.items():
  assert safe_name(n) and not p.is_symlink() and root in p.resolve().parents
  assert sha(p)==expected[n]['sha256'] and p.stat().st_size==expected[n]['bytes'],'source_manifest_SHA'
 directory=campaign/'archives';directory.mkdir(exist_ok=True);p=directory/(identity+'.tar.gz');tmp=directory/(identity+'.tar.gz.tmp')
 assert not p.exists() and not tmp.exists(),'No container overwrite'
 with tarfile.open(tmp,'w:gz',compresslevel=3) as t:
  for n in sorted(actual):t.add(actual[n],arcname=n,recursive=False)
 with tmp.open('rb') as f:os.fsync(f.fileno())
 tmp.replace(p)
 info={'type':'verified_tar_gzip_original_bytes','archive':'archives/'+p.name,'sha256':sha(p),'bytes':p.stat().st_size,'file_count':len(expected),'after_solver_process_exit':True}
 probe={'identity':identity,'storage':info,'output_files':expected}
 # A separate full read must match every original file, before space is released.
 verified=ArchiveRecord(campaign,probe)
 assert set(verified.files)==set(expected)
 fd=os.open(str(directory),os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
 # Only this newly ended identity is compacted; its exact bytes survive above.
 assert root.parent==campaign/'runs' and root.name==identity
 shutil.rmtree(str(root))
 return info
