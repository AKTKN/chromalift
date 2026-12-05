#!/usr/bin/env bash
#PBS -N chromalift-a0-d7-p001
#PBS -l select=1:ncpus=96:mem=350gb
#PBS -o cluster/logs/chromalift-a0-d7-p001.o
#PBS -e cluster/logs/chromalift-a0-d7-p001.e

set -euo pipefail
cd "${PBS_O_WORKDIR:?submit from the experiment workspace}"
ulimit -s unlimited
QEC_EXEC="${QEC_EXEC:-$HOME/containers/qec-decoder/bin/qec-exec}"

POINT_DIR="${POINT_DIR:-configs/d7_p0p001}"
LOCK_FILE="$POINT_DIR/work/${PBS_JOBID:?PBS job ID is required}/benchmark.lock.json"
"$QEC_EXEC" --check-pbs 96 350
mkdir -p "$(dirname "$LOCK_FILE")"
"$QEC_EXEC" qec-benchmark prepare "$POINT_DIR/chromalift_a0.v4.yaml" --output "$LOCK_FILE" --offline
exec "$QEC_EXEC" qec-benchmark run --lock "$LOCK_FILE" --runtime "$POINT_DIR/runtime.yaml"
