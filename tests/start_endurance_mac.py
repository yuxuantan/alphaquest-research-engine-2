"""Build a one-shot launchd description in ignored build/, never a login item."""
from pathlib import Path
import os
import plistlib
import shutil
import sys

if __name__=='__main__':
    repo=Path(__file__).resolve().parents[1]
    name=sys.argv[1]
    assert name.isalnum() and name.startswith('d25') and sys.platform=='darwin'
    build=repo/'build'
    assert not (build/name).exists()
    label='local.alphaquest.'+name
    if not __debug__ or sys.argv[2:] not in (['--signed-once'],['--repeat-program'],['--after-pause'],['--remaining']):
        raise ValueError('Specify the approved one-shot mode with assertions enabled.')
    job=dict(Label=label,WorkingDirectory=str(repo),RunAtLoad=True,KeepAlive=False,
        LaunchOnlyOnce=True,ProcessType='Interactive',
        ProgramArguments=['/usr/bin/caffeinate','-i',sys.executable,'-u','tests/run_endurance.py',
                          'build/'+name,'--signed-once'],
        EnvironmentVariables=dict(PATH=os.environ['PATH'],HOME=str(Path.home()),
            PYTHONPATH=os.pathsep.join([str(repo),str(build/'aar-deps')]),
            ALPHAQUEST_TEST_BROWSER_CHANNEL='chrome',ALPHAQUEST_PROP_WORKERS='1'),
        StandardOutPath=str(build/(name+'.log')),StandardErrorPath=str(build/(name+'.err')))
    if sys.argv[2]=='--signed-once':
        cli=shutil.which('codex')
        assert cli and Path(cli).is_file()
        job['EnvironmentVariables']['D25_CLI']=cli
    else:
        job['ProgramArguments'][4:]=['tests/resume_endurance.py',sys.argv[2]]
    with (build/(name+'.plist')).open('xb') as f:
        plistlib.dump(job,f)
    print(label)
