#!/usr/bin/env bash
#PBS -N chromalift-02
#PBS -l select=1:ncpus=96:mem=350gb
#PBS -j oe
#PBS -o cluster/logs/

set -euo pipefail
: "${PBS_O_WORKDIR:?submit from the ChromaLift repository root}"
: "${PBS_JOBID:?run this launcher with qsub}"
cd "$PBS_O_WORKDIR"
ulimit -s unlimited
QEC_EXEC="${QEC_EXEC:-$HOME/containers/qec-decoder/bin/qec-exec}"
"$QEC_EXEC" --check-pbs 96 350

CONFIG_FILE="cluster/param_sweep/02-ensemble-large/experiment.v4.yaml"
RUNTIME_FILE="${RUNTIME_FILE:-cluster/param_sweep/02-ensemble-large/runtime.yaml}"
LOCK_FILE="${LOCK_FILE:-cluster/param_sweep/02-ensemble-large/prepared/apptainer/benchmark.lock.json}"

if [[ -n "${REUSE_LOCK_JOB_ID:-}" ]]; then
    printf '%s\n' 'Prepared locks are reused automatically. To resume an older job, set LOCK_FILE and RUNTIME_FILE to its retained paths and use the matching implementation.' >&2
    exit 2
fi

prepared_dir=$(dirname "$LOCK_FILE")
mkdir -p "$prepared_dir"
(
    flock 9
    config_receipt="$prepared_dir/experiment.sha256"
    if [[ ! -f "$LOCK_FILE" ]]; then
        sha256sum "$CONFIG_FILE" > "$config_receipt"
        "$QEC_EXEC" qec-benchmark prepare "$CONFIG_FILE" --output "$LOCK_FILE" --offline
    fi

    # Compare contents so a retained receipt can still name the old config path.
    if ! read -r expected_checksum _ < "$config_receipt"; then
        printf 'Missing or unreadable configuration checksum for %s\n' "$LOCK_FILE" >&2
        exit 1
    fi
    actual_checksum=$(sha256sum "$CONFIG_FILE")
    if [[ "${actual_checksum%% *}" != "$expected_checksum" ]]; then
        printf 'Prepared lock %s belongs to a different configuration.\n' "$LOCK_FILE" >&2
        exit 1
    fi
) 9>>"$prepared_dir/.prepare.lock"

if [[ "${PREFLIGHT_ONLY:-0}" == 1 ]]; then
    exec "$QEC_EXEC" qec-benchmark preflight --lock "$LOCK_FILE" --runtime "$RUNTIME_FILE"
fi
exec "$QEC_EXEC" qec-benchmark run --lock "$LOCK_FILE" --runtime "$RUNTIME_FILE"
