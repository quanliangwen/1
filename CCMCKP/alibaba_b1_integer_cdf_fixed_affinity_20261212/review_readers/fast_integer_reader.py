"""Independent rational/integer reader. No solver or certificate-writer imports.

Arithmetic only uses the system GMP C library via ctypes. Packing base is
different from the writer. After truncation, evaluate at 1 by reduction mod
(base-1); the coefficient sum is <=denominator<base-1, so this reduction is
the EXACT sum, not a hash or approximate convolution.
"""
from fractions import Fraction
from collections import Counter
from functools import lru_cache
from pathlib import Path
import ctypes as c,ctypes.util,time
lib=c.CDLL(ctypes.util.find_library('gmp'))
class MPZ(c.Structure):_fields_=[('alloc',c.c_int),('size',c.c_int),('limbs',c.POINTER(c.c_ulong))]
def bind(name,args,restype=None):
 f=getattr(lib,'__gmpz_'+name);f.argtypes=args;f.restype=restype;return f
ptr=c.POINTER(MPZ)
init=bind('init',[ptr]);clear=bind('clear',[ptr]);mul=bind('mul',[ptr,ptr,ptr]);rem2=bind('fdiv_r_2exp',[ptr,ptr,c.c_ulong]);mod=bind('mod',[ptr,ptr,ptr])
imp=bind('import',[ptr,c.c_size_t,c.c_int,c.c_size_t,c.c_int,c.c_size_t,c.c_void_p]);exp=bind('export',[c.c_void_p,c.POINTER(c.c_size_t),c.c_int,c.c_size_t,c.c_int,c.c_size_t,ptr],c.c_void_p)
sizebase=bind('sizeinbase',[ptr,c.c_int],c.c_size_t)
class Z:
 def __init__(self,data=b''):
  self.x=MPZ();init(c.byref(self.x))
  if data:
   b=(c.c_ubyte*len(data)).from_buffer_copy(data);imp(c.byref(self.x),len(data),-1,1,0,0,b)
 def close(self):
  if self.x is not None:clear(c.byref(self.x));self.x=None
 def integer(self):
  n=(sizebase(c.byref(self.x),2)+7)//8;buf=(c.c_ubyte*n)();written=c.c_size_t()
  exp(buf,c.byref(written),-1,1,0,0,c.byref(self.x));return int.from_bytes(bytes(buf[:written.value]),'little')
 def __del__(self):
  if getattr(self,'x',None) is not None:self.close()
@lru_cache(maxsize=2000)
def atoms(path):return tuple(Fraction(x) for x in Path(path).read_text().split())
@lru_cache(maxsize=10000)
def quantized(path,T,bins,up):
 out=[]
 for value in atoms(path):
  x=value*bins/T;n,d=x.numerator,x.denominator
  out.append(min(bins,(n+d-1)//d if up else n//d))
 return tuple(out)
def count_quantized(rows,bins):
 den=1
 for a in rows:den*=len(a)
 offset=sum(min(a) for a in rows);cut=bins-offset
 if cut<=0:return 0,den
 if sum(max(a) for a in rows)<bins:return den,den
 # Whole-byte radix strictly MORE than twice all possible counts. No carries;
 # coefficient sum cannot wrap under reduction modulo radix-1.
 stride=(den.bit_length()+1+7)//8;bits=stride*8
 radix_minus_one=Z(((1<<bits)-1).to_bytes(stride,'little'));polys=[]
 for a in rows:
  lo=min(a);freq=Counter(x-lo for x in a if x-lo<cut)
  if not freq:return 0,den
  packed=bytearray((max(freq)+1)*stride)
  for k,n in freq.items():packed[k*stride:(k+1)*stride]=n.to_bytes(stride,'little')
  polys.append(Z(packed))
 while len(polys)>1:
  nxt=[]
  for k in range(0,len(polys),2):
   if k+1==len(polys):nxt.append(polys[k]);continue
   a,b=polys[k:k+2];out=Z();mul(c.byref(out.x),c.byref(a.x),c.byref(b.x));rem2(c.byref(out.x),c.byref(out.x),cut*bits)
   a.close();b.close();nxt.append(out)
  polys=nxt
 result=Z();mod(c.byref(result.x),c.byref(polys[0].x),c.byref(radix_minus_one.x));answer=result.integer()
 assert 0<=answer<=den
 return answer,den
def count(samples,selection,T,bins,up):
 rows=[]
 for j in selection:
  row=[]
  for value in samples[j]:
   x=Fraction(value)*bins/T;n,d=x.numerator,x.denominator
   row.append(min(bins,(n+d-1)//d if up else n//d))
  rows.append(row)
 return count_quantized(rows,bins)
def count_files(directory,selection,T,bins,up):
 return count_quantized([quantized(str(Path(directory)/(str(j)+'_sample.txt')),T,bins,up) for j in selection],bins)
