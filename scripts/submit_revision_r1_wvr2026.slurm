#!/bin/bash
#SBATCH --job-name=isingcr-r1-wvr2026
#SBATCH --account=c4139
#SBATCH --partition=shared
#SBATCH --qos=cpu
#SBATCH --nodes=1
#SBATCH --cpus-per-task=16
#SBATCH --time=03:00:00
#SBATCH --output=/scratch/global/tomas.rojas_s/isingcr_r1/logs/r1_wvr2026_%j.out
#SBATCH --error=/scratch/global/tomas.rojas_s/isingcr_r1/logs/r1_wvr2026_%j.err
# Physica A revision 1: regenerate the 2026 winner-vs-runner-up distrito best-T chains
# (16 seeds per arm, run in parallel) for McNemar and the paired block test.
set -euo pipefail
ISINGCR_PYTHON=/home/tomas.rojas_s/bin/miniforge3/envs/isingcr/bin/python
cd /scratch/global/tomas.rojas_s/isingcr_r1
export ISINGCR_NJOBS=16 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
echo "start $(date -Is) on $(hostname)"
srun --exact -n 1 -c "$SLURM_CPUS_PER_TASK" "$ISINGCR_PYTHON" scripts/run_revision_r1_checks.py --wvr2026-distrito
echo "end $(date -Is)"
