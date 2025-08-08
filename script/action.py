from misc import color, dumpStatus
from tqdm import tqdm
import json
import os
import pandas as pd
import time
import uuid
import yaml
from jobQuery import findJob, getJsonPathList, rcTmpPath, hotPath, donePath
from pymatgen.io.vasp import Vasprun, Incar, Kpoints
import logging
import asyncio

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

pd.set_option("display.max_rows", None)
pd.options.display.float_format = "{:.2f}".format

# define the tags
actionList = ["submit", "kill", "callback", "rerun", "chain"]
# optional
appList = ["vasp"]
partitionList = ["compute", "6138",]
# large: normally, a job will be submitted without copying large files to the compute node.
# This tag will promise to copy all the files to the compute node.
miscList = ["large"]


def vaspInputCheck(tarPath):
    # tarPath have INCAR, POSCAR, POTCAR, KPOINTS
    if all(os.path.exists(f"{tarPath}/{i}") for i in ["INCAR", "POTCAR", "KPOINTS"]):
        return True
    else:
        return False

def determine_vasp_executable(incar_file="INCAR", kpoints_file="KPOINTS"):
    """
    根据 INCAR 和 KPOINTS 文件内容确定使用的 VASP 可执行文件。

    Args:
        incar_file (str): INCAR 文件路径，默认为 "INCAR"。
        kpoints_file (str): KPOINTS 文件路径，默认为 "KPOINTS"。

    Returns:
        str: 推荐的 VASP 可执行文件名称（vasp_gam、vasp_std 或 vasp_ncl）。
    """

    if not os.path.exists(incar_file) or not os.path.exists(kpoints_file):
        raise FileNotFoundError("INCAR or KPOINTS file not found.")
    
    # 读取 INCAR 和 KPOINTS 文件
    incar = Incar.from_file(incar_file)
    kpoints = Kpoints.from_file(kpoints_file)
    if incar.get("LNONCOLLINEAR", False) or incar.get("LSORBIT", False):
        vasp_exec = "ncl"
    elif kpoints.style.name == "Gamma" and kpoints.kpts == [(1,1,1)] and kpoints.kpts_shift == (0, 0, 0):
        vasp_exec = "gam"
    else:
        vasp_exec = "std"
    
    if incar.get("IMAGES", 0) > 0:
        vasp_type = "vtst"
    elif incar.get("LDMATRIX", False):
        vasp_type = "zfs"
    else:
        vasp_type = "normal"
    
    return vasp_exec, vasp_type

def classifyTags(tags, path="."):
    app = []
    action = "submit"
    partition = ""
    misc = []
    unknownTags = []

    # if there are duplicate tags for app, partition, and misc, only the last one will be taken
    # for tag in tags:
    #     if tag in appList:
    #         app = tag
    #     elif tag in actionList:
    #         action = tag
    #     elif tag in partitionList:
    #         partition = tag
    #     elif tag in miscList:
    #         misc.append(tag)
    #     else:
    #         unknownTags.append(tag)
    # 遍历所有标签并进行分类
    for tag in tags:
        match tag:
            case _ if tag in appList:
                app.append(tag)
            case _ if tag in actionList:
                action = tag
            case _ if tag in partitionList:
                partition = tag
            case _ if tag in miscList:
                misc.append(tag)
            case _:
                unknownTags.append(tag)
    
    if "vasp" in app:
        try:
            vasp_exec, vasp_type = determine_vasp_executable(f"{path}/INCAR", f"{path}/KPOINTS")
            app.append(vasp_exec)
            app.append(vasp_type)
        except FileNotFoundError as e:
            print(e)

    # print the tags
    print(f"{'Application:':<15} {color.green}{', '.join(app) if app else 'None'}{color.reset}")
    print(f"{'Action:':<15} {color.green}{action}{color.reset}")
    print(f"{'Partition:':<15} {color.green}{partition if partition else 'None'}{color.reset}")
    print(f"{'Miscellaneous:':<15} {color.green}{', '.join(misc) if misc else 'None'}{color.reset}")
    print(f"{'Unknown Tags:':<15} {color.green}{', '.join(unknownTags) if unknownTags else 'None'}{color.reset}")

    if unknownTags:
        print(f"Unknown tags {color.red}{', '.join(unknownTags)}{color.reset} are taken as uuid.")

    return {
        "app": app,
        "action": action,
        "partition": partition,
        "misc": misc,
        "unknown": unknownTags,
    }



# self.saveJson(f"{self.workdir}/partitionStatus.json", partitionStatusAsDict)
# def showPartition():
#     if os.path.exists(f"{rcTmpPath}/partitionStatus.json"):
#         print(10 * "=" + " Partition Status " + 10 * "=")
#         partitionStatus = json.load(open(f"{rcTmpPath}/partitionStatus.json"))
#         df = pd.DataFrame(partitionStatus)
#         # cluster partition busyness
#         # 2690v2 p100 test 99
#         df.columns = ["cluster", "partition", "busyness"]
#         print(df)


def showJob(uuid):
    jsonPathList = getJsonPathList(hotPath) + getJsonPathList(donePath)
    for jsonPath in jsonPathList:
        jsonName = os.path.basename(jsonPath)
        if jsonName.startswith(uuid):
            jobInfo = json.load(open(jsonPath))
            print(10 * "=" + " Job Info " + 10 * "=")
            for key, value in jobInfo.items():
                print(f"{key:<15} {color.red}{value}{color.reset}")
            break


# def removeJob(jsonPath):
#     jobInfo = json.load(open(jsonPath))
#     jobName = os.path.basename(jsonPath)
#     print(f"Remove job {color.red}{jobName}{color.reset} in {color.red}{jobInfo['submitDir']}{color.reset}?")
#     # This will kill the job, remove both remote and local files, and remove the json file
#     input("Press any key to continue. ")
#     killJob(jsonPath)
#     # os.system(f"rm -r {jobInfo['submitDir']}")
#     # os.remove(jsonPath)
#     print("Done.")


# def removeAll(tarPath):
#     # check path
#     assert os.path.exists(tarPath), f"{tarPath} not exists."
#     fullSourcePath = os.path.abspath(tarPath)
#     jsonPathList = getJsonPathList(hotPath) + getJsonPathList(donePath)
#     for jsonPath in jsonPathList:
#         jobInfo = json.load(open(jsonPath))
#         if jobInfo["submitDir"].startswith(fullSourcePath):
#             removeJob(jsonPath)


# def moveJob(jsonPath, tarPath):
#     jobInfo = json.load(open(jsonPath))
#     jobName = os.path.basename(jsonPath)
#     fullTarPath = os.path.abspath(tarPath)
#     print(
#         f"Move job {color.red}{jobName}{color.reset} from {color.red}{jobInfo['submitDir']}{color.reset} to {color.red}{fullTarPath}{color.reset}?"
#     )
#     input("Press any key to continue. ")
#     os.system(f"mv {jobInfo['submitDir']} {fullTarPath}")
#     jobInfo["submitDir"] = fullTarPath
#     json.dump(jobInfo, open(jsonPath, "w"), indent=4)
#     print("Done.")


# def moveAll(sourcePath, tarPath):
#     # check paths
#     assert os.path.exists(sourcePath), f"{sourcePath} not exists."
#     # mkdir tarPath
#     if os.path.exists(tarPath):
#         print(f"{tarPath} already exists.")
#         if input("Overwrite? [y/n]") == "y":
#             os.system(f"rm -r {tarPath}")
#         else:
#             return
#     fullSourcePath = os.path.abspath(sourcePath)
#     jsonPathList = getJsonPathList(hotPath) + getJsonPathList(donePath)
#     for jsonPath in jsonPathList:
#         jobInfo = json.load(open(jsonPath))
#         if jobInfo["submitDir"].startswith(fullSourcePath):
#             _tarPath = jobInfo["submitDir"].replace(fullSourcePath, tarPath)
#             moveJob(jsonPath, _tarPath)


def getOutofDateJob():
    # jsonPathList = getJsonPathList(hotPath) + getJsonPathList(donePath)
    jsonPathList = getJsonPathList(hotPath)
    submitDir_JsonMapping = {}
    outOfDate = []
    for jsonPath in tqdm(jsonPathList):
        try:
            jobInfo = json.load(open(jsonPath))
            if jobInfo["status"] != "KILL":
                if jobInfo["submitDir"] in submitDir_JsonMapping:
                    # take the latest job for each submitDir
                    if jobInfo["submitTime"] > submitDir_JsonMapping[jobInfo["submitDir"]]["submitTime"]:
                        outOfDate.append(submitDir_JsonMapping[jobInfo["submitDir"]]["jsonPath"])
                        submitDir_JsonMapping[jobInfo["submitDir"]].update({"jsonPath": jsonPath, "submitTime": jobInfo["submitTime"]})
                    else:
                        outOfDate.append(jsonPath)
                else:
                    submitDir_JsonMapping[jobInfo["submitDir"]] = {
                        "jsonPath": jsonPath,
                        "submitTime": jobInfo["submitTime"],
                    }
        except Exception as e:
            print(f"Error in {jsonPath}")
            print(e)
            continue

    if outOfDate:
        for jsonPath in outOfDate:
            print(f"{color.red}{jsonPath}{color.reset}")
        print("One job in each directory. Leave the latest one and kill others?")
        # input("Press any key to continue. ")
        for jsonPath in tqdm(outOfDate):
            # tqdm.write(f"Removing {jsonPath}")
            killJob(jsonPath)
            # os.remove(jsonPath)
        return []
    else:
        return []


def checkJobByPath(submitDir):
    isConverged = "to be determined"
    if not os.path.exists(submitDir):
        isConverged = "lost 作业路径丢失"
    else:
        if os.path.exists(os.path.join(submitDir, "vasprun.xml")):
            vasp_run_path = os.path.join(submitDir, "vasprun.xml")           
        elif os.path.exists(os.path.join(submitDir, "01", "vasprun.xml")):
            vasp_run_path = os.path.join(submitDir, "01", "vasprun.xml")
        else:
            isConverged = "miss 未找到vasprun.xml"
    
    if isConverged == "to be determined":
        try:
            vasprun = Vasprun(vasp_run_path)
            converged = vasprun.converged
            converged_electronic = vasprun.converged_electronic
            # converged_ionic = vasprun.converged_ionic
            if converged:
                isConverged = "totally"
            elif converged_electronic:
                isConverged = "partly 离子步未收敛"
            else:
                isConverged = "notabit 电子步未收敛"
        except Exception as e:
            logging.error(f"{e} in {submitDir}")
            isConverged = "failed 未知错误"
    return isConverged


def checkJobByJson(jsonPath):
    jobInfo = json.load(open(jsonPath))
    if "converge" in jobInfo:
        return jobInfo["converge"]
    isConverged = checkJobByPath(jobInfo["submitDir"])
    jobInfo.update({"converge": isConverged})
    json.dump(jobInfo, open(jsonPath, "w"), indent=4)
    dumpStatus(jobInfo["submitDir"], {"converge": jobInfo["converge"]})
    return isConverged


def check():
    outOfDate = getOutofDateJob()
    jsonPathList = getJsonPathList(donePath)
    classifiedJob = {}

    for jsonPath in tqdm(jsonPathList):
        try:
            isConverged = checkJobByJson(jsonPath)
            if isConverged not in classifiedJob:
                classifiedJob[isConverged] = []
            classifiedJob[isConverged].append(jsonPath)
        except Exception as e:
            print(f"Error in {jsonPath}")
            print(e)
            continue

    classifiedJob.pop("totally", None)

    if outOfDate:
        classifiedJob["outOfDate 重复/过时计算"] = outOfDate
        for reason in classifiedJob:
            if reason == "outOfDate 重复/过时计算":
                continue
            else:
                classifiedJob[reason] = list(set(classifiedJob[reason]) - set(outOfDate))

    if any(classifiedJob.values()):
        print(10 * "=" + " Manual Check Required " + 10 * "=")

    for reason in classifiedJob:
        print(f"{reason}:")
        for jsonPath in classifiedJob[reason]:
            print(f"{color.red}{jsonPath}{color.reset}")

    json.dump(classifiedJob, open(f"{rcTmpPath}/jsonPathClassified.json", "w"), indent=4)


def showBundle():
    statusDict = {}
    for path in tqdm(os.listdir()):
        tqdm.write(f"Checking {path}")
        if os.path.isdir(path) and vaspInputCheck(path):
            if os.path.exists(f"{path}/status.json"):
                _statusDict = json.load(open(f"{path}/status.json"))
                if "converge" in _statusDict:
                    isConverged = _statusDict["converge"]
                elif _statusDict["status"] == "CALLBACK":
                    isConverged = checkJobByPath(path)
                    dumpStatus(path, {"converge": isConverged})
                else:
                    isConverged = "to be determined"
            else:
                isConverged = checkJobByPath(path)
                # job not submitted also trigger miss
                if isConverged != "miss 未找到vasprun.xml":
                    dumpStatus(path, {"status": "CALLBACK", "converge": isConverged})

            if isConverged not in statusDict:
                statusDict[isConverged] = []
            statusDict[isConverged].append(path)

    displayDict = {}
    for key in statusDict:
        for value in statusDict[key]:
            displayDict[value] = key
    df = pd.DataFrame(displayDict.items(), columns=["submitDir", "converge"])
    print(df)
    total = df.shape[0]
    # count for status = "totally"
    totally = df[df["converge"] == "totally"].shape[0]
    if total:
        print(f"completed: {totally/total*100} %")

    return statusDict


def show():
    check()
    classifiedJob = json.load(open(f"{rcTmpPath}/jsonPathClassified.json"))
    jsonPathList = getJsonPathList(hotPath) + sum(classifiedJob.values(), [])
    jobInfoList = []
    for jsonPath in tqdm(jsonPathList):
        jobInfo = json.load(open(jsonPath))
        jobInfo.update({"uuid": os.path.basename(jsonPath).split("-")[0]})
        jobInfo.update({"submitDir": "/".join(jobInfo["submitDir"].split("/")[-3:])[:30]})

        for key in ["submitTime", "updateTime"]:
            if key in jobInfo:
                jobInfo[key] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(jobInfo[key]))
        jobInfoList.append(jobInfo)

    if jobInfoList:
        print(10 * "=" + " Job Status " + 10 * "=")
        df = pd.DataFrame(jobInfoList).sort_values(by="status", ascending=False)
        columns = [
            "uuid",
            "submitDir",
            "submitTime",
            "updateTime",
            "jobID",
            "runServerName",
            "partition",
            "status",
            "converge",
        ]
        df = df[[c for c in columns if c in df.columns]]
        print(df)
    return jobInfoList


def killJob(jsonPath):
    jobInfo = json.load(open(jsonPath))
    jobName = os.path.basename(jsonPath)
    # change status
    # cancel job
    # remove remote dir
    # remove json file
    if jobInfo["status"] in ["KILL", "CALLBACK"]:
        return

    print(f"Kill job {color.red}{jobName}{color.reset} in {color.red}{jobInfo['submitDir']}{color.reset}?")
    # input("Press any key to continue. ")
    jobInfo["status"] = "KILL"
    json.dump(jobInfo, open(jsonPath, "w"), indent=4)
    dumpStatus(jobInfo["submitDir"], {"status": jobInfo["status"]})
    print("Done.")


def kill(tags, submitDir):
    tagDict = classifyTags(tags, submitDir)
    # kill jobs by change its status to "KILL"
    # find the job by uuid or path first
    jsonInHotPath = getJsonPathList(hotPath)

    jsonPathList = []
    if tagDict["unknown"] != []:
        for uuid in tagDict["unknown"]:
            jsonPathList += findJob(jsonInHotPath, uuid=uuid)
    else:
        print("No uuid is provided. Using current directory.")
        jsonPathList += findJob(jsonInHotPath, submitDir)

    for jsonPath in jsonPathList:
        killJob(jsonPath)


def callbackJob(jsonPath):
    jobInfo = json.load(open(jsonPath))
    jobName = os.path.basename(jsonPath)

    if jobInfo["status"] != "CALLBACK":
        print(f"Job {color.red}{jobName}{color.reset} is not finished yet.")
        return

    print(
        f"Call back job {color.red}{jobName}{color.reset} in {color.red}{jobInfo['submitDir']}{color.reset} from {color.red}{jobInfo['runServerName']}:{jobInfo['runDir']}{color.reset}?"
    )
    # input("Press any key to continue. ")

    jobInfo["status"] = "DONE"
    if "large" not in jobInfo["tags"]:
        jobInfo["tags"].append("large")
    jobInfo.pop("converge", None)
    json.dump(jobInfo, open(jsonPath, "w"), indent=4)
    dumpStatus(jobInfo["submitDir"], {"status": jobInfo["status"]})
    os.system(f"mv {os.path.join(donePath,jobName)} {os.path.join(hotPath,jobName)}")
    print("The callback rquest is already sent. It can take minutes for transferring files.")


def callback(tags, submitDir):
    tagDict = classifyTags(tags, submitDir)
    jsonPathList = []
    jsonInDonePath = getJsonPathList(donePath)
    if tagDict["unknown"] != []:
        for uuid in tagDict["unknown"]:
            jsonPathList += findJob(jsonInDonePath, uuid=uuid)
    else:
        print("No uuid is provided. Dealing job in the current directory.")
        jsonPathList += findJob(jsonInDonePath, submitDir)

    for jsonPath in jsonPathList:
        callbackJob(jsonPath)


def rerunJob(jsonPath):
    jobInfo = json.load(open(jsonPath))
    jobName = os.path.basename(jsonPath)

    if jobInfo["status"] != "CALLBACK":
        print(f"Job {color.red}{jobName}{color.reset} is not finished yet.")
        return

    print(f"Rerun job {color.red}{jobName}{color.reset} in {color.red}{jobInfo['submitDir']}{color.reset}?")
    # input("Press any key to continue. ")

    jobInfo["status"] = "SUBMIT"
    jobInfo["submitTime"] = time.time()
    rerunTimes = jobInfo["tags"].count("rerun")
    if rerunTimes > 0:
        logging.warning(f"{jobName} in {jobInfo['submitDir']} has been rerun for {jobInfo['tags'].count('rerun')} times.")
    jobInfo["tags"].append("rerun")
    for i in ["runServerName", "partition", "runDir", "jobID", "converge"]:
        jobInfo.pop(i, None)

    # CONTCAR exists and not empty, then copy it to POSCAR
    if os.path.exists(f"{jobInfo['submitDir']}/CONTCAR") and os.path.getsize(f"{jobInfo['submitDir']}/CONTCAR") > 0:
        os.system(f"cp '{jobInfo['submitDir']}/CONTCAR' '{jobInfo['submitDir']}/POSCAR'")

    json.dump(jobInfo, open(jsonPath, "w"), indent=4)
    dumpStatus(jobInfo["submitDir"], {"status": jobInfo["status"], "converge": "to be determined"})
    os.system(f"mv {os.path.join(donePath,jobName)} {os.path.join(hotPath,jobName)}")
    print("Done.")


def rerun(tags, submitDir):
    tagDict = classifyTags(tags, submitDir)
    jsonPathList = []
    jsonInDonePath = getJsonPathList(donePath)
    if tagDict["unknown"] != []:
        for uuid in tagDict["unknown"]:
            jsonPathList += findJob(jsonInDonePath, uuid=uuid)

    elif os.path.exists(f"{rcTmpPath}/jsonPathClassified.json"):
        print("Updating job status ...")
        jsonPathClassified = json.load(open(f"{rcTmpPath}/jsonPathClassified.json"))
        # for reason in ["failed 未知错误", "partly 离子步未收敛", "miss 未找到vasprun.xml"]:
        for reason in ["partly 离子步未收敛"]:
            if reason in jsonPathClassified:
                jsonPathList += jsonPathClassified[reason]
    else:
        jsonPathList += findJob(jsonInDonePath, submitDir)

    logging.info(f"Domain of rerun: {jsonPathList}")
    for jsonPath in jsonPathList:
        rerunJob(jsonPath)

def submit(tags, submitDir):
    tagDict = classifyTags(tags, submitDir)
    jobInfo = {
        "submitDir": submitDir,
        "status": "SUBMIT",
        "app": tagDict["app"],
        "submitTime": time.time(),
        "tags": [],
    }
    
    # 将tagDict中的值作为tag列表加入到jobInfo中
    for value in tagDict.values():
        if value:
            if type(value) == list:
                jobInfo["tags"] += value
            else:
                jobInfo["tags"].append(value)

    if tagDict["partition"] != "":
        jobInfo["partition"] = tagDict["partition"]

    if not vaspInputCheck(submitDir):
        print(f"{submitDir} fails vaspInputCheck.")
        if os.path.exists(f"{submitDir}/POSCAR"):
            os.system(f"cd {submitDir}; vise vs -t defect -x pbesol --options set_hubbard_u True -k 0.1 -uis NSW 50")
            print("POSAR is found. Try to deploy with vise.")

    id = uuid.uuid4()
    # print(f"{'Application:':<15} {color.green}{', '.join(app) if app else 'None'}{color.reset}")
    # print(f"{'Action:':<15} {color.green}{action}{color.reset}")
    # print(f"{'Partition:':<15} {color.green}{partition if partition else 'None'}{color.reset}")
    # print(f"{'Miscellaneous:':<15} {color.green}{', '.join(misc) if misc else 'None'}{color.reset}")
    # print(f"{'Unknown Tags:':<15} {color.green}{', '.join(unknownTags) if unknownTags else 'None'}{color.reset}")
    # print(f"Job {color.red}{id}{color.reset} in {color.red}{submitDir}{color.reset} is submitted.")
    print(f"{'Submit Dir:':<15} {color.red}{submitDir}{color.reset}")
    print(f"{'Job ID:':<15} {color.red}{id}{color.reset}")
    json.dump(jobInfo, open(f"{hotPath}/{id}.json", "w"), indent=4)
    dumpStatus(jobInfo["submitDir"], {"status": jobInfo["status"]})


async def chain(tags, submitDir):
    # read defect_in.yaml and get all the calculations
    # show the status of all the calculations
    # copy POSCAR to the calculation that is ready to submit
    # give the path of calculations that are ready to submit

    assert os.path.exists("defect_in.yaml"), "defect_in.yaml does not exist."
    defect_in = yaml.safe_load(open("defect_in.yaml", "r"))

    # input("Here is an long time loop. Press any key to continue. ")

    showBundle()
    progress = []
    for name, valence in defect_in.items():
        # recommended_valence is the middle value of the valence range
        valence.sort()
        length = len(valence)
        chain1 = valence[: length // 2 + 1][::-1]
        chain2 = valence[length // 2 :]

        for c in [chain1, chain2]:
            subProgress = []
            # update
            for v in c:
                _submitDir = f"{submitDir}/{name}_{v}"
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
                        "valence": v,
                        "status": status,
                        "converge": isConverged,
                        "submitDir": _submitDir,
                    }
                )

            # submit
            if len(subProgress) == 1:
                if subProgress[0]["status"] == "ready":
                    logging.info(f"Submit {subProgress[0]['submitDir']} with tags {tags}")
                    submit(tags, subProgress[0]["submitDir"])
            else:
                for i, p in enumerate(subProgress[:-1]):
                    status = p["status"]
                    isConverged = p["converge"]
                    _submitDir = p["submitDir"]
                    nextStatus = subProgress[i + 1]["status"]
                    nextSubmitDir = subProgress[i + 1]["submitDir"]

                    if i == 0:
                        if status == "ready":
                            logging.info(f"Submit {_submitDir} with tags {tags}")
                            submit(tags, _submitDir)
                    if isConverged == "totally" and nextStatus == "ready":
                        os.system(f"cp {_submitDir}/CONTCAR {nextSubmitDir}/POSCAR")
                        logging.info(f"Submit {nextSubmitDir} with tags {tags}")
                        submit(tags, nextSubmitDir)

            progress += subProgress

    df = pd.DataFrame(progress)
    print(df)

    total = df.shape[0]
    # count for status = "totally"
    callback = df[df["status"] == "CALLBACK"].shape[0]
    print(f"completed: {callback/total*100} %")
    await asyncio.sleep(10)
