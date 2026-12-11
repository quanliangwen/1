"""Complete all four training-only feasibility counts without changing the freeze.

For positive ordered Pod counts, greedy earliest valid cuts maximize the number
of segments with sum >= L. At least20 such segments iff a20-way partition exists.
The squared-imbalance optimization was performed separately for the frozen set.
"""
from common_3d import *
from collections import defaultdict
source_guard();training_guard()
before=sha(ROOT/'metadata/SELECTION_FROZEN_3D.json')
s1=read(ROOT/'metadata/STEP1_SCAN_TRAIN_7SHARDS.json');stats=read(ROOT/'processed/TRAIN_POD_STATISTICS.json')
eligible={q['dm'] for q in s1['candidate_ranking']};pods=defaultdict(list)
for q in stats:
 if q['dm'] in eligible and q['training_count']>=100:pods[q['dm']].append(q)
ladder=[]
for minimum in [2000,1800,1600,1500]:
 passed=[]
 for dm,ps in pods.items():
  total=0;segments=0
  for q in sorted(ps,key=lambda p:(p['training_mean'],p['pod'])):
   total+=q['training_count']
   if total>=minimum:segments+=1;total=0
  if segments>=20:passed.append(dm)
 ladder.append(dict(L_min=minimum,passing_services=len(passed),services=sorted(passed)))
assert [{k:r[k] for k in ['L_min','passing_services']} for r in ladder[:len(s1['DP_ladder'])]]==s1['DP_ladder']
highest=next(q['L_min'] for q in ladder if q['passing_services']>=60)
assert highest==read(ROOT/'metadata/SELECTION_FROZEN_3D.json')['L_large']
assert before==sha(ROOT/'metadata/SELECTION_FROZEN_3D.json')
write(ROOT/'metadata/TRAINING_LADDER_INDEPENDENT_AUDIT.json',dict(status='PASS',ladder=ladder,
      highest_feasible_L_for60=highest,selection_sha256_unchanged=before,
      method='Exact greedy feasibility theorem for positive contiguous segment counts; no new partition or selection',
      inputs=['processed/TRAIN_POD_STATISTICS.json','metadata/STEP1_SCAN_TRAIN_7SHARDS.json'],future_opened=False))
print('COMPLETE_TRAIN_LADDER',[(q['L_min'],q['passing_services']) for q in ladder],flush=True)
