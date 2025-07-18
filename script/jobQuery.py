from math import e
import os
import json
from misc import color


# in case the directory does not exist

if os.path.exists("/mnt/shared/rc-tmp"):
    rcTmpPath = "/mnt/shared/rc-tmp"
else:
    rcTmpPath = os.path.expanduser("~/rc-tmp")
    
hotPath = rcTmpPath + "/jobs"
donePath = hotPath + "/done"

for path in [rcTmpPath, hotPath, donePath]:
    if not os.path.exists(path):
        os.makedirs(path)


def getJsonPathList(jsonDir):
    print(f"Searching for json files in {color.red}{jsonDir}{color.reset} ...")
    jsonPathList = []
    for jsonName in os.listdir(jsonDir):
        if jsonName.endswith(".json"):
            jsonPathList.append(os.path.join(jsonDir, jsonName))
    print("Done.")
    print(f"Found {len(jsonPathList)} json files.")
    return jsonPathList


def findJob(jsonPathList, submitDir=None, uuid=None):
    # submitDir and uuid cannot be both None
    assert (
        submitDir is not None or uuid is not None
    ), "submitDir and uuid cannot be both None."
    print(
        f"Searching for job by {color.red}{submitDir if submitDir is not None else uuid}{color.reset} ..."
    )
    query = []
    if submitDir is not None:
        for jsonPath in jsonPathList:
            jobInfo = json.load(open(jsonPath))
            if jobInfo["submitDir"] == submitDir:
                query.append(jsonPath)
    else:
        for jsonPath in jsonPathList:
            if os.path.basename(jsonPath).startswith(uuid):
                query.append(jsonPath)

    print("Done.")

    return query
