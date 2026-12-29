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
    cli=shutil.which('codex')
    assert cli and Path(cli).is_file()
    job=dict(Label=label,WorkingDirectory=str(repo),RunAtLoad=True,KeepAlive=False,
        LaunchOnlyOnce=True,ProcessType='Interactive',
        ProgramArguments=['/usr/bin/caffeinate','-i',sys.executable,'-u','tests/run_endurance.py',
                          'build/'+name,'--signed-once'],
        EnvironmentVariables=dict(PATH=os.environ['PATH'],D25_CLI=cli,HOME=str(Path.home()),
            PYTHONPATH=os.pathsep.join([str(repo),str(build/'aar-deps')]),
            ALPHAQUEST_TEST_BROWSER_CHANNEL='chrome',ALPHAQUEST_PROP_WORKERS='1'),
        StandardOutPath=str(build/(name+'.log')),StandardErrorPath=str(build/(name+'.err')))
    if len(sys.argv)>2:
        assert sys.argv[2:] in (['--repeat-program'],['--remaining'])
        job['ProgramArguments'][4:]=['tests/resume_endurance.py',sys.argv[2]]
        del job['EnvironmentVariables']['D25_CLI']
    with (build/(name+'.plist')).open('xb') as f:
        plistlib.dump(job,f)
    print(label)
