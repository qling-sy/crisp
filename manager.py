import paramiko
import pyotp
from issh import SSHClient_auth_interactive
import json
import os
import time
import re
import asyncio
import uuid
import numpy as np

import pandas as pd
from pymatgen.io.vasp import Incar
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

statusMapping = {
    "PD": "PEND",
    "R": "RUN",
    "S": "SUSPEND",
    "UNKWN": "KILL",
    "RH": "KILL",
}

statusMapping = {
    "PD": "PEND",
    "R": "RUN",
    "S": "SUSPEND",
    "UNKWN": "KILL",
    "RH": "KILL",
}

partitionMapping = {
    "6138_caf": "6138",
    "6138_cat": "6138",
    "6138_ck": "6138",
    "6138_ql": "6138",
    "6138_test": "6138",
}


def renamePartition(partition):
    return partitionMapping.get(partition, partition)


def renameStatus(status):
    return statusMapping.get(status, status)


# partition name that have job limit
err_white_list = [
    "rm:",
    "dos2unix:",
    "ls:",
    "mkdir:",
    "md5sum:",
    "sbatch: error:",
    "No unfinished job found",
]

rootDir = "D:/github/crisp/"
partitionPath = rootDir + "partition"
loginPath = rootDir + "login"
scriptPath = rootDir + "script"


# better display output of interactive command
def reform_ANSI(ansi):
    ansi_escape = re.compile(r"/x1B(?:[@-Z/\-_]|\[[0-?]*[ -/]*[@-~])")
    return ansi_escape.sub("", ansi)


def getResponseInteractive(shellInteractive, command):
    shellInteractive.send(command + "\n")
    # there are delay in response, so we need to wait for a while
    for loop in range(60):
        time.sleep(1)
        if shellInteractive.recv_ready():
            break
    else:
        warning(f"No response from {command} in interactive shell")
        return None

    count = 0
    # wait until the response is finished
    while True:
        if shellInteractive.recv_ready():
            response = reform_ANSI(shellInteractive.recv(1024).decode(errors="ignore"))
            count = 0
        elif count > 10 + loop * 3:
            break
        else:
            count += 1
        time.sleep(1)
    return response


def echoStyle(serverName, message):
    return f"[{serverName}] {message}"


def info(message):
    logging.info(message)


def warning(message):
    logging.warning(message)


def try3TimesWrapper(func):
    def wrapper(*args, **kwargs):
        while True:
            _return = func(*args, **kwargs)
            # if the function failed, return False !!
            if _return != False:
                break
            else:
                time.sleep(20)
        return _return

    return wrapper


def time_str_to_minutes(time_str):
    if "-" in time_str:
        day, time_str = time_str.split("-")
        day = int(day)
    else:
        day = 0
    time_int = list(map(int, time_str.split(":")))
    if len(time_int) == 3:
        hours, minutes, seconds = time_int
    elif len(time_int) == 2:
        minutes, seconds = time_int
        hours = 0
    else:
        print(f"Unknown time format: {time_str}")
    return day * 24 * 60 + hours * 60 + minutes + seconds / 60


class server:
    # with python env mp_api pymatgen numpy pandas
    def __init__(self, jsonPath):
        self.hostInfo = json.load(open(jsonPath))

        info(
            echoStyle(
                self.hostInfo["name"],
                f"Successfully load hostInfo from {jsonPath}:\n{self.hostInfo}",
            )
        )

        # load all partition info
        self.partitionInfo = {}
        for jsonPath in os.listdir(partitionPath):
            if not jsonPath.endswith(".json"):
                continue
            partitionName = os.path.basename(jsonPath).split(".")[0]
            self.partitionInfo[partitionName] = json.load(
                open(f"{partitionPath}/{jsonPath}")
            )

        info(
            echoStyle(
                self.hostInfo["name"],
                f"Successfully load partitionInfo from {partitionPath}:\n{self.partitionInfo}",
            )
        )

    def __str__(self):
        return self.hostInfo["name"]

    def __repr__(self):
        return self.hostInfo["name"]

    def isActive(self):
        return (
            hasattr(self, "client")
            and self.client.get_transport()
            and self.client.get_transport().is_active()
        )

    def login(self):
        is_login = False
        if self.isActive():
            is_login = True
        else:
            try:
                self.client = SSHClient_auth_interactive()
                self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                self.client.connect(
                    self.hostInfo["ip"],
                    port=self.hostInfo["port"],
                    username=self.hostInfo["username"],
                    password=self.hostInfo["password"],
                    otp=(
                        None if self.hostInfo["totp_secret"] == None else self.totpNow()
                    ),
                )
                is_login = True

            except Exception as e:
                warning(
                    echoStyle(
                        self.hostInfo["name"],
                        f"Log in failed:\n{e}",
                    )
                )
        return is_login

    def pushFile(self, file, path):
        is_push = False
        self.login()
        sftp = self.client.open_sftp()
        try:
            sftp.put(file, f"{path}/{os.path.basename(file)}")
            is_push = True
        except Exception as e:
            warning(
                echoStyle(
                    self.hostInfo["name"],
                    f"Push {file} failed:\n{e}",
                )
            )
        sftp.close()
        return is_push

    def syncScript(self):
        # make sure the workdir exists
        self.getCommandResponse(f"mkdir -p {self.hostInfo['workdir']}")
        self.getCommandResponse(f"mkdir -p {self.hostInfo['workdir']}/jobs")
        # make sure the done directory exists
        self.getCommandResponse(f"mkdir -p {self.hostInfo['workdir']}/jobs/done")
        # copy scripts to workdir
        for path in os.listdir(scriptPath):
            if os.path.isdir(f"{scriptPath}/{path}"):
                continue
            self.pushFile(f"{scriptPath}/{path}", self.hostInfo["workdir"])
            self.getCommandResponse(f"dos2unix {self.hostInfo['workdir']}/{path}")
            self.getCommandResponse(f"chmod +x {self.hostInfo['workdir']}/{path}")
        # add workdir to PATH
        self.getCommandResponse(
            f"grep {self.hostInfo['workdir']} ~/.bashrc || echo 'export PATH=$PATH:{self.hostInfo['workdir']}' >> ~/.bashrc"
        )

    def totpNow(self):
        return pyotp.TOTP(self.hostInfo["totp_secret"]).now()

    @try3TimesWrapper
    def getCommandResponse(self, command):
        self.login()
        try:
            stdin, stdout, stderr = self.client.exec_command(command)
            stdout = stdout.read().decode().strip()
            stderr = stderr.read().decode().strip()
            if stderr != "" and not any([err in stderr for err in err_white_list]):
                warning(
                    echoStyle(
                        self.hostInfo["name"],
                        f"{command} failed:\n{stderr}",
                    )
                )
            return stdout, stderr
        except Exception as e:
            warning(
                echoStyle(
                    self.hostInfo["name"],
                    f"Bizarre! Run {command} failed:\n{e}",
                )
            )
            return False

    def interactiveAuthorizeForRemoteCommand(self, runServer, command):
        self.login()
        shellInteractive = self.client.invoke_shell()
        # clear the buffer
        while shellInteractive.recv_ready():
            shellInteractive.recv(1024)
        response = getResponseInteractive(shellInteractive, command)

        for _ in range(2):
            if "Password" in response or "password" in response:
                response = getResponseInteractive(
                    shellInteractive, runServer.hostInfo["password"] + "\n"
                )
            elif "Verification code" in response or "verification code" in response:
                response = getResponseInteractive(
                    shellInteractive, runServer.totpNow() + "\n"
                )
        shellInteractive.close()

    def rsync(self, srcPath, tarServer, tarPath, limited=True):
        if self.hostInfo["name"] == tarServer.hostInfo["name"]:
            return True

        srcDir = srcPath.rsplit("/", 1)[0]
        if (
            self.getCommandResponse(f'ls "{srcDir}"')[1] != ""
            or tarServer.getCommandResponse(f'ls "{tarPath}"')[1] != ""
        ):
            return False

        port = tarServer.hostInfo["port"]
        username = tarServer.hostInfo["username"]
        ip = tarServer.hostInfo["ip"]
        command = f"rsync {'--max-size=100m' if limited else ''} -au -e 'ssh -p {port}' {srcPath} {username}@{ip}:{tarPath}; "
        command = (
            command.replace("(", r"\(")
            .replace(")", r"\)")
            .replace("[", r"\[")
            .replace("]", r"\]")
        )

        info(echoStyle(self.hostInfo["name"], command))

        try:
            self.interactiveAuthorizeForRemoteCommand(tarServer, command)
            success = True
        except Exception as e:
            warning(
                echoStyle(
                    self.hostInfo["name"],
                    f"rsync {tarServer.hostInfo['name']}:{tarPath} failed:\n{e}",
                )
            )
            success = False

        return success

    def getJson(self, path):
        stdout, stderr = self.getCommandResponse(f"cat '{path}'")
        if stderr != "":
            return {}
        return json.loads(stdout)

    def saveJson(self, path, data):
        self.getCommandResponse(f"echo '{json.dumps(data, indent=4)}' > '{path}'")

    def getHotJobList(self):
        stdout, stderr = self.getCommandResponse(f"ls {self.hostInfo['workdir']}/jobs")
        return [i for i in stdout.split() if i.endswith(".json")]

    def getHotJobAsDict(self, jobName):
        return self.getJson(f"{self.hostInfo['workdir']}/jobs/{jobName}")

    def saveHotJobAsJson(self, JobInfo, jobName):
        self.saveJson(f"{self.hostInfo['workdir']}/jobs/{jobName}", JobInfo)

    def getJobStatusFromQueue(self):
        lines = self.getCommandResponse(self.hostInfo["query"])[0].strip().split("\n")
        group_lines = np.array([i.strip().split() for i in lines]).T
        tidy_lines = {}
        for i in group_lines:
            tidy_lines[str(i[0])] = i[1:].tolist()
        tidy_lines["NODES"] = np.array(list(map(int, tidy_lines["NODES"])))
        tidy_lines["TIME"] = np.array(
            list(map(time_str_to_minutes, tidy_lines["TIME"]))
        )
        tidy_lines["ST"] = list(map(renameStatus, tidy_lines["ST"]))
        tidy_lines["PARTITION"] = list(map(renamePartition, tidy_lines["PARTITION"]))
        df = pd.DataFrame(tidy_lines)
        df.columns = [
            "jobID",
            "partition",
            "NAME",
            "USER",
            "status",
            "TIME",
            "NODES",
            "NODELIST",
        ]
        return df
        # if not self.hostInfo["resource_manager"]:
        #     return []
        # else:
        #     jobStatus = []
        #     lines = (
        #         self.getCommandResponse(self.hostInfo["query"])[0]
        #         .strip()
        #         .split("\n")[1:]
        #     )
        #     # if self.hostInfo["resource_manager"] == "slurm":
        #     # JOBID PARTITION     NAME     USER ST       TIME  NODES NODELIST(REASON)
        #     # 109039   compute  PBE_2Mn    bcpan PD       0:00      3 (QOSMaxCpuPerUserLimit)
        #     # 104438   compute      MOF     xjwu  R 7-11:29:00      1 c23
        #     # 109038   compute  PBE_2Mn    bcpan  R      32:31      3 c[03-05]
        #     for line in lines:
        #         parts = line.split()
        #         jobID = parts[0]
        #         status = parts[4]
        #         partition = parts[1]
        #         status = statusMapping.get(status, status)
        #         jobStatus.append(
        #             {
        #                 "jobID": jobID,
        #                 "status": status,
        #                 "partition": partition,
        #             }
        #         )

        # elif self.hostInfo["resource_manager"] == "lsf":
        #     # JOBID    USER    STAT  QUEUE      FROM_HOST   EXEC_HOST   JOB_NAME   SUBMIT_TIME
        #     # 5538103  ckduan2 UNKWN smallib    tc4600v3    24*node37   * vasp_gam May  3 02:04
        #     # 5538106  ckduan2 RUN   smallib    tc4600v3    24*node274  * vasp_gam May  3 02:11
        #     # 5538105  ckduan2 PEND  smallopa   tc4600v3                * vasp_gam May  3 02:09
        #     for line in lines:
        #         parts = line.split()
        #         if len(parts) < 3:
        #             continue
        #         jobID = parts[0]
        #         status = parts[2]
        #         partition = parts[3]
        #         status = statusMapping.get(status, status)
        #         jobStatus.append(
        #             {
        #                 "jobID": jobID,
        #                 "status": status,
        #                 "partition": partition,
        #             }
        #         )
        # return jobStatus

    def getJobStatusFromJson(self):
        hotJobList = self.getHotJobList()
        jobStatus = []
        for jobName in hotJobList:
            jobInfo = self.getHotJobAsDict(jobName)
            jobStatus.append(jobInfo)
        return jobStatus

    def getJobStatusFromQueueGlobally(self, serverDict):
        jobStatusGlobally = []
        for serverName in serverDict:
            server_obj = serverDict[serverName]
            jobStatusGlobally.append(server_obj.getJobStatusFromQueue())
        return pd.concat(jobStatusGlobally)

    def getJobStatusFromJsonGlobally(self, serverDict):
        jobStatusGlobally = []
        for serverName in serverDict:
            server_obj = serverDict[serverName]
            jobStatusGlobally += server_obj.getJobStatusFromJson()
        return jobStatusGlobally

    def getPartitionStatusGlobal(self, serverDict):
        jobStatusFromQueue = self.getJobStatusFromQueueGlobally(serverDict)
        jobStatusFromJson = self.getJobStatusFromJsonGlobally(serverDict)

        for job in jobStatusFromJson:
            partition = job.get("partition", None)
            jobID = job.get("jobID", uuid.uuid4())
            status = job.get("status", None)

            match = jobStatusFromQueue[
                (jobStatusFromQueue["jobID"] == jobID)
                & (jobStatusFromQueue["partition"] == partition)
            ]

            if match.empty:
                # jobID	partition	NAME	USER	status	TIME	NODES	NODELIST
                jobStatusFromQueue = pd.concat(
                    [
                        jobStatusFromQueue,
                        pd.DataFrame(
                            {
                                "jobID": jobID,
                                "partition": partition,
                                "NAME": None,
                                "USER": None,
                                "status": status,
                                "TIME": 0,
                                "NODES": 1,
                                "NODELIST": None,
                            },
                            index=[0],
                        ),
                    ]
                )

        info(jobStatusFromQueue)

        partitionStatusGlobal = []

        for partition in self.partitionInfo:
            _df = jobStatusFromQueue[(jobStatusFromQueue["partition"] == partition)]
            is_r = _df["status"] == "RUN"
            is_pd = _df["status"] == "PEND"
            is_not_r = _df["status"].isin(["PEND", "SUBMITTED", "SUBMIT"])
            weighted_pd_count = (is_pd * _df["NODES"]).sum()
            weighted_r_count = (is_r * _df["NODES"]).sum()
            weighted_not_r_count = (is_not_r * _df["NODES"]).sum()

            if weighted_pd_count != 0:
                weighted_pd_count = weighted_not_r_count

            est_time = (
                _df["NODES"].dot(_df["TIME"])
                * 2
                * weighted_pd_count
                / (weighted_r_count + 0.01) ** 2
            )

            partitionStatusGlobal.append(
                {
                    "severName": self.partitionInfo[partition]["host"],
                    "partition": partition,
                    "busy": est_time,
                }
            )

        df = pd.DataFrame(partitionStatusGlobal)

        # sort by busy
        df.sort_values(by="busy", inplace=True)
        info(df)

        # # jobStatusFromJson = {(job["jobID"], job["partition"]): job["status"] for job in self.getJobStatusFromJsonGlobally(serverDict)}
        # jobStatusFromJson = {}
        # for job in self.getJobStatusFromJsonGlobally(serverDict):
        #     partition = job.get("partition", None)
        #     if partition == None:
        #         continue
        #     jobID = job.get("jobID", uuid.uuid4())
        #     jobStatusFromJson[(jobID, partition)] = job["status"]

        # jobStatusFromQueue = {
        #     (job["jobID"], job["partition"]): job["status"]
        #     for job in self.getJobStatusFromQueueGlobally(serverDict)
        # }
        # jobStatusFromJson.update(jobStatusFromQueue)
        # info(jobStatusFromJson)
        # partitionStatusCount = {}
        # for job in jobStatusFromJson:
        #     jobID, partition = job
        #     if partition not in partitionStatusCount:
        #         partitionStatusCount[partition] = {}
        #     if jobStatusFromJson[job] not in partitionStatusCount[partition]:
        #         partitionStatusCount[partition][jobStatusFromJson[job]] = 0
        #     partitionStatusCount[partition][jobStatusFromJson[job]] += 1

        # partitionStatusGlobal = []
        # for partition in self.partitionInfo:
        #     if partition not in partitionStatusCount:
        #         busy = 0
        #     else:
        #         NR = partitionStatusCount[partition].get("RUN", 0)
        #         NP = partitionStatusCount[partition].get("PEND", 0)
        #         NS = partitionStatusCount[partition].get("SUBMIT", 0)
        #         NS2 = partitionStatusCount[partition].get("SUBMITTED", 0)
        #         busy = (NP + NS + NS2) / (NR + 0.3)

        #     busy += self.partitionInfo[partition]["bias"]
        #     partitionStatusGlobal.append(
        #         {
        #             "severName": self.partitionInfo[partition]["host"],
        #             "partition": partition,
        #             "busy": busy,
        #         }
        #     )
        # df = pd.DataFrame(partitionStatusGlobal)

        # # sort by busy
        # df.sort_values(by="busy", inplace=True)
        # info(df)

        return df

    def getRecommendClusterAndPartition(self, serverDict, jobInfo):
        # 获取队列繁忙程度

        df = self.getPartitionStatusGlobal(serverDict)

        # 而且该队列有响应的应用程序
        if "zfs" in jobInfo["tags"]:
            vasp_type = "zfs"
        elif "vtst" in jobInfo["tags"]:
            vasp_type = "vtst"
        else:
            vasp_type = "normal"

        for i in range(len(df)):
            # 有提交权限 有队列 有可执行文件
            if (
                df.iloc[i]["severName"] in self.hostInfo["slave"]
                and df.iloc[i]["partition"] in self.partitionInfo
                and "vasp" in self.partitionInfo[df.iloc[i]["partition"]]
                and vasp_type in self.partitionInfo[df.iloc[i]["partition"]]["vasp"]
            ):
                serverName = df.iloc[i]["severName"]
                partition = df.iloc[i]["partition"]
                break
        else:
            warning(
                echoStyle(
                    self.hostInfo["name"],
                    f"Cannot found a suitable partition for {jobInfo}",
                )
            )
            serverName = None
            partition = None

        return serverName, partition

    def runAppRemote(self, jobInfo, serverDict):
        runServer = serverDict[jobInfo["runServerName"]]
        if self.hostInfo["name"] != jobInfo["runServerName"]:
            runServer.getCommandResponse(f"mkdir {jobInfo['runDir']}")
            # 不同计算任务的需要进行传输的文件
            # if "large" in jobInfo["tags"]:
            #     copyWhat = "*"
            # elif "vasp" in jobInfo["app"]:
            #     copyWhat = "{INCAR,POSCAR,POTCAR,KPOINTS}"
            # else:
            #     copyWhat = "*"
            success = self.rsync(
                f"{jobInfo['submitDir']}/*",
                runServer,
                f"{jobInfo['runDir']}",
                limited=("large" not in jobInfo["tags"]),
            )
        else:
            success = True

        if success:
            runServer.runAppLocal(jobInfo)

    def runAppLocal(self, jobInfo):
        # submit job
        self.getCommandResponse(
            f"cd '{jobInfo['runDir']}'; rm *.log; echo '{self.generateSubmittion(jobInfo)}' > autogen.sh"
        )
        stdout, stderr = self.getCommandResponse(
            f"cd '{jobInfo['runDir']}';{'sbatch autogen.sh' if self.hostInfo['resource_manager'] == 'slurm' else 'bsub < autogen.sh'}"
        )
        if stderr == "" and stdout != "":
            jobID = (
                stdout.split()[-1]
                if self.hostInfo["resource_manager"] == "slurm"
                else stdout.split()[1][1:-1]
            )
            # Successfully submit
            if jobID.isdigit():
                jobInfo["jobID"] = jobID
                jobInfo["status"] = "SUBMITTED"
                jobInfo["startTime"] = time.time()

            # fail to unrecongnize jobID
            else:
                warning(
                    echoStyle(
                        self.hostInfo["name"],
                        f"SUBMIT FAIL {jobInfo['runDir']}\n{stdout}",
                    )
                )
        # fail to error or blank stdout
        elif not any([err in stderr for err in err_white_list]):
            warning(
                echoStyle(
                    self.hostInfo["name"],
                    f"SUBMIT FAIL {jobInfo['runDir']}\n{stderr}",
                )
            )

    def generateSubmittion(self, jobInfo):
        if "zfs" in jobInfo["tags"]:
            vasp_type = "zfs"
        elif "vtst" in jobInfo["tags"]:
            vasp_type = "vtst"
        else:
            vasp_type = "normal"

        if "gam" in jobInfo["app"]:
            vasp_exec = "vasp_gam"
        elif "ncl" in jobInfo["app"]:
            vasp_exec = "vasp_ncl"
        else:
            vasp_exec = "vasp_std"

        script_path = (
            self.partitionInfo[jobInfo["partition"]].get("vasp").get(vasp_type)
        )
        script = (
            open(f"{scriptPath}/{script_path}", "r")
            .read()
            .replace("$vasp_exe", vasp_exec)
        )
        # app = self.partitionInfo[jobInfo["partition"]].get(jobInfo["app"])

        if "vasp" in jobInfo["app"]:
            # set ncore and nsim and kpar
            incar = Incar.from_str(
                self.getCommandResponse(f"cat '{jobInfo['runDir']}/INCAR'")[0]
            )
            # "ncpu"
            if incar.get("NCORE", 0) != 1:
                if incar.get("IBRION", 0) in [5, 6, 7, 8]:
                    incar["NCORE"] = 1
                elif "IMAGES" in incar:
                    ncpu_per_image = self.partitionInfo[jobInfo["partition"]][
                        "ncpu"
                    ] // incar.get("IMAGES")
                    incar["NCORE"] = ncpu_per_image
                else:
                    incar["NCORE"] = self.partitionInfo[jobInfo["partition"]]["ncore"]

            incar["NSIM"] = self.partitionInfo[jobInfo["partition"]]["nsim"]
            self.getCommandResponse(
                f"echo '{incar.get_str()}' > '{jobInfo['runDir']}/INCAR'"
            )
        return script

    def updateJob(self, serverDict):
        # update job status
        hotJobList = self.getHotJobList()
        for jobName in hotJobList:
            info(echoStyle(self.hostInfo["name"], f"Update job {jobName}"))
            jobInfo = self.getHotJobAsDict(jobName)
            # 如果有机器中途出现问题，跳过
            if (
                "runServerName" in jobInfo
                and jobInfo["runServerName"] not in serverDict
            ):
                warning(
                    echoStyle(
                        self.hostInfo["name"],
                        f"Sever {jobInfo['runServerName']} not in active server list [{','.join(serverDict.keys())}]",
                    )
                )
                continue

            elif jobInfo["status"] == "SUBMIT":
                # if submission is failed, 'runDir' does exist in jobInfo for with "SUBMIT" status
                # therefore, 'runDir' is used to determine whether the job is submitted or not
                if "runDir" not in jobInfo:
                    # for job are assigned to specific server already
                    # if "partition" in jobInfo and jobInfo["partition"] in self.partitionInfo and self.partitionInfo[jobInfo["partition"]]["host"] in serverDict:
                    #         jobInfo["runServerName"] = self.partitionInfo[jobInfo["partition"]]["host"]
                    # else:
                    jobInfo["runServerName"], jobInfo["partition"] = (
                        self.getRecommendClusterAndPartition(serverDict, jobInfo)
                    )

                    if jobInfo["runServerName"] == None:
                        continue

                    if jobInfo["runServerName"] not in serverDict:
                        continue

                    runServer = serverDict[jobInfo["runServerName"]]

                    jobInfo["runDir"] = (
                        jobInfo["submitDir"]
                        if jobInfo["runServerName"] == self.hostInfo["name"]
                        else f"{runServer.hostInfo['workdir']}/{uuid.uuid4()}"
                    )

                self.runAppRemote(jobInfo, serverDict)

            elif jobInfo["status"] == "KILL":
                if "jobID" in jobInfo:
                    runServer = serverDict[jobInfo["runServerName"]]
                    runServer.getCommandResponse(
                        f"{'scancel' if runServer.hostInfo['resource_manager'] == 'slurm' else 'bkill'} {jobInfo['jobID']}"
                    )
                jobInfo["status"] = "KILLED"

            elif jobInfo["status"] == "CALLBACK":
                pass

            # job finished or not started
            else:
                runServer = serverDict[jobInfo["runServerName"]]
                jobStatusFromQueue = self.getJobStatusFromQueueGlobally(serverDict)

                jobStatus = None
                inQueue = False
                # for i in jobStatusFromQueue:
                #     if (
                #         i["jobID"] == jobInfo["jobID"]
                #         and i["partition"] == jobInfo["partition"]
                #     ):
                #         jobStatus = i["status"]
                #         inQueue = True
                #         break

                match = jobStatusFromQueue[
                    (jobStatusFromQueue["jobID"] == jobInfo["jobID"])
                    & (jobStatusFromQueue["partition"] == jobInfo["partition"])
                ]

                if not match.empty:
                    jobStatus = match.iloc[0]["status"]
                    inQueue = True

                # job finished
                if not inQueue:
                    # remote job, rsync needed
                    if jobInfo["runServerName"] == self.hostInfo["name"]:
                        success = True
                    else:
                        # if "large" in jobInfo["tags"]:
                        #     copyWhat = "*"
                        # elif "vasp" in jobInfo["app"]:
                        #     copyWhat = "{*.log,*.json,AECCAR*,OUTCAR,vasprun.xml,OSZICAR,CONTCAR,PROCAR,DOSCAR,EIGENVAL}"
                        # else:
                        #     copyWhat = "*"

                        # if runDir not exist, success = True
                        # 远程计算文件没了
                        if (
                            runServer.getCommandResponse(f"ls \"{jobInfo['runDir']}\"")[
                                1
                            ]
                            != ""
                        ):
                            success = True
                        else:
                            success = runServer.rsync(
                                f"{jobInfo['runDir']}/*",
                                self,
                                f"{jobInfo['submitDir']}",
                                limited=False,
                            )

                    if success:
                        jobInfo["status"] = "CALLBACK"

                # job running, update files
                else:
                    # if (
                    #     jobInfo["runServerName"] != self.hostInfo["name"]
                    #     and jobStatus == "RUN"
                    # ):
                    #     runServer.rsync(
                    #         f"{jobInfo['runDir']}/*",
                    #         self,
                    #         f"{jobInfo['submitDir']}",
                    #     )
                    jobInfo["status"] = jobStatus
                    jobInfo["updateTime"] = time.time()

            self.saveHotJobAsJson(jobInfo, jobName)
            # self.saveJson(f"{jobInfo['submitDir']}/{jobName.split("-")[0]}.json", jobInfo)
            self.saveJson(
                f"{jobInfo['submitDir']}/status.json", {"status": jobInfo["status"]}
            )

            if jobInfo["status"] == "CALLBACK":
                self.getCommandResponse(
                    f"mv {self.hostInfo['workdir']}/jobs/{jobName} {self.hostInfo['workdir']}/jobs/done"
                )
            elif jobInfo["status"] == "KILLED":
                self.getCommandResponse(f"rm {self.hostInfo['workdir']}/jobs/{jobName}")

    async def submitJobAndCallback(self, serverDict):
        while True:
            self.updateJob(serverDict)
            # print current time
            # if self.hostInfo['name'] == "homelab":
            info(echoStyle(self.hostInfo["name"], "Another loop"))
            await asyncio.sleep(300)


class servers:
    def __init__(self):
        self.serverDict = {}
        for jsonFile in os.listdir(loginPath):
            if jsonFile.endswith(".json"):
                server_obj = server(f"{loginPath}/{jsonFile}")
                server_obj.login()
                if server_obj.isActive():
                    self.serverDict[server_obj.hostInfo["name"]] = server_obj

    def login(self):
        for server in self.serverDict.values():
            server.login()

    def purge(self):
        for serverName, server in self.serverDict.items():
            info(f"Purging {serverName}")
            server.getCommandResponse(f"rm {server.hostInfo['workdir']}/*")
            server.getCommandResponse(
                f"find {server.hostInfo['workdir']} -type d -mtime +7 | xargs rm -r"
            )
            server.getCommandResponse(
                f"find {server.hostInfo['workdir']}/jobs/done -type f -mtime +7 | xargs rm"
            )

    def update(self):
        for serverName, server in self.serverDict.items():
            info(f"Updating {serverName}")
            server.syncScript()


if __name__ == "__main__":
    ss = servers()
    ss.purge()
    ss.update()
    homelab = ss.serverDict["homelab"]
    micro = ss.serverDict["micro"]
    # c606 = ss.serverDict["c606"]
    # ckduan2 = ss.serverDict["ckduan2"]
    # hh20 = ss.serverDict["hh20"]
    # t1 = ss.serverDict["T420-1"]
    # t2 = ss.serverDict["T420-2"]

    async def main():
        task_list = []
        for s in [homelab, micro]:
            task_list.append(asyncio.create_task(s.submitJobAndCallback(ss.serverDict)))
        await asyncio.gather(*task_list)

    asyncio.run(main())
