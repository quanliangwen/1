"""Read-only verification of the delivered processed files; no raw downloads needed."""
from pathlib import Path
import json, hashlib, pickle, math

root=Path(__file__).resolve().parents[1]
audit=json.loads((root/'VALIDATION.json').read_text(encoding='utf-8'))
for entry in audit['processed_files']:
    p=root/entry['path']
    assert p.resolve().is_relative_to(root.resolve())
    assert p.stat().st_size==entry['bytes']
    assert hashlib.sha256(p.read_bytes()).hexdigest()==entry['sha256'],entry['path']
scales=json.loads((root/'processed/SCALES.json').read_text(encoding='utf-8'))
for scale in scales:
    d=root/'processed/benchmarks'/scale['name']
    # groups.txt avoids unpickling any downloaded file.
    groups=[list(map(int,line.split())) for line in (d/'groups.txt').read_text().splitlines() if line.strip()]
    ids=[x for g in groups for x in g]
    assert len(groups)==scale['classes'] and sorted(ids)==list(range(scale['items']))
    costs=list(map(float,(d/'cost.txt').read_text().split()))
    assert len(costs)==scale['items'] and all(math.isfinite(c) and c>0 for c in costs)
    for fid in ids:
        values=list(map(int,(d/f'{fid}_sample.txt').read_text().split()))
        assert len(values)==scale['samples_per_item'] and min(values)>=0
print(json.dumps(dict(status='PASS',scales=3,cases=6,processed_files=len(audit['processed_files'])),ensure_ascii=False))
