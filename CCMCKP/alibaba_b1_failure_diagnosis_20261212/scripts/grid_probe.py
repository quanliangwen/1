"""Linux/GMP independent replay of original quantization bounds. No optimizer."""
from pathlib import Path
from fractions import Fraction
import argparse,json,time
from fast_integer_reader import count_files
p=argparse.ArgumentParser();p.add_argument('--instance',type=Path,required=True);p.add_argument('--candidates-json',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
q=next(q for q in json.loads(a.candidates_json.read_text())['candidates'] if q['candidate_id']=='b230ab1825907cf0bfdc')
out=[]
for bins in [479,4096,16384,65536]:
 begin=time.perf_counter();lo,d=count_files(a.instance,q['selection'],Fraction(479),bins,True);hi,d2=count_files(a.instance,q['selection'],Fraction(479),bins,False);assert d==d2
 out.append(dict(bins=bins,lower_numerator=str(lo),upper_numerator=str(hi),denominator=str(d),lower=lo/d,upper=hi/d,seconds=time.perf_counter()-begin))
a.output.write_text(json.dumps(out,indent=2)+'\n')
