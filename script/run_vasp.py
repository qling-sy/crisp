#!/home/duguex/.conda/envs/pydefect/bin/python

"""
# VASP Calculation Runner

This project provides a user-friendly way to run VASP calculations using a Python script that automatically determines the appropriate VASP executable based on your input files.

## Files

- `run_vasp.py`: Main script to run VASP calculations
- `INCAR`, `KPOINTS`, `POSCAR`: VASP input files

## Usage

1. Ensure your VASP input files (INCAR, KPOINTS, POSCAR) are in the current directory
2. Run the script:

```bash
python run_vasp.py
```

The script will:
- Automatically determine the appropriate VASP executable type (ncl, gam, or std) based on your INCAR and KPOINTS files
- Create a SLURM script with appropriate settings
- Submit the job to the SLURM queue

## Configuration

You can customize the default settings by setting environment variables:

- `NTASKS`: Number of tasks (default: 40)
- `PARTITION`: SLURM partition (default: 6138)

Example:

```bash
export NTASKS=80
export PARTITION=your_partition
python run_vasp.py
```

## How It Works

The script determines the VASP executable type using the same logic as the original `type.py` script:

1. If `LNONCOLLINEAR` or `LSORBIT` is set in INCAR, it uses the "ncl" executable
2. If KPOINTS is Gamma with (1,1,1) k-points and no shift, it uses the "gam" executable
3. Otherwise, it uses the standard "std" executable

This approach makes it easier to run VASP calculations without having to manually select the correct executable.
"""

import os
import sys
import subprocess
from pymatgen.io.vasp import Incar, Kpoints

# Configuration
SIF_PATH = "/mnt/shared/vasp_latest.sif"
VASP_PATH = "/opt/vasp.6.5.1/bin/"
DEFAULT_NTASKS = 40
DEFAULT_PARTITION = "6138"
DEFAULT_NCORE = 4


# Function to determine VASP executable type
# Based on the logic from type.py
def get_vasp_exec_type():
    incar = Incar.from_file("INCAR")
    kpoints = Kpoints.from_file("KPOINTS")

    if incar.get("LNONCOLLINEAR", False) or incar.get("LSORBIT", False):
        return "vasp_ncl"
    elif (
        kpoints.style.name == "Gamma"
        and kpoints.kpts == [(1, 1, 1)]
        and kpoints.kpts_shift == (0, 0, 0)
    ):
        return "vasp_gam"
    else:
        return "vasp_std"


# Function to run VASP calculation
def run_vasp_calculation():
    # Get the VASP executable type
    vasp_exec = get_vasp_exec_type()

    # Determine number of tasks
    ntasks = os.environ.get("NTASKS", str(DEFAULT_NTASKS))

    # Determine partition
    partition = os.environ.get("PARTITION", DEFAULT_PARTITION)

    # Check if NCORE is specified in INCAR, if not set to DEFAULT_NCORE

    for i in os.listdir():
        if i.startswith("INCAR"):
            incar = Incar.from_file(i)
            if "NCORE" not in incar:
                incar["NCORE"] = DEFAULT_NCORE
                incar.write_file(i)

    # Create SLURM script
    # slurm_script = f"""#!/bin/bash
    # #SBATCH -p {partition}
    # #SBATCH -n {ntasks}
    # #SBATCH -N 1
    # #SBATCH -o %j.log
    # #SBATCH --threads-per-core=1
    # ulimit -s unlimited
    # dos2unix POSCAR
    # singularity exec {SIF_PATH} mpirun {VASP_PATH}{vasp_exec}
    # """

    if os.path.exists("INCAR_2"):
        slurm_script = """#!/bin/bash
    #SBATCH -p {partition}
    #SBATCH -n {ntasks}
    #SBATCH -N 1
    #SBATCH -o %j.log
    #SBATCH --threads-per-core=1
    ulimit -s unlimited
    dos2unix POSCAR
    singularity exec {SIF_PATH} mpirun {VASP_PATH}{vasp_exec}
    cp INCAR_2 INCAR
    singularity exec {SIF_PATH} mpirun {VASP_PATH}{vasp_exec}
    """
    else:
        
        slurm_script = """#!/bin/bash
    #SBATCH -p {partition}
    #SBATCH -n {ntasks}
    #SBATCH -N 1
    #SBATCH -o %j.log
    #SBATCH --threads-per-core=1
    ulimit -s unlimited
    dos2unix POSCAR
    singularity exec {SIF_PATH} mpirun {VASP_PATH}{vasp_exec}
    """

    slurm_script = slurm_script.format(
        partition=partition, ntasks=ntasks, vasp_exec=vasp_exec
    )

    # Write SLURM script to file
    with open("run_vasp.sh", "w") as f:
        f.write(slurm_script)

    # Make script executable
    os.chmod("run_vasp.sh", 0o755)

    # Submit job
    try:
        result = subprocess.run(
            ["sbatch", "run_vasp.sh"], capture_output=True, text=True, check=True
        )
        print(f"Job submitted successfully: {result.stdout.strip()}")
    except subprocess.CalledProcessError as e:
        print(f"Error submitting job: {e.stderr}")
        sys.exit(1)


if __name__ == "__main__":
    run_vasp_calculation()
