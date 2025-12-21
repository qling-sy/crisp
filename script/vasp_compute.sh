#!/bin/bash
#SBATCH -p compute
#SBATCH -n 48
#SBATCH -N 1
#SBATCH -o %j.log
#SBATCH --qos=cpu
ulimit -s unlimited
env -i /opt/ohpc/pub/libs/singularity/3.4.1/bin/singularity exec /share/home/ckduan/vasp_latest.sif mpirun /opt/vasp.6.5.1/bin/$vasp_exe
if [ -f "INCAR_2" ]; then
    mv INCAR_2 INCAR
    env -i /opt/ohpc/pub/libs/singularity/3.4.1/bin/singularity exec /share/home/ckduan/vasp_latest.sif mpirun /opt/vasp.6.5.1/bin/$vasp_exe
fi