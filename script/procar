#!/usr/bin/env python3

import re
import os
import sys


def linux_command(command):
    with os.popen(command, "r") as p:
        command_return = p.read()
    return command_return


def read_procar(path, kpoint=1, bandN=0, decomposed=False):
    global spd_mode
    global plabel
    global ocp

    band_pattern = re.compile(r"band\s+(\d+) # energy\s+([\d\.\-]+) # occ.\s+([\d\.\-]+)")
    spd_mode = False
    spd_begin = False
    KPOINT = False
    BAND = True
    ocp = 1
    spd_dict = {}
    current_band = {}
    band_list = []
    procar_list = []
    with open(path + "/POSCAR", "r") as f:
        lines = f.readlines()
        plabel = [
            (i, m + 1, k)
            for i, j, k in zip(
                lines[5].split(), [int(n) for n in lines[6].split()], range(len(lines[5].split()))
            )
            for m in range(j)
        ]
    with open(path + "/PROCAR", "r") as f:
        # for i in f.readlines():
        while True:
            i = f.readline()
            if not i:
                break
            # spin-updown
            if "k-points" in i:
                if band_list:
                    procar_list.append(band_list)
                    band_list = []
            # k-point
            if "weight" in i:
                KPOINT = kpoint == int(i.split()[1])
            if not KPOINT:
                continue
            # band行
            if "occ." in i:
                current_band["num"], current_band["energy"], current_band["occ"] = [
                    float(j) for j in band_pattern.search(i).groups()
                ]
                current_band["num"] = int(current_band["num"])  # By xhm
                if current_band["occ"] > 1:
                    ocp = 2
                BAND = not bandN or current_band["num"] == bandN
            if not BAND:
                continue
            # ion行
            elif " s " in i:
                if not spd_mode:
                    spd_mode = [
                        s if decomposed and s[0] in decomposed.group() else s[0]
                        for s in i.replace("x2-y2", "dx2-y2").split()
                    ]
                    spd_pattern = re.compile(
                        r"\s+".join([r"([\d\.]+)" for j in range(len(spd_mode))])
                    )
                spd_begin = True
            elif spd_begin:
                match_result = spd_pattern.search(i)
                if match_result:
                    # tot>0.01 获取主要部分
                    if float(match_result.groups()[-1]) > 0.0001:
                        for j, k in zip(spd_mode[1:-1], match_result.groups()[1:-1]):
                            # 投影>0.001 获取主要部分
                            if float(k) > 0.0001:
                                component = (
                                    (plabel[int(match_result.groups()[0]) - 1], j)
                                    if decomposed
                                    else (plabel[int(match_result.groups()[0]) - 1], j[0])
                                )
                                if not component in spd_dict:
                                    # spd_dict.append(component)
                                    spd_dict[component] = float(k)
                                else:
                                    spd_dict[component] += float(k)
                else:
                    # 当前band结束
                    spd_begin = False
                    spd_sum = {}
                    if spd_dict:
                        for j in spd_dict:
                            component = j[0][0] + "-" + str(j[1])
                            if not component in spd_sum:
                                spd_sum[component] = spd_dict[j]
                            else:
                                spd_sum[component] += spd_dict[j]
                            spd_dict[j] = round(spd_dict[j], 3)
                        for j in spd_sum:
                            spd_sum[j] = round(spd_sum[j], 3)
                    current_band["spd"] = dict(
                        sorted(spd_sum.items(), key=lambda d: d[1], reverse=True)
                    )
                    current_band["spddict"] = dict(sorted(spd_dict.items(), reverse=True))
                    spd_dict = {}
                    band_list.append(current_band)
                    current_band = {}
        procar_list.append(band_list)
    return procar_list


if __name__ == "__main__":
    if len(sys.argv) == 1:
        path = "."
        num = False
    elif len(sys.argv) == 2:
        if re.match(r"-?[0-9]+", sys.argv[1]):
            path = "."
            num = int(sys.argv[1])
        else:
            path = sys.argv[1]
            num = False
    else:
        path = sys.argv[1]
        if re.match(r"-?[0-9]+", sys.argv[2]):
            num = int(sys.argv[2])
        else:
            num = False
        num = int(sys.argv[2]) if re.match(r"-?[0-9]+", sys.argv[2]) else False
    kpoint = int(sys.argv[3]) if len(sys.argv) > 3 and re.match(r"-?[0-9]+", sys.argv[3]) else 1
    decomposed = len(sys.argv) > 2 and re.search(r"[spdf]+", "".join(sys.argv[2:]))
    procar = read_procar(path, kpoint, 0, decomposed)
    spdf = spd_mode[1:-1] if decomposed else ["s", "p", "d", "f"]
    YN = [set(), set()]
    OC = [{}.fromkeys(spdf, 0.0), {}.fromkeys(spdf, 0.0)]
    OB = [{}.fromkeys(spdf, 0.0), {}.fromkeys(spdf, 0.0)]
    if num:
        a = plabel[abs(num) - 1]
        for j in range(len(procar)):
            for i in range(len(procar[0])):
                x = {}
                for k in spdf:
                    t = procar[j][i]["spddict"].get((a, k), 0)
                    OB[j][k] += t
                    OC[j][k] += t * procar[j][i]["occ"]
                    if t > 0.01:
                        x.update({str(a[1]) + a[0] + "-" + k: t})
                        YN[j].add(i)
                if len(x) > 0:
                    x = dict(sorted(x.items(), key=lambda d: d[1], reverse=True))
                    x.update(procar[j][i]["spd"])
                    procar[j][i]["spd"] = x
            for k in spdf:
                OB[j][k] = round(OB[j][k], 1)
                OC[j][k] = round(OC[j][k], 1)

    if True or num >= 0:
        vbm = 1
        for i in range(len(procar[0])):
            if procar[0][i]["occ"] * ocp < 0.5:
                vbm = i
                break
        if len(procar) == 2:
            for i in range(len(procar[1])):
                if procar[1][i]["occ"] * ocp < 0.5:
                    cbm = i if i > vbm else vbm
                    vbm = i if i < vbm else vbm
                    break
        for i in range(len(procar[0])):
            if len(procar) == 1:
                t = procar[0][i]
                if (
                    num is int(0) or num < 0 or abs(i - vbm) < 10
                ):  # or (num<0 and i in YN[0] and t['occ'] > 0):
                    if ocp == 2:
                        occ = (
                            "  ◆  "
                            if t["occ"] >= 1.99
                            else (
                                "  ◇  "
                                if t["occ"] <= 0.01
                                else str(round(t["occ"], 3)).replace("0.", "◇.").replace("1.", "◆.")
                            )
                        )
                    else:
                        occ = (
                            "  ■  "
                            if t["occ"] >= 0.99
                            else "  □  " if t["occ"] <= 0.01 else str(round(t["occ"], 3))
                        )
                    print(
                        "E ={1:13.8f} {0:>5d} {3:5.5} {2:5} {4:.150s}".format(
                            t["num"],
                            t["energy"],
                            occ,
                            (list(t["spd"].keys()) + ["{ }"])[0],
                            str(t["spd"]).replace("'", "").replace(": ", ":"),
                        )
                    )
            elif len(procar) == 2:
                u = procar[0][i]
                d = procar[1][i]
                if (
                    num is int(0)
                    or num < 0
                    or abs(i - vbm) < 10
                    or abs(i - cbm) < 10
                    or vbm < i < cbm
                ):  # or (num<0 and i in YN[0] and u['occ'] > 0) or (num<0 and i in YN[1] and d['occ'] > 0):
                    occu = (
                        "  ▲  "
                        if u["occ"] >= 0.99
                        else (
                            "  △  "
                            if u["occ"] <= 0.01
                            else str(round(u["occ"], 3)).replace("0.", "△.")
                        )
                    )
                    occd = (
                        "  ▼  "
                        if d["occ"] >= 0.99
                        else (
                            "  ▽  "
                            if d["occ"] <= 0.01
                            else str(round(d["occ"], 3)).replace("0.", "▽.")
                        )
                    )
                    if decomposed:
                        print(
                            "E={1:13.8f} {0:>5d} {3:5.5} {2:5}  {4:60.150s}".format(
                                u["num"],
                                u["energy"],
                                occu,
                                (list(u["spd"].keys()) + ["{ }"])[0],
                                str(u["spd"]).replace("'", "").replace(": ", ":"),
                            )
                        )
                        print(
                            "E={1:13.8f} {0:>5d} {3:5.5} {2:5}  {4:60.150s}".format(
                                d["num"],
                                d["energy"],
                                occd,
                                (list(d["spd"].keys()) + ["{ }"])[0],
                                str(d["spd"]).replace("'", "").replace(": ", ":"),
                            )
                        )
                    else:
                        print(
                            "E={1:13.8f} {0:>5d} {5:5.5}{3:5}{4:5}{6:5.5} {2:13.8f} {7:60.60s} {8:.60s}".format(
                                u["num"],
                                u["energy"],
                                d["energy"],
                                occu,
                                occd,
                                (list(u["spd"].keys()) + ["{ }"])[0],
                                (list(d["spd"].keys()) + ["{ }"])[0],
                                str(u["spd"]).replace("'", "").replace(": ", ":")
                                + " -" * 60 * (i % 2),
                                str(d["spd"]).replace("'", "").replace(": ", ":"),
                            )
                        )

    if num != 0:
        print(OC)
        print(OB)
