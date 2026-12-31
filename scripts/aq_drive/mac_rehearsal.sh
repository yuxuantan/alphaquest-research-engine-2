#!/bin/bash
# Run in Terminal on the Mac with the trusted Code-D49 code.json pin.
set -euo pipefail
umask 077
[[ "$(uname -s)" == Darwin ]] || { echo "Run this step on the Mac."; exit 1; }
kit="$(cd "$(dirname "$0")" && pwd -P)"
code="$kit/Code-D49"
work="$HOME/Library/Application Support/AlphaQuest/D49"
checkout="$work/checkout"
pin="${1:?Supply the independently recorded code.json SHA-256}"
[[ "$(shasum -a 256 "$code/code.json" | cut -d' ' -f1)" == "$pin" ]] ||
    { echo "Code kit differs. Stop and recheck the transfer."; exit 1; }
unset PYTHONPATH PYTHONHOME VIRTUAL_ENV AQ_DRIVE_DEPS ALPHAQUEST_CODEX_CLI ALPHAQUEST_DATA_DIR
unset ALPHAQUEST_RESEARCH_SESSION_ROOT ALPHAQUEST_QUALIFICATION_SEED_LIBRARY
export ALPHAQUEST_PROP_BACKEND=python ALPHAQUEST_PROP_WORKERS=1 PYTHONUTF8=1
mkdir -p "$work"
cd "$work"
git --version
if command -v uv >/dev/null; then
    uvbin="$(command -v uv)"
else
    echo "Preparing uv in a private helper environment."
    if [[ ! -x tool/bin/python ]]; then python3 -m venv tool; fi
    if [[ ! -x tool/bin/uv ]]; then tool/bin/python -m pip install uv; fi
    uvbin="$work/tool/bin/uv"
fi
p="$work/venv/bin/python"
if [[ ! -x "$p" ]]; then "$uvbin" venv --python 3.12.16 "$work/venv"; fi
revision=$("$p" -I - "$code" "$pin" <<'PY'
import hashlib, json, pathlib, sys
code = pathlib.Path(sys.argv[1])
raw = (code/'code.json').read_bytes()
if hashlib.sha256(raw).hexdigest() != sys.argv[2]:
    sys.exit('Receipt mismatch.')
m = json.loads(raw)
for name, key in [('research_code_backup.py','helper'),('environment.json','environment')]:
    if hashlib.sha256((code/name).read_bytes()).hexdigest()!=m[key]:
        sys.exit('Code kit component differs.')
print(m['revision'])
PY
)
if [[ ! -e "$checkout" ]]; then
    "$p" -I "$code/research_code_backup.py" restore "$code" "$checkout" --sha256 "$pin"
fi
cd "$checkout"
[[ "$(git rev-parse HEAD)" == "$revision" ]] && git -c core.autocrlf=true diff --quiet HEAD -- || {
    echo "The private drill checkout has changed. Preserve it for review."; exit 1; }
if [[ ! -e "$work/installed" ]]; then
    "$uvbin" pip install --python "$p" -r requirements.lock colorama==0.4.6 tzdata==2026.6 psutil==7.2.2
    "$uvbin" run --no-project --isolated --python "$p" --with 'setuptools>=75' --with Cython==3.3.0 python setup.py egg_info
    "$uvbin" pip install --python "$p" --target build/aar43/drive-deps -r scripts/aq_drive/requirements.txt
    touch "$work/installed"
fi
"$p" - "$code/environment.json" <<'PY'
import json, pathlib, sys
from alphaquest.optimization_cache import engine_provenance
from scripts.aq_drive.compatibility import fingerprint
src = json.loads(pathlib.Path(sys.argv[1]).read_bytes())
old = [src['python'], sorted(src['packages'].items()), list(src['sources'].items()), *src['backends']]
if not fingerprint(old) or fingerprint(old)!=fingerprint(engine_provenance()):
    sys.exit('Mac runtime or library versions differ. Preserve the checkout for review.')
print('The portable AQ runtime matches the Windows kit.')
PY
if [[ ! -s "$kit/mac.json" ]]; then
    if [[ ! -s "$kit/synthetic.ticket" ]]; then echo "Missing synthetic invitation."; exit 1; fi
    if [[ ! -f "$work/connected" || "${2:-}" == reconnect ]]; then
        "$p" -m scripts.aq_drive.connect --client "$kit/desktop.json"
        touch "$work/connected"
    fi
    "$p" -m scripts.aq_drive.rehearsal receive "$work/receiver" --ticket "$kit/synthetic.ticket" --receipt "$kit/mac.json"
fi
echo "Return to the VPS for verification. Historical backup is still off."
if [[ ! -s "$kit/history.json" ]]; then
    echo "Optional local D31 check. Close only the original development portal first."
    echo "Enter the absolute folder containing datasets.sqlite3 and backtests.sqlite3."
    echo "Leave blank if uncertain. Only a comparison receipt goes to Downloads."
    read -r -p 'Closed development library (no quotes): ' library
    if [[ -n "$library" ]]; then
        [[ "$library" = /* ]] || { echo "Use an absolute path."; exit 1; }
        "$p" -m scripts.aq_drive.reconcile --receipt "$kit/history.json" mac "$library" \
          "$HOME/Downloads/AQ-development-transfer.zip" "$work/staged"
    fi
fi
