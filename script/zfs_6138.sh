#!/bin/bash
#SBATCH -p 6138
#SBATCH -n 40
#SBATCH -N 1
#SBATCH -o %j.log
#SBATCH --threads-per-core=1
ulimit -s unlimited
dos2unix POSCAR
singularity exec /mnt/shared/vasp_latest.sif mpirun /opt/vasp.6.5.1/bin/$vasp_exe
if [ -f "INCAR_2" ]; then
    cp INCAR_2 INCAR
    singularity exec /mnt/shared/vasp_latest.sif mpirun /opt/vasp.6.5.1/bin/$vasp_exe
fi