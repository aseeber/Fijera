#!/usr/bin/env bash
#SBATCH --job-name=fijera-batch
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=02:00:00
#SBATCH --output=fijera-%j.out

set -euo pipefail

# Usage:
#   sbatch examples/hpc/submit_fijera.sbatch /data/raw /data/out [pipeline.yaml] [fijera.sif]
# Or override via environment variables: INPUT_DIR, OUTPUT_DIR, PATTERN, CONTAINER_SIF.

INPUT_DIR="${1:-${INPUT_DIR:-./data/raw}}"
OUTPUT_DIR="${2:-${OUTPUT_DIR:-./results}}"
PIPELINE_PATH="${3:-${PIPELINE_PATH:-}}"
CONTAINER_SIF="${4:-${CONTAINER_SIF:-}}"
PATTERN="${PATTERN:-*.ome.tif,*.tif}"

mkdir -p "${OUTPUT_DIR}"

CMD=(
    fijera --no-prefs
    --batch-folder "${INPUT_DIR}"
    --pattern "${PATTERN}"
    --out-dir "${OUTPUT_DIR}"
    --workers "${SLURM_CPUS_PER_TASK:-4}"
    --results-csv "${OUTPUT_DIR}/results.csv"
    --qc-report "${OUTPUT_DIR}/qc_report.html"
    --report "${OUTPUT_DIR}/batch_report.json"
    --resume
)

if [[ -n "${PIPELINE_PATH}" ]]; then
    CMD+=(--pipeline "${PIPELINE_PATH}")
fi

if [[ -n "${CONTAINER_SIF}" ]]; then
    exec apptainer exec --cleanenv "${CONTAINER_SIF}" "${CMD[@]}"
else
    exec "${CMD[@]}"
fi
