#!/usr/bin/env python3
"""wakecheck: decide with a plain command whether a scheduled agent run is needed, and measure whether that decision is right.

  wakecheck.py run NAME [options] --check CMD -- AGENT COMMAND...
      --shadow         always start the agent; only record what the check would have decided
      --did CMD        prints a fingerprint of the state the agent works on; a change means "the run did something"
      --changes        for a check that prints a state, not a to-do list: same output as last time = no work
      --max-skips N    start anyway after N skips in a row (default 6, 0 = never)
      --check-timeout S  (default 30)
  wakecheck.py report NAME

The check follows one rule: exit 0 with output = work, exit 0 without output = no work.
Anything else (other exit code, timeout, cannot start) starts the agent, so a broken check never hides work.
With --changes the output is compared with the last output the agent FINISHED with exit 0. "Seen" is saved only
after that, so a crashed run or a change that arrives during the run is offered again.
The script sends nothing. Its own log holds times, decisions, exit codes and hashes, no text."""
import sys,os,json,hashlib,subprocess,time,fcntl
D=os.environ.get('WAKECHECK_DIR') or os.path.expanduser('~/.local/state/wakecheck')
h=lambda b:hashlib.sha256(b).hexdigest()[:16]
def sh(cmd,t):
    try:p=subprocess.run(cmd,shell=True,capture_output=True,timeout=t,stdin=subprocess.DEVNULL)
    except (subprocess.TimeoutExpired,OSError):return None,b''
    return p.returncode,p.stdout if p.stdout.strip() else b''
def load(f):
    try:return json.load(open(f))
    except (OSError,ValueError):return {}      # lost or broken state means "never seen": the agent starts
def save(f,s):
    open(f+'.tmp','w').write(json.dumps(s));os.replace(f+'.tmp',f)
def decide(rc,out,s,maxs,changes):
    if rc!=0:return True,'check-failed',None
    if not out:why='empty';s.pop('seen',None)     # A, empty, A again: the second A is new work
    elif changes and h(out)==s.get('seen'):why='already-seen'
    else:return True,'work',h(out)
    if maxs and s.get('skips',0)>=maxs:return True,'max-skips',h(out) if out else None
    return False,why,h(out) if out else None
def run(name,a):
    o=dict(shadow=False,changes=False,check=None,did=None,maxs=6,t=30);cmd=[]
    while a:
        x=a.pop(0)
        if x=='--':cmd=a;break
        if x in('--shadow','--changes'):o[x[2:]]=True;continue
        k={'--check':'check','--did':'did','--max-skips':'maxs','--check-timeout':'t'}.get(x)
        if not k or not a:sys.exit('unknown or incomplete option: '+x)
        o[k]=a.pop(0) if k in('check','did') else int(a.pop(0))
    if not cmd or not o['check']:sys.exit(__doc__)
    os.makedirs(D,exist_ok=True);f=f'{D}/{name}.json';lk=open(f'{D}/{name}.lock','w')
    try:fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:print('wakecheck: the previous run is still going',file=sys.stderr);return 0
    s=load(f);go,why,fp=decide(*sh(o['check'],o['t']),s,o['maxs'],o['changes']);r=dict(at=int(time.time()),would=go,why=why,shadow=o['shadow']);code=0
    if go or o['shadow']:
        b=sh(o['did'],o['t']) if o['did'] else None;t0=time.time()
        code=subprocess.run(cmd,pass_fds=(lk.fileno(),)).returncode     # the agent keeps the lock if this process dies
        code=128-code if code<0 else code;r.update(exit=code,sec=round(time.time()-t0,1))
        if b:
            e=sh(o['did'],o['t']);r['did']=None if code or b[0]!=0 or e[0]!=0 else b[1]!=e[1]
        if code==0 and fp:s['seen']=fp
    # in shadow mode the skip counter still follows the decision, so max-skips is judged as it would really behave
    s['skips']=0 if go else s.get('skips',0)+1;save(f,s)
    with open(f'{D}/{name}.log','a') as l:l.write(json.dumps(r)+'\n')
    return code
def report(name):
    L=[json.loads(l) for l in open(f'{D}/{name}.log')];S=[x for x in L if x['shadow'] and x.get('did') is not None]
    print(f"{name}: {len(L)} runs, check would skip {sum(not x['would'] for x in L)}, check failed {sum(x['why']=='check-failed' for x in L)}")
    if not S:print('misses: not measured (needs --shadow and --did)');return
    e=[x for x in S if not x['did']];w=[x for x in S if x['did']];k=[x for x in S if not x['would']];m=[x for x in k if x['did']]
    print(f"graded in shadow mode: {len(S)}\n  idle runs {len(e)}/{len(S)}, of which the check would skip {len(k)-len(m)}/{len(e)}\n  runs with work {len(w)}/{len(S)}, of which the check would MISS {len(m)}/{len(w)}")
    if w and not m:print(f"  no miss seen; with {len(w)} working runs the true miss rate can still be up to about {min(100,100*(1-.05**(1/len(w)))):.0f}% (95%)")
if __name__=='__main__':
    if len(sys.argv)>3 and sys.argv[1]=='run':sys.exit(run(sys.argv[2],sys.argv[3:]))
    if len(sys.argv)==3 and sys.argv[1]=='report':report(sys.argv[2])
    else:sys.exit(__doc__)
