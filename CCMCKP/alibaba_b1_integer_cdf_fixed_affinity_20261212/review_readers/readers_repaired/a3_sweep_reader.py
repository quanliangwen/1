"""Read-only independent dispersion and scan reconstruction; no writer imports."""
from fractions import Fraction as F
from copy import deepcopy
import math
from be_reader import moments,sqrt_bounds
from linear_reader import outward,verify_adaptive_grid,verify_radius_grid,row_values


def trunc(q):
    # Independently mimic GMP get_d's truncation toward zero.
    return float(outward(q,q<0))


def forward_contexts(raw,groups,samples):
    m=raw['BE_RO_model'];f=m['forward_dispersion']
    assert raw['algorithm_version']==m['algorithm_version']==m['revision']=='B1_v2_4_Eval_FFT_CDF_NoSubCap_IntLattice_FeasFirst'
    assert raw['dispersion_mode']==m['dispersion_mode']=='dual_sym_sumfwd'
    for k in ['theta_sum','forward_dispersion','ro_sweeps']:assert raw[k]==m[k]
    assert f['method']=='empirical_centered_log_mean_exp'
    assert not f['statistical_coverage_claim'] and not f['binary64_mgf_is_directed_bound']
    assert f['variance_floor']=='exact original population variance'
    params=moments(samples);sigma=[math.sqrt(trunc(v)) for mu,v,dev in params]
    total=0.
    for g in groups:
        vs=sorted(sigma[j]*sigma[j] for j in g);n=len(vs)
        total+=vs[n//2] if n%2 else .5*(vs[n//2-1]+vs[n//2])
    typical=max(1e-9,math.sqrt(total));theta=2.3263478740408408/typical
    assert math.isfinite(theta) and theta>0
    assert f['z099']==2.3263478740408408 and f['sum_median_variance']==total and f['s_typ']==typical
    assert abs(f['theta_sum']-theta)<=1e-12 and m['theta_sum']==f['theta_sum']
    assert len(f['items'])==len(params)
    forward=[]
    for j,(mu,v,dev) in enumerate(params):
        sd=sigma[j];lme=0.
        if sd>1e-12:
            zs=[theta*trunc(F(a)-mu) for a in samples[j]];peak=max(zs);acc=0.
            for z in zs:acc+=math.exp(z-peak)
            lme=peak+math.log(acc/len(zs))
            if lme>0:sd=max(sd,math.sqrt(2*lme)/theta)
        p=f['items'][j];assert p['item']==j and p['sigma_sym']==sigma[j]
        # libm portability: this tolerance verifies the represented binary64
        # parameter, not a directed exp/log or statistical-confidence bound.
        for key,expected in [('sigma_fwd_sum',sd),('log_mean_exp',lme)]:
            assert math.isfinite(p[key]) and abs(p[key]-expected)<=1e-12*max(1.,abs(expected))
        represented=F(p['sigma_fwd_sum']);variance=max(v,represented*represented)
        assert F(p['variance'])==variance and p['sigma_fwd_sum']>=sigma[j]
        assert p['tiny_positive_floor_only']==(v>0 and sigma[j]<=1e-12)
        forward.append((mu,variance,dev))
    return {'sym':params,'fwd_sum':forward}


def verify_sweeps(raw,groups,contexts,capacity,archive,good_queries,costs):
    m=raw['BE_RO_model'];states=m['ro_sweeps'];queries=m['queries'];batches=m['lambda_batches']
    assert len(states)<=2
    if 'fwd_sweep_schedule' in m:
        schedule=m['fwd_sweep_schedule'];rem=max(0.,598-schedule['decision_sec'])
        assert abs(schedule['remaining_search_sec']-rem)<1e-8 and schedule['scheduled']==(rem>.05)
        if len(states)==2:assert schedule['scheduled']
        elif not m.get('partial'):assert not schedule['scheduled'] and len(states)==1
    else:assert m.get('partial')=='global_new_call_deadline' and len(states)<=1
    if not m.get('partial'):assert states and all(s['complete'] for s in states)
    end=0;batch_end=0;last_finish=0.
    for si,state in enumerate(states):
        tag=('sym','fwd_sum')[si];assert state['metric_tag']==tag and state['include_box_corner']==(si==0)
        params=contexts[tag];begin=state['query_begin'];finish=state['query_end']
        assert begin==end and state['batch_begin']==batch_end and begin<=finish<=len(queries)
        assert state['start_sec']>=last_finish and state['start_sec']<=state['finish_sec']<=598.1
        # Writer records elapsed and finish with consecutive clock reads.
        # This accounting tolerance does not alter the independent600s guard.
        assert state['elapsed_sec']>=0
        assert state['start_sec']+state['elapsed_sec']>=max((q['finish'] for q in m['queries'][state['query_begin']:state['query_end']]),default=state['start_sec'])-1e-8
        assert state['start_sec']+state['elapsed_sec']<=state['finish_sec']+1e-8
        capsum=sum((max((d*d/v if v else F() for mu,v,d in (params[j] for j in g)),default=F()) for g in groups),F())
        assert F(state['omega_cap'])==min(F(8),sqrt_bounds(capsum)[0])
        assert state['n_lambda']==state['resource_grid_count']==state['adaptive_lambda_config']['adaptive_n_lambda']
        assert state['mip_calls']==sum(q['array_feasible'] for q in queries[begin:finish])
        new=[a for a in archive.values() if begin<=a['origins'][0]['query_index']<finish]
        assert state['new_cands_added']==len(new)
        prefix={s:a for s,a in archive.items() if a['origins'][0]['query_index']<finish}
        assert state['archive_min_cost']==min((a['cost'] for a in prefix.values()),default=None)
        projected=deepcopy(m);projected.update(deepcopy(state));projected['revision']=projected['algorithm_version']='B1-v2.3'
        projected['queries']=deepcopy(queries[begin:finish]);projected['certified_pool']=[];projected['native_calls']=[]
        for q in projected['queries']:assert q['metric_tag']==tag and q['phase']!='escape_pool'
        assert si==0 or all(q['phase']!='box_corner_pool' for q in projected['queries'])
        projected['lambda_batches']=deepcopy(batches[state['batch_begin']:state['batch_end']])
        for b in projected['lambda_batches']:assert b['metric_tag']==tag;b['query_begin']-=begin
        for c in projected['calibration']:c['query_begin']-=begin;c['query_end']-=begin
        if state['complete']:projected.pop('partial',None)
        else:assert m.get('partial')=='global_new_call_deadline' and si==len(states)-1;projected['partial']=m['partial']
        proxy={'BE_RO_model':projected,'algorithm_version':'B1-v2.3'}
        for k in ['lambda_rel_tol','sigma_min','sigma_max','adaptive_n_lambda_raw','adaptive_n_lambda']:proxy[k]=state['adaptive_lambda_config'][k]
        verify_adaptive_grid(proxy,groups,params,capacity)
        if 'omega_resource_lower' in state:
            verify_radius_grid(projected,prefix,{k-begin:good_queries[k] for k in range(begin,finish)},costs)
        else:assert not state['complete'] and not projected['queries'] and not projected['calibration']
        if state['complete']:
            assert len(state['resource_probes'])==(12 if F(state['omega_cap'])>0 else 0)
            assert state['omega_max']==trunc(F(state['omega_resource_used'])) and state['omega_star_value']==trunc(F(state['omega_star']))
            weights,rhs,rounded,rr=row_values(params,state['omega_resource_used'],0,'box_corner',capacity)
            feasible=sum((min(rounded[j] for j in g) for g in groups),F())<=rr
            assert state['box_array_feasible']==feasible
            assert sum(q['phase']=='box_corner_pool' for q in queries[begin:finish])==(int(feasible) if si==0 else 0)
        end=finish;batch_end=state['batch_end'];last_finish=state['finish_sec']
    # The unchanged post-sweep escape runs only under the symmetric metric.
    assert all(q['phase']=='escape_pool' and q['metric_tag']=='sym' for q in queries[end:])
    assert all(b['phase']=='escape_pool' and b['metric_tag']=='sym' for b in batches[batch_end:])
    if states and states[0]['complete']:
        sym=states[0];cfg=sym['adaptive_lambda_config'];sm=F(sym['sigma_min']);sx=F(sym['sigma_max']);n=cfg['adaptive_n_lambda']
        star=F(sym['omega_star']);maximum=F(sym['omega_resource_used']);omega=star
        escape_batches=batches[batch_end:];assert len(escape_batches)<=3
        for i,b in enumerate(escape_batches):
            omega=maximum if i==2 else omega+(maximum-omega)/4
            assert F(b['omega'])==omega
            if omega<=0:xs=[F()]
            else:
                lo=math.log(trunc(sm/(4*omega)));hi=math.log(trunc(2*sx/omega))
                xs=[F(math.exp(lo+(hi-lo)*k/(n-1))) for k in range(n)]
            assert list(map(F,b['lambda_grid']))==xs and b['grid_length']==len(xs) and b['zero_radius_singleton']==(omega<=0)
            assert b['spacing_bound_satisfied']==all(xs[k-1]<xs[k]<=xs[k-1]*F(529,400) for k in range(1,len(xs)))
            bbegin=b['query_begin'];bend=escape_batches[i+1]['query_begin'] if i+1<len(escape_batches) else len(queries)
            assert bbegin==(end if i==0 else escape_batches[i-1]['query_begin']+len(xs_previous))
            part=queries[bbegin:bend];assert len(part)<=len(xs)
            if b['complete']:assert len(part)==len(xs)
            else:assert i==len(escape_batches)-1 and m.get('partial')=='global_new_call_deadline'
            for q,lam in zip(part,xs):assert F(q['radius'])==omega and F(q['lambda'])==lam
            if i<len(m['escape']):
                e=m['escape'][i];assert e['round']==i+1 and F(e['omega'])==omega and e['certified_before']==0
            xs_previous=xs
        assert len(m['escape'])<=len(escape_batches)<=len(m['escape'])+int(bool(m.get('partial')))
        for key in ['resource_probes','calibration','critical_points','omega_cap','resource_grid_count','omega_resource_lower','omega_resource_upper','coarse_r_star','tight_bracket_initial','tight_bracket_final','omega_resource_used','omega_star','omega_best']:
            assert m[key]==sym[key]
    else:assert not queries[end:] and not m['native_calls'] and not m['certification_frames']
    assert m['archive_min_cost']==min((a['cost'] for a in archive.values()),default=None)
