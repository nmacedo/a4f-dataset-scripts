import json
import io
import sys
import re


def analisa(root):
    bases = {}
    with open("bases.json", encoding='utf8') as f:
        for line in f:
            try:
                t = json.loads(line)
                bases[t['_id']] = t
            except ValueError:
                continue

    # get the comments from the root model, to be preserved
    builts = []
    builts += re.findall(r'/\*[\s\S]*?\*/',bases[root]['code'])
    builts += re.findall(r'\{\-[\s\S]*?\-\}',bases[root]['code'])
    builts += re.findall(r'//.*',bases[root]['code']) 
    builts += re.findall(r'--.*',bases[root]['code']) 

    models = {}
    with io.open(root+".json", encoding="utf-8") as f:
        for line in f:
            t = json.loads(line)
            models[t['_id']] = t

    if (logging):
        print(builts)

    for m in models:
        # this will probably be wrong for nested comment blocks
        allcs = []
        allcs += re.findall(r'/\*[\s\S]*?\*/',models[m]['code'])
        allcs += re.findall(r'\{\-[\s\S]*?\-\}',models[m]['code'])
        allcs += re.findall(r'//.*',models[m]['code']) 
        allcs += re.findall(r'--.*',models[m]['code']) 

        ## the output must still be revised, because the shared entry of the original model will appear in the json (sharing a private model does not break the tree)
        ## 07/23: does it really?

        # remove all comments that did not appear in the root model
        nopref = lambda x,l : [y for y in l if y.startswith(x)] == []
        localc = [l for l in allcs if nopref(l,builts)]
        # hack because a comment can be a prefix of another one
        localc.sort(key=lambda x: -len(x))
        for l in localc:
            models[m]['code'] = models[m]['code'].replace(l,'')
            if (logging):
                print(l.encode('utf-8'))
        if (not logging):
            print(json.dumps(models[m],sort_keys=True))

logging = len(sys.argv) > 2
if len(sys.argv) > 1:
    analisa(sys.argv[1])


