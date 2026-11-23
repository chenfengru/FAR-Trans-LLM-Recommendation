#!/bin/sh
set -eu
umask 077
if [ "$#" -ne 4 ]; then
  printf '%s\n' 'Usage: launch-april300.sh ORIGINAL_PACKET PINNED_PYTHON MODEL_SNAPSHOT AUTHORIZATION_JSON' >&2
  exit 2
fi
root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd -P)
packet=$1
python=$2
model=$3
record=$4
run=$(dirname -- "$record")/run
cd "$root"
# Verify Chen's standalone v2 execution receipt before entering offline mode.
"$python" -I -B "$root/hw3/authorization/april300.py" --root "$root" \
  --packet "$packet" --model "$model" --record "$record" --run "$run"

export PYTHONHASHSEED=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export APRIL_EXPECTED_CONTRACT_SHA256=d3b69d43b7e2f85f847feb60659a4aa0e1e07000444d307add380069d92172dc
export PYTHONPATH="$packet/guard"
"$python" -B -c 'import os, sys; sys.exit(0 if not sys.flags.optimize and os.environ.get("APRIL_GUARD_PID") == str(os.getpid()) else "April300 offline guard did not initialize")'
exec "$python" -B -m hw3.inference.paired_runner --execute --run-dir "$run" \
  --inputs "$packet/normalized/inputs.json" --inputs-sha256 7ba7cc6226998079cd6d7a37ea60f0122c6126c3daa0cd922036bb83f8961249 \
  --settings-preimage "$packet/normalized/settings-preimage.json" --settings-preimage-sha256 4c33d829b119ee246aa674c9e73e4601f4f2eac14a8d5944e4e5f2afc13355f0 \
  --input-provenance "$packet/normalized/provenance.json" --input-provenance-sha256 a9201bcdeb1922f17c7f860712fc5d121b5d4a351ff24591f1bd12b90cfa9b54 \
  --model-dir "$model"
