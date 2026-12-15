"""Submit chunked compute jobs to a Slurm cluster (docking, conformer generation, descriptors).

Runs against a real cluster when sbatch is present; otherwise --dry-run writes the scripts only,
which is what CI checks.
"""
from __future__ import annotations

import math
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass
class JobSpec:
    name: str
    command: str              # one task; use $CHUNK for the chunk file
    partition: str = "cpu"
    cpus: int = 4
    mem_gb: int = 8
    time: str = "02:00:00"
    chunk_size: int = 250
    conda_env: str = "cheminf"


def write_array_job(spec: JobSpec, items: list[str], workdir: Path) -> Path:
    """Split items into chunk files and write a Slurm array script over them."""
    chunks_dir = workdir / "chunks"
    chunks_dir.mkdir(parents=True, exist_ok=True)
    n = max(1, math.ceil(len(items) / spec.chunk_size))
    for i in range(n):
        (chunks_dir / f"chunk_{i:04d}.smi").write_text(
            "\n".join(items[i * spec.chunk_size:(i + 1) * spec.chunk_size]) + "\n", encoding="utf-8")
    script = workdir / f"{spec.name}.sbatch"
    script.write_text(f"""#!/bin/bash
#SBATCH --job-name={spec.name}
#SBATCH --partition={spec.partition}
#SBATCH --cpus-per-task={spec.cpus}
#SBATCH --mem={spec.mem_gb}G
#SBATCH --time={spec.time}
#SBATCH --array=0-{n - 1}%20
#SBATCH --output={workdir}/logs/%x_%A_%a.out
#SBATCH --error={workdir}/logs/%x_%A_%a.err
set -euo pipefail
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate {spec.conda_env}
CHUNK=$(printf "{chunks_dir}/chunk_%04d.smi" "$SLURM_ARRAY_TASK_ID")
export OMP_NUM_THREADS={spec.cpus}
{spec.command}
""", encoding="utf-8")
    script.chmod(0o755)
    (workdir / "logs").mkdir(exist_ok=True)
    return script


def submit(script: Path, dry_run: bool = False) -> str:
    if dry_run or shutil.which("sbatch") is None:
        return f"DRY-RUN sbatch {script}"
    out = subprocess.run(["sbatch", str(script)], capture_output=True, text=True, check=True)
    return out.stdout.strip()          # "Submitted batch job 12345"
