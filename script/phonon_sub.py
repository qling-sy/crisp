import json
import os
import random

import numpy as np

import scc_lib
from poscar import Poscar

'''
run jobs, should run read_yaml first
to reduce the effect of pulay stress, the ENCUT should be increased

INCAR tags for NV- center

LHYPERFINE = .TRUE.
NGYROMAG = 307.66 1070.5
LEFG = .TRUE.
QUAD_EFG= 20.44 0
'''


def remove_wavecar(_prefix):
    for _dir in os.listdir():
        if _dir.split("_")[0] == _prefix and os.path.isdir(_dir):
            print(f"checking {_dir} ...")

            # still running? jobid and log
            # good? ' writing wavefunctions'
            if os.path.isfile(f"{_dir}/jobid") and os.path.getsize(f"{_dir}/jobid") > 0:
                with open(f"{_dir}/jobid", "r") as jobid:
                    lines = jobid.readlines()

                # by default the first job is the vasp static calculation
                jobid = lines[0].split("<")[1].split(">")[0]
                if os.path.isfile(f"{_dir}/{jobid}.log"):
                    with open(f"{_dir}/{jobid}.log", "r") as log:
                        lines = log.readlines()
                    if lines and lines[-1] and 'writing wavefunctions' in lines[-1]:
                        case = "good"
                    else:
                        case = "bad end"
                else:
                    case = "running"
            else:
                case = "not submitted"

            if case == "not submitted":
                scc_lib.linux_command(f"rm {_dir} -r")
            elif case == "bad end":
                print(f"bad end: {_dir}")
                scc_lib.linux_command(f"rm {_dir} -r")
            elif case == "good":
                # remove CHGCAR unconditionally
                for filename in ["CHG", "CHGCAR"]:
                    if os.path.isfile(f"{_dir}/{filename}"):
                        scc_lib.linux_command(f"rm {_dir}/{filename}")

                if os.path.isfile(f"{_dir}/WAVECAR"):
                    # zfs calculation finished
                    if os.path.isfile(f"{_dir}/zfs.json"):
                        scc_lib.linux_command(f"rm {_dir}/WAVECAR")
                    # zfs calculation still running
                    elif os.path.isfile(f"{_dir}/zfs_submitted"):
                        pass
                    # zfs calculation not submitted
                    else:
                        # situ_zfs
                        scc_lib.linux_command(f"cd {_dir}; "
                                              f"situ_zfs {random.choice(['ckduan', 'smallopa', 'smallopa'])} 28; "
                                              f"touch zfs_submitted"
                                              f"cd ..;")

                # zfs not calculated but WAVECAR has been removed
                # rerun needed
                # elif not os.path.isfile(f"{_dir}/zfs.json"):
                #     scc_lib.linux_command(f"cd {_dir}; "
                #                           f"rm jobid *log; "
                #                           f"0run -q {random.choice(['ckduan'])}; "
                #                           f"touch rerun"
                #                           f"cd ..;")


if __name__ == '__main__':
    C = 239.22657077980037
    json_path = "mode.json"
    mass, frequency, motion = json.load(open(json_path, "r"))
    motion = np.array(motion)
    mass = np.array(mass)
    motion_without_mass = (motion.transpose([0, 2, 1]) / np.sqrt(mass)).transpose([0, 2, 1])
    number_of_mode = len(frequency)

    ground_state_path = "CONTCAR"
    ground_state_structure = Poscar(ground_state_path)
    ground_state_structure.d2c()

    prefix = "p"
    remove_wavecar(prefix)

    for mode_index in range(number_of_mode)[3:]:

        '''
        Disk quotas for usr qif (uid 1292):
             Filesystem    used   quota   limit   grace   files   quota   limit   grace
         /home/phys/qif  776.7G   1000G   1000G       - 1284607       0       0       -
        Disk quotas for grp phys (gid 510):
             Filesystem    used   quota   limit   grace   files   quota   limit   grace
         /home/phys/qif      0k      0k      0k       -       0       0       0       -
        '''

        if float(list(filter(None, scc_lib.linux_command("lfs quota -h ~")[2].split(" ")))[1][:-1]) > 950:
            remove_wavecar(prefix)

        for factor in [1]:
            for sign in [1, -1]:
                # the motions are replaced by factors, since the motions are well normed.
                # print(frequency[mode_index], .5 * (factor * frequency[mode_index]) ** 2 * C)
                print(mode_index)
                work_path = f"{prefix}_{mode_index}_{factor * sign}"
                if work_path not in os.listdir():
                    a_motion = ground_state_structure.copy()
                    a_motion.d2c()
                    a_motion.table["position"] += motion_without_mass[mode_index] * factor * sign
                    a_motion.write(f"POSCAR_{mode_index}_{factor * sign}")
                    scc_lib.linux_command(
                        f"mkdir {work_path}; "
                        f"mv POSCAR_{mode_index}_{factor * sign} {work_path}/POSCAR; "
                        f"cp INCAR POTCAR KPOINTS WAVECAR {work_path}; "
                        f"cd {work_path}; "
                        f"0run -q {random.choice(['ckduan', 'smallopa', 'smallopa'])}; "
                        f"cd ..;")
