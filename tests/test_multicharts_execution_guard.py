"""Compile the C# 5 execution policy and actual Twin order routing without a broker."""
import os
from pathlib import Path
import subprocess

import pytest


@pytest.mark.skipif(os.name != "nt", reason="Windows .NET Framework C# compiler")
def test_execution_guard(tmp_path):
    root = Path(__file__).resolve().parents[1]
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    program = tmp_path / "ExecutionGuard.exe"
    sources = [f"multicharts/AQOrderMirror{part}.cs" for part in
               ("Core", "Journal", "History", "Pump", "Binary", "Attribution")]
    sources.extend([
        "multicharts/AQExecutionGuard.cs",
        "multicharts/signals/twin_continuation/OFB_TwinContinuation_Signal.cs",
        "tests/multicharts_execution_guard/Program.cs",
    ])
    subprocess.run([
        str(compiler), "/nologo", "/define:AQ_TWIN_CORE_ONLY", "/r:System.IO.Compression.dll",
        "/r:System.Runtime.Serialization.dll", "/out:" + str(program), *map(Path, sources),
    ], cwd=root, check=True, timeout=45)
    subprocess.run([str(program)], cwd=tmp_path, check=True, timeout=15)
