import os
import json

class color:
    red = "\033[91m"
    green = "\033[92m"
    yellow = "\033[93m"
    reset = "\033[0m"

def dumpStatus(workDir, updateDict):
    if os.path.exists(f"{workDir}/status.json"):
        statusDict = json.load(open(f"{workDir}/status.json"))
        statusDict.update(updateDict)
    else:
        statusDict = updateDict
    json.dump(statusDict, open(f"{workDir}/status.json", "w"), indent=4)