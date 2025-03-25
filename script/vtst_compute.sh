#!/bin/bash
#SBATCH -p compute
#SBATCH -n 48
#SBATCH -N 1
#SBATCH -o %j.log
#SBATCH --qos=cpu
ulimit -s unlimited
source /share/softwares/intel_oneAPI/setvars.sh
mpirun /share/softwares/vasp/vasp.6.3.0-sol-vtst/vasp.6.3.0_gam-sol-vtst
