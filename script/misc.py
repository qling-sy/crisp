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

class Incar:
    def __init__(self, incarAsString):
        lines = incarAsString.strip().replace(";", "\n").split("\n")
        self.asDict = {}
        self.comments = []
        for i in lines:
            i = i.strip()
            if "=" in i and i[0] not in "!#":
                key, value = i.split("=")[:2]
                value = value.split("#")[0].split("!")[0]
                key = key.strip()
                value = value.strip()
                try:
                    value = float(value)
                    if value.is_integer():
                        value = int(value)
                except:
                    if value.lower() in ["true", ".true.", "t"]:
                        value = True
                    elif value.lower() in ["false", ".false.", "f"]:
                        value = False
                self.asDict[key] = value
            elif i:
                self.comments.append(i)

    def save(self):
        incarAsString = ""
        for key, value in self.asDict.items():
            incarAsString += f"{key} = {value}\n"
        for i in self.comments:
            incarAsString += f"{i}\n"
        return incarAsString