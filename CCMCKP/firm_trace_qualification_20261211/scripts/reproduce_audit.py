"""Offline evidence checks; --fetch obtains only the first 1 MiB of the source.

Python 3.10+; optional network dependency: curl_cffi. No optimizer is run.
"""
from pathlib import Path
import argparse, collections, csv, hashlib, io, json, re, zlib

ROOT = Path(__file__).resolve().parents[1]
FAMILIES = {'media-service', 'hotel-reservation', 'social-network', 'ticket-booking'}
SAMPLE = 'tracing-data/media-service/13_reviewstorage_uniqueid.csv'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def parse_listing(obj):
    names = re.findall(r'</span>\s*([^<\n]+)', obj['peek_text'])
    result, family = [], 'root'
    for name in map(str.strip, names):
        if name in FAMILIES:
            family = name
        elif name.endswith(('.csv', '.txt', '.md')):
            kind = 'csv' if name.endswith('.csv') else ('paths' if name == 'execution_paths.txt' else 'readme')
            result.append(dict(family='root' if kind == 'readme' else family, name=name, type=kind))
    return result

def extract_prefix_sample(compressed):
    tar = zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(compressed)
    pos = 0
    while pos + 512 <= len(tar):
        header = tar[pos:pos + 512]
        if not header.strip(b'\0'):
            break
        name = header[:100].split(b'\0')[0].decode('utf-8')
        size = int(header[124:136].strip(b'\0 ') or b'0', 8)
        if name == SAMPLE:
            data = tar[pos + 512:pos + 512 + size]
            lines = data.split(b'\n')
            assert len(lines) >= 1003
            return b'\n'.join(lines[:1002]) + b'\n'
        pos += 512 + ((size + 511) // 512) * 512
    raise RuntimeError('Expected CSV not found in bounded prefix')

def fetch_prefix():
    from curl_cffi import requests
    url = 'https://databank.illinois.edu/datafiles/ozpyy/download'
    # Do not print/persist the presigned redirect URL or download the full archive.
    r = requests.get(url, headers={'Range': 'bytes=0-1048575'},
                     impersonate='chrome', stream=True, timeout=90)
    try:
        assert r.status_code == 206, 'Server did not honor bounded range'
        assert r.headers.get('Content-Range', '').startswith('bytes 0-1048575/')
        chunks, length = [], 0
        for chunk in r.iter_content(chunk_size=65536):
            length += len(chunk)
            assert length <= 1048576, 'Range exceeded'
            chunks.append(chunk)
        data = b''.join(chunks)
        assert len(data) == 1048576
        return data
    finally:
        r.close()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fetch', action='store_true', help='Compare a fresh 1 MiB source range; no full download')
    args = parser.parse_args()
    manifest = json.loads((ROOT / 'MANIFEST_SHA256.json').read_text(encoding='utf-8'))
    for rel, expected in manifest.items():
        assert sha((ROOT / rel).read_bytes()) == expected, rel
    listing = json.loads((ROOT / 'evidence/DATABANK_LIST_CONTENTS.json').read_text(encoding='utf-8'))
    files = parse_listing(listing)
    expected = json.loads((ROOT / 'ARCHIVE_CONTENTS_AUDIT.json').read_text(encoding='utf-8'))
    assert files == expected
    counts = collections.Counter((x['family'], x['type']) for x in files)
    assert len(files) == 77
    assert sum(v for (f, t), v in counts.items() if t == 'csv') == 72
    compressed = (ROOT / 'evidence/archive_prefix_1MiB.gz.part').read_bytes()
    sample = (ROOT / 'evidence/media-service_13_reviewstorage_uniqueid_FIRST_1001_ROWS.csv').read_bytes()
    assert extract_prefix_sample(compressed) == sample
    audit = json.loads((ROOT / 'RAW_SAMPLE_AUDIT.json').read_text(encoding='utf-8'))
    rows = list(csv.DictReader(io.StringIO(sample.decode('utf-8'))))
    assert len(rows) == audit['sample_rows'] == 1001
    assert len({r['trace_id'] for r in rows}) == audit['unique_trace_ids'] == 1001
    assert list(rows[0]) == audit['columns']
    assert len(audit['columns']) - 1 == audit['component_columns'] == 19
    assert all(float(v) >= 0 for r in rows for k, v in r.items() if k != 'trace_id')
    assert sha(sample) == audit['sample_file_sha256']
    assert int(rows[0]['0_nginx_compose-review']) == 817
    assert int(rows[0]['13_reviewstorage_uniqueid']) == 245322
    decision = json.loads((ROOT / 'QUALIFICATION.json').read_text(encoding='utf-8'))
    assert decision['direct_ccmckp_qualification'] == 'FAIL_CURRENT_PUBLIC_EVIDENCE'
    assert decision['constructed_instances'] == 0
    if args.fetch:
        assert sha(fetch_prefix()) == sha(compressed)
    print(json.dumps(dict(status='PASS_EVIDENCE_REPRODUCTION', regular_files=77,
                          csv_files=72, inspected_records=1001, component_columns=19,
                          new_source_range_checked=args.fetch,
                          qualification=decision['direct_ccmckp_qualification']), ensure_ascii=False))

if __name__ == '__main__':
    main()
