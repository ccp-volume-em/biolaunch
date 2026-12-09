#!/bin/bash
# napari on a GPU node, in your browser. Submit with:  sbatch examples/slurm-napari.sh
# Then follow the two steps printed in slurm-<jobid>.out (an ssh command, then a link).
#SBATCH --job-name=napari
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=04:00:00
#SBATCH --output=slurm-%j.out

# Apptainer runs inside the job's limits, and sees only the job's GPUs. When the job
# ends, Slurm sends SIGTERM and biolaunch closes everything cleanly.
biolaunch run napari-clemreg-empanada --mode xpra-html5 --no-browser \
    --ro "/scratch/$USER/em-volumes" --work "/scratch/$USER/napari-results"
