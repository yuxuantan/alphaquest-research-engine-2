"""Receive a private D31 transfer in a new, local AQ workspace. Never launch or merge."""
import argparse
import asyncio
import json
import os
from pathlib import Path
from shutil import copyfileobj
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from alphaquest.app import create_app
from alphaquest.datasets import MAX_BYTES, instrument_settings, validate_csv_file
from alphaquest import research_handoff as handoff
from scripts.export_development_handoff import CSV, RECORDS, check_d31, file_hash


LIMITS = dict(zip(RECORDS, (96 * 1024**2, 1024**2, 32 * 1024**2)))
LIMITS[CSV] = MAX_BYTES


def unpack(archive, folder, synthetic):
    entries = archive.infolist()
    if len(entries) != len(LIMITS) or any(
            item.orig_filename not in LIMITS or not 0 < item.file_size <= LIMITS[item.orig_filename]
            for item in entries) or set(archive.namelist()) != set(LIMITS):
        raise ValueError('Expected the four original files with no extra or duplicate entries.')
    raw = {name: archive.read(name) for name in RECORDS}
    body = handoff.Handoff(dataset_id='pending', development_only=True,
                           report=raw['report.json'].decode('utf8'),
                           readiness=json.loads(raw['readiness.json']),
                           inventory=json.loads(raw['after.json']))
    session, _, _, _ = handoff.verified_reference(body)
    scope = session['night']['scope']
    if synthetic:
        if scope['label'] != 'synthetic':
            raise ValueError('Expected a synthetic fixture.')
    else:
        check_d31(session)
    for name, data in raw.items():
        (folder/name).write_bytes(data)
    with archive.open(CSV) as source, (folder/CSV).open('xb') as output:
        copyfileobj(source, output)
    return body, scope


async def import_checked(root, csv, body, scope, synthetic):
    # Run the normal application lifecycle only on a newly created empty root.
    with csv.open('rb') as stream:
        if file_hash(stream) != scope['sha256']:
            raise ValueError('CSV differs from the development source in the sealed report.')
        metadata = validate_csv_file(stream, CSV, scope['timezone'])
        if not synthetic and (metadata['row_count'], metadata['start'], metadata['end']) != (
                2281650, '2017-05-31T22:01:00Z', '2023-11-29T22:00:00Z'):
            raise ValueError('Expected the complete approved D26 copy.')
        metadata['instrument_settings'] = instrument_settings(**scope['instrument'])
        name = 'SYNTHETIC development transfer' if synthetic else 'NQ development 2017-06-01 to 2023-11-29'
        app = create_app(root/'datasets.sqlite3')
        async with app.router.lifespan_context(app):
            state = app.state
            dataset = state.store.save_file(stream, metadata, name, scope['symbol'])
            state.research_access.public_dataset(dataset, disclosure='metadata_only', origin='dataset_save')
            result = handoff.review(state, body.model_copy(update={'dataset_id': dataset['id']}))
    review = result['review']
    source = review['source']
    if not synthetic and (source['first'], source['last'], source['sessions'], review['earlier'],
                          review['reference_grids'], review['added'], review['variations']) != (
            '2017-06-01', '2023-11-29', 1680, 60, 660, 720, 2160):
        raise ValueError('Unexpected D26 session coverage or D31 registry totals.')
    return result


def receive(package, checksum, destination, *, synthetic=False):
    if destination.exists():
        raise ValueError('Choose a new workspace. Existing directories are never reused.')
    if not synthetic and destination.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError('Choose private storage outside the checkout.')
    if os.name == 'nt' and destination.resolve().drive.startswith('\\\\'):
        raise ValueError('Use local storage for the active Windows library.')
    if package.stat().st_size > sum(LIMITS.values()) + 2 * 1024**2:
        raise ValueError('Transfer exceeds the maximum handoff size.')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as temp:
        stage = Path(temp)
        incoming = stage/'handoff.zip'
        with package.open('rb') as source, incoming.open('xb') as output:
            copyfileobj(source, output)
        with incoming.open('rb') as stream:
            if file_hash(stream) != checksum.lower():
                raise ValueError('The ZIP differs from the SHA-256 printed on the Mac.')
            with ZipFile(stream) as archive:
                body, scope = unpack(archive, stage, synthetic)
        root = stage/'library'
        previous = os.environ.get('ALPHAQUEST_RESEARCH_SESSION_ROOT')
        os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT'] = str(root.resolve())
        try:
            result = asyncio.run(import_checked(root, stage/CSV, body, scope, synthetic))
        finally:
            if previous is None:
                os.environ.pop('ALPHAQUEST_RESEARCH_SESSION_ROOT', None)
            else:
                os.environ['ALPHAQUEST_RESEARCH_SESSION_ROOT'] = previous
        (stage/'review.json').write_text(json.dumps(result, indent=2), encoding='utf8')
        (stage/'SHA256SUMS.txt').write_text(checksum.lower()+'  handoff.zip\n', encoding='ascii')
        destination.mkdir(mode=0o700)
        # Publish the closed library last. The original ZIP retains the exact CSV.
        for name in ('handoff.zip', 'SHA256SUMS.txt', *RECORDS, 'review.json', 'library'):
            (stage/name).rename(destination/name)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('--sha256', required=True, help='SHA-256 printed separately by the Mac helper')
    parser.add_argument('--destination', type=Path, required=True, help='New private local workspace')
    args = parser.parse_args()
    try:
        receipt = receive(args.package, args.sha256, args.destination)
    except (BadZipFile, ValueError, TypeError, KeyError, IndexError, AttributeError, OSError, RuntimeError) as exc:
        sys.exit('Transfer stopped. '+str(exc)[:240])
    print('Verified 2,281,650 bars and 1,680 sessions. Review 720 grids before a separate merge.')
    print('No research started. Check', args.destination/'review.json')
