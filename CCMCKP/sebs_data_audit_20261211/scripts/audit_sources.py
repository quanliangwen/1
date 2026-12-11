"""Audit real task/configuration/observation counts; source files remain unchanged.

No output contains source configuration objects, credentials, or service endpoints.
Protocols, inputs and campaigns are strata, never deployment alternatives.
"""
from pathlib import Path
from collections import defaultdict, Counter
import json, csv, re, math, statistics, hashlib

W=Path(__file__).resolve().parents[1]; S=W/'stage';S.mkdir(exist_ok=True)
def write(name,data):
    (S/name).write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def num(x):
    try:
        y=float(x)
        return y if math.isfinite(y) else None
    except (ValueError,TypeError):return None
def summary(values):
    a=sorted(x for x in values if x is not None)
    if not a:return None
    return dict(n=len(a),min=a[0],median=statistics.median(a),max=a[-1])
def q(a,p):
    a=sorted(a)
    return a[max(0,math.ceil(len(a)*p)-1)] if a else None
def label_memory(name):
    m=re.search(r'(?:results_|(?:cold|warm|burst|sequential)_)(\d+)',name)
    return int(m.group(1)) if m else None

def audit_sebs():
    root=W/'raw/sebs/data/performance'; files=[]; observations=[];counts=Counter()
    for p in sorted(root.glob('*_perf_cost/*/perf-cost/*.json')):
        if not p.name.endswith('-processed.json'):continue
        d=json.loads(p.read_text(encoding='utf-8'))
        provider=p.relative_to(root).parts[0].split('_')[0]
        benchmark=p.relative_to(root).parts[1]
        protocol=p.name.split('_')[0]
        runtime=d.get('config',{}).get('experiments',{}).get('runtime',{})
        language=runtime.get('language','unknown');version=runtime.get('version','unknown')
        rows=[]; keys=Counter()
        for function,inv in d.get('_invocations',{}).items():
            for rid,r in inv.items():
                bill=r.get('billing',{});times=r.get('times',{});stats=r.get('stats',{});pt=r.get('provider_times',{})
                mem=num(bill.get('_memory')); dur=num(bill.get('_billed_time'));gb=num(bill.get('_gb_seconds'))
                client=num(times.get('client'));execution=num(pt.get('execution'))
                failure=stats.get('failure') is True
                valid=client is not None and client>=0 and not failure
                billing=mem is not None and mem>0 and dur is not None and dur>0
                gbs=mem*dur/1024/1000 if billing else None
                o=dict(dataset='SeBS',benchmark=benchmark,function=function,provider=provider,
                    language=language,runtime_version=version,protocol=protocol,
                    declared_memory_mb=label_memory(p.name),observed_memory_mb=mem,
                    client_us=client,provider_execution_us=execution,valid_client=valid,
                    failure=failure,cold=stats.get('cold_start'),billed_duration_ms=dur,
                    raw_gb_seconds=gb,computed_gb_seconds=gbs,
                    billing_complete=billing,source=p.relative_to(root).as_posix(),request_id=rid)
                rows.append(o);observations.append(o)
                keys.update('billing.'+k for k in bill)
        actual=sorted(set(x['observed_memory_mb'] for x in rows if x['observed_memory_mb'] is not None))
        mismatch=sum(x['observed_memory_mb'] is not None and x['observed_memory_mb']>0 and x['declared_memory_mb'] is not None and x['observed_memory_mb']!=x['declared_memory_mb'] for x in rows)
        counts['canonical_files']+=1
        files.append(dict(source=p.relative_to(root).as_posix(),provider=provider,benchmark=benchmark,
            language=language,runtime_version=version,protocol=protocol,
            declared_memory_mb=label_memory(p.name),observed_memory_mb=actual,
            observations=len(rows),valid_client_samples=sum(x['valid_client'] for x in rows),
            failed=sum(x['failure'] for x in rows),observed_cold=sum(x['cold'] is True for x in rows),
            observed_warm=sum(x['cold'] is False for x in rows),
            billing_complete_samples=sum(x['billing_complete'] for x in rows),
            filename_memory_mismatch=mismatch,billing_field_names=sorted(keys),
            mean_compute_gb_seconds=statistics.mean([x['computed_gb_seconds'] for x in rows if x['computed_gb_seconds'] is not None]) if any(x['billing_complete'] for x in rows) else None,
            client_us=summary(x['client_us'] for x in rows if x['valid_client']),
            empirical_client_p99_us=q([x['client_us'] for x in rows if x['valid_client']],.99),
            source_sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    # Each task, implementation and protocol has its own matrix, no pooling of cold/warm.
    strata=defaultdict(list)
    for o in observations:strata[(o['benchmark'],o['language'],o['runtime_version'],o['protocol'])].append(o)
    matrices=[]
    for k,rs in sorted(strata.items()):
        opts=defaultdict(list)
        for r in rs:
            mem=r['observed_memory_mb'] if r['observed_memory_mb'] and r['observed_memory_mb']>0 else r['declared_memory_mb']
            opts[(r['provider'],mem)].append(r)
        options=[]
        for (provider,mem),rr in sorted(opts.items(),key=lambda x:str(x[0])):
            seen=set();unique=[]
            for r in rr:
                if r['request_id'] not in seen:seen.add(r['request_id']);unique.append(r)
            options.append(dict(provider=provider,memory_mb=mem,
                memory_evidence='billing' if any(r['observed_memory_mb'] and r['observed_memory_mb']>0 for r in rr) else 'filename_or_managed_platform',
                source_files=sorted(set(r['source'] for r in rr)),rows=len(rr),unique_invocations=len(unique),
                valid_samples=sum(r['valid_client'] for r in unique),billing_complete_samples=sum(r['billing_complete'] for r in unique)))
        matrices.append(dict(benchmark=k[0],language=k[1],runtime_version=k[2],protocol=k[3],
            alternatives=len(options),options=options))
    raw_tasks=sorted(set(o['benchmark'] for o in observations))
    overview=dict(canonical_json_files=len(files),implementation_workloads=raw_tasks,
        implementation_workload_count=len(raw_tasks),functional_task_note='Five broad function families, six implementation workload IDs. Thumbnail Python emits aspect-preserving JPEG, while Node.js resizes to PNG; they are not treated as interchangeable configurations in constructed cases.',
        raw_invocation_records=len(observations),valid_client_samples=sum(o['valid_client'] for o in observations),
        protocols=sorted(set(o['protocol'] for o in observations)),
        providers=sorted(set(o['provider'] for o in observations)),
        distinct_workload_provider_memory_combinations=len(set((o['benchmark'],o['provider'],o['observed_memory_mb'] if o['observed_memory_mb'] and o['observed_memory_mb']>0 else o['declared_memory_mb']) for o in observations)),
        filename_memory_mismatch_rows=sum(f['filename_memory_mismatch'] for f in files),
        iaas_json_files_outside_faas_matrix=len(list((root/'iaas_results').rglob('*.json'))),
        direct_dollar_cost_field=False,preexisting_end_to_end_sla_field=False,
        native_workflow_graph=False)
    iaas=[]
    for p in sorted((root/'iaas_results').rglob('results/time_*_00.json')):
        d=json.loads(p.read_text(encoding='utf-8'));ts=d.get('experiment',{}).get('timestamps',[])
        durations=[]
        for pair in ts:
            if isinstance(pair,list) and len(pair)>=2 and num(pair[0]) is not None and num(pair[1]) is not None:
                durations.append(float(pair[1])-float(pair[0]))
        pp=p.relative_to(root/'iaas_results').parts
        iaas.append(dict(source=p.relative_to(root).as_posix(),storage_deployment=pp[0],implementation_workload=pp[1],
            protocol=pp[2],observations=len(ts),valid_time_pairs=len(durations),duration_s=summary(durations),
            per_invocation_billing_field=False,role='Fixed IaaS comparison run; not a memory-configuration sweep'))
    overview['iaas_timing_runs']=len(iaas)
    overview['iaas_timing_observations']=sum(x['observations'] for x in iaas)
    write('SEBS_IAAS_AUDIT.json',iaas)
    write('SEBS_FILE_AUDIT.json',files);write('SEBS_TASK_CONFIGURATION_MATRIX.json',matrices);write('SEBS_OVERVIEW.json',overview)
    print('SEBS',json.dumps(overview),flush=True)

def audit_flow():
    root=W/'raw/sebs_flow/perf-cost';inventory=[];files=[];observations=[];timing=[]
    for p in sorted(root.rglob('*.csv')):
        rel=p.relative_to(root).as_posix();pp=p.relative_to(root).parts
        body=p.read_bytes(); rows=list(csv.DictReader(body.decode('utf-8-sig',errors='replace').splitlines()))
        columns=list(rows[0]) if rows else[]
        processed=p.name.endswith('_processed.csv')
        ancillary=any(t in p.name for t in ['first_iteration','_temp','_simultaneous'])
        primary=processed and not ancillary and {'func','start','end','request_id'}.issubset(columns)
        inventory.append(dict(source=rel,bytes=len(body),sha256=hashlib.sha256(body).hexdigest(),rows=len(rows),
            columns=columns,processed=processed,ancillary=ancillary,primary_observation_table=primary))
        if not processed or not {'func','start','end','request_id'}.issubset(columns):continue
        benchmark=pp[0];platform_input=pp[1]
        provider_match=re.match(r'^(aws|gcp|azure)(.*)$',platform_input)
        provider=provider_match.group(1) if provider_match else platform_input.split('_')[0]
        suffix=provider_match.group(2) if provider_match else ''
        context_parts=list(pp[2:-1]);campaign='/'.join(context_parts) or 'undated'
        run_match=re.match(r'^(-new(?:-\d+)?)(.*)$',suffix)
        if run_match:
            campaign+='/' + run_match.group(1).lstrip('-')
            suffix=run_match.group(2)
        input_variant=suffix.lstrip('_') or 'default'
        if input_variant=='30_11_2023':
            campaign='2023-11-30';input_variant='default'
        mode=p.name.split('_')[0];declared=label_memory(p.name)
        byfunc=defaultdict(list);byroot=defaultdict(list)
        for line,r in enumerate(rows,2):
            start=num(r.get('start'));end=num(r.get('end'))
            duration=(end-start) if start is not None and end is not None else None
            mem=num(r.get('billing.mem'));billdur=num(r.get('billing.duration'));gbs=num(r.get('billing.gbs'))
            complete=mem is not None and mem>0 and billdur is not None and billdur>0
            rid=r.get('provider.request_id') or ''
            o=dict(benchmark=benchmark,function=r.get('func'),provider=provider,input_variant=input_variant,
                campaign=campaign,protocol=mode,declared_memory_mb=declared,observed_memory_mb=mem,
                request_id=r['request_id'],provider_request_id=rid,start=start,end=end,duration_s=duration,
                valid_duration=duration is not None and duration>=0,billed_duration_ms=billdur,
                billing_complete=complete,raw_gbs=gbs,
                computed_gb_seconds=mem*billdur/1024/1000 if complete else None,
                primary=primary,source=rel,source_line=line)
            byfunc[o['function']].append(o);byroot[o['request_id']].append(o)
            if primary:observations.append(o)
        for func,rr in sorted(byfunc.items()):
            actual=sorted(set(r['observed_memory_mb'] for r in rr if r['observed_memory_mb'] is not None))
            ids=[r['provider_request_id'] for r in rr if r['provider_request_id']]
            files.append(dict(source=rel,benchmark=benchmark,function=func,provider=provider,
                input_variant=input_variant,campaign=campaign,protocol=mode,primary=primary,
                declared_memory_mb=declared,observed_memory_mb=actual,rows=len(rr),
                unique_root_requests=len(set(r['request_id'] for r in rr)),
                nonempty_provider_ids=len(ids),unique_provider_ids=len(set(ids)),
                valid_samples=sum(r['valid_duration'] for r in rr),
                billing_complete_samples=sum(r['billing_complete'] for r in rr),
                filename_memory_mismatch_rows=sum(r['observed_memory_mb'] is not None and r['observed_memory_mb']>0 and declared is not None and r['observed_memory_mb']!=declared for r in rr),
                duration_s=summary(r['duration_s'] for r in rr if r['valid_duration']),
                duration_p99_s=q([r['duration_s'] for r in rr if r['valid_duration']],.99),
                mean_compute_gb_seconds=statistics.mean([r['computed_gb_seconds'] for r in rr if r['billing_complete']]) if any(r['billing_complete'] for r in rr) else None,
                raw_gbs_positive_samples=sum(r['raw_gbs'] is not None and r['raw_gbs']>0 for r in rr)))
        if primary:
            overlaps=0;gaps=[];n_valid=0
            for rid,rr in byroot.items():
                rr=[r for r in rr if r['function']!='run_workflow' and r['valid_duration']]
                if not rr:continue
                rr.sort(key=lambda r:r['start']);n_valid+=1
                overlap=any(r['start']<max(x['end'] for x in rr[:i])-1e-6 for i,r in enumerate(rr) if i)
                overlaps+=overlap
                gaps.append(rr[-1]['end']-rr[0]['start']-sum(r['duration_s'] for r in rr))
            timing.append(dict(source=rel,benchmark=benchmark,root_requests=n_valid,
                requests_with_overlapping_function_intervals=overlaps,
                span_minus_sum_function_durations_s=summary(gaps)))
    # Actual billed memory overrides a filename. Protocol, input and campaign remain fixed.
    opts=defaultdict(list)
    for r in observations:
        if r['function']=='run_workflow':continue
        mem=r['observed_memory_mb'] if r['observed_memory_mb'] is not None and r['observed_memory_mb']>0 else (None if r['provider']=='azure' else r['declared_memory_mb'])
        k=(r['benchmark'],r['input_variant'],r['campaign'],r['protocol'],r['function'],r['provider'],mem)
        opts[k].append(r)
    items=[]
    for k,rr in sorted(opts.items(),key=lambda kv:str(kv[0])):
        seen=set();unique=[];ambiguous=0
        for r in rr:
            # Missing provider IDs cannot safely identify a repeated call solely by its workflow ID.
            ident=('provider',r['provider_request_id']) if r['provider_request_id'] else ('timing',r['request_id'],r['start'],r['end'],r['function'])
            if ident in seen:continue
            seen.add(ident);unique.append(r)
        items.append(dict(benchmark=k[0],input_variant=k[1],campaign=k[2],protocol=k[3],function=k[4],provider=k[5],memory_mb=k[6],
            memory_evidence='billing' if any(r['observed_memory_mb'] and r['observed_memory_mb']>0 for r in rr) else 'managed_platform' if k[5]=='azure' else 'filename_only_not_billing_verified',
            source_files=sorted(set(r['source'] for r in rr)),rows=len(rr),unique_invocations=len(unique),
            valid_samples=sum(r['valid_duration'] for r in unique),
            root_requests=len(set((r['source'],r['request_id']) for r in unique)),
            billing_complete_samples=sum(r['billing_complete'] for r in unique)))
    contexts=defaultdict(list)
    for x in items:contexts[(x['benchmark'],x['input_variant'],x['campaign'],x['protocol'])].append(x)
    matrices=[]
    for k,rr in sorted(contexts.items()):
        funs=defaultdict(list)
        for r in rr:funs[r['function']].append(r)
        matrices.append(dict(benchmark=k[0],input_variant=k[1],campaign=k[2],protocol=k[3],
            function_types=len(funs),functions=[dict(function=f,reported_alternatives=len(v),
                billing_verified_alternatives=sum(x['billing_complete_samples']>0 for x in v),
                options=[dict(provider=x['provider'],memory_mb=x['memory_mb'],valid_samples=x['valid_samples'],billing_complete_samples=x['billing_complete_samples'],memory_evidence=x['memory_evidence']) for x in v]) for f,v in sorted(funs.items())]))
    byprovider={p:dict(rows=sum(r['provider']==p for r in observations),billing_complete=sum(r['provider']==p and r['billing_complete'] for r in observations)) for p in sorted(set(r['provider'] for r in observations))}
    overview=dict(csv_files=len(inventory),processed_function_tables=len(set(f['source'] for f in files)),
        primary_function_tables=sum(x['primary_observation_table'] for x in inventory),
        primary_function_rows=len(observations),
        workflow_or_microbenchmark_directories=sorted(set(x['benchmark'] for x in files)),
        application_2024_burst_matrix=[m for m in matrices if m['campaign']=='2024' and m['protocol']=='burst' and m['input_variant']=='default'],
        billing_by_provider=byprovider,filename_memory_mismatch_rows=sum(f['filename_memory_mismatch_rows'] for f in files if f['primary']),
        direct_per_function_dollar_cost_field=False,preexisting_end_to_end_sla_field=False)
    write('SEBS_FLOW_FILE_INVENTORY.json',inventory);write('SEBS_FLOW_FUNCTION_FILE_AUDIT.json',files)
    write('SEBS_FLOW_ITEMS.json',items);write('SEBS_FLOW_TASK_CONFIGURATION_MATRIX.json',matrices)
    write('SEBS_FLOW_TIMING_AUDIT.json',timing);write('SEBS_FLOW_OVERVIEW.json',overview)
    print('FLOW',json.dumps({k:v for k,v in overview.items() if k!='application_2024_burst_matrix'}),flush=True)
    print('FLOW_MAIN_MATRIX',json.dumps(overview['application_2024_burst_matrix']),flush=True)

if __name__=='__main__':
    audit_sebs();audit_flow()
