#!/usr/bin/env bash
#PBS -N chromalift-01
#PBS -l select=1:ncpus=96:mem=350gb
#PBS -j oe

set -eo pipefail
cd "${PBS_O_WORKDIR:?submit from the ChromaLift repository root}"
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

CONFIG_FILE="benchmarks/parametersweep/01-ensemble-small/experiment.v4.yaml"
RUNTIME_FILE="benchmarks/parametersweep/01-ensemble-small/runtime.yaml"
LOCK_FILE="benchmarks/parametersweep/01-ensemble-small/work/${PBS_JOBID:?PBS job ID is required}/benchmark.lock.json"

if [[ -n "${REUSE_LOCK_JOB_ID:-}" ]]; then
    if [[ ! "$REUSE_LOCK_JOB_ID" =~ ^[0-9][0-9A-Za-z._-]*$ ]]; then
        printf '%s\n' 'REUSE_LOCK_JOB_ID must be a PBS job ID.' >&2
        exit 2
    fi
    LOCK_FILE="benchmarks/parametersweep/01-ensemble-small/work/$REUSE_LOCK_JOB_ID/benchmark.lock.json"
else
    mkdir -p "$(dirname "$LOCK_FILE")"
    sha256sum "$CONFIG_FILE" > "$(dirname "$LOCK_FILE")/experiment.sha256"
    qec-benchmark prepare "$CONFIG_FILE" --output "$LOCK_FILE" --offline
fi

# Require the same source config. The CLI verifies the lock and its provenance.
sha256sum --check "$(dirname "$LOCK_FILE")/experiment.sha256"

if [[ "${PREFLIGHT_ONLY:-0}" == 1 ]]; then
    exec qec-benchmark preflight --lock "$LOCK_FILE" --runtime "$RUNTIME_FILE"
fi
exec qec-benchmark run --lock "$LOCK_FILE" --runtime "$RUNTIME_FILE"
