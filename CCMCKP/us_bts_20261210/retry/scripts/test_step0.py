"""Isolated synthetic fixtures test audit behavior, never dataset authenticity."""
import hashlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import patch
from bts_common import ROOT, tasks, ONTIME_FIELDS, DB1B_FIELDS, TICKET_FIELDS, write_json

def run(root):
    p = subprocess.run([sys.executable, str(ROOT/'scripts/00_verify_raw.py'), '--root', str(root)],
                       capture_output=True, text=True, check=False)
    return p.returncode, json.loads(p.stdout)

def main():
    checks = []
    # Fixtures live only in a temporary directory and are deleted by TemporaryDirectory.
    with tempfile.TemporaryDirectory(prefix='_step0_fixture_', dir=ROOT) as d:
        root = Path(d)
        code, result = run(root)
        assert code == 2 and result['valid'] == 0 and not result['frozen_manifest']
        checks.append('Missing all archives fails without creating frozen manifest')
        for task in tasks():
            path = root/task['path']
            path.parent.mkdir(parents=True, exist_ok=True)
            fields = {'ontime': ONTIME_FIELDS, 'db1b': DB1B_FIELDS, 'ticket': TICKET_FIELDS}[task['kind']]
            with zipfile.ZipFile(path, 'w') as z:
                z.writestr('fixture.csv', ','.join(f.lower() for f in fields)+'\n')
        code, result = run(root)
        assert code == 0 and result['valid'] == 52 and result['frozen_manifest']
        frozen = root/'metadata/RAW_SHA256SUMS.json'
        original = frozen.read_bytes()
        checks.append('52 CRC-valid header fixtures pass case-insensitive column audit')
        code, result = run(root)
        assert code == 0 and frozen.read_bytes() == original
        checks.append('Successful rerun does not rewrite frozen manifest')
        first = root/next(tasks())['path']
        with first.open('ab') as f:
            f.write(b'changed')
        code, result = run(root)
        assert code == 2 and result['failures'] == 1 and frozen.read_bytes() == original
        checks.append('SHA256 mutation rejected and frozen manifest retained')
        # Check that an empty HTML response never enters the raw directory.
        first.unlink()
        first.write_bytes(b'<html>WAF</html>')
        code, result = run(root)
        assert code == 2 and frozen.read_bytes() == original
        checks.append('HTML masquerading as ZIP is rejected')
    with tempfile.TemporaryDirectory(prefix='_download_fixture_', dir=ROOT) as d:
        spec = importlib.util.spec_from_file_location('download_bts', ROOT/'scripts/00_download_bts.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            z.writestr('fixture.csv', ','.join(ONTIME_FIELDS)+'\n')
        class FakeResponse:
            # curl_cffi Response has close(), but no context manager methods.
            status_code = 200
            def iter_content(self, chunk_size):
                yield buf.getvalue()
            def close(self):
                pass
        class FakeSession:
            def get(self, *args, **kwargs):
                return FakeResponse()
        with patch.object(sys, 'argv', ['00_download_bts.py','--root',d,'--limit','1']), \
             patch.object(module.requests, 'Session', return_value=FakeSession()), \
             patch.object(module.time, 'sleep'):
            assert module.main() == 3  # Explicit partial result, never full success.
        downloaded = Path(d)/next(tasks())['path']
        assert downloaded.read_bytes() == buf.getvalue()
        assert not (Path(d)/'metadata/RAW_SHA256SUMS.json').exists()
        checks.append('Streamed response is closed, ZIP verified, partial download never reported complete')
    write_json(ROOT/'metadata/STEP0_SCRIPT_TESTS.json', dict(
        status='PASS', scope='Synthetic fixtures only; NOT real dataset acceptance', checks=checks))
    print(json.dumps(dict(status='PASS', checks=len(checks), real_data_verified=False)))

if __name__ == '__main__':
    main()
