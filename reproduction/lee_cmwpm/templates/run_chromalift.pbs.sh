#!/usr/bin/env bash
#PBS -N chromalift-a0-d7-p001
#PBS -l select=1:ncpus=96
#PBS -o cluster/logs/chromalift-a0-d7-p001.o
#PBS -e cluster/logs/chromalift-a0-d7-p001.e

set -eo pipefail
cd "${PBS_O_WORKDIR:?submit from the experiment workspace}"
ulimit -s unlimited
source activate qec-decoder-sim

export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export RAYON_NUM_THREADS=1

POINT_DIR="${POINT_DIR:-configs/d7_p0p001}"
LOCK_FILE="$POINT_DIR/work/${PBS_JOBID:?PBS job ID is required}/benchmark.lock.json"
mkdir -p "$(dirname "$LOCK_FILE")"
qec-benchmark prepare "$POINT_DIR/chromalift_a0.v4.yaml" --output "$LOCK_FILE" --offline
exec qec-benchmark run --lock "$LOCK_FILE" --runtime "$POINT_DIR/runtime.yaml"
