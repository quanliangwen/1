"""Sequential, resumable Step 0. Existing raw archives are NEVER overwritten.

Stops after one archive exhausts retries to avoid hammering the BTS service.
Use --root to select the temporary data workspace; --limit 1 for a first probe.
An optional --proxy uses an explicitly supplied existing download proxy.
"""
import argparse
from contextlib import closing
import json
import random
import time
from datetime import datetime, timezone
from pathlib import Path
from curl_cffi import requests
from bts_common import ROOT, tasks, inspect_zip, write_json

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=ROOT)
    p.add_argument('--limit', type=int, default=44)
    p.add_argument('--attempts', type=int, default=3)
    p.add_argument('--timeout', type=int, default=180)
    p.add_argument('--proxy')
    args = p.parse_args()
    if not (1 <= args.limit <= 44 and 1 <= args.attempts <= 3):
        p.error('limit must be 1..44; attempts must be 1..3')
    root = args.root.resolve()
    frozen_path = root/'metadata/RAW_SHA256SUMS.json'
    if frozen_path.exists():
        frozen = json.loads(frozen_path.read_text(encoding='utf-8'))
        if frozen.get('status') != 'PASS' or len(frozen.get('files', {})) != 44:
            raise ValueError('Invalid existing frozen manifest; refusing to alter raw')
        for task in tasks():
            actual = inspect_zip(root/task['path'], task['kind'])
            assert actual['sha256'] == frozen['files'][task['path']]['sha256']
        print('All 44 frozen archives still match. No downloads performed.')
        return 0
    session = requests.Session(impersonate='chrome')
    evidence = dict(status='RUNNING', started_utc=datetime.now(timezone.utc).isoformat(),
                    requested=44, verified=[], attempts=[], failure=None)
    out = root/'metadata/STEP0_DOWNLOAD_STATUS.json'
    write_json(out, evidence)
    for task in list(tasks())[:args.limit]:
        dst = root/task['path']
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            # A bad existing raw file is evidence, not permission to replace it.
            info = inspect_zip(dst, task['kind'])
            evidence['verified'].append(dict(**task, **info))
            write_json(out, evidence)
            print('[EXISTING VERIFIED]', dst.name, flush=True)
            continue
        tmp = dst.with_suffix('.zip.part')
        if tmp.exists():
            raise FileExistsError(f'Previous partial file retained; inspect it first: {tmp}')
        success = False
        for attempt in range(1, args.attempts+1):
            record = dict(path=task['path'], attempt=attempt,
                          utc=datetime.now(timezone.utc).isoformat())
            try:
                print('[GET]', attempt, task['url'], flush=True)
                with closing(session.get(task['url'], stream=True, timeout=args.timeout,
                                         proxy=args.proxy)) as response:
                    record['http_status'] = response.status_code
                    if response.status_code != 200:
                        raise RuntimeError(f'HTTP {response.status_code}')
                    with tmp.open('xb') as f:
                        first = True
                        for chunk in response.iter_content(chunk_size=1 << 20):
                            if not chunk:
                                continue
                            if first and not chunk.startswith(b'PK\x03\x04'):
                                raise ValueError('Response is not ZIP (possible WAF HTML)')
                            first = False
                            f.write(chunk)
                info = inspect_zip(tmp, task['kind'])
                # rename, unlike replace, refuses to overwrite on Windows;
                # also check explicitly for portable safe reruns.
                if dst.exists():
                    raise FileExistsError(dst)
                tmp.rename(dst)
                evidence['verified'].append(dict(**task, **info))
                record['status'] = 'PASS'
                success = True
                print('[VERIFIED]', dst.name, info['bytes'], flush=True)
            except Exception as e:
                record.update(status='FAIL', error_type=type(e).__name__, error=str(e))
                print('[FAIL]', type(e).__name__, str(e), flush=True)
                # Only discard untrusted temporary bytes, never a raw ZIP.
                if tmp.exists():
                    tmp.unlink()
            evidence['attempts'].append(record)
            write_json(out, evidence)
            if success:
                break
            if attempt < args.attempts:
                time.sleep(min(10*attempt, 30))
        if not success:
            evidence.update(status='BLOCKED_DOWNLOAD', failure=task['path'])
            write_json(out, evidence)
            return 2
        time.sleep(random.uniform(3, 6))
    evidence['status'] = 'DOWNLOADS_VERIFIED' if len(evidence['verified']) == 44 else 'PARTIAL'
    write_json(out, evidence)
    print(evidence['status'], len(evidence['verified']), '/44')
    return 0 if len(evidence['verified']) == 44 else 3

if __name__ == '__main__':
    raise SystemExit(main())
