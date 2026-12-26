"""Replay against a private installation. A fresh tag adds new test data."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
from statistics import median
from time import perf_counter
from datetime import datetime, timezone
import csv
import json
import sys
import requests

root, folder, tag = sys.argv[1:]
target=Path(folder)
target.mkdir(exist_ok=True, parents=True)
checks=['words','starts','lengths']
clients=[requests.Session() for _ in range(3)]
notes=[]


def clock():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def proof(idx, name, data, purpose, fields=checks):
    start=perf_counter()
    r=clients[idx].post(root+'/api/proof',data={'check':fields},
                        files={'caption':(name+'.txt',data,'text/plain')},timeout=40)
    ms=round((perf_counter()-start)*1000,2)
    r.raise_for_status()
    result=r.json()
    assert set(result['results'])==set(fields)
    notes.append([clock(), purpose, name, len(data), ms, result["ms"],
                  result["cached"],result["key"]])
    return ms, result


def text(key):
    return ((tag+key+'. ')+'Wet roads on the climb. A marshal waves three riders towards the bend. '*95).encode()


def trial(pool, i, concurrent):
    mark=('P' if concurrent else 'S')+str(i)
    items=[(j, mark+str(j),text(mark+str(j)),mark) for j in range(3)]
    start=perf_counter()
    if concurrent:
        jobs=[pool.submit(proof,*a) for a in items]
        results=[f.result() for f in jobs]
    else:
        results=[proof(*a) for a in items]
    ms=round(1000*(perf_counter()-start),2)
    assert not any(row[1]["cached"] for row in results)
    return ms


def run():
    sample=clients[0].get(root+'/examples',timeout=45).json()['01-Bend.txt'].encode()
    selected=[]
    for n in (1,2,3):
        for group in combinations(checks,n):
            _,x=proof(len(selected)%3,'Sample',sample,'options',list(group))
            selected.append(sorted(x['results']))
    for fields,raw,code in [([],sample,400),(['bad'],sample,400),(['words'],b'\xff',422)]:
        r=clients[0].post(root+'/api/proof',data={'check':fields},
                          files={'caption':('check.txt',raw)},timeout=35)
        assert r.status_code==code
    raw=text('Copy')
    initial,ref=proof(0,'Initial',raw,'first')
    assert not ref['cached'],'Choose an unused tag'
    repeats=[]
    for i in range(5):
        ms,reused=proof(0,'Rename'+str(i),raw,'repeat')
        assert reused['cached'] and reused['key']==ref['key'] and reused['results']==ref['results']
        repeats.append(ms)
    trials=[]
    with ThreadPoolExecutor(3) as pool:
        for i in range(5):
            if i%2:
                p=trial(pool,i,True)
                s=trial(pool,i,False)
            else:
                s=trial(pool,i,False)
                p=trial(pool,i,True)
            trials.append([s,p])
    summary=dict(tag=tag,first=initial,hits=repeats,hitMedian=median(repeats),
                 bytes=len(raw),trials=trials,serial=median(t[0] for t in trials),
                 parallel=median(t[1] for t in trials),selections=selected,rejections=[400,400,422])
    print(summary)
    (target/'benchmark.json').write_text(json.dumps(summary,indent=2))


try:
    run()
finally:
    with (target/'requests.csv').open('w',newline='') as f:
        csv.writer(f).writerows([['utc','phase','name','bytes','wall_ms','server_ms',
                                  'cached','sha256'],*notes])
