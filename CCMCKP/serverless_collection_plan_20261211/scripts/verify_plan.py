"""Validate a design package. Does not deploy or create measured observations."""
from pathlib import Path
import csv,json,math

ROOT=Path(__file__).resolve().parents[1]
def main():
    p=json.loads((ROOT/'collection_protocol.json').read_text(encoding='utf-8'))
    assert p['status']=='DESIGN_ONLY_NOT_DEPLOYED'
    assert p['deployment_authorized_by_this_package'] is False
    assert p['budget_usd'] is None
    with (ROOT/'planned_configurations.csv').open(encoding='utf-8-sig',newline='') as f:
        configs=list(csv.DictReader(f))
    assert len(configs)==40
    assert len({r['config_id'] for r in configs})==40
    for r in configs:
        assert 128<=int(r['memory_mb'])<=10240
        assert r['verified_deployed']=='false'
        assert r['qualified_function_arn']==''
    for scale in p['scales']:
        selected=[r for r in configs if r[scale['id']]=='true']
        assert len(selected)==5*scale['items_per_stage']==scale['total_items']
        assert scale['combinations']==scale['items_per_stage']**5
        for stage in p['stages']:
            assert sum(r['stage_id']==stage['stage_id'] for r in selected)==scale['items_per_stage']
    names=['small','medium','large']
    sets=[{r['config_id'] for r in configs if r[n]=='true'} for n in names]
    assert sets[0]<sets[1]<sets[2]
    assert p['profiling']['full_requests']==800*8==6400
    assert p['profiling']['max_stage_invocations']==6400*5==32000
    total=6400+12*2000+8*5000
    assert total==p['formal_collection_upper_bound']['workflows']==70400
    assert total*5==p['formal_collection_upper_bound']['business_function_invocations']==352000
    assert math.isclose(total/.2/3600,p['formal_collection_upper_bound']['nominal_send_hours'],abs_tol=.001)
    assert p['slo']['deadlines_ms']==[10000,20000]
    assert p['slo']['origin']=='PRE_REGISTERED_EXPERIMENTAL_SLO_NOT_PRODUCTION_SLA'
    empty_templates=0
    for path in (ROOT/'templates').glob('*.csv'):
        with path.open(encoding='utf-8-sig',newline='') as f:
            reader=csv.DictReader(f)
            assert reader.fieldnames and len(reader.fieldnames)==len(set(reader.fieldnames))
            assert len(list(reader))==0,path
        empty_templates+=1
    assert empty_templates==6
    # For iid Bernoulli trials, n all-successes has one-sided 95% lower bound .05**(1/n).
    n=math.ceil(math.log(.05)/math.log(.99))
    assert n==299 and .05**(1/n)>=.99 and .05**(1/(n-1))<.99
    print(json.dumps(dict(status='PASS_DESIGN_CONSISTENCY',planned_configurations=40,
                         scales=[20,30,40],empty_observation_templates=empty_templates,
                         collected_observations=0,deployed_resources=0,
                         planned_max_workflows=total,planned_max_business_invocations=total*5,
                         iid_zero_failure_min_n_single_95pct=n),ensure_ascii=False))

if __name__=='__main__':main()
