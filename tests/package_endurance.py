"""Archive only the synthetic D25 exports and traces. Re-read the portable copy."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

from review_endurance import balances, digest, load, lines, program_check, read, review

REPO=Path(__file__).resolve().parents[1]
ROOT=REPO/'build'/'d25mac1'
DEST=REPO/'docs'/'autonomous_research'/'evidence'/'D25'


def files(folder):
    for path in sorted(folder.rglob('*')):
        if not path.is_file() or path.is_symlink():
            continue
        parts=path.relative_to(folder).parts
        if len(parts)==1 and path.suffix in ('.json','.jsonl'):
            yield path
        if len(parts)==2 and parts[0] in ('opening','program') and path.suffix in ('.png','.zip','.json','.log'):
            yield path
        if len(parts)==3 and parts[1] in ('next-night','readback') and path.suffix in ('.png','.zip'):
            yield path
        if len(parts)==4 and (parts[1],parts[3]) in (
                ('research_sessions','analysis.zip'),('backtest_runs','trades.csv'),
                ('prop_analyses','analysis.zip')):
            yield path


def archive(label,folder,dest):
    data=review(folder)
    path=dest/(label+'.zip')
    with ZipFile(path,'x',compression=ZIP_DEFLATED) as z:
        for file in files(folder):
            z.write(file,file.relative_to(ROOT))
    with TemporaryDirectory(dir=REPO/'build') as tmp:
        with ZipFile(path) as z:
            assert z.testzip() is None
            z.extractall(tmp)
        assert review(Path(tmp)/folder.relative_to(ROOT))==data
    with (dest/(label+'.json')).open('x') as out:
        json.dump(data,out,default=str,indent=2)
    return data


def interrupted(dest,label,directory,reason):
    folder=ROOT/directory/'1'
    root=folder/'program'
    sid=load(folder/'sessions.json')['program']
    assert lines(folder/'events.jsonl')[-1]['event']=='browser_closed'
    last=lines(folder/'samples.jsonl')[-1]
    assert last['elapsed']<28800 and not (root/'morning.zip').exists()
    with closing(sqlite3.connect((root/'backtests.sqlite3').as_uri()+'?mode=ro',uri=True)) as db:
        db.execute('BEGIN')
        raw,seal=db.execute('SELECT payload,seal FROM research_observations WHERE session_id=?',(sid,)).fetchone()
        state=json.loads(raw)
        assert digest(state)==seal and state['status']=='observing' and state['elapsed']<28800
        history=[json.loads(row[0]) for row in db.execute(
            'SELECT payload FROM research_heartbeats WHERE session_id=? ORDER BY sequence',(sid,))]
        previous=None
        for i,row in enumerate(history,1):
            assert row['session']==sid and row['sequence']==i and row['previous']==previous
            previous=digest(row)
        assert previous==state['head'] and len(history)==state['sequence']
        actions=db.execute('SELECT * FROM session_actions').fetchall()
    path=dest/(label+'.zip')
    with ZipFile(path,'x',compression=ZIP_DEFLATED) as z:
        if directory=='repeat':
            z.write(ROOT/'PAUSED.md','PAUSED.md')
        for file in files(folder):
            z.write(file,file.relative_to(ROOT))
        z.writestr(f'{directory}/1/program/heartbeat.json',json.dumps(dict(summary=state,seal=seal,history=history)))
        z.writestr(f'{directory}/1/program/reservations.json',json.dumps(actions))
    with TemporaryDirectory(dir=REPO/'build') as tmp:
        with ZipFile(path) as z:
            assert z.testzip() is None
            z.extractall(tmp)
        copy=Path(tmp)/directory/'1/program'
        # Only in the disposable verification copy, alias the sealed local export for the reader.
        src=copy/'research_sessions'/sid/'analysis.zip'
        assert read(src)['session']['status']=='complete'
        (copy/'morning.zip').write_bytes(src.read_bytes())
        data=dict(status=reason,credited_seconds=0,elapsed=last['elapsed'],wall=last['wall'],
                  last_sample=last['utc'],session=sid,
                  observation=state,program=balances(copy),arithmetic=program_check(copy))
        (dest/(label+'.json')).write_text(json.dumps(data,default=str,indent=2))


def prepare(dest):
    # D25 was closed by the operator after the first window and two partial observations.
    assert not (ROOT/'2').exists() and not (ROOT/'3').exists()
    archive('productive',ROOT/'1',dest)
    interrupted(dest,'interrupted-repeat','repeat','Mac restart requested')
    interrupted(dest,'final-repeat','resumed','Operator waived remaining endurance tests')
    with ZipFile(dest/'supervision.zip','x',compression=ZIP_DEFLATED) as z:
        for file in [ROOT/'run.json',ROOT/'signed.lock',
                     ROOT/'1/reserved-design',ROOT/'1/reserved-review']:
            z.write(file,file.relative_to(ROOT))
        for n in (1,2,3):
            for suffix in ('log','err'):
                file=ROOT.parent/f'd25mac{n}.{suffix}'
                z.write(file,file.name)
    with (dest/'SHA256SUMS.txt').open('x') as out:
        for file in sorted([*DEST.iterdir(),*dest.iterdir()]):
            if file.is_file() and file.name not in ('README.md','SHA256SUMS.txt'):
                print(sha256(file.read_bytes()).hexdigest(),file.name,sep='  ',file=out)


def main():
    if not __debug__:
        raise RuntimeError('Assertions must be enabled')
    assert not (DEST/'SHA256SUMS.txt').exists()
    with TemporaryDirectory(dir=DEST) as tmp:
        stage=Path(tmp)
        prepare(stage)
        assert all(not (DEST/file.name).exists() for file in stage.iterdir())
        for file in sorted(stage.iterdir(),key=lambda p:p.name=='SHA256SUMS.txt'):
            (DEST/file.name).hardlink_to(file)


if __name__=='__main__':
    main()
