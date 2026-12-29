#!/usr/bin/env python3
"""idlecheck: after long breaks, did Claude Code compact the conversation while you were away, or did it rewrite everything?

  python3 idlecheck.py [--days 30] [--list] [--min-gap 60] [--min-tokens 200000] [--dir ~/.claude/projects]

Reads the session transcripts on this computer and, on macOS, the power log (pmset -g log) to see whether the
computer slept. Uses only times, token counts, versions and record types. Prints counts only. Changes nothing, sends nothing.
"Possible reason" is what the records allow, not proof: Claude Code does not write down why it skipped,
and the records don't show whether the session was still open during the break."""
import sys,os,json,glob,re,subprocess,platform,bisect
from datetime import datetime,timedelta,timezone
from collections import Counter,defaultdict
IDLE=(50,60)          # minutes after the last request in which an automatic compaction counts as an idle one
FIRST=(2,1,299)       # first version whose changelog names idle compaction in the terminal
ts=lambda s:datetime.fromisoformat(s.replace('Z','+00:00'))
ver=lambda s:tuple(int(x) for x in re.findall(r'\d+',s or '')[:3])
def read(root,since):
    """per transcript: main-conversation requests and compactions in time order. Copied history is counted once."""
    seen=set();out=[]
    for f in sorted(glob.glob(os.path.join(root,'**','*.jsonl'),recursive=True)):
        if os.sep+'subagents'+os.sep in f or os.path.getmtime(f)<since.timestamp():continue
        ev={}
        with open(f,encoding='utf-8',errors='ignore') as fh:L=[l for l in fh if '"usage"' in l and '"assistant"' in l or 'compact_boundary' in l]
        for l in L:
            try:d=json.loads(l);t=ts(d['timestamp'])
            except (ValueError,KeyError,TypeError,AttributeError):continue
            if d.get('isSidechain'):continue
            if d.get('subtype')=='compact_boundary':
                k='c'+str(d.get('uuid') or t);ev[k]=dict(t=t,kind='compact',auto=(d.get('compactMetadata') or {}).get('trigger')=='auto',pre=(d.get('compactMetadata') or {}).get('precomputed') is True)
            elif d.get('type')=='assistant':
                m=d.get('message') or {};u=m.get('usage') or {};w=u.get('cache_creation_input_tokens') or 0
                ctx=(u.get('input_tokens') or 0)+w+(u.get('cache_read_input_tokens') or 0)
                if not ctx:continue
                k='r'+str(d.get('requestId') or m.get('id') or t);old=ev.get(k)
                # one request is stored as several lines: keep the first start, the last end and the last stop reason
                ev[k]=dict(t=old['t'] if old else t,end=t,kind='req',ctx=ctx,w=w,h1=(u.get('cache_creation') or {}).get('ephemeral_1h_input_tokens') or 0,
                    m5=(u.get('cache_creation') or {}).get('ephemeral_5m_input_tokens') or 0,stop=m.get('stop_reason') or (old or {}).get('stop'),ver=d.get('version'),entry=str(d.get('entrypoint') or ''))
        new=[v for k,v in ev.items() if k not in seen];seen|=set(ev)
        out.append(sorted(new,key=lambda e:e['t']))
    return out
def power():
    """macOS: times the computer went to sleep, and the start of the log. None = not available."""
    if platform.system()!='Darwin':return None
    try:o=subprocess.run(['pmset','-g','log'],capture_output=True,text=True,errors='ignore',timeout=60).stdout
    except (OSError,subprocess.TimeoutExpired):return None
    p=re.compile(r'^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d [+-]\d{4}) (.*)');first=None;S=[]
    for l in o.splitlines():
        m=p.match(l)
        if not m:continue
        t=datetime.strptime(m[1],'%Y-%m-%d %H:%M:%S %z');first=first or t
        if 'Entering Sleep' in m[2]:S.append(t)
    return (first,sorted(S)) if first else None
def reason(a,pw):
    """a condition for idle compaction that the records show was not met, or None"""
    if a['entry'].startswith('sdk'):return 'headless run (claude -p or SDK)'
    if ver(a['ver'])<FIRST:return 'version before 2.1.299'
    if a['m5'] and not a['h1']:return 'on the 5-minute cache'
    if a['ctx']<200000:return 'under 200k tokens (the default threshold)'
    if a['stop']=='tool_use':return 'stopped on a tool call or question'
    if pw and pw[0]<=a['end']:
        i=bisect.bisect_left(pw[1],a['end'])
        if i<len(pw[1]) and pw[1][i]<=a['end']+timedelta(minutes=IDLE[1]):return 'computer went to sleep'
        return None
    return 'sleep unknown'
def gaps(sessions,since,min_gap,min_tok,pw):
    G=[]
    for ev in sessions:
        last=None;comp=[]
        for e in ev:
            if e['kind']=='compact':comp.append(e);continue
            if last and last['end']>=since and e['t']-last['end']>=timedelta(minutes=min_gap) and last['ctx']>=min_tok:
                # the terminal compacts at about 55 minutes; VS Code and the desktop app can apply a summary made in the meantime later
                if any(c['pre'] or c['auto'] and IDLE[0]<=(c['t']-last['end']).total_seconds()/60<=IDLE[1] for c in comp):res,why='idle',None
                elif comp:res,why='other',None
                elif e['w']*2>=last['ctx']:res,why='rewrote',reason(last,pw)
                else:res,why='kept',None
                G.append(dict(start=last['end'],hours=(e['t']-last['end']).total_seconds()/3600,ctx=last['ctx'],w=e['w'],res=res,why=why,ver=last['ver']))
            last=e;comp=[]
    return sorted(G,key=lambda g:g['start'])
def show(G,days,min_gap,min_tok,lst):
    n=Counter(g['res'] for g in G);R=[g for g in G if g['res']=='rewrote'];k=lambda x:f'{x/1000:,.0f}k'
    print(f"Last {days} days: {len(G)} breaks of {min_gap}+ min with {k(min_tok)}+ tokens of context")
    if not G:print('Nothing to check. Try --days 90 or --min-tokens 100000.');return
    print(f"  compacted while you were away   {n['idle']}\n  context rewritten on return     {n['rewrote']}")
    if n['other']:print(f"  compacted at another time       {n['other']}")
    if n['kept']:print(f"  neither (cache still warm, or a new smaller context)  {n['kept']}")
    if R:
        w=sorted(g['w'] for g in R);print(f"  tokens rewritten: {k(sum(w))} in total, median {k(w[len(w)//2])}\n\nPossible reasons for the {len(R)} rewrites")
        for r,c in Counter(g['why'] or 'none found' for g in R).most_common():print(f'  {c:4}  {r}')
    D=defaultdict(Counter)
    for g in G:D[g['start'].astimezone().strftime('%Y-%m-%d %a')][g['res']]+=1
    print('\nBy day (local time)       compacted  rewritten')
    for d,c in sorted(D.items()):print(f"  {d:22}{c['idle']:9}{c['rewrote']:11}")
    if any(g['why'] is None for g in R):print('\n"none found": the records show no unmet condition (they cannot show whether the session was still open). If these bunch up before your weekly reset, compare with\nhttps://github.com/anthropics/claude-code/issues/113407 (idle compaction reported as skipped near a usage limit).')
    if lst:
        print('\nstart (local)     hours  context  rewritten  result    version   possible reason')
        for g in G:print(f"{g['start'].astimezone():%Y-%m-%d %H:%M}  {g['hours']:5.1f}  {k(g['ctx']):>7}  {k(g['w']):>9}  {g['res']:8}  {g['ver'] or '?':8}  {(g['why'] or 'none found') if g['res']=='rewrote' else ''}")
def main(a):
    o={'--days':30,'--min-gap':60,'--min-tokens':200000,'--dir':os.path.expanduser('~/.claude/projects')};lst=False
    while a:
        x=a.pop(0)
        if x=='--list':lst=True
        elif x in o and a:o[x]=type(o[x])(a.pop(0))
        else:print(__doc__);return 0 if x in('-h','--help') else 2
    since=datetime.now(timezone.utc)-timedelta(days=o['--days'])
    show(gaps(read(os.path.expanduser(o['--dir']),since),since,o['--min-gap'],o['--min-tokens'],power()),o['--days'],o['--min-gap'],o['--min-tokens'],lst);return 0
if __name__=='__main__':sys.exit(main(sys.argv[1:]))
