"""Timed CP + LSS + Degrade using the supplied reference operators (Linux)."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))
from functions.func_solution_factor import Statistic_factor
from functions.func_localsearch_cp import Construct_Procedure
from functions.func_cl_estimator import advanced_exact_evaluation, advanced_monte_carlo, factorization_list
from functions.func_localsearch import Local_Swap_Search, Degrade_
import numpy as np

class DeadlineReached(Exception):
    pass

def run(args):
    if not math.isfinite(args.seconds) or args.seconds <= 0:
        raise ValueError('seconds must be finite and positive')
    if not 0 < args.confidence < 1:
        raise ValueError('confidence must be between 0 and 1')
    folder = Path(args.instance).resolve()
    param = re.fullmatch(r'(?:LAB|APP)_(\d+)_(\d+)_(\d+)_', folder.name)
    if param is None:
        raise ValueError('Expected LAB_m_n_L_ or APP_m_n_L_ instance directory')
    param = list(map(int, param.groups()))
    random.seed(args.seed)
    np.random.seed(args.seed)
    output = Path(args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    method = 'advanced_exact' if param[2] ** param[0] < 10**7 else 'advanced_monte_carlo'
    base_eval = advanced_exact_evaluation if method == 'advanced_exact' else advanced_monte_carlo
    result = dict(algorithm='CP + LSS + Degrade', fss=False, sfe=False,
                  instance=folder.name, tmax=args.tmax, confidence=args.confidence,
                  time_limit_s=args.seconds, seed=args.seed, lambda_weight=args.weight,
                  mc_samples=args.mc_samples, evaluator=method, iterations=0,
                  evaluations=0, best=None, history=[], status='running',
                  timing_scope='data loading, quick-check setup, CP, LSS and Degrade; excludes imports and result serialization')
    start = time.perf_counter()
    deadline = start + args.seconds
    factors = None
    def check():
        if time.perf_counter() >= deadline:
            raise DeadlineReached()
    def evaluate(items, *values):
        check()
        p = float(base_eval(items, *values))
        check()
        result['evaluations'] += 1
        if p >= args.confidence:
            cost = float(sum(f.cost for f in items))
            if result['best'] is None or cost < result['best']['cost']:
                result['best'] = dict(cost=cost, estimated_confidence=p,
                                      solution=[int(f.id) for f in items],
                                      found_at_s=time.perf_counter()-start)
                result['history'].append(dict(result['best']))
        return p
    def alarm(signum, frame):
        raise DeadlineReached()
    hard_timer = hasattr(signal, 'setitimer')
    result['timer_backend'] = 'SIGALRM' if hard_timer else 'cooperative'
    if hard_timer:
        previous = signal.signal(signal.SIGALRM, alarm)
        signal.setitimer(signal.ITIMER_REAL, args.seconds)
    try:
        aw, au, av, factors = Statistic_factor(param, args.weight, str(folder))
        quick = factorization_list(param[2], param[0], args.confidence, 10, 50)
        cp = Construct_Procedure(evaluate, aw, au, factors, args.confidence,
                                 args.tmax, param, args.mc_samples, quick)
        if result['best'] is None:
            result['status'] = 'no_feasible_initial_solution'
        else:
            current = np.array(result['best']['solution'])
            p = result['best']['estimated_confidence']
            count, records, confidence_records, costs, probabilities = cp[3], [], np.ones(2+param[0]), [], []
            while True:
                check()
                _, p, current, count = Local_Swap_Search(evaluate, current, p, av, factors,
                    args.confidence, args.tmax, param, args.mc_samples, quick, count,
                    records, confidence_records, costs, probabilities)
                _, p, current, _ = Degrade_(evaluate, current, p, av, factors,
                    args.confidence, args.tmax, param, args.mc_samples, [], list(current),
                    quick, confidence_records)
                # Reference operators append every candidate; bound unused diagnostic storage.
                records.clear()
                result['iterations'] += 1
    except DeadlineReached:
        result['status'] = 'time_limit'
    except Exception as exc:
        result['status'] = 'error'
        result['error'] = repr(exc)
        raise
    finally:
        if hard_timer:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous)
        result['elapsed_s'] = time.perf_counter()-start
        result['feasible_found'] = result['best'] is not None
        result['versions'] = dict(python=sys.version, numpy=np.__version__)
        files = sorted(folder.glob('*_sample.txt')) + [folder/'cost.txt', folder/'node_to_factor.pkl']
        result['input_sha256'] = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
        tmp = output.with_suffix('.tmp')
        tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        tmp.replace(output)
        print(json.dumps({k:result[k] for k in ['status','elapsed_s','iterations','evaluations','best']}, ensure_ascii=False), flush=True)
    return result

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--instance', default=str(ROOT/'benchmark/benchmark/LAB_3_5_30_'))
    parser.add_argument('--tmax', type=float, default=14)
    parser.add_argument('--seconds', type=float, default=600)
    parser.add_argument('--confidence', type=float, default=.99)
    parser.add_argument('--weight', type=float, default=5)
    parser.add_argument('--seed', type=int, default=832273)
    parser.add_argument('--mc-samples', type=int, default=1000000)
    parser.add_argument('--output', default='results/lab_3_5_30_t14_seed832273_600s.json')
    run(parser.parse_args())
