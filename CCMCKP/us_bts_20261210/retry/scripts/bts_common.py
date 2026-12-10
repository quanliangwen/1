"""Step 0 shared definitions. No holdout observation rows are read here."""
import csv
import hashlib
import io
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = 'https://transtats.bts.gov/PREZIP/'
ONTIME_FIELDS = '''Year Month FlightDate Marketing_Airline_Network OriginCityMarketID
DestCityMarketID Origin Dest Flight_Number_Marketing_Airline CRSDepTime Cancelled
Diverted ArrDelayMinutes'''.split()
DB1B_FIELDS = '''Year Quarter OriginCityMarketID DestCityMarketID Origin Dest TkCarrier
MktCoupons BulkFare Passengers MktFare ItinID'''.split()

TICKET_FIELDS = ['Year', 'Quarter', 'ItinID', 'DollarCred']

def tasks():
    for year in (2022, 2023, 2024):
        for month in range(1, 13):
            name = f'On_Time_Marketing_Carrier_On_Time_Performance_Beginning_January_2018_{year}_{month}.zip'
            yield dict(path=f'raw/ontime/{name}', url=BASE + name, year=year,
                       period=month, kind='ontime')
    for year in (2022, 2023):
        for quarter in range(1, 5):
            name = f'Origin_and_Destination_Survey_DB1BMarket_{year}_{quarter}.zip'
            yield dict(path=f'raw/db1b/{name}', url=BASE + name, year=year,
                       period=quarter, kind='db1b')

    for year in (2022, 2023):
        for quarter in range(1, 5):
            name = f'Origin_and_Destination_Survey_DB1BTicket_{year}_{quarter}.zip'
            yield dict(path=f'raw/ticket/{name}', url=BASE + name, year=year,
                       period=quarter, kind='ticket')

def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(8 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

def inspect_zip(path, kind):
    with Path(path).open('rb') as f:
        if f.read(4) != b'PK\x03\x04':
            raise ValueError('ZIP magic mismatch')
    with zipfile.ZipFile(path) as z:
        bad = z.testzip()
        if bad is not None:
            raise ValueError(f'CRC failure: {bad}')
        candidates = [n for n in z.namelist() if n.lower().endswith('.csv')]
        if len(candidates) != 1:
            raise ValueError(f'Expected one data CSV; got {candidates}')
        with z.open(candidates[0]) as f:
            # Only header is decoded. CRC checks bytes, not 2024 observations.
            header = next(csv.reader(io.StringIO(f.readline().decode('utf-8-sig'))))
        normalized = [s.strip().lower() for s in header]
        required = {'ontime': ONTIME_FIELDS, 'db1b': DB1B_FIELDS, 'ticket': TICKET_FIELDS}[kind]
        missing = [s for s in required if s.lower() not in normalized]
        if missing:
            raise ValueError(f'Missing required columns: {missing}')
    return dict(bytes=Path(path).stat().st_size, sha256=sha256(path),
                csv=candidates[0], header=header, crc='PASS')

def write_json(path, obj, exclusive=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x' if exclusive else 'w', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write('\n')
