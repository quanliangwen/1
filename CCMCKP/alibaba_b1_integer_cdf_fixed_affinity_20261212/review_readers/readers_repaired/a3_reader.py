"""Independent A3 reader. No C++ writer, optimizer or random sampling imports.

Two branch projections reuse the frozen parent grid/radius checking functions.
Projection changes only helper schema labels and global-to-local query indices;
the actual A3 identity and metric provenance are independently asserted first.
"""
from fractions import Fraction as F
from copy import deepcopy
import math
from be_reader import moments,verify_proof,sqrt_bounds
from linear_reader import row_values,verify_row,model_cost,outward,verify_adaptive_grid,verify_radius_grid
from r05_fft_reader import r05_private_tools
from fft_policy_reader_repaired import replay_final_policy
from a3_sweep_reader import forward_contexts,verify_sweeps

def verify_a3(raw, groups, costs, samples, capacity):
    m = raw['BE_RO_model']
    assert raw['search_flow'] == 'be_ro_pure' and m['model'] == 'BE_RO_Pure_B1_v2'
    assert m['beta'] == '19/20' and m['K'] == 1
    assert m['subproblem_wall_cap_policy']==raw['subproblem_wall_cap_policy']=='global_remaining_only'
    for key in ('finite_lambda_grid_is_exact_optimizer', 'omega_max_is_exact_claim',
                'external_MIPstarts', 'historical_solution_inputs', 'local_search_enabled',
                'radius_is_probability_guarantee', 'CDF_solution_probability_monotonicity_claim',
                'private_FFT_is_certificate'):
        assert m[key] is False, key
    contexts = forward_contexts(raw,groups,samples)
    params = contexts['sym']
    seen_first = {}
    assert len(params) == len(m['items'])
    for j, p in enumerate(m['items']):
        assert p['item'] == j and tuple(F(p[k]) for k in ('mu', 'variance', 'deviation')) == params[j]
    selection, cost, probability, _, near = r05_private_tools(groups, costs, samples, capacity)
    known_rows = {}
    good_queries = {}
    for qi, q in enumerate(m['queries']):
        metric=q['metric_tag'];assert metric in contexts;params=contexts[metric]
        assert 0 <= q['start'] < 598 and q['finish'] >= q['start']
        assert q['model'] == 'BE_Linear_MCKP' and not q['external_MIPstarts']
        grid_query = q['phase'] in ('private_coarse', 'private_bisection')
        assert q['default_mip_limit_sec'] is None and q['PoolSolutions'] == (1 if grid_query else 10)
        rem=598-q['start'];assert rem>.05-1e-8 and abs(q['remaining_search_at_launch']-rem)<1e-8
        assert abs(q['time_limit']-rem)<1e-8 and q['effective_mip_cap_sec']==q['time_limit'] and q['finish']<=598.1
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
            assert p['witness_metric']==metric
            if p.get('duplicate_existing',False):
                assert tuple(s) in seen_first
                first_metric,first_omega=seen_first[tuple(s)]
                assert p['reused_witness_metric']==first_metric and F(p['reused_witness_omega'])==first_omega
                good.add(tuple(s))
            elif verify_proof(p, params, capacity):
                good.add(tuple(s))
                assert tuple(s) not in seen_first
                seen_first[tuple(s)]=(metric,F(p['omega']))
        good_queries[qi] = good
    archive = {}
    for a in m['archive']:
        s = a['selection']; selection(s); key = tuple(s)
        assert key not in archive; archive[key] = a
        near(a['cost'], float(cost(s)))
        metric=a['witness_metric'];assert metric in contexts;params=contexts[metric]
        assert a['witness']['witness_metric']==metric and seen_first[key]==(metric,F(a['omega']))
        assert a['witness']['selection'] == s and F(a['witness']['omega']) == F(a['omega'])
        assert verify_proof(a['witness'], params, capacity)
        assert a['origins']
        for origin in a['origins']:
            qi = origin['query_index']; q = m['queries'][qi]
            assert key in good_queries[qi]
            assert (origin['omega'], origin['lambda'], origin['kind'], origin['phase']) == (q['radius'], q['lambda'], q['kind'], q['phase'])
            assert origin['metric_tag']==q['metric_tag']
            assert verify_row(origin['row'], s, contexts[q['metric_tag']], capacity)
        assert [o['query_index'] for o in a['origins']]==sorted(o['query_index'] for o in a['origins'])
        first = a['origins'][0];assert first['metric_tag']==metric
        assert (a['omega'], a['lambda'], a['kind']) == (first['omega'], first['lambda'], first['kind'])
        if a['private_probability_complete']:
            near(a['private_probability'], probability(s))
        else:
            assert a['private_probability'] is None and m.get('partial') == 'global_new_call_deadline'
    for qi, vectors in good_queries.items():
        assert vectors <= set(archive), 'A binary-search/pool candidate was discarded'
        for s in vectors:
            assert any(o['query_index'] == qi for o in archive[s]['origins'])
    verify_sweeps(raw,groups,contexts,capacity,archive,good_queries,costs)
    accepted=replay_final_policy(raw,archive,selection,cost,near,model_cost,costs)
    assert len(m['escape']) <= 3
    assert all(not p['full_model_infeasibility_claim'] for st in m['ro_sweeps'] for p in st['resource_probes'])
    assert raw['entropic_model'] is None and raw['adaptive_RO_model'] is None and raw['DRO_model'] is None
    assert not raw['match_history'] and not raw['local_history'] and not raw['block_history']
    return {'archive': len(archive), 'native_calls': len(m['native_calls']), 'certified': len(accepted),
            'scope': 'BE rows/archive/clock/provenance; native integer certificates separately checked by audit_one'}
