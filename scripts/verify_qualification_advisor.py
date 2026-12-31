"""Check a local explanation against the operator's original Program ZIP."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import BadZipFile, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from alphaquest import qualification_advisor as advisor, qualification_plan
from alphaquest.optimization_cache import digest
from alphaquest.research import ResearchConflict


def check(archive, receipt):
    # The trusted original is supplied locally. Never extract paths or open referenced files.
    with ZipFile(archive) as z:
        if z.namelist().count('report.json') != 1 or z.getinfo('report.json').file_size > 96*1024**2:
            raise ValueError('Missing, ambiguous or oversized report.')
        raw = z.read('report.json')
    s = json.loads(raw)['session']
    advisor.check_scope(s)
    qualification_plan.verify(s)
    packet = advisor.checked_summary(s, sha256(raw).hexdigest())
    supplied = json.loads(receipt.read_bytes())
    proposal = advisor.Proposal.model_validate(supplied['proposal']) if supplied['source'] == 'submitted' else None
    expected = advisor.receipt_for(packet, proposal)
    if digest(supplied) != digest(expected):
        raise ValueError('Explanation differs from the report or reference response.')
    return expected['receipt_sha256']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('receipt', type=Path)
    args = parser.parse_args()
    try:
        print('Explanation matches the supplied report', check(args.archive, args.receipt))
    except (OSError, BadZipFile, KeyError, TypeError, ValueError, ResearchConflict, IndexError, ArithmeticError):
        parser.exit(1, 'Could not verify the explanation against the supplied report.\n')
