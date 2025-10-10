#!/bin/bash
#SBATCH -J test
#SBATCH -p compute
#SBATCH -n 48
#SBATCH -N 1
#SBATCH --time=144:00:00
#SBATCH -o %j.log
#SBATCH --qos=cpu
mpirun -np 9 python -O /mnt/shared/zfs_zx/run.py -w WAVECAR

-s 1

singularity exec /mnt/shared/vasp_latest.sif mpirun /opt/vasp.6.5.1/bin/vasp_gam


# coarse
D E (MHz)
vasp 1689.90062953 52.47390526
home 1465.08 49.19

# fine
D E (MHz)
vasp 1703.7975 61.0975
home 1467.50 56.71

# fine + grid*4 
D E (MHz)
vasp 1703.7975 61.0815
home 1467.51 56.70

# fine + ENCUT=600
D E (MHz)
vasp 1708.062 62.161
home 1467.13 57.97

442
INFO:Scalar D = 1429.42 MHz, E = -31.96 MHz
1650.53414559
31.00953664  


export OPENAI_BASE_URL="http://192.168.1.130:8080/v1"
export OPENAI_MODEL="qwen3-coder"
