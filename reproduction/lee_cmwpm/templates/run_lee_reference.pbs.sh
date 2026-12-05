#!/usr/bin/env bash
#PBS -N lee-d7-p001
#PBS -l select=1:ncpus=96:mem=350gb
#PBS -o cluster/logs/lee-d7-p001.o
#PBS -e cluster/logs/lee-d7-p001.e

set -euo pipefail
cd "${PBS_O_WORKDIR:?submit from the experiment workspace}"
ulimit -s unlimited
QEC_EXEC="${QEC_EXEC:-$HOME/containers/qec-decoder/bin/qec-exec}"

POINT_DIR="${POINT_DIR:-configs/d7_p0p001}"
WORKERS="${WORKERS:-96}"
"$QEC_EXEC" --check-pbs "$WORKERS" 350
exec "$QEC_EXEC" chromalift-lee-reference --config "$POINT_DIR/lee_reference.yaml" \
    --output "$POINT_DIR/results/lee_counts.csv" --workers "$WORKERS"
