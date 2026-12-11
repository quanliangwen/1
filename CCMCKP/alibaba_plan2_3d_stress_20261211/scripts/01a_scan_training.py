from common_3d import *
source_guard();training_guard();assert read(ROOT/'metadata/STEP0_ENVIRONMENT.json')['status'].startswith('PASS')
for k in range(7):
 p=CACHE/f'shard_{k:02d}'
 if not Path(str(p)+'.pass1.json').exists():scanner('parents',k)
 if not Path(str(p)+'.pass2.json').exists():scanner('extract',k)
 assert read(Path(str(p)+'.pass2.json')).get('noninteger_rt',0)==0
print('TRAINING_7SHARDS_SCANNED',flush=True)
