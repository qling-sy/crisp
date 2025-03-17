#!/bin/bash
#SBATCH -p compute
#SBATCH -n 48
#SBATCH -N 1
#SBATCH -o %j.log
#SBATCH --qos=cpu
ulimit -s unlimited
source /share/softwares/intel_oneAPI/setvars.sh
[[ -s CONTCAR ]] && [[ CONTCAR -nt POSCAR ]] && mv POSCAR POSCAR.old && cp CONTCAR POSCAR
dos2unix POSCAR
mpirun /share/home/ckduan/VASPlib/vasp.6.4.2/bin/$vasp_exe