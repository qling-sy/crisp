import os
import json
import argparse

def getHotJobList():
    hotJobList = os.listdir(os.path.expanduser(f"/mnt/shared/rc-tmp/jobs"))
    return hotJobList

def getJobByCWD():
    cwd = os.getcwd()
    hotJobList = getHotJobList()
    for jobName in hotJobList:
        jobInfo = json.load(open(os.path.expanduser(f"/mnt/shared/rc-tmp/jobs/{jobName}")))
        if jobInfo["submitDir"] == cwd:
            print(json.dumps(jobInfo, indent=4))

def getJobByStatus(status):
    hotJobList = getHotJobList()
    for jobName in hotJobList:
        jobInfo = json.load(open(os.path.expanduser(f"/mnt/shared/rc-tmp/jobs/{jobName}")))
        if jobInfo["status"] == status:
            print(json.dumps(jobInfo, indent=4))

def jobStatusCount():
    hotJobList = getHotJobList()
    statusCount = {}
    for jobName in hotJobList:
        jobInfo = json.load(open(os.path.expanduser(f"/mnt/shared/rc-tmp/jobs/{jobName}")))
        status = jobInfo["status"]
        if status in statusCount:
            statusCount[status] += 1
        else:
            statusCount[status] = 1
    print(json.dumps(statusCount, indent=4))

def main():
    parser = argparse.ArgumentParser(description="Get job info")
    parser.add_argument("--cwd", action="store_true", help="Get job info by current working directory")
    parser.add_argument("--status", help="Get job info by status")
    parser.add_argument("--count", action="store_true", help="Get job status count")
    args = parser.parse_args()

    if args.cwd:
        getJobByCWD()
    elif args.status:
        getJobByStatus(args.status)
    elif args.count:
        jobStatusCount()

if __name__ == "__main__":
    main()