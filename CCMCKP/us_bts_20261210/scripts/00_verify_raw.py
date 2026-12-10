"""Read-only raw audit. Freeze a manifest only after ALL 44 archives pass.

If a frozen manifest already exists it is compared and NEVER rewritten.
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from bts_common import ROOT, tasks, inspect_zip, write_json

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=ROOT)
    args = p.parse_args()
    root = args.root.resolve()
    frozen_path = root/'metadata/RAW_SHA256SUMS.json'
    frozen = json.loads(frozen_path.read_text(encoding='utf-8')) if frozen_path.exists() else None
    report = dict(status='RUNNING', checked_utc=datetime.now(timezone.utc).isoformat(),
                  expected=44, files={}, failures=[])
    expected = list(tasks())
    for task in expected:
        try:
            info = inspect_zip(root/task['path'], task['kind'])
            if frozen is not None and info['sha256'] != frozen['files'][task['path']]['sha256']:
                raise ValueError('Frozen SHA256 mismatch')
            report['files'][task['path']] = dict(**info, url=task['url'], year=task['year'],
                                                 period=task['period'], kind=task['kind'])
        except Exception as e:
            report['failures'].append(dict(path=task['path'], error_type=type(e).__name__, error=str(e)))
    actual = {p.relative_to(root).as_posix() for p in (root/'raw').rglob('*.zip')}
    extras = actual - {t['path'] for t in expected}
    if extras:
        report['failures'].append(dict(error='Unexpected raw archives', paths=sorted(extras)))
    report['status'] = 'PASS' if not report['failures'] and len(report['files']) == 44 else 'FAIL'
    write_json(root/'metadata/STEP0_VERIFY_REPORT.json', report)
    if report['status'] == 'PASS' and frozen is None:
        write_json(frozen_path, report, exclusive=True)
    print(json.dumps(dict(status=report['status'], valid=len(report['files']), expected=44,
                          failures=len(report['failures']), frozen_manifest=frozen_path.exists())))
    return 0 if report['status'] == 'PASS' else 2

if __name__ == '__main__':
    raise SystemExit(main())
