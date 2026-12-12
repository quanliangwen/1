"""Read-only original-byte archive decoder. No optimizer or record writer imports."""
from pathlib import Path,PurePosixPath
from types import SimpleNamespace
import hashlib,tarfile
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def safe_name(n):
 p=PurePosixPath(n);return bool(n) and not p.is_absolute() and '..' not in p.parts and str(p)==n
class ArchiveRecord:
 def __init__(self,campaign,outcome):
  campaign=Path(campaign).resolve();info=outcome['storage'];n=info['archive'];assert safe_name(n)
  p=(campaign/n).resolve();assert p.parent==campaign/'archives' and p.is_file()
  assert p.stat().st_size==info['bytes'] and sha(p)==info['sha256'],'archive_SHA'
  self.files={};expected=outcome['output_files']
  with tarfile.open(p,'r:gz') as t:
   members=t.getmembers();assert len(members)==len(expected)
   for m in members:
    assert m.isfile() and safe_name(m.name) and m.name in expected and m.name not in self.files,'archive_members'
    data=t.extractfile(m).read();q=expected[m.name]
    assert len(data)==q['bytes'] and hashlib.sha256(data).hexdigest()==q['sha256'],'archived_original_SHA'
    self.files[m.name]=data
  assert set(self.files)==set(expected)
 def path(self):return BytesPath(self,'')
class BytesPath:
 def __init__(self,owner,name):self.owner=owner;self.name=name
 def __truediv__(self,n):
  n=str(n);assert safe_name(n);return BytesPath(self.owner,self.name+'/'+n if self.name else n)
 def exists(self):return self.name in self.owner.files
 def is_file(self):return self.exists()
 def read_bytes(self):return self.owner.files[self.name]
 def read_text(self,encoding='utf-8'):return self.read_bytes().decode(encoding)
 def stat(self):return SimpleNamespace(st_size=len(self.read_bytes()))
 def __str__(self):return 'lossless_archive:'+self.name

def record_root(campaign,outcome):
 if outcome.get('storage',{}).get('type')=='verified_tar_gzip_original_bytes':return ArchiveRecord(campaign,outcome).path()
 return Path(campaign)/'runs'/outcome['identity']
