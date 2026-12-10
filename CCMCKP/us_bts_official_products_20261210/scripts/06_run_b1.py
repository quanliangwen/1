"""Portable Linux B1-only replay. Supply benchmarks alone to the solver host."""
import argparse, json, os, time, subprocess, hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--binary',type=Path,required=True);p.add_argument('--benchmarks',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--jobs',type=int,default=2)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    cases=json.loads((a.benchmarks/'CASES_BTS.json').read_text())
    def run(c):
        name='B1_v2_4_Eval_FFT_CDF_NoSubCap_case%02d'%c['index'];folder=a.out/name
        cmd=[str(a.binary.resolve()),'--instance',str((a.benchmarks/c['instance']).resolve()),'--capacity',str(c['tmax']),
             '--seed','960001','--out',str(folder.resolve()),'--seconds','600','--search-flow','be_ro_pure',
             '--local-phases','none','--manifest',str((a.benchmarks/'BENCHMARK_MANIFEST.json').resolve())]
        started=time.monotonic();env=dict(os.environ,CCMCKP_LAUNCH_MONOTONIC=str(started),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
        with (a.out/(name+'.log')).open('wb') as log:
            proc=subprocess.Popen(cmd,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
            try:proc.wait(timeout=599)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
        elapsed=time.monotonic()-started;result={}
        if (folder/'RESULT.json').exists():result=json.loads((folder/'RESULT.json').read_text())
        cert=result.get('certificate',{});valid=result.get('status')=='completed' and elapsed<=600 and int(cert.get('lower_numerator',0))*100>=int(cert.get('denominator',1))*99
        out=dict(case=c,seed=960001,command=cmd,returncode=proc.returncode,whole_seconds=elapsed,valid=valid,result=result)
        (a.out/(name+'.json')).write_text(json.dumps(out,indent=2));return out
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:outcomes=list(pool.map(run,cases))
    combined=dict(final='COMPLETED',protocol=dict(algorithm='B1_v2_4_Eval_FFT_CDF_NoSubCap',repetitions=1,budget_seconds=600,
                  seed=960001,binary_sha256=hashlib.sha256(a.binary.read_bytes()).hexdigest(),holdout_access=False),outcomes=outcomes)
    (a.out/'B1_RESULTS.json').write_text(json.dumps(combined,indent=2))

if __name__=='__main__':main()
