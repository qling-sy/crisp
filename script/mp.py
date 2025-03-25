#!/usr/bin/env python3

from mp_api.client import MPRester
import pandas as pd
import os
import json
from pymatgen.core.structure import Structure
import numpy as np
import argparse

# pandas display settings
pd.set_option("display.max_rows", None)

pointGroupMapping = {
    "1": "C1",
    "4": "C4",
    "2": "C2",
    "2/m": "C2h",
    "mm2": "C2v",
    "3": "C3",
    "-6": "C3h",
    "-3": "C3i",
    "3m": "C3v",
    "4/m": "C4h",
    "4mm": "C4v",
    "6": "C6",
    "6/m": "C6h",
    "6mm": "C6v",
    "-1": "Ci",
    "m": "Cs",
    "222": "D2",
    "-42m": "D2d",
    "mmm": "D2h",
    "32": "D3",
    "-3m": "D3d",
    "-6m2": "D3h",
    "422": "D4",
    "4/mmm": "D4h",
    "622": "D6",
    "6/mmm": "D6h",
    "432": "O",
    "m-3m": "Oh",
    "-4": "S4",
    "23": "T",
    "-43m": "Td",
    "m-3": "Th",
}


def countMethod(queryResultAsList):
    method = {}
    for sysInfoAsDict in queryResultAsList:
        for method in sysInfoAsDict["entries"]:
            if method not in method:
                method[method] = 0
            method[method] += 1
    return method


def dumpPoscar(sysInfoAsDict, path="."):
    structure = Structure.from_dict(sysInfoAsDict["structure"])
    poscar = structure.to(
        os.path.join(".", sysInfoAsDict["material_id"].replace("mp-", "") + f".{sysInfoAsDict['formula_pretty']}.vasp"),
        "poscar",
    )
    return poscar


def displaySysInfo(queryResultAsList, method):
    charactorList = ["ID", "Formula", "Space","Point","Energy/Atom"]
    displayDataAsList = []
    for sysInfoAsDict in queryResultAsList:
        if method not in sysInfoAsDict["entries"]:
            continue
        else:
            displayDataAsList.append(
                [
                    sysInfoAsDict["material_id"],
                    sysInfoAsDict["formula_pretty"],
                    sysInfoAsDict["symmetry"]["symbol"],
                    pointGroupMapping[sysInfoAsDict["symmetry"]["point_group"]],
                    sysInfoAsDict["entries"][method]["energy"]
                    / sysInfoAsDict["nsites"],
                ]
            )
    df = pd.DataFrame(displayDataAsList, columns=charactorList)
    df = df.sort_values(by=["Energy/Atom"])
    print(df)
    return df


def isApiKeyValid(api_key):
    try:
        with MPRester(api_key) as mpr:
            mpr.materials.search(material_ids="mp-1")
        return True
    except:
        return False


class mpDataBase:
    def __init__(self, api_key, repoDir):
        self.api_key = api_key

        # check out the index file
        # dict of chemical systems, key is the chemical system, value is the list of material ids

        if not os.path.isdir(repoDir):
            os.mkdir(repoDir)

        self.localChemSysInfo = (
            json.load(open(os.path.join(repoDir, "chemSysInfo.json")))
            if os.path.isfile(os.path.join(repoDir, "chemSysInfo.json"))
            else {}
        )

        # list of material project ids
        self.localIDList = (
            json.load(open(os.path.join(repoDir, "mpIDList.json")))
            if os.path.isfile(os.path.join(repoDir, "mpIDList.json"))
            else []
        )

    # chemSysInfo is structured as follows:
    # chemSysInfo[query]=[material_id_0,material_id_1,material_id_2,...]
    # material_id_*.json is the file that contains the data of the material

    def queryDataOnline(self, queryTarget, update=False):
        with MPRester(api_key) as mpr:
            # Get all available fields
            # available_fields = mpr.materials.available_fields
            # display(available_fields)

            # query data
            # docs = mpr.materials.search(formula="Cr2O3")

            docs = (
                mpr.materials.search(chemsys=queryTarget)
                if "-" in queryTarget
                else mpr.materials.search(formula=queryTarget)
            )

        mpIDListForQueryTarget = []
        for chemSysInfo in docs:
            sysInfoAsDict = chemSysInfo.dict()
            if update == False and sysInfoAsDict["material_id"] in self.localIDList:
                pass
            else:
                json.dump(
                    sysInfoAsDict,
                    open(
                        os.path.join(repoDir, sysInfoAsDict["material_id"] + ".json"),
                        "w",
                    ),
                )
                if sysInfoAsDict["material_id"] not in self.localIDList:
                    self.localIDList.append(sysInfoAsDict["material_id"])
            mpIDListForQueryTarget.append(sysInfoAsDict["material_id"])
        return mpIDListForQueryTarget

    def queryData(self, queryTarget, update=False):
        queryResultAsList = []
        if update == False and queryTarget in self.localChemSysInfo:
            print(f"Querying {queryTarget} from local database ...")
        else:
            print(f"Querying {queryTarget} from material project database ...")
            self.localChemSysInfo[queryTarget] = self.queryDataOnline(
                queryTarget=queryTarget, update=update
            )

        for id in self.localChemSysInfo[queryTarget]:
            queryResultAsList.append(
                json.load(open(os.path.join(repoDir, id + ".json"), "r"))
            )

        json.dump(
            self.localChemSysInfo, open(os.path.join(repoDir, "chemSysInfo.json"), "w")
        )
        json.dump(self.localIDList, open(os.path.join(repoDir, "mpIDList.json"), "w"))
        return queryResultAsList

    def query(self, queryTarget,method):
        queryResultAsList = self.queryData(queryTarget)
        for sysInfoAsDict in queryResultAsList:
            dumpPoscar(sysInfoAsDict)
        displaySysInfo(queryResultAsList, method)


if __name__ == "__main__":
    # material project api key
    api_key = "h23tbqBbyWBRqWSF4ar6yblZg1eGlEu3"
    # repoDir = "/home/duguex/mp_repo"
    repoDir = os.path.join(os.path.expanduser("~"), "backup/mp_repo")
    mpdb = mpDataBase(api_key, repoDir)
    # the method used to calculate the energy, it can be R2SCAN SCAN GGA PBESol
    parser = argparse.ArgumentParser(description=f"Query the material project database.")
    parser.add_argument("queryTarget", type=str, help="The query target.")
    parser.add_argument("-m","--method", type=str, choices=["R2SCAN", "SCAN", "GGA", "PBESol"], default="GGA", help="The method used to calculate the energy.")
    args = parser.parse_args()
    
    queryTarget = args.queryTarget
    method = args.method
    mpdb.query(queryTarget,method)


