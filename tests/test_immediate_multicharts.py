"""Compile the actual C# 5 signals and exercise their order submissions under host doubles.

These checks do not substitute for an installed MultiCharts execution export.
"""
import os
import json
from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET

import pytest


@pytest.mark.parametrize('project', [
    'multicharts_orb_validation/ValidationCheck.csproj',
    'multicharts_relative_strength/RelativeStrengthCheck.csproj',
])
def test_actual_signal_immediate_protection_harness(tmp_path, project):
    dotnet = shutil.which('dotnet') or '/opt/homebrew/opt/dotnet@9/bin/dotnet'
    if not Path(dotnet).exists():
        pytest.skip('A local .NET SDK is required for the C# signal harnesses.')
    env = dict(os.environ, DOTNET_CLI_HOME=str(tmp_path/'dotnet'), DOTNET_NOLOGO='1',
               DOTNET_CLI_TELEMETRY_OPTOUT='1')
    sdks = subprocess.check_output([dotnet, '--list-sdks'], text=True, env=env, timeout=10).splitlines()
    version, location = sdks[-1].split(' [', 1)
    major = version.split('.')[0]
    sdk = Path(location.rstrip(']'))/version
    packs = sdk.parent.parent/'packs/Microsoft.NETCore.App.Ref'
    pack = max((p for p in packs.iterdir() if p.name.split('.')[0] == major),
               key=lambda p: tuple(map(int, p.name.split('.'))))
    references = sorted((pack/'ref'/('net'+major+'.0')).glob('*.dll'))
    path = Path(__file__).parent/project
    sources = sorted(path.parent.glob('*.cs')) + [path.parent/node.attrib['Include']
        for node in ET.parse(path).findall('.//Compile')]
    output = tmp_path/(path.stem+'.dll')
    build = subprocess.run([dotnet, str(sdk/'Roslyn/bincore/csc.dll'), '-nologo', '-langversion:5',
        '-define:AQ_ROUTING_TEST', '-target:exe', '-nostdlib', '-out:'+str(output),
        *('-r:'+str(p) for p in references), *(str(p) for p in sources)],
        env=env, text=True, capture_output=True, timeout=60)
    assert build.returncode == 0, build.stdout+build.stderr
    output.with_suffix('.runtimeconfig.json').write_text(json.dumps({'runtimeOptions': {
        'tfm':'net'+major+'.0', 'framework':{'name':'Microsoft.NETCore.App', 'version':major+'.0.0'}}}))
    calendar = Path(__file__).parents[1]/'calendars'
    run = subprocess.run([dotnet, str(output), str(calendar)], env=env,
                         text=True, capture_output=True, timeout=60)
    assert run.returncode == 0, run.stdout+run.stderr
    assert 'pass' in run.stdout.lower()
