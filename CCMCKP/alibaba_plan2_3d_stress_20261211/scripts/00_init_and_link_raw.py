from common_3d import *
source_guard()
baseline=read(WORK/'metadata/SOURCE_BASELINE_CORE_VERIFIED.json');assert baseline['status']=='PASS'
for folder in ['raw','metadata','processed/provenance','processed/cleaned_training_pools','processed/future_pools','processed/holdout_by_service','processed/holdout','processed/benchmarks']:(ROOT/folder).mkdir(parents=True,exist_ok=True)
info=read(SOURCE/'DATASET_METADATA.json');raw=[]
for q in info['raw_files']:
 src=SOURCE/'raw'/q['name'];dst=ROOT/'raw'/q['name']
 if not dst.exists():os.link(src,dst)
 assert src.samefile(dst) and src.stat().st_size==q['bytes'] and sha(dst)==q['sha256']
 raw.append(q);print('RAW_HASH_PASS',q['name'],flush=True)
write(ROOT/'metadata/STEP0_ENVIRONMENT.json',dict(status='PASS_CURRENT_FROZEN_SOURCE_SELF_VALIDATION',
 historical_parent_comparison='UNAVAILABLE_MISSING_DIRECTORY_DISCLOSED',raw_files=raw,python=sys.version,numpy=np.__version__,
 compiler=subprocess.check_output(['g++','--version'],text=True).splitlines()[0],compiler_standard='C++11 compatible with installed GCC; no C++17 feature used',
 source_manifest_sha256=sha(SOURCE/'SHA256SUMS.json'),source_baseline=baseline,
 raw_hash_stage_is_not_selection='Step0 hash audit and original dataset integrity verification may read raw/future bytes; training selection never does',
 original_directory_modified=False,formal_delivery='GitHub quanliangwen/1 under CCMCKP; E:/codex is temporary workspace'))
print('STEP0_PASS',flush=True)
