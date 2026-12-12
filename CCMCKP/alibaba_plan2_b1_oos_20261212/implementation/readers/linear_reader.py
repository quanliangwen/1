"""Independent Fraction reader: unchanged BE/native core plus v2.1 grid checks.

No optimizer/writer imports. Original integer-CDF certificates and final LSS
still require the existing native/full-record audit in a future test campaign.
"""
from fractions import Fraction as F
import math
import struct
from be_reader import moments, verify_proof, sqrt_bounds, witness
from r05_fft_reader import r05_private_tools
from final_policy_reader import replay_final_policy


def outward(q, up):
    x = float(q)
    if not math.isfinite(x):
        raise AssertionError('Nonfinite coefficient')
    while ((F(x) < q) if up else (F(x) > q)):
        # Server Python3.8 has no math.nextafter. Step one IEEE754 binary64 ULP.
        if x == 0:
            x = float.fromhex('0x0.0000000000001p-1022') * (1 if up else -1)
        else:
            bits = struct.unpack('>Q', struct.pack('>d', x))[0]
            bits += 1 if (x > 0) == up else -1
            x = struct.unpack('>d', struct.pack('>Q', bits))[0]
    return F(x)


def row_values(parameters, omega, lam, kind, capacity):
    omega, lam, capacity = F(omega), F(lam), F(str(capacity))
    assert omega >= 0 and capacity > 0
    assert kind in ('lambda_huber', 'zero_radius', 'box_corner')
    if kind == 'lambda_huber':
        assert omega > 0 and lam > 0
    elif kind == 'zero_radius':
        assert omega == 0 and lam == 0
    else:
        assert lam == 0
    weights = []
    for mu, var, dev in parameters:
        a = mu
        if kind == 'box_corner':
            a += dev
        elif kind == 'lambda_huber' and var > 0 and dev > 0:
            z = min(dev, var / (2 * lam))
            a += z - lam * z * z / var
        weights.append(a)
    rhs = capacity - F(1, 10**8)
    if kind == 'lambda_huber':
        rhs -= lam * omega**2
    return weights, rhs, [outward(a / capacity, True) for a in weights], outward(rhs / capacity, False)


def verify_row(p, s, parameters, capacity):
    weights, rhs, rounded, rr = row_values(parameters, p['omega'], p['lambda'], p['kind'], capacity)
    lhs = sum((weights[j] for j in s), F())
    actual = sum((rounded[j] for j in s), F())
    assert F(p['exact_lhs']) == lhs and F(p['exact_rhs']) == rhs
    assert F(p['rounded_lhs']) == actual and F(p['rounded_rhs']) == rr
    assert p['row_feasible'] == (lhs <= rhs and actual <= rr)
    return p['row_feasible']


def model_cost(s, costs):
    # Independently reproduce the inherited eight-lane binary64 model sum.
    # Final LSS costs retain the original separate sequential-sum convention.
    def total(a):
        n = len(a)
        if n < 8:
            value = -0.0
            for x in a:
                value += x
            return value
        if n > 128:
            half = (n//2) & ~7
            return total(a[:half]) + total(a[half:])
        lanes = list(a[:8]); blocks = n-n%8
        for i in range(8, blocks, 8):
            for j in range(8):
                lanes[j] += a[i+j]
        value = ((lanes[0]+lanes[1])+(lanes[2]+lanes[3])) + ((lanes[4]+lanes[5])+(lanes[6]+lanes[7]))
        for i in range(blocks, n):
            value += a[i]
        return value
    return total([costs[j] for j in s])


def verify_adaptive_grid(raw, groups, params, capacity):
    m=raw['BE_RO_model'];c=m['adaptive_lambda_config']
    low=sum((min(params[j][1] for j in g) for g in groups),F())
    high=sum((max(params[j][1] for j in g) for g in groups),F())
    sm=max(F(1,10000),sqrt_bounds(low)[0]);sx=max(sm*F(6,5),sqrt_bounds(high)[1])
    assert F(m['sigma_min'])==F(c['sigma_min_exact'])==sm
    assert F(m['sigma_max'])==F(c['sigma_max_exact'])==sx
    # GMP get_d truncates toward zero; independent IEEE754 predecessor logic.
    gd=lambda x:float(outward(x,False))
    r=8.*(gd(sx)/gd(sm));raw_n=1+math.ceil(math.log(r)/(2.*math.log(1.+.15)));n=max(6,min(32,raw_n))
    assert c['lambda_rel_tol']==.15 and c['sigma_min']==gd(sm) and c['sigma_max']==gd(sx) and c['r_sigma']==r
    assert c['adaptive_n_lambda_raw']==raw_n and c['adaptive_n_lambda']==n and c['upper_guard_clipped']==(raw_n>32)
    assert c['error_bound_requires_optimizer_in_interval'] and not c['global_optimizer_interval_coverage_claim']
    assert raw['algorithm_version']==m['algorithm_version']=='B1-v2.3'
    for k in ['lambda_rel_tol','sigma_min','sigma_max','adaptive_n_lambda_raw','adaptive_n_lambda']:assert raw[k]==c[k]
    assert m['resource_grid_count']==n
    def grid(omega):
        if omega<=0:return [F()]
        a=math.log(gd(sm/(4*omega)));b=math.log(gd(2*sx/omega))
        return [F(math.exp(a+(b-a)*k/(n-1))) for k in range(n)]
    def spacing(xs):return all(xs[i-1]<xs[i]<=xs[i-1]*F(529,400) for i in range(1,len(xs)))
    def check_grid(q):
        om=F(q['omega']);xs=grid(om)
        assert list(map(F,q['lambda_grid']))==xs and q['grid_length']==len(xs)
        assert q['zero_radius_singleton']==(om<=0) and q['spacing_bound_satisfied']==spacing(xs)
        if raw_n<=32:assert spacing(xs)
        return xs
    def feasible(omega,lam,kind):
        weights,rhs,rounded,rr=row_values(params,omega,lam,kind,capacity)
        s=[min(g,key=lambda j:(rounded[j],j)) for g in groups]
        return sum((rounded[j] for j in s),F())<=rr and witness(params,s,omega)[1]<=F(str(capacity))-F(1,10**8)
    lo=F();hi=F(m['omega_cap'])
    for q in m['resource_probes']:
        om=F(q['omega']);assert om==(lo+hi)/2 and q['box_corner_first']
        xs=check_grid(q);yes=feasible(om,F(),'box_corner');exam=0;src='box_corner' if yes else 'none'
        if not yes:
            for i,lam in enumerate(xs):
                exam=i+1
                if feasible(om,lam,'zero_radius' if om==0 else 'lambda_huber'):yes=True;src='lambda_grid';break
        assert q['grid_feasible']==yes and q['grid_rows_examined']==exam and q['feasible_source']==src
        if yes:lo=om
        else:hi=om
    if 'omega_resource_lower' in m:assert F(m['omega_resource_lower'])==lo and F(m['omega_resource_upper'])==hi
    batches=m['lambda_batches'];covered=set();last=0
    for i,batch in enumerate(batches):
        xs=check_grid(batch);begin=batch['query_begin'];end=batches[i+1]['query_begin'] if i+1<len(batches) else len(m['queries'])
        # The unchanged single box-corner query is between pool and escape batches.
        indices=[k for k in range(begin,end) if m['queries'][k]['phase']!='box_corner_pool']
        assert begin>=last and len(indices)<=len(xs)
        if batch['complete']:assert len(indices)==len(xs)
        else:assert m.get('partial')=='global_new_call_deadline' and i==len(batches)-1
        for k,lam in zip(indices,xs):
            q=m['queries'][k];assert q['phase']==batch['phase'] and F(q['radius'])==F(batch['omega']) and F(q['lambda'])==lam
            assert k not in covered;covered.add(k)
        last=end
    assert covered=={i for i,q in enumerate(m['queries']) if q['phase']!='box_corner_pool'}


def verify_radius_grid(m, archive, good_queries, costs):
    assert m['revision'] == 'B1-v2.3' and m['global_coarse_retained'] is True and m['top1_choice_only'] is True
    assert m['grid_resolution_is_complete'] is False and m['local_bisection_monotonicity_guarantee'] is False
    maximum = F(m['omega_resource_used']) if 'omega_resource_used' in m else F(m['omega_resource_lower'])
    scans = m['calibration']; assert len(scans) <= 14
    coarse = scans[:8]; end = 0; rstar = 8; eligible = []
    if len(coarse) == 8:
        choices = [(q['top1_cost'], i+1) for i, q in enumerate(coarse) if q['top1_private_feasible']]
        if choices:
            rstar = min(choices)[1]
        assert m['coarse_r_star'] == rstar
        lo, hi = maximum * F(rstar-1, 8), maximum * F(rstar, 8)
        assert [F(x) for x in m['tight_bracket_initial']] == [lo, hi]
    for i, scan in enumerate(scans):
        stage, index = ('private_coarse', i+1) if i < 8 else ('private_bisection', i-7)
        omega = maximum * F(index, 8) if i < 8 else (lo+hi)/2
        assert scan['pass'] == stage and scan['point'] == index and F(scan['omega']) == omega
        assert scan['original_CDF_calls'] == 0 and scan['query_begin'] == end
        begin, end = scan['query_begin'], scan['query_end']
        assert end-begin == (1 if omega == 0 else m['adaptive_lambda_config']['adaptive_n_lambda'])
        possible = set()
        for qi in range(begin, end):
            q = m['queries'][qi]
            assert q['phase'] == stage and F(q['radius']) == omega and q['default_mip_limit_sec'] is None and q['PoolSolutions'] == 1
            assert abs(q['time_limit']-(598-q['start']))<1e-8 and q['effective_mip_cap_sec']==q['time_limit']
            assert q['no_good_count'] == 0 and q['cost_cutoff'] is None
            possible.update(good_queries[qi])
        assert scan['no_returned_candidate'] == (not possible)
        if possible:
            selected = min(possible, key=lambda s: (model_cost(s, costs), s))
            value = model_cost(selected, costs)
            assert tuple(scan['selection']) == selected and scan['top1_cost'] == value
            assert scan['private_probability'] == archive[selected]['private_probability']
            assert scan['top1_private_feasible'] == (scan['private_probability'] >= .99)
            if scan['top1_private_feasible']:
                eligible.append(value)
        else:
            assert scan['top1_cost'] is None and scan['top1_private_feasible'] is False and 'selection' not in scan
        if i >= 8:
            assert [F(x) for x in scan['bracket_before']] == [lo, hi]
            move_hi = scan['no_returned_candidate'] or scan['top1_private_feasible']
            if move_hi:
                hi = omega
            else:
                lo = omega
            assert scan['update'] == ('hi' if move_hi else 'lo')
            assert [F(x) for x in scan['bracket_after']] == [lo, hi]
    if len(scans) < 14:
        assert m.get('partial') == 'global_new_call_deadline' and not m['certified_pool'] and not m['native_calls']
        return
    assert [F(x) for x in m['tight_bracket_final']] == [lo, hi] and hi-lo == maximum/512
    assert F(m['omega_star']) == F(m['omega_best']) == hi
    assert m['scan_top1_min_private_feasible_cost'] == min(eligible, default=None)
    clip = lambda x: min(maximum, max(F(), x))
    points = []
    for x in (clip(max(F(1, 20), hi*F(97, 100))), clip(max(F(1, 20), hi*F(99, 100))), clip(hi), clip(hi*F(51, 50))):
        if x not in points:
            points.append(x)
    actual = [F(x) for x in m['critical_points']]
    assert actual == points[:len(actual)]
    if len(actual) < len(points):
        assert m.get('partial') == 'global_new_call_deadline'
    assert m['archive_min_cost'] == min((x['cost'] for x in archive.values()), default=None)

def verify_v2(raw, groups, costs, samples, capacity):
    m = raw['BE_RO_model']
    assert raw['search_flow'] == 'be_ro_pure' and m['model'] == 'BE_RO_Pure_B1_v2'
    assert m['beta'] == '19/20' and m['K'] == 5
    for key in ('finite_lambda_grid_is_exact_optimizer', 'omega_max_is_exact_claim',
                'external_MIPstarts', 'historical_solution_inputs', 'local_search_enabled',
                'radius_is_probability_guarantee', 'CDF_solution_probability_monotonicity_claim',
                'private_FFT_is_certificate'):
        assert m[key] is False, key
    params = moments(samples)
    assert len(params) == len(m['items'])
    for j, p in enumerate(m['items']):
        assert p['item'] == j and tuple(F(p[k]) for k in ('mu', 'variance', 'deviation')) == params[j]
    selection, cost, probability, _, near = r05_private_tools(groups, costs, samples, capacity)
    known_rows = {}
    good_queries = {}
    for qi, q in enumerate(m['queries']):
        assert 0 <= q['start'] < 570 and q['finish'] >= q['start']
        assert q['model'] == 'BE_Linear_MCKP' and not q['external_MIPstarts']
        grid_query = m.get('revision') == 'B1-v2.3' and q['phase'] in ('private_coarse', 'private_bisection')
        assert q['default_mip_limit_sec'] == (.5 if grid_query else 1) and q['PoolSolutions'] == (1 if grid_query else 10)
        rem=570-q['start'];assert rem>.05-1e-8 and abs(q['remaining_search_at_launch']-rem)<1e-8
        assert abs(q['time_limit']-min(q['default_mip_limit_sec'],rem))<1e-8 and q['finish']<=570.1
        weights, rhs, rounded, rr = row_values(params, q['radius'], q['lambda'], q['kind'], capacity)
        minimum = sum((min(rounded[j] for j in g) for g in groups), F())
        assert F(q['minimum_rounded_sum']) == minimum and F(q['rounded_rhs']) == rr
        assert q['array_feasible'] == (minimum <= rr)
        rows = set()
        for p in q['returned_rows']:
            s = p['selection']; selection(s)
            assert p['omega'] == q['radius'] and p['lambda'] == q['lambda'] and p['kind'] == q['kind']
            clean = verify_row(p, s, params, capacity)
            if p['kept']:
                assert clean
                if q['cost_cutoff'] is not None:
                    assert float(cost(s)) <= q['cost_cutoff'] + 1e-10
                rows.add(tuple(s))
        known_rows[qi] = rows
        good = set()
        for p in q['returned']:
            s = p['selection']; selection(s); assert tuple(s) in rows
            assert F(p['omega']) == F(q['radius'])
            if verify_proof(p, params, capacity):
                good.add(tuple(s))
        good_queries[qi] = good
    archive = {}
    for a in m['archive']:
        s = a['selection']; selection(s); key = tuple(s)
        assert key not in archive; archive[key] = a
        near(a['cost'], float(cost(s)))
        assert a['witness']['selection'] == s and F(a['witness']['omega']) == F(a['omega'])
        assert verify_proof(a['witness'], params, capacity)
        assert a['origins']
        for origin in a['origins']:
            qi = origin['query_index']; q = m['queries'][qi]
            assert key in good_queries[qi]
            assert (origin['omega'], origin['lambda'], origin['kind'], origin['phase']) == (q['radius'], q['lambda'], q['kind'], q['phase'])
            assert verify_row(origin['row'], s, params, capacity)
        first = a['origins'][0]
        assert (a['omega'], a['lambda'], a['kind']) == (first['omega'], first['lambda'], first['kind'])
        if a['private_probability_complete']:
            near(a['private_probability'], probability(s))
        else:
            assert a['private_probability'] is None and m.get('partial') == 'global_new_call_deadline'
    for qi, vectors in good_queries.items():
        assert vectors <= set(archive), 'A binary-search/pool candidate was discarded'
        for s in vectors:
            assert any(o['query_index'] == qi for o in archive[s]['origins'])
    verify_adaptive_grid(raw,groups,params,capacity)
    verify_radius_grid(m, archive, good_queries, costs)
    accepted=replay_final_policy(raw,archive,selection,cost,near,model_cost,costs)
    assert len(m['escape']) <= 3
    assert all(not p['full_model_infeasibility_claim'] for p in m['resource_probes'])
    assert raw['entropic_model'] is None and raw['adaptive_RO_model'] is None and raw['DRO_model'] is None
    assert not raw['match_history'] and not raw['local_history'] and not raw['block_history']
    return {'archive': len(archive), 'native_calls': len(m['native_calls']), 'certified': len(accepted),
            'scope': 'BE rows/archive/clock/provenance; full native/LSS audit additionally required'}
