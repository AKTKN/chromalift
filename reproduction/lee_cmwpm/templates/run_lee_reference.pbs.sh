#!/usr/bin/env bash
#PBS -N lee-d7-p001
#PBS -l select=1:ncpus=96
#PBS -o cluster/logs/lee-d7-p001.o
#PBS -e cluster/logs/lee-d7-p001.e

set -eo pipefail
cd "${PBS_O_WORKDIR:?submit from the experiment workspace}"
ulimit -s unlimited
source activate qec-decoder-sim

export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export RAYON_NUM_THREADS=1

POINT_DIR="${POINT_DIR:-configs/d7_p0p001}"
WORKERS="${WORKERS:-96}"
exec chromalift-lee-reference --config "$POINT_DIR/lee_reference.yaml" \
    --output "$POINT_DIR/results/lee_counts.csv" --workers "$WORKERS"
