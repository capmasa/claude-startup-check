"""Compare ways to decide whether to start, on a synthetic queue. No model is called.
A run every 15 minutes, 200 separate days, about 6 jobs a day. The stand-in agent finishes every job it can see.
Assumed faults: the check breaks 2% of the time, the agent crashes 5% of the time, some jobs arrive during a run.
missed = jobs not done by the end of the day. Jobs from the last 4 slots are left out of both counts.
Every mode sees the same days; job counts differ because a job can only arrive during a run if there is a run. "wakecheck" calls the real decide() from ../wakecheck.py."""
import random,json,sys,os
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
from wakecheck import decide
def make(R):return [dict(new=R.random()<6/96,broken=R.random()<.02,crash=R.random()<.05,late=R.random()<6/96*.1) for _ in range(96)]
def day(D,mode):
    arr={};done=set();n=seen=starts=idle=0;st={}
    for t,e in enumerate(D):
        if e['new']:n+=1;arr[n]=t
        pend=[x for x in arr if x not in done]
        if mode=='always':go=True
        elif mode=='naive':                # marks a change as seen before the agent runs, and treats a broken check as "no work"
            go=not e['broken'] and n>seen
            if go:seen=n
        else:
            go,_,_=decide(1 if e['broken'] else 0,' '.join(map(str,pend)).encode(),st,6,False);st['skips']=0 if go else st.get('skips',0)+1
        if go:
            starts+=1;idle+=not pend
            if e['late']:n+=1;arr[n]=t     # arrives during the run
            if not e['crash']:done.update(pend)
    c=[x for x in arr if arr[x]<92];return starts,idle,len(c),sum(x not in done for x in c)
if __name__=='__main__':
    R=random.Random(7);W=[make(R) for _ in range(200)]
    for m in('always','naive','wakecheck'):
        T=[day(d,m) for d in W];s=[sum(x) for x in zip(*T)];print(json.dumps(dict(mode=m,starts_per_day=round(s[0]/200,1),idle_starts_per_day=round(s[1]/200,1),jobs=s[2],missed=s[3])))
