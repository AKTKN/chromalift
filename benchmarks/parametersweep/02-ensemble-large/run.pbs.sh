#!/usr/bin/env bash
#PBS -N chromalift-02
#PBS -l select=1:ncpus=96:mem=350gb
#PBS -j oe
#PBS -o cluster/logs/

set -eo pipefail
: "${PBS_O_WORKDIR:?submit from the ChromaLift repository root}"
: "${PBS_JOBID:?run this launcher with qsub}"
cd "$PBS_O_WORKDIR"
ulimit -s unlimited
source activate qec-decoder-sim
set -u

unset PYTHONPATH
export PYTHONNOUSERSITE=1
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1
export VECLIB_MAXIMUM_THREADS=1
export RAYON_NUM_THREADS=1

CONFIG_FILE="cluster/param_sweep/02-ensemble-large/experiment.v4.yaml"
RUNTIME_FILE="cluster/param_sweep/02-ensemble-large/runtime.yaml"
LOCK_FILE="cluster/param_sweep/02-ensemble-large/prepared/benchmark.lock.json"

if [[ -n "${REUSE_LOCK_JOB_ID:-}" ]]; then
    printf '%s\n' 'Prepared locks are reused automatically. To resume an older job, set LOCK_FILE and RUNTIME_FILE to its retained paths in a copy of this launcher.' >&2
    exit 2
fi

prepared_dir=$(dirname "$LOCK_FILE")
mkdir -p "$prepared_dir"
(
    flock 9
    config_receipt="$prepared_dir/experiment.sha256"
    if [[ ! -f "$LOCK_FILE" ]]; then
        sha256sum "$CONFIG_FILE" > "$config_receipt"
        qec-benchmark prepare "$CONFIG_FILE" --output "$LOCK_FILE" --offline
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
    exec qec-benchmark preflight --lock "$LOCK_FILE" --runtime "$RUNTIME_FILE"
fi
exec qec-benchmark run --lock "$LOCK_FILE" --runtime "$RUNTIME_FILE"
