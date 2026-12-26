"""Findet in einer durchgehenden Aufnahme die Pausen zwischen den Sätzen."""
import re,math
def cuts(lines,spans,duration):
    gaps=[((a+b)/2,b-a) for a,b in spans if a>.55 and b<duration-.58]
    if len(gaps)<len(lines)-1 or len(gaps)>90:return None
    weights=[max(3,len(re.findall(r'[aeiouyäöü]+',s.lower()))+.07*len(s)) for s in lines]
    expected=[duration*w/sum(weights) for w in weights]
    stages={0:(0,[])}
    for i,goal in enumerate(expected):
        nxt={}
        for mid,pause in (gaps if i<len(lines)-1 else [(duration,.6)]):
            for start,(score,route) in stages.items():
                length=mid-start
                if length<.52 or not .52<=length/goal<=1.66:continue
                cost=score+math.log(length/goal)**2+.075*max(0,1-pause/.42)
                if mid not in nxt or cost<nxt[mid][0]:nxt[mid]=(cost,route+[mid])
        stages=nxt
    if not stages or stages[duration][0]>.98:return None
    return [0]+stages[duration][1]
