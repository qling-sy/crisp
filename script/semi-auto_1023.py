import json
import os
import re
import shutil
import logging
import asyncio

import numpy as np
import pandas as pd
import yaml
from pymatgen.core import Composition, Structure
import argparse
from tqdm import tqdm
import time

from action import (
    showBundle,
    vaspInputCheck,
    checkJobByPath,
    submit,
    kill,
    callback,
    rerun,
    chain,
    show,
    check,
)

from complex_defect_maker import generate_complex_defects_strcutre
from pydefect.input_maker.supercell_info import SupercellInfo
from pydefect.input_maker.defect import SimpleDefect
import itertools

# setting logging
logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s %(filename)s[line:%(lineno)d] %(levelname)s %(message)s",
    datefmt="%a, %d %b %Y %H:%M:%S",
)


# 开始一个项目需要 原胞结构文件 以及掺杂的元素种类
# 原胞文件由用户提供或者通过mp数据库计算得到

mol_corr = {"Cl2": 0.614 * 2, "O2": 0.687 * 2, "F2": 0.462 * 2}

cpd_dir = "cpd"
unitcell_dir = "unitcell"
defect_dir = "defect"

def run_command(command):
    logging.info(f"Running command: {command}")
    os.system(command)


def check_vasp_status(path_list):
    statusDict = {}
    for path in tqdm(path_list):
        try:
            statusDict[path] = json.load(open(os.path.join(path, "status.json"))).get(
                "converge", None
            )
        except:
            statusDict[path] = checkJobByPath(path)
    return statusDict


def get_formula(path):
    short_path = path.split("/")[-1]
    if "_mp-" in short_path:
        formula, mpid = short_path.split("_mp-")
    elif "mol_" in short_path:
        formula = short_path.split("mol_")[1]
        mpid = None
    else:
        print(f"Unknown path: {path}")
        formula = None
        mpid = None

    return formula, mpid


def countdown():
    """
    终端倒计时 seconds 秒。
    Ctrl+C 立即终止程序；否则倒计时结束后继续。
    """
    # for left in range(seconds, 0, -1):
    #     print(
    #         f"\r Before submit calculations, there is a {left}s counting down, Ctrl+C to stop.",
    #         end="",
    #         flush=True,
    #     )
    #     time.sleep(1)

    input("Press Enter to continue.")


def dump_complex_defect_structure(complex_defect_entries, defect_path):
    complex_defect_in = {}
    for i in tqdm(complex_defect_entries):
        complex_defect, site, _distance, complex_defect_structure = i
        
        complex_defect_in[f"{complex_defect.name}.{site}"] = complex_defect.charges
        for charge in complex_defect.charges:
            name = f"{complex_defect.name}.{site}_{charge}"
            abs_path = os.path.join(defect_path, name)
            os.makedirs(abs_path, exist_ok=True)
            if os.path.isdir(abs_path) and not vaspInputCheck(abs_path):
                complex_defect_structure.to(os.path.join(abs_path, "POSCAR"))
                with open(os.path.join(abs_path, "prior_info.yaml"), "w") as f:
                    yaml.dump({"charge": charge}, f, default_flow_style=False)

    # json.dump(complex_defect_in, open(os.path.join(defect_path, "complex_defect_in.json"), "w"))
    # yaml.dump(complex_defect_in, open(os.path.join(defect_abs_path, "complex_defect_in.yaml"), "w"), default_flow_style=None)
    return complex_defect_in


def chain(tags, submitDir, defect_in):
    progress = []
    for name, valence in defect_in.items():
        # recommended_valence is the middle value of the valence range
        valence.sort()
        length = len(valence)
        chain1 = valence[: length // 2 + 1][::-1]
        chain2 = valence[length // 2 :]

        for chain in [chain1, chain2]:
            subProgress = []
            # update
            for _valence in chain:
                _submitDir = f"{submitDir}/{name}_{_valence}"
                status = "ready"
                isConverged = None
                try:
                    _statusDict = json.load(open(f"{_submitDir}/status.json"))
                    status = _statusDict["status"]
                    isConverged = _statusDict.get("converge", None)
                except:
                    pass

                subProgress.append(
                    {
                        "name": name,
                        "valence": _valence,
                        "status": status,
                        "converge": isConverged,
                        "submitDir": _submitDir,
                    }
                )

            # submit
            if len(subProgress) == 1:
                if subProgress[0]["status"] == "ready":
                    logging.info(
                        f"Submit {subProgress[0]['submitDir']} with tags {tags}"
                    )
                    submit(tags, subProgress[0]["submitDir"])
            else:
                for index, _progress in enumerate(subProgress[:-1]):
                    status = _progress["status"]
                    isConverged = _progress["converge"]
                    _submitDir = _progress["submitDir"]
                    nextStatus = subProgress[index + 1]["status"]
                    nextSubmitDir = subProgress[index + 1]["submitDir"]

                    if index == 0:
                        if status == "ready":
                            logging.info(f"Submit {_submitDir} with tags {tags}")
                            submit(tags, _submitDir)
                    if isConverged == "totally" and nextStatus == "ready":
                        os.system(f"cp {_submitDir}/CONTCAR {nextSubmitDir}/POSCAR")
                        logging.info(f"Submit {nextSubmitDir} with tags {tags}")
                        submit(tags, nextSubmitDir)

            progress += subProgress

    df = pd.DataFrame(progress)
    # print(df.iloc[:,:-1])

    total = len(progress)
    # count for status = "totally"
    callback = df[df["status"] == "CALLBACK"].shape[0]
    print(f"completed: {callback/total*100} %")


async def achain(tags, submitDir, defect_in):
    # read defect_in.yaml and get all the calculations
    # show the status of all the calculations
    # copy POSCAR to the calculation that is ready to submit
    # give the path of calculations that are ready to submit

    defect_path_list = []
    for defect in defect_in:
        for valence in defect_in[defect]:
            path = f"{defect}_{valence}"
            abs_path = os.path.join(defect_abs_path, path)
            defect_path_list.append(abs_path)

    while True:
        check()
        rerun([], "")
        vasp_status = check_vasp_status(defect_path_list)
        if set(list(vasp_status.values())) == {"totally"}:
            break
        chain(tags, submitDir, defect_in)
        await asyncio.sleep(600)



# settings
bulk_name = "ZnO"
dopant_list = ["B", "N"]
consider_interstitial = True
consider_complex_defect = True
special_potential = []  # ["Mn_pv"]
# 复合缺陷由两个孤立缺陷组成
# 描述孤立缺陷间的距离阈值
pair_distance_threshold = 3.2
unitcell_poscar_path = None


#############################
# init dirs
workdir = os.path.abspath(bulk_name)
cpd_abs_path = os.path.join(workdir, cpd_dir)
unitcell_abs_path = os.path.join(workdir, unitcell_dir)
defect_abs_path = os.path.join(workdir, defect_dir)

for path in [workdir, cpd_abs_path, unitcell_abs_path, defect_abs_path]:
    os.makedirs(path, exist_ok=True)

os.chdir(workdir)

#############################
# init vasp_tree
# 描述vasp计算目录结构的字典
# 键值对为vasp计算目录的一级目录名和二级目录名列表
# 例如{"cpd": ["ZnO_B", "ZnO_N"], "unitcell": [], "defect": []}
vasp_tree = {"cpd": [], "unitcell": [], "defect": []}

for i in os.walk(workdir):
    path = i[0]
    if not vaspInputCheck(path):
        continue
    path_split = [i for i in path.replace(workdir, "").split("/") if i]
    if path_split[0] not in ["unitcell", "defect", "cpd"]:
        print(f"unrecognized path: {path}, not in cpd, unitcell or defect.")
        continue
    elif len(path_split) > 2:
        print(f"unrecognized path: {path}, more than 2 levels.")
        continue
    else:
        vasp_tree[path_split[0]].append(path_split[1])


##################################
# cpd
have_query_mp = False

if len(vasp_tree["cpd"]) > 2:
    have_query_mp = True

intrinsic_list = list(Composition(bulk_name).as_dict().keys())

if have_query_mp == False:
    run_command(f"cd {cpd_abs_path}; pydefect_vasp mp -e {' '.join(intrinsic_list + dopant_list)} --e_above_hull 0.0005")
    have_query_mp = True

for path in os.listdir(cpd_abs_path):
    abs_path = os.path.join(workdir, "cpd", path)
    if not os.path.isdir(abs_path):
        continue
    if path in vasp_tree["cpd"]:
        continue

    formula, _ = get_formula(path)
    if formula is None:
        continue

    _element_list = list(Composition(formula).as_dict().keys())
    # only keep the cpd with intrinsic elements
    # 禁止完全由掺杂离子间形成的化合物
    if len(_element_list) == 1 or any([i in _element_list for i in intrinsic_list]):
        run_command(
            f'cd "{abs_path}"; vise vs -x pbesol -k 2 --options set_hubbard_u True -uis NSW 50 {("--potcar " + " ".join(special_potential)) if special_potential else ""}'
        )
        print(f"Add cpd {path} to vasp_tree")
        vasp_tree["cpd"].append(path)


target_composition = Composition(bulk_name)

for path in vasp_tree["cpd"]:
    composition = Composition(get_formula(path)[0])
    if composition == target_composition:
        unitcell_poscar_path = path
        break

if unitcell_poscar_path == None:
    print(f"Cannot find cpd with formula {bulk_name} in the cpd dir.")
    exit()

unitcell_poscar_path = os.path.join(cpd_abs_path, unitcell_poscar_path)
print(f"Current unitcell_poscar_path is {unitcell_poscar_path}.")
countdown()

for path in vasp_tree["cpd"][:]:
    abs_path = os.path.join(cpd_abs_path, path)
    if not os.path.isfile(f"{abs_path}/status.json"):
        # run_command(f'cd "{path}"; touch "remove [status.json] to reset"; future.py vasp')

        if "(" in path or ")" in path:
            shutil.move(
                abs_path,
                os.path.join(
                    cpd_abs_path, path.replace("(", "_l_").replace(")", "_r_")
                ),
            )
            abs_path = os.path.join(
                cpd_abs_path, path.replace("(", "_l_").replace(")", "_r_")
            )
            vasp_tree["cpd"].append(path.replace("(", "_l_").replace(")", "_r_"))
            vasp_tree["cpd"].remove(path)

        submit(["vasp"], abs_path)


vasp_status = check_vasp_status(
    [os.path.join(cpd_abs_path, path) for path in vasp_tree["cpd"]]
)

# post-processing
# async

if set(list(vasp_status.values())) == {"totally"}:
    for path in vasp_tree["cpd"][:]:
        if "_l_" in path or "_r_" in path:
            shutil.move(
                os.path.join(cpd_abs_path, path),
                os.path.join(
                    cpd_abs_path, path.replace("_l_", "(").replace("_r_", ")")
                ),
            )
            vasp_tree["cpd"].append(path.replace("_l_", "(").replace("_r_", ")"))
            vasp_tree["cpd"].remove(path)
    # for path in to_be_calculated:
    #     if path not in os.listdir("/mnt/shared/cpd_repo"):
    #         # run_command(f"mv '{path}' /mnt/shared/cpd_repo; ln -s '/mnt/shared/cpd_repo/{path}' .")
    #         # shutil.move(path, f"/mnt/shared/cpd_repo/{path}")
    #         # os.symlink(f"/mnt/shared/cpd_repo/{path}", path)
    #         shutil.copytree(path, f"/mnt/shared/cpd_repo/{path}")

    # 生成composition_energies.yaml
    # if not os.path.isfile("composition_energies.yaml"):
    if not os.path.isfile(os.path.join(cpd_abs_path, "target_vertices.yaml")):
        dir_string = " ".join(vasp_tree["cpd"])
        dir_string = dir_string.replace("(", "\(").replace(")", "\)")
        run_command(f"cd {cpd_abs_path}; pydefect_vasp mce -d {dir_string}")

        # 双原子气体能量修正
        composition_energies = yaml.safe_load(
            open(os.path.join(cpd_abs_path, "composition_energies.yaml"), "r")
        )

        for formula in mol_corr:
            if formula in composition_energies:
                composition_energies[formula]["energy"] += mol_corr[formula]

        with open(os.path.join(cpd_abs_path, "composition_energies.yaml"), "w") as f:
            yaml.dump(composition_energies, f, default_flow_style=None)

    # create `relative_energies.yaml` and `standard_energies.yaml`
    if not os.path.isfile(os.path.join(cpd_abs_path, "target_vertices.yaml")):
        # if not os.path.isfile("relative_energies.yaml") or not os.path.isfile("standard_energies.yaml"):
        run_command(f"cd {cpd_abs_path}; pydefect sre")

    # 生成端点
    if not os.path.isfile(os.path.join(cpd_abs_path, "target_vertices.yaml")):
        relative_energies = yaml.safe_load(
            open(os.path.join(cpd_abs_path, "relative_energies.yaml"), "r")
        )
        # 调节不稳定化合物能量

        for composition_string in relative_energies:
            composition = Composition(composition_string)
            if composition == target_composition:
                break
        else:
            raise

        origin_energy = relative_energies[composition_string]
        current_energy = origin_energy
        run_command(f'cd {cpd_abs_path}; pydefect cv -t "{composition_string}"')
        while not os.path.isfile(os.path.join(cpd_abs_path, "chem_pot_diag.json")):
            current_energy -= 0.01
            relative_energies[composition_string] = current_energy
            with open(os.path.join(cpd_abs_path, "relative_energies.yaml"), "w") as f:
                yaml.dump(relative_energies, f, default_flow_style=None)
            run_command(f'cd {cpd_abs_path}; pydefect cv -t "{composition_string}"')
        if current_energy != origin_energy:
            print(
                f"Energy of {composition_string} is adjusted from {origin_energy} to {current_energy}."
            )

        run_command(f"cd {cpd_abs_path}; pydefect pc")



#############################
# unitcell
if not os.path.isdir(os.path.join(unitcell_abs_path, "structure_opt")):
    shutil.copytree(
        unitcell_poscar_path, os.path.join(unitcell_abs_path, "structure_opt")
    )

vise_dict_for_unitcell = {
    "band": "vise vs -x pbesol -t band",
    "dos": "vise vs -x pbesol -t dos -k 2 -uis LVTOT True LAECHG True KPAR 1",
    "dielectric": "vise vs -x pbesol -t dielectric_dfpt -k 2",
}

for task in vise_dict_for_unitcell:
    vise_dict_for_unitcell[
        task
    ] += f' --options set_hubbard_u True {("--potcar " + " ".join(special_potential)) if special_potential else ""}'

# shutil.copy("structure_opt/CONTCAR", "structure_opt/POSCAR")
shutil.copy(
    os.path.join(unitcell_abs_path, "structure_opt/CONTCAR"),
    os.path.join(unitcell_abs_path, "structure_opt/POSCAR"),
)


for path in ["band", "dos", "dielectric"]:
    os.makedirs(os.path.join(unitcell_abs_path, path), exist_ok=True)
    if not vaspInputCheck(os.path.join(unitcell_abs_path, path)):
        shutil.copy(
            os.path.join(unitcell_abs_path, "structure_opt/POSCAR"),
            os.path.join(unitcell_abs_path, path, "POSCAR"),
        )
        # shutil.copy("structure_opt/prior_info.yaml", os.path.join(unitcell_abs_path, f"{path}/prior_info.yaml"))
        run_command(
            f"cd {os.path.join(unitcell_abs_path, path)}; {vise_dict_for_unitcell[path]}"
        )

print("Submit unitcell VASP jobs.")
countdown()

for path in ["band", "dos", "dielectric"]:
    if not os.path.isfile(os.path.join(unitcell_abs_path, path, "status.json")):
        # run_command(f"cd {path}; touch 'remove [status.json] to reset'; future.py vasp")
        submit(["vasp"], os.path.join(unitcell_abs_path, path))
# shutil.copy("dos/POSCAR", "structure_opt/POSCAR")

vasp_status = check_vasp_status(
    [os.path.join(unitcell_abs_path, path) for path in ["band", "dos", "dielectric"]]
)

# async
if set(list(vasp_status.values())) == {"totally"}:
    if not os.path.isfile(os.path.join(unitcell_abs_path, "unitcell.yaml")):
        run_command(f"cd {os.path.join(unitcell_abs_path, 'band')}; vise pb")
        run_command(f"cd {os.path.join(unitcell_abs_path, 'dos')}; vise pd")
        run_command(f"cd {os.path.join(unitcell_abs_path, 'dielectric')}; vise pdf")
        run_command(
            f"cd {os.path.join(unitcell_abs_path, 'dos')}; pydefect_vasp le -v AECCAR0 AECCAR1 AECCAR2 -i all_electron_charge"
        )
        run_command(
            f"cd {unitcell_abs_path}; pydefect_vasp u -vb band/vasprun.xml -ob band/OUTCAR -odc dielectric/OUTCAR -odi dielectric/OUTCAR -n '{bulk_name}'"
        )


# for interstitial
dos_extrema_path = os.path.join(
    unitcell_abs_path, "dos", "volumetric_data_local_extrema.json"
)
# for vertex plot
chem_pot_path = os.path.join(cpd_abs_path, "target_vertices.yaml")

###################################
# defect
if not os.path.isfile(os.path.join(defect_abs_path, "supercell_info.json")):
    run_command(
        f"cd {defect_abs_path}; pydefect s -p {unitcell_abs_path}/structure_opt/POSCAR --max_atoms 400"
    )

print(
    f"Current supercell is in {defect_abs_path}, replace the POSCAR if you want another structure."
)
countdown()

# interstitial
run_command(f"pydefect_print {dos_extrema_path}")

supercell_info = SupercellInfo.from_dict(
    json.load(open(os.path.join(defect_abs_path, "supercell_info.json")))
)

if supercell_info.interstitials == []:
    run_command(
        f"cd {defect_abs_path}; pydefect_util ai --local_extrema {dos_extrema_path} -i {' '.join(map(str, range(1, len(dos_extrema['extrema_points'])+1))) if consider_interstitial else '1'}"
    )

if not os.path.isfile(os.path.join(defect_abs_path, "defect_in.yaml")):
    if dopant_list:
        run_command(f"cd {defect_abs_path}; pydefect ds -d {' '.join(dopant_list)}")
    else:
        run_command(f"cd {defect_abs_path}; pydefect ds")

# single defects
defect_in = yaml.safe_load(open(os.path.join(defect_abs_path, "defect_in.yaml")))
for key, value in defect_in.items():
    if len(value) == 1:
        defect_in[key] = [value[0] - 1, value[0], value[0] + 1]

yaml.dump(
    defect_in,
    open(os.path.join(defect_abs_path, "defect_in.yaml"), "w"),
    default_flow_style=None,
)

defect_in = yaml.safe_load(open(os.path.join(defect_abs_path, "defect_in.yaml")))

print("Create single defect computation.")
countdown(10)
run_command(f"cd {defect_abs_path}; pydefect_vasp de")

single_defect_list = []
for k, v in defect_in.items():
    single_defect_list.append(SimpleDefect(*k.split("_"), v))

pairs = list(itertools.combinations_with_replacement(single_defect_list, 2))

print(f"Total {len(pairs)} pairs of pair defects.")


if consider_complex_defect and not os.path.isfile(
    os.path.join(defect_abs_path, "complex_defect_in.yaml")
):
    # complex defect set
    complex_defect_entries = generate_complex_defects_strcutre(
        supercell_info, dopant_list, pair_distance_threshold, pairs
    )
    # dump structure
    dump_complex_defect_structure(complex_defect_entries, defect_abs_path)

complex_defect_in = dump_complex_defect_structure(complex_defect_entries, defect_abs_path)

yaml.dump(
    complex_defect_in,
    open(os.path.join(defect_abs_path, "complex_defect_in.yaml"), "w"),
    default_flow_style=None,
)

complex_defect_in = yaml.safe_load(
    open(os.path.join(defect_abs_path, "complex_defect_in.yaml"))
)

defect_in.update(complex_defect_in)

path = "perfect"
abs_path = os.path.join(defect_abs_path, path)
if os.path.isdir(abs_path) and not vaspInputCheck(abs_path):
    run_command(
        f"cd {abs_path}; vise vs -x pbesol -t defect -k 0.1 --options set_hubbard_u True -uis NSW 50 SIGMA 0.02 LORBIT 11 {('--potcar ' + ' '.join(special_potential)) if special_potential else ''}"
    )

for defect in tqdm(defect_in):
    for valence in defect_in[defect]:
        path = f"{defect}_{valence}"
        abs_path = os.path.join(defect_abs_path, path)
        if os.path.isdir(abs_path):
            if not vaspInputCheck(abs_path):
                run_command(
                    f"cd {abs_path}; vise vs -x pbesol -t defect -k 0.1 --options set_hubbard_u True -uis NSW 50 SIGMA 0.02 LORBIT 11 {('--potcar ' + ' '.join(special_potential)) if special_potential else ''}"
                )
            # defect_entry.json
            if not os.path.isfile(os.path.join(abs_path, "defect_entry.json")):
                run_command(
                    f"pydefect_vasp_util de -d {abs_path} -p {defect_abs_path}/perfect/POSCAR -n {defect}"
                )
        else:
            print(f"Path {abs_path} missing, please check.")


print("Submit defect calculations.")

countdown()

if not os.path.isfile(f"{defect_abs_path}/perfect/status.json"):
    submit(["vasp"], f"{defect_abs_path}/perfect")


await achain(["vasp"], defect_abs_path, defect_in)


defect_path_list = []
for defect in defect_in:
    for valence in defect_in[defect]:
        path = f"{defect}_{valence}"
        abs_path = os.path.join(defect_abs_path, path)
        defect_path_list.append(abs_path)


short_defect_path_list = " ".join([path.split("/")[-1] for path in defect_path_list])


if not os.path.isfile(os.path.join(defect_abs_path, "energy_AA.pdf")):
    vasp_status = check_vasp_status(defect_path_list)
    if set(list(vasp_status.values())) == {"totally"}:
        run_command(
            f"cd {defect_abs_path}; pydefect_vasp cr -d {short_defect_path_list} perfect"
        )
        run_command(
            f"cd {defect_abs_path}; pydefect efnv -d {short_defect_path_list} -pcr perfect/calc_results.json -u {unitcell_abs_path}/unitcell.yaml"
        )
        run_command(f"cd {defect_abs_path}; pydefect dsi -d {short_defect_path_list}")
        run_command(
            f"cd {defect_abs_path}; pydefect_util dvf -d {short_defect_path_list}"
        )
        run_command(f"cd {defect_abs_path}; pydefect_vasp pbes -d perfect")
        run_command(
            f"cd {defect_abs_path}; pydefect_vasp beoi -d {short_defect_path_list} -pbes perfect/perfect_band_edge_state.json"
        )
        run_command(
            f"cd {defect_abs_path}; pydefect bes -d {short_defect_path_list} -pbes perfect/perfect_band_edge_state.json"
        )
        run_command(
            f"cd {defect_abs_path}; pydefect dei -d {short_defect_path_list} -pcr perfect/calc_results.json -u {unitcell_abs_path}/unitcell.yaml -s {cpd_abs_path}/standard_energies.yaml"
        )
        run_command(
            f"cd {defect_abs_path}; pydefect des -d {short_defect_path_list} -u {unitcell_abs_path}/unitcell.yaml -pbes perfect/perfect_band_edge_state.json -t {cpd_abs_path}/target_vertices.yaml"
        )
        run_command(
            f"cd {defect_abs_path}; pydefect cs -d {short_defect_path_list} -pcr perfect/calc_results.json"
        )

    yaml.safe_load(open(chem_pot_path, "r"))
    if os.path.isfile(chem_pot_path):
        target_vertices = list(yaml.safe_load(open(chem_pot_path, "r")).keys())[1:]
        for vertex in target_vertices:
            # run_command(f"cd {defect_abs_path}; pydefect pe -d defect_energy_summary.json -l {vertex} --no_label_line --no_add_charges")
            run_command(
                f"cd {defect_abs_path}; pydefect pe -d defect_energy_summary.json --allow_shallow -l {vertex}"
            )
