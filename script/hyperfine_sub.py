'''
NCORE = 4
GGA = PE
ENCUT = 400
ISMEAR = 0
SIGMA = 0.05
ISPIN = 2
NELECT = 2046
NUPDOWN = 2
NSW = 0
ALGO=F
ISYM=-1
EDIFF = 1E-6
NELM = 50
LREAL=Auto
LHYPERFINE = .TRUE.
NGYROMAG = 307.66 1000*1070.5
LEFG = .TRUE.
QUAD_EFG= 20.44 0
'''

import poscar
import numpy as np
import random
import scc_lib
import os

# run jobs, should run read_yaml first
grd = poscar.poscar("POSCAR")
amp = 0.01
work_dir = "a111"
for delta in np.linspace(-amp, amp, 21):
    pos = poscar.poscar(grd)
    pos.lattice[0][0] *= (1 + delta)
    pos.lattice[1][1] *= (1 + delta)
    pos.lattice[2][2] *= (1 + delta)
    pos.write(f"poscar_{delta}")
    scc_lib.linux_command(
        f"mkdir {work_dir}/s{delta}; "
        f"mv poscar_{delta} {work_dir}/s{delta}/POSCAR; "
        f"cp INCAR POTCAR KPOINTS WAVECAR {work_dir}/s{delta};"
        f"cd {work_dir}/s{delta}; "
        f"0run;"
        f"cd ../..;")

work_dir = "a110"
for delta in np.linspace(-amp, amp, 21):
    pos = poscar.poscar(grd)
    pos.lattice[0][0] *= (1 + delta)
    pos.lattice[1][1] *= (1 + delta)
    pos.write(f"poscar_{delta}")
    scc_lib.linux_command(
        f"mkdir {work_dir}/s{delta}; "
        f"mv poscar_{delta} {work_dir}/s{delta}/POSCAR; "
        f"cp INCAR POTCAR KPOINTS WAVECAR {work_dir}/s{delta};"
        f"cd {work_dir}/s{delta}; "
        f"0run;"
        f"cd ../..;")

work_dir = "a100"
for delta in np.linspace(-amp, amp, 21):
    pos = poscar.poscar(grd)
    pos.lattice[0][0] *= (1 + delta)
    pos.write(f"poscar_{delta}")
    scc_lib.linux_command(
        f"mkdir {work_dir}/s{delta}; "
        f"mv poscar_{delta} {work_dir}/s{delta}/POSCAR; "
        f"cp INCAR POTCAR KPOINTS WAVECAR {work_dir}/s{delta};"
        f"cd {work_dir}/s{delta}; "
        f"0run;"
        f"cd ../..;")

work_dir = "cross_x+xy"
for delta in np.linspace(-amp, amp, 21):
    pos = poscar.poscar(grd)
    pos.lattice[0][0] *= (1 + delta)
    pos.lattice[0][1] = delta * pos.lattice[0][0]
    pos.write(f"poscar_{delta}")
    scc_lib.linux_command(
        f"mkdir {work_dir}/s{delta}; "
        f"mv poscar_{delta} {work_dir}/s{delta}/POSCAR; "
        f"cp INCAR POTCAR KPOINTS WAVECAR {work_dir}/s{delta};"
        f"cd {work_dir}/s{delta}; "
        f"0run;"
        f"cd ../..;")

work_dir = "cross_x-xy"
for delta in np.linspace(-amp, amp, 21):
    pos = poscar.poscar(grd)
    pos.lattice[0][0] *= (1 + delta)
    pos.lattice[0][1] = -delta * pos.lattice[0][0]
    pos.write(f"poscar_{delta}")
    scc_lib.linux_command(
        f"mkdir {work_dir}/s{delta}; "
        f"mv poscar_{delta} {work_dir}/s{delta}/POSCAR; "
        f"cp INCAR POTCAR KPOINTS WAVECAR {work_dir}/s{delta};"
        f"cd {work_dir}/s{delta}; "
        f"0run;"
        f"cd ../..;")

work_dir = "cross_z+xy"
for delta in np.linspace(-amp, amp, 21):
    pos = poscar.poscar(grd)
    pos.lattice[2][2] *= (1 + delta)
    pos.lattice[0][1] = delta * pos.lattice[0][0]
    pos.write(f"poscar_{delta}")
    scc_lib.linux_command(
        f"mkdir {work_dir}/s{delta}; "
        f"mv poscar_{delta} {work_dir}/s{delta}/POSCAR; "
        f"cp INCAR POTCAR KPOINTS WAVECAR {work_dir}/s{delta};"
        f"cd {work_dir}/s{delta}; "
        f"0run;"
        f"cd ../..;")

work_dir = "cross_z-xy"
for delta in np.linspace(-amp, amp, 21):
    pos = poscar.poscar(grd)
    pos.lattice[2][2] *= (1 + delta)
    pos.lattice[0][1] = -delta * pos.lattice[0][0]
    pos.write(f"poscar_{delta}")
    scc_lib.linux_command(
        f"mkdir {work_dir}/s{delta}; "
        f"mv poscar_{delta} {work_dir}/s{delta}/POSCAR; "
        f"cp INCAR POTCAR KPOINTS WAVECAR {work_dir}/s{delta};"
        f"cd {work_dir}/s{delta}; "
        f"0run;"
        f"cd ../..;")

# for dir in os.listdir():
#     if dir[0] == 'p' and os.path.isdir(dir):
#         # 1. jobid
#         # 2. '.log'
#         # 3. ' writing wavefunctions'
#         if os.path.isfile(f"{dir}/jobid"):
#             with open(f"{dir}/jobid", "r") as jobid:
#                 lines = jobid.readlines()
#             jobid = lines[-1].split("<")[1].split(">")[0]
#             if os.path.isfile(f"{dir}/{jobid}.log"):
#                 with open(f"{dir}/{jobid}.log", "r") as log:
#                     lines = log.readlines()
#                 if lines and lines[-1] and 'writing wavefunctions' in lines[-1]:
#                     case = "good"
#                 else:
#                     case = "bad end"
#             else:
#                 case = "no log"
#         else:
#             case = "no jobid"
#
#         if case in ["bad end", "no jobid"]:
#             scc_lib.linux_command(f"rm {dir} -r")
#
# for nmode in range(2000)[3:]:
#     if float([i for i in scc_lib.linux_command("lfs quota -h ~")[2].split(" ") if i][1].split("G")[0]) > 960:
#         # if float(scc_lib.linux_command("du -sh")[0].split("G")[0]) > 150:
#         for dir in os.listdir():
#             if os.path.isdir(dir) and len(os.listdir(dir)) == 19:
#                 # 4598164.log DOSCAR IBZKPT jobid
#                 # OSZICAR PCDAT POTCAR vasprun.xml
#                 # CONTCAR EIGENVAL INCAR KPOINTS
#                 # OUTCAR POSCAR REPORT XDATCAR
#                 # WAVECAR CHG CHGCAR
#                 scc_lib.linux_command(f"rm {dir}/WAVECAR {dir}/CHG*")
#
#     mode_sub(nmode, 0.25, "p")


# def mode_sub(*args):
#     # run jobs, should run read_yaml first
#     nmode, displacement, name = args
#     pos = poscar.poscar(ground)
#     pos.position = modewom[nmode]
#     for j in [-1, 1]:
#         if f"{name}{nmode}_{displacement * j}" not in os.listdir():
#             (ground + pos * (j * displacement)).write(f"z{nmode}_{displacement * j}")
#             scc_lib.linux_command(
#                 f"mkdir {name}{nmode}_{displacement * j}; "
#                 f"mv z{nmode}_{displacement * j} {name}{nmode}_{displacement * j}/POSCAR; "
#                 f"cp INCAR POTCAR KPOINTS WAVECAR {name}{nmode}_{displacement * j};"
#                 f"cd {name}{nmode}_rtyui{displacement * j}; "
#                 f"0run -q {random.choice(['smallopa', 'smallopa', 'smallib'])};"
#                 f"cd ..;")
#     return None
#
#
# def expand_sub(lattice):
#     # run jobs, should run read_yaml first
#     pos = poscar.poscar(ground)
#     pos.c2d()
#     pos.lattice = pos.lattice / pos.lattice[0][0] * (lattice / 100 + 10) / 3 * 4
#     if f"z{lattice}" not in os.listdir():
#         pos.write(f"z{lattice}")
#         scc_lib.linux_command(
#             f"mkdir s{lattice}; "
#             f"mv z{lattice} s{lattice}/POSCAR; "
#             f"cp INCAR POTCAR KPOINTS WAVECAR s{lattice};"
#             f"cd s{lattice}; "
#             f"0run -q {random.choice(['smallopa'])};"
#             f"cd ..;")
#     return None
#
#
# def random_sub(displacement, label):
#     # run jobs, should run read_yaml first
#     if f"r{displacement}_{label}" not in os.listdir():
#         scc_lib.linux_command(f"mkdir r{displacement}_{label}; ")
#         ground.random_distort(displacement).write(f"r{displacement}_{label}/POSCAR")
#         scc_lib.linux_command(f"cp INCAR POTCAR KPOINTS WAVECAR r{displacement}_{label};"
#                               f"cd r{displacement}_{label}; "
#                               f"0run -q {random.choice(['smallopa'])};"
#                               f"cd ..;")
#     return None
#
#     elif pat == 4:
#         for i in range(5):
#             random_sub(0.1, i)
#             random_sub(0.05, i)
#             random_sub(0.01, i)


# for nmode in set(sum(dominant_term_dict.values(), [])):
#     for displacement in [0.02, 0.04, 0.06, 0.07, 0.08, 0.1, 0.12, 0.14, 0.16, 0.18, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6,
#                      0.7, 0.8, 0.9, 1]:
#         # number_of_phonon_for_specfic_mode=1 / (np.exp(freq[nmode] / (K * 300)) - 1)
#         # mode_sub(nmode, np.sqrt(2 * (number_of_phonon_for_specfic_mode + 0.5) / freq[nmode] / C))
#         mode_sub(nmode, displacement)
# lattice_list = [round(10.7+i*0.002,3) for i in range(25)]
# lattice_list = [70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82]

# lattice_list = [70, 70.5, 71, 71.5, 72, 72.5, 73, 73.5, 74, 74.5, 75, 75.5, 76, 76.5, 77, 77.5, 78]
# for i in lattice_list:
#     expand_sub(i)

#     ground = poscar.poscar(r"D:\OneDrive\10.20\POSCAR").d2c()
#     if pat == 8:
#         # 分解随机位移测试
#
#         ground_c2d = ground.c2d()
#         energy0 = get_energy("d0_0")
#         # omega 就是声子能量
#         # print(sum(freq) / 2)
#
#         for j in [0.01, 0.05, 0.1]:
#             for i in range(5):
#                 path = f"r{j}_{i}"
#                 rp = poscar.poscar()
#                 rp.read(path + "/CONTCAR")
#                 distort = (rp - ground_c2d)
#                 distort.d2c()
#                 energy = 0
#                 # 包含了虚频模
#                 # for nmode in range(len(mode)):
#                 # 未包含虚频模
#                 for nmode in range(len(mode))[3:]:
#                     proj_on_specific_mode = sum(
#                         [distort.position[natom].dot(mode[nmode][natom]) * np.sqrt(mass[natom]) for natom in
#                          range(len(mass))])
#                     # print(nmode, proj_on_specific_mode ** 2)
#                     energy += (proj_on_specific_mode * freq[nmode]) ** 2
#                 energy *= C / 2
#                 print(energy, get_energy(path) - energy0)
