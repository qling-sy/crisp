import paramiko
import pyotp
from issh import SSHClient_auth_interactive
import json
import os
import time
import re
import asyncio
import uuid
import random

import pandas as pd
from pymatgen.io.vasp import Incar

rootDir = "D:/github/crisp/"
partitionPath = rootDir + "partition"
loginPath = rootDir + "login"
scriptPath = rootDir + "script"

statusMapping = {
    "PD": "PEND",
    "R": "RUN",
    "S": "SUSPEND",
    "UNKWN": "KILL",
    "RH": "KILL",
}

# partition name that have job limit
err_white_list = ["rm:", "dos2unix:", "ls:", "mkdir:", "md5sum:", "sbatch: error:", "No unfinished job found"]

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
        elif count > 5 + loop * 2:
            break
        else:
            count += 1
        time.sleep(1)
    return response


def echoStyle(head, string):
    return f"[{head}] {string}"


def warning(string):
    print(string)

# %%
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

# wrapper print function name and parameters
def printWrapper(func):
    def wrapper(*args, **kwargs):
        print(f"Function: {func.__name__}({args}, {kwargs})")
        return func(*args, **kwargs)
    return wrapper

# %%
class server:
    # with python env mp_api pymatgen numpy pandas
    def __init__(self, jsonPath):
        nodeInfoAsDict = json.load(open(jsonPath))
        self.serverName = nodeInfoAsDict.get("nickname")
        self.host = nodeInfoAsDict.get("host")
        self.username = nodeInfoAsDict.get("username")
        self.password = nodeInfoAsDict.get("password")
        self.port = nodeInfoAsDict.get("port", 22)
        self.totp_secret = nodeInfoAsDict.get("totp_secret")
        self.workdir = nodeInfoAsDict.get("workdir", "~/rc-tmp")
        self.resource_manager = nodeInfoAsDict.get("resource_manager", None)
        self.partitions = nodeInfoAsDict.get("partitions", [])
        self.slave = nodeInfoAsDict.get("slave", [])
        # self.python = nodeInfoAsDict.get("python")

        # load all partition info
        self.partitionInfo = {}
        for jsonPath in os.listdir(partitionPath):
            if not jsonPath.endswith(".json"):
                continue
            partitionName = os.path.basename(jsonPath).split(".")[0]
            self.partitionInfo[partitionName] = json.load(open(f"{partitionPath}/{jsonPath}"))

    def __str__(self):
        return self.serverName

    def __repr__(self):
        return self.serverName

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
                    self.host,
                    port=self.port,
                    username=self.username,
                    password=self.password,
                    otp=(None if self.totp_secret == None else self.totpNow()),
                )
                is_login = True

            except Exception as e:
                pass
        return is_login

    def pushFile(self, file, path):
        is_push = False
        self.login()
        sftp = self.client.open_sftp()
        try:
            sftp.put(file, f"{path}/{os.path.basename(file)}")
            is_push = True
        except Exception as e:
            pass
        sftp.close()
        return is_push

    def syncScript(self):
        # make sure the workdir exists
        self.getCommandResponse(f"mkdir -p {self.workdir}")
        self.getCommandResponse(f"mkdir -p {self.workdir}/jobs")
        # make sure the done directory exists
        self.getCommandResponse(f"mkdir -p {self.workdir}/jobs/done")
        # copy scripts to workdir
        for path in os.listdir(scriptPath):
            if os.path.isdir(f"{scriptPath}/{path}"):
                continue
            self.pushFile(f"{scriptPath}/{path}", self.workdir)
            self.getCommandResponse(f"dos2unix {self.workdir}/{path}")
            self.getCommandResponse(f"chmod +x {self.workdir}/{path}")
        # add workdir to PATH
        self.getCommandResponse(
            f"grep {self.workdir} ~/.bashrc || echo 'export PATH=$PATH:{self.workdir}' >> ~/.bashrc"
        )

    def totpNow(self):
        return pyotp.TOTP(self.totp_secret).now()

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
                        self.serverName,
                        f"COMMAND: {command}\nERROR:\n{stderr}",
                    )
                )
            return stdout, stderr
        except Exception as e:
            # warning(
            #     echoStyle(
            #         self.serverName,
            #         f"Failed to execute\n{command} and got\n{e}",
            #     )
            # )
            return False

    def getPartitionBusynessAsDict(self):
        # 0 is available, the larger the busier
        partitionStatusAsDict = {}
        for partition in self.partitions:
            NR = float(
                self.getCommandResponse(
                    f"squeue {self.partitionInfo[partition]['query']} -t RUNNING | wc -l")[0]
            )
            NP = float(
                self.getCommandResponse(
                    f"squeue {self.partitionInfo[partition]['query']} -t PENDING | wc -l")[0]
            )

            # TODO: NP need to add jobs in status SUBMIT SUBMITTED

            if self.resource_manager == "slurm":
                NR -= 1
                NP -= 1

            NR += 0.3
            print(NR, NP)
            busy = NP / NR
            partitionStatusAsDict[partition] = busy

        return partitionStatusAsDict
    
    def getPartitionStatusGlobal(self, serverDict):
        partitionStatusGlobal = []
        jobStatusFromJson = self.getJobStatusGlobally(serverDict)
        for serverName in serverDict:
            server_obj = serverDict[serverName]
            partitionStatus = server_obj.getPartitionBusynessAsDict()
            for partition in partitionStatus:
                if partition in jobStatusFromJson and self.partitionInfo[partition]["jobNumLimit"]:
                    busy = jobStatusFromJson[partition]
                else:
                    busy = partitionStatus[partition]
                busy += self.partitionInfo[partition]["bias"]
                partitionStatusGlobal.append(
                    {"severName": serverName, "partition": partition, "busy": busy}
                )
        df = pd.DataFrame(partitionStatusGlobal)
        # sort by busy
        df.sort_values(by="busy", inplace=True)
        print(df)
        try:
            df.to_csv("partitionStatus.csv", index=False)
        except:
            pass
        return df
    

    def getRecommendClusterAndPartition(self, serverDict, jobInfo):
        # 获取队列繁忙程度
        if random.random() < 1 or not os.path.exists("partitionStatus.csv"):
            df = self.getPartitionStatusGlobal(serverDict)
        else:
            print("read partitionStatus.csv")
            df = pd.read_csv("partitionStatus.csv")
        # partitionStatusGlobal.sort(key=lambda x: x[2])
        # dump the partition status to workdir
        # self.saveJson(f"{self.workdir}/partitionStatus.json", partitionStatusGlobal)

        # return the serverName and partition for the least busy partition and serverName in self.slave
        # 而且该队列有响应的应用程序
        if "zfs" in jobInfo["tags"]:
            vasp_type = "zfs"
        elif "vtst" in jobInfo["tags"]:
            vasp_type = "vtst"
        else:
            vasp_type = "normal"
        
        for i in range(len(df)):
            if (df.iloc[i]["severName"] in self.slave and 
            df.iloc[i]["partition"] in self.partitionInfo and 
            "vasp" in self.partitionInfo[df.iloc[i]["partition"]] and 
            vasp_type in self.partitionInfo[df.iloc[i]["partition"]]["vasp"]):
                serverName = df.iloc[i]["severName"]
                partition = df.iloc[i]["partition"]
                break
        else:
            raise Exception("No partition support the job")

        return serverName, partition
        # return partitionStatusGlobal

    def interactiveAuthorizeForRemoteCommand(self, runServer, command):
        self.login()
        shellInteractive = self.client.invoke_shell()
        # clear the buffer
        while shellInteractive.recv_ready():
            shellInteractive.recv(1024)
        response = getResponseInteractive(shellInteractive, command)

        for _ in range(2):
            if "Password" in response or "password" in response:
                response = getResponseInteractive(shellInteractive, runServer.password + "\n")
            elif "Verification code" in response or "verification code" in response:
                response = getResponseInteractive(shellInteractive, runServer.totpNow() + "\n")
        shellInteractive.close()

    def getMd5sumAsDict(self, path):
        _path, _file = path.rsplit("/", 1)
        stdout, stderr = self.getCommandResponse(f"cd '{_path}'; md5sum {_file}")
        md5sumAsDict = {}
        if stdout != "":
            for line in stdout.strip().split("\n"):
                md5sum, fileName = line.split()
                md5sumAsDict[fileName] = md5sum

        if stderr != "":
            for line in stderr.strip().split("\n"):
                _, fileName, _ = line.split(": ")
                md5sumAsDict[fileName] = None
        return md5sumAsDict

    # @printWrapper
    def scp(self, srcPath, tarServer, tarPath):
        if self.serverName == tarServer.serverName:
            return True

        # split the path and file by the last "/"
        srcPath, srcFile = srcPath.rsplit("/", 1)

        # if srcPath or tarPath not exist, scpSuccess is False
        if (
            self.getCommandResponse(f'ls "{srcPath}"')[1] != ""
            or tarServer.getCommandResponse(f'ls "{tarPath}"')[1] != ""
        ):
            return False

        srcMd5sumAsDict = self.getMd5sumAsDict(f"{srcPath}/{srcFile}")
        tarMd5sumAsDict = tarServer.getMd5sumAsDict(f"{tarPath}/{srcFile}")

        srcFileNotFound = []
        tarFileNotMatch = []
        for srcFile in srcMd5sumAsDict:
            if srcMd5sumAsDict[srcFile] == None:
                srcFileNotFound.append(srcFile)
            elif (
                srcFile not in tarMd5sumAsDict
                or srcMd5sumAsDict[srcFile] != tarMd5sumAsDict[srcFile]
            ):
                tarFileNotMatch.append(srcFile)

        try:
            for i in range(3):
                if tarFileNotMatch == []:
                    break
                copyFileAsStr = (
                    f"{{{','.join(tarFileNotMatch)}}}"
                    if len(tarFileNotMatch) > 1
                    else tarFileNotMatch[0]
                )
                # update the md5sum of the file that is not match
                srcMd5sumAsDict = self.getMd5sumAsDict(f"{srcPath}/{copyFileAsStr}")
                scpCommand = f"scp -P {tarServer.port} {srcPath}/{copyFileAsStr} {tarServer.username}@{tarServer.host}:'{tarPath}'"
                scpCommand = scpCommand.replace("(", r"\(").replace(")", r"\)")
                # if i > 0:
                #     print(echoStyle(self.serverName, scpCommand))
                self.interactiveAuthorizeForRemoteCommand(tarServer, scpCommand)
                tarMd5sumAsDict = tarServer.getMd5sumAsDict(f"{tarPath}/{copyFileAsStr}")
                tarFileNotMatch = [
                    i for i in tarFileNotMatch if srcMd5sumAsDict[i] != tarMd5sumAsDict[i]
                ]
            scpSuccess = True
        except Exception as e:
            warning(
                echoStyle(
                    self.serverName,
                    f"SCP FAIL {tarServer.serverName}:{tarPath}\n{e}",
                )
            )
            scpSuccess = False
        return scpSuccess

    def updateJobStatus(self):
        jobStatusAsDict = {}
        if self.resource_manager:
            lines = (
                self.getCommandResponse(
                    f"{'squeue' if self.resource_manager == 'slurm' else 'bjobs'} -u {self.username}"
                )[0]
                .strip()
                .split("\n")
            )

            if self.resource_manager == "slurm":
                # JOBID PARTITION     NAME     USER ST       TIME  NODES NODELIST(REASON)
                # 109039   compute  PBE_2Mn    bcpan PD       0:00      3 (QOSMaxCpuPerUserLimit)
                # 104438   compute      MOF     xjwu  R 7-11:29:00      1 c23
                # 109038   compute  PBE_2Mn    bcpan  R      32:31      3 c[03-05]
                for line in lines[1:]:
                    parts = line.split()
                    jobID = parts[0]
                    status = parts[4]
                    # partition = parts[1]
                    status = statusMapping.get(status, status)
                    jobStatusAsDict[jobID] = status

            elif self.resource_manager == "lsf":
                # JOBID    USER    STAT  QUEUE      FROM_HOST   EXEC_HOST   JOB_NAME   SUBMIT_TIME
                # 5538103  ckduan2 UNKWN smallib    tc4600v3    24*node37   * vasp_gam May  3 02:04
                # 5538106  ckduan2 RUN   smallib    tc4600v3    24*node274  * vasp_gam May  3 02:11
                # 5538105  ckduan2 PEND  smallopa   tc4600v3                * vasp_gam May  3 02:09
                for line in lines[1:]:
                    parts = line.split()
                    if len(parts) < 3:
                        continue
                    jobID = parts[0]
                    status = parts[2]
                    # partition = parts[3]
                    status = statusMapping.get(status, status)
                    jobStatusAsDict[jobID] = status
        return jobStatusAsDict

    def updateJobStatusGlobally(self, serverDict):
        _partitionStatus = {}
        for serverName in serverDict:
            server_obj = serverDict[serverName]
            _partitionStatus[serverName] = server_obj.updateJobStatus()
        return _partitionStatus

    def getHotJobList(self):
        stdout, stderr = self.getCommandResponse(f"ls {self.workdir}/jobs")
        return [i for i in stdout.split() if i.endswith(".json")]

    def getJson(self, path):
        stdout, stderr = self.getCommandResponse(f"cat '{path}'")
        if stderr != "":
            return {}
        return json.loads(stdout)

    # @printWrapper
    def getHotJobAsDict(self, jobName):
        return self.getJson(f"{self.workdir}/jobs/{jobName}")

    def saveJson(self, path, data):
        self.getCommandResponse(f"echo '{json.dumps(data, indent=4)}' > '{path}'")

    def saveHotJobAsJson(self, JobInfo, jobName):
        self.saveJson(f"{self.workdir}/jobs/{jobName}", JobInfo)

    def runAppRemote(self, jobInfo, serverDict):
        runServer = serverDict[jobInfo["runServerName"]]
        if self.serverName != jobInfo["runServerName"]:
            runServer.getCommandResponse(f"mkdir {jobInfo['runDir']}")
            # 不同计算任务的需要进行传输的文件
            if "large" in jobInfo["tags"]:
                copyWhat = "*"
            elif "vasp" in jobInfo["app"]:
                copyWhat = "{INCAR,POSCAR,POTCAR,KPOINTS}"
            else:
                copyWhat = "*"
            scpSuccess = self.scp(
                f"{jobInfo['submitDir']}/{copyWhat}", runServer, f"{jobInfo['runDir']}"
            )
        else:
            scpSuccess = True

        if scpSuccess:
            runServer.runAppLocal(jobInfo)

    def runAppLocal(self, jobInfo):
        # submit job
        self.getCommandResponse(
            f"cd '{jobInfo['runDir']}'; rm *.log; echo '{self.generateSubmittion(jobInfo)}' > autogen.sh"
        )
        stdout, stderr = self.getCommandResponse(
            f"cd '{jobInfo['runDir']}';{'sbatch autogen.sh' if self.resource_manager == 'slurm' else 'bsub < autogen.sh'}"
        )
        if stderr == "" and stdout != "":
            jobID = (
                stdout.split()[-1] if self.resource_manager == "slurm" else stdout.split()[1][1:-1]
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
                        self.serverName,
                        f"SUBMIT FAIL {jobInfo['runDir']}\n{stdout}",
                    )
                )
        # fail to error or blank stdout
        elif not any([err in stderr for err in err_white_list]):
            warning(
                echoStyle(
                    self.serverName,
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
        
        script_path = self.partitionInfo[jobInfo["partition"]].get("vasp").get(vasp_type)
        f"./script/{script_path}"
        script = open(f"./script/{script_path}", "r").read().replace("$vasp_exe", vasp_exec)
        # app = self.partitionInfo[jobInfo["partition"]].get(jobInfo["app"])

        if "vasp" in jobInfo["app"]:
            # set ncore and nsim and kpar
            incar = Incar.from_str(self.getCommandResponse(f"cat '{jobInfo['runDir']}/INCAR'")[0])
            if incar.get("NCORE", 0) != 1:
                incar["NCORE"] = (
                    1
                    if incar.get("IBRION", 0) in [5, 6, 7, 8]
                    else self.partitionInfo[jobInfo["partition"]]["ncore"]
                )
            incar["NSIM"] = self.partitionInfo[jobInfo["partition"]]["nsim"]
            self.getCommandResponse(
                f"echo '{incar.get_str()}' > '{jobInfo['runDir']}/INCAR'"
            )
        return script

    def dealJob(self, jobName, jobStatusFromQueue, serverDict):
        jobInfo = self.getHotJobAsDict(jobName)
        if "runServerName" in jobInfo and jobInfo["runServerName"] not in serverDict:
            warning(
                echoStyle(
                    self.serverName,
                    f"Failed to find {jobInfo['runServerName']} in hot server list",
                )
            )
            return

        elif jobInfo["status"] == "SUBMIT":
            # if submission is failed, 'runDir' does exist in jobInfo for with "SUBMIT" status
            # therefore, 'runDir' is used to determine whether the job is submitted or not
            if "runDir" not in jobInfo:
                # for job are assigned to specific server already
                if "partition" in jobInfo and jobInfo["partition"] in self.partitionInfo:
                    jobInfo["runServerName"] = self.partitionInfo[jobInfo["partition"]]["master"]
                else:
                    jobInfo["runServerName"], jobInfo["partition"] = (
                        self.getRecommendClusterAndPartition(serverDict, jobInfo)
                    )
                runServer = serverDict[jobInfo["runServerName"]]
                jobInfo["runDir"] = (
                    jobInfo["submitDir"]
                    if jobInfo["runServerName"] == self.serverName
                    else f"{runServer.workdir}/{uuid.uuid4()}"
                )

            self.runAppRemote(jobInfo, serverDict)

        elif jobInfo["status"] == "KILL":
            if "jobID" in jobInfo:
                runServer = serverDict[jobInfo["runServerName"]]
                runServer.getCommandResponse(
                    f"{'scancel' if runServer.resource_manager == 'slurm' else 'bkill'} {jobInfo['jobID']}"
                )
            jobInfo["status"] = "KILLED"

        elif jobInfo["status"] == "CALLBACK":
            pass

        # job finished or not started
        else:
            runServer = serverDict[jobInfo["runServerName"]]
            inQueue = jobInfo["jobID"] in jobStatusFromQueue[jobInfo["runServerName"]]

            # job finished
            # if not inQueue or jobStatusFromQueue[jobInfo["runServerName"]][jobInfo["jobID"]]["status"] in ["COMPLETED","CANCELLED","FAILED","TIMEOUT","DONE","EXIT"]:
            if not inQueue:
                # remote job, scp needed
                if jobInfo["runServerName"] != self.serverName:
                    if "large" in jobInfo["tags"]:
                        copyWhat = "*"
                    elif "vasp" in jobInfo["app"]:
                        copyWhat = "{*.log,*.json,AECCAR*,OUTCAR,vasprun.xml,OSZICAR,CONTCAR,PROCAR,DOSCAR,EIGENVAL}"
                    else:
                        copyWhat = "*"

                    # if runDir not exist, scp scpSuccess = True
                    # 远程计算文件没了
                    if runServer.getCommandResponse(f"ls \"{jobInfo['runDir']}\"")[1] != "":
                        scpSuccess = True
                    else:
                        scpSuccess = runServer.scp(
                            f"{jobInfo['runDir']}/{copyWhat}",
                            self,
                            f"{jobInfo['submitDir']}",
                        )
                        # if scpSuccess:
                        #     self.getCommandResponse(f"rm '{jobInfo['submitDir']}/STOPCAR'")

                else:
                    scpSuccess = True

                if scpSuccess:
                    jobInfo["status"] = "CALLBACK"

            # job running
            else:
                if (
                    jobInfo["runServerName"] != self.serverName
                    and jobStatusFromQueue[jobInfo["runServerName"]][jobInfo["jobID"]] == "RUN"
                ):
                    runServer.scp(
                        f"{jobInfo['runDir']}/{{*.log,CONTCAR,OSZICAR,PROCAR}}",
                        self,
                        f"{jobInfo['submitDir']}",
                    )
                jobInfo["status"] = jobStatusFromQueue[jobInfo["runServerName"]][jobInfo["jobID"]]
                jobInfo["updateTime"] = time.time()

        self.saveHotJobAsJson(jobInfo, jobName)
        self.saveJson(f"{jobInfo['submitDir']}/{jobName.split("-")[0]}.json", jobInfo)
        self.saveJson(f"{jobInfo['submitDir']}/status.json", {"status": jobInfo["status"]})

        if jobInfo["status"] == "CALLBACK":
            self.getCommandResponse(f"mv {self.workdir}/jobs/{jobName} {self.workdir}/jobs/done")
        elif jobInfo["status"] == "KILLED":
            self.getCommandResponse(f"rm {self.workdir}/jobs/{jobName}")

    def getJobStatus(self):
        hotJobList = self.getHotJobList()
        jobStatusAsDict = []
        for jobName in hotJobList:
            jobInfo = self.getHotJobAsDict(jobName)
            jobStatusAsDict.append(jobInfo)
        return jobStatusAsDict

    def getJobStatusGlobally(self, serverDict):
        globalJobStatusAsDict = []
        for serverName in serverDict:
            server_obj = serverDict[serverName]
            globalJobStatusAsDict += server_obj.getJobStatus()

        _partitionStatus = {}
        for jobInfo in globalJobStatusAsDict:
            # only for the jobs have partition
            if "partition" in jobInfo:
                if jobInfo["partition"] in _partitionStatus:
                    _partitionStatus[jobInfo["partition"]].append(jobInfo.get("status"))
                else:
                    _partitionStatus[jobInfo["partition"]] = [jobInfo.get("status")]

        for partition in _partitionStatus:
            NR = _partitionStatus[partition].count("RUN")
            NP = _partitionStatus[partition].count("PEND")
            NS = _partitionStatus[partition].count("SUBMIT")
            NS2 = _partitionStatus[partition].count("SUBMITTED")
            _partitionStatus[partition] = (NP + NS + NS2) / (NR + 0.3)
        return _partitionStatus

    def _submitJobAndCallback(self, serverDict):
        # update job status
        hotJobList = self.getHotJobList()
        jobStatusFromQueue = self.updateJobStatusGlobally(serverDict)
        for jobName in hotJobList:
            self.dealJob(jobName, jobStatusFromQueue, serverDict)

    async def submitJobAndCallback(self, serverDict):
        while True:
            self._submitJobAndCallback(serverDict)
            # print current time
            if self.serverName == "homelab":
                print(echoStyle(self.serverName, time.strftime("%Y-%m-%d %H:%M:%S")))
            await asyncio.sleep(600)

class servers:
    def __init__(self):
        self.serverDict = {}
        for jsonFile in os.listdir(loginPath):
            if jsonFile.endswith(".json"):
                server_obj = server(f"{loginPath}/{jsonFile}")
                print(f"LOGIN {loginPath}/{jsonFile}")
                server_obj.login()
                if server_obj.isActive():
                    self.serverDict[server_obj.serverName] = server_obj
                else:
                    print(f"LOGIN FAIL {server_obj.serverName}")

    def login(self):
        for server in self.serverDict.values():
            server.login()

    def purge(self):
        for serverName, server in self.serverDict.items():
            print(f"PURGE {serverName}")
            server.getCommandResponse(f"rm {server.workdir}/*")
            server.getCommandResponse(
                f"find {server.workdir} -type d -mtime +7 | xargs rm -r"
            )
            server.getCommandResponse(
                f"find {server.workdir}/jobs/done -type f -mtime +7 | xargs rm"
            )

    def update(self):
        for serverName, server in self.serverDict.items():
            print(f"UPDATE {serverName}")
            server.syncScript()


if __name__ == "__main__":
    ss = servers()
    ss.serverDict
    ss.purge()
    ss.update()
    homelab = ss.serverDict["homelab"]
    # micro = ss.serverDict["micro"]
    # ckduan2 = ss.serverDict["ckduan2"]
    # hh20 = ss.serverDict["hh20"]
    # t1 = ss.serverDict["T420-1"]
    # t2 = ss.serverDict["T420-2"]

    async def main():
        task_list = []
        for s in [homelab]:
            task_list.append(asyncio.create_task(s.submitJobAndCallback(ss.serverDict)))

        await asyncio.gather(*task_list)

    asyncio.run(main())