from pathlib import Path,PurePosixPath
import json,gzip,stat,collections,re,hashlib
W=Path(__file__).resolve().parent;rows=[json.loads(s) for s in gzip.open(W/'FILES_BEFORE.jsonl.gz','rt',encoding='utf-8')]
ENV={'.venv','venv','node_modules','.git','runtimes'}
INPUT={'inputs','input_manifests','fixtures','tiny_fixture','unit_fixture','enumerable_fixture','enumerable_fixture_v2','be_ro_fixture','validation_fixture','wrapper_fixture','benchmarks','final_benchmarks','anchors','training_package','instances','data','config'}
CODE={'.py','.cpp','.hpp','.h','.cc','.c','.cxx','.hxx','.sh','.bash','.ps1','.bat','.cmd','.mjs','.js','.ts','.tsx','.jsx','.jl','.r','.m','.mod','.ipynb','.patch','.diff','.cmake','.toml','.yaml','.yml','.ini','.cfg','.f90','.f','.rs','.go','.java','.R','.cu','.cuh'}
MODEL={'.pt','.pth','.onnx','.h5','.hdf5','.keras','.ckpt','.pb'}
DOC={'.md','.rst'}
RUNTIME={'audit_existing_fast','budget_probe','controller_integration','controller_integration_outer_clock','diagnostic_gdb','diagnostic_gdb_debug','engineering_export','engineering_exports','evidence','exports','final_smoke','firstwave_cost_reader_review_v2','initial','integration','integration_v2','integration_v3','jobs','logs','outcomes','reader_replay','reader_replay2','reader_replay3','reader_validation','record_store_test','regression','reports','runs','smoke','smoke12','smoke_v1','smoke_v2','storage_test_round2','supervisor_stress','targeted_regression','validation','results','outputs','output','result','error','summary','Temp','Sol','Bounds','formal_example'}
DELETE=[];KEEP=[];BACKUP=[];unknown=[]
for r in rows:
 rel,size,blocks,mode,*_=r;p=PurePosixPath(rel);parts=p.parts;name=p.name;low=name.lower();ext=p.suffix
 category=None;backup=False;remove=False
 if stat.S_ISLNK(mode):category='symlink_preserved'
 elif set(parts)&ENV:category='environment_preserved'
 elif set(parts)&INPUT:category='input_or_fixture_preserved';backup=ext in CODE
 elif name in ['.env','gurobi.lic'] or low.endswith(('.pem','.key','.p12','.pfx')) or 'credential' in low or 'password' in low:category='private_or_license_preserved'
 elif ext in CODE or name in ['Makefile','makefile','CMakeLists.txt','Dockerfile','requirements.txt','requirements.lock','Pipfile','Pipfile.lock','package.json','package-lock.json','poetry.lock']:
  category='source_script_or_configuration';backup=True
 elif mode&0o111:category='executable_preserved';backup=True
 elif set(parts)&{'source','src','build','bin','readers','readers_repaired','runner','compact_support','posthoc_support','validation_deps'}:
  if ext in ['.log','.pyc'] or '__pycache__' in parts:category='build_or_bytecode_log';remove=True
  else:category='code_support_preserved';backup=True
 elif ext in MODEL:category='algorithm_model_preserved';backup=True
 elif any(x in parts for x in ['__pycache__','.pytest_cache']):category='runtime_bytecode_cache';remove=True
 elif ext in DOC and not any(x in parts for x in ['results','outputs','output','report_exports_20261128','report_exports_20261129']):category='algorithm_documentation';backup=True
 elif re.search(r'(source|support|deployment|training|inputs|dataset|benchmark)',low) and low.endswith(('.tar.gz','.zip','.tgz','.tar')):category='code_or_input_archive_preserved';backup='source' in low or 'support' in low or 'deployment' in low
 elif low.endswith('.json') and (re.match(r'^(PROTOCOL|CASES|REGISTRY|RUN_REGISTRY|CONFIG|PARAMETERS|INPUT_|SOURCE_MANIFEST|MANIFEST|TRAINING_FILE_SHA256|BENCHMARK_MANIFEST|ORIGINAL_IMMUTABLE_MANIFEST)',name) or low in ['unit_cases.json','math_cases.json','validation_candidates.json']):category='reproduction_metadata';backup=True
 elif any(x in RUNTIME or x.startswith(('full40','campaign','report_exports','report_smoke','precache_preparation','preparation_')) for x in parts):category='run_output';remove=True
 elif ext in ['.log','.out','.err','.pyc'] or '.err_' in low:category='run_log';remove=True
 elif low.endswith(('.stdout.json','.stderr.json')) or name in ['TRACE_MATRIX.json','cross_audit_6cases.csv','BUILD_LOG.txt','DISPATCH.jsonl','CONTROLLER.lock'] or re.match(r'^unit_(LAB|APP|A3|EXACT)',name):category='run_diagnostic_output';remove=True
 elif low.endswith('.json') and re.search(r'(SOURCE|INPUT|BASE_FROZEN|RUN_REGISTRY|ANALYSIS_PLAN|PAIRED_ORDER|RESOURCES|PROTOCOL|CASES|DESIGN|DEPENDENCY|BUILD|INHERITED|INHERITANCE|RETAINED_VERSIONS|CODE_ONLY|CONFIG|TEMPLATE|PLAN|PINS)',name):category='reproduction_metadata';backup=True
 elif low.endswith('.json') and re.search(r'(RESULT|SUMMARY|VALIDATION|VERIFIED|COMPARISON|COMPLETED|TERMINAL|STATUS|STATE|COVERAGE|RECEIPT|AUDIT|SMOKE|RECOVERY|FAILURE|LAUNCH|REQUEST|QUEUE|WORKFLOW|TRANSFER|REGRESSION|CANDIDATE|CHECK)',name):category='run_receipt_or_result';remove=True
 elif low.endswith('.json') and (low.startswith('integration_') or re.search(r'(comparison|diagnos|fresh_preflight|static_review|count_scan|observed_output|empirical_cdf|integration_progress|scheduler_replay|parent_reference40|nondegenerate_test|budget_probe)',low)):category='run_diagnostic_output';remove=True
 elif name in ['WORKFLOW.lock','workflow.lock']:category='completed_run_lock';remove=True
 else:category='unclassified_preserved';unknown.append(r)
 item=dict(path=rel,size=size,allocated=blocks,mode=mode,mtime_ns=r[4],dev=r[5],ino=r[6],nlink=r[7],category=category)
 if remove:DELETE.append(item)
 else:
  KEEP.append(item)
  if backup:BACKUP.append(item)
kept_inodes={(r['dev'],r['ino']) for r in KEEP};seen=set();reclaim=0
for r in DELETE:
 key=r['dev'],r['ino']
 if key not in seen and key not in kept_inodes:
  links=sum(1 for q in DELETE if (q['dev'],q['ino'])==key) if r['nlink']>1 else 1
  if links==r['nlink']:reclaim+=r['allocated']
 seen.add(key)
def dump(name,z):p=W/name;p.write_text(json.dumps(z,ensure_ascii=True,separators=(',',':'))+'\n',encoding='utf-8');return hashlib.sha256(p.read_bytes()).hexdigest()
assert not {x['path'] for x in DELETE}&{x['path'] for x in KEEP};assert len(DELETE)+len(KEEP)==len(rows)
dh=dump('DELETE_PLAN.json',DELETE);kh=dump('PRESERVE_PLAN.json',KEEP);bh=dump('CODE_BACKUP_PLAN.json',BACKUP)
summary=dict(scope='/home/junhao/quan/parallel_test_solver',inventory_files=len(rows),delete_files=len(DELETE),preserve_files=len(KEEP),code_backup_files=len(BACKUP),delete_logical_bytes=sum(x['size'] for x in DELETE),estimated_reclaim_allocated_bytes=reclaim,estimated_reclaim_GiB=reclaim/2**30,backup_logical_bytes=sum(x['size'] for x in BACKUP),delete_manifest_sha256=dh,preserve_manifest_sha256=kh,code_manifest_sha256=bh,delete_categories=dict(collections.Counter(x['category'] for x in DELETE)),preserve_categories=dict(collections.Counter(x['category'] for x in KEEP)),unknown_preserved_files=len(unknown))
dump('PLAN_SUMMARY.json',summary);dump('UNCLASSIFIED_PRESERVED.json',unknown)
print(json.dumps(summary,ensure_ascii=False,indent=2))
print('UNKNOWN_LARGEST',[(r[0],r[1]) for r in sorted(unknown,key=lambda r:-r[1])[:18]])
print('BACKUP_LARGEST',[(r['path'],r['size']) for r in sorted(BACKUP,key=lambda r:-r['size'])[:12]])
