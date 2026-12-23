#!/usr/bin/env bash
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
repo_root=$(cd -- "$script_dir/.." && pwd)
phase6_root=${1:-"$repo_root/../../release/phase6"}
phase6_root=$(realpath "$phase6_root")
results="$phase6_root/reports/TEST_RESULTS.json"
manifest="$phase6_root/checksums/SHA256SUMS.txt"
python3 "$script_dir/../tests/packaging/phase6_release_gate.py" "$phase6_root" "$results" "$manifest" "${ARIA_TRUSTED_RESULTS_SHA256:-}"
