#!/usr/bin/env python3
"""Count repeated steps and hidden check failures in your local Claude Code history.
Read-only, no network. Commands found in the history are never executed.
Usage: python3 repeat.py <history folder>... [--days 7] [--max 20] [--json] [--ja]
Prints kinds and counts only: no arguments, file names, prompts or output. Unknown programs are shown as "other"."""
import json,os,re,sys,glob,time,shlex
from collections import Counter,defaultdict
TEST={'pytest','jest','vitest','mocha','rspec','phpunit','playwright','unittest','tox'}
LINT={'eslint','ruff','flake8','prettier','black','biome','clippy','shellcheck','pylint','stylelint'}
TYPE={'tsc','mypy','pyright'}
KNOWN=set('ls cat head tail grep rg find sed awk wc sort uniq diff cp mv rm mkdir touch chmod echo printf date curl wget jq tar unzip ssh scp docker kubectl terraform make cmake gh git npm pnpm yarn npx bun deno node python python3 pip pip3 uv poetry cargo go java mvn gradle ruby bundle php composer swift xcodebuild psql sqlite3 vercel codex claude orca kill pkill ps sleep test open xargs tee'.split())
SUBS={'git':'status diff log show add commit push pull fetch checkout switch branch merge rebase stash worktree clone rev-parse restore reset'.split(),
 'gh':'api pr issue run repo search release auth workflow label'.split(),'docker':'build run compose ps logs exec'.split()}
SKIP={'cd','export','set','source','.','true','false',':','if','then','else','fi','for','while','do','done','case','esac','{','}','(',')','[','[[','!','exit','wait','local','read','return','unset','trap','function','echo','printf'}
SUMM=re.compile(r'(\b\d+ (passed|failed)\b.* in [\d.]+s|^Tests:\s+.*\d+ (passed|failed)|^\s*Tests\s+\d+ (passed|failed)|^test result: (ok|FAILED)|^(ok|FAIL)\s+\S+\s+[\d.]+s|^Ran \d+ tests? in|^ℹ (pass|fail) \d+|^# (pass|fail) \d+)',re.M)
FAILED=re.compile(r'(\b[1-9]\d* failed\b|^test result: FAILED|^FAIL\s+\S+\s+[\d.]+s|^FAILED \((failures|errors)=|^(ℹ|#) fail [1-9])',re.M)
CHECK={'test','lint','typecheck','build'}
def heredoc(c):  # heredoc bodies are data, not commands that ran
    return re.sub(r"<<-?\s*(['\"]?)([\w.-]+)\1([^\n]*)\n(?:.*?\n)??\s*\2(?=\n|$)",r'\3',c,flags=re.S)
QUOTED=re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"",re.S)
HIDE=str.maketrans({x:chr(0xE000+i) for i,x in enumerate(';&|()<>\n')})
def edits(w):  # does this command look like it changes a file?
    if w[0]=='sed': return any(re.match(r'-[a-zA-Z]*i|--in-place',x) for x in w[1:])
    if w[0]=='tee': return True
    if w[0]=='git': return bool(set(w[1:3])&{'checkout','restore','stash','merge','pull','apply','switch','reset'})
    return any(re.match(r'\d*>{1,2}',x) and not (x.lstrip('0123456789>') or ''.join(w[q+1:q+2])).startswith('/dev/') for q,x in enumerate(w))
def segs(c):
    """[(kind, piped into the next command, fed by a pipe, words)]; words are used for comparison only and never printed"""
    c=QUOTED.sub(lambda m:m.group().translate(HIDE),re.sub(r'\\\n',' ',heredoc(c))).replace('\n',' ; ')
    c=re.sub(r'\d*>&(\d|-)|&>>?',' ',c)  # the & in 2>&1 is not a separator
    try:
        lx=shlex.shlex(c,posix=True,punctuation_chars=';&|()');lx.whitespace_split=True;lx.commenters='';t=list(lx)
    except ValueError: return None
    out=[];cur=[];fed=False;stack=[];group=None
    for x in t+[';']:
        if not (x and set(x)<=set(';&|()')): cur.append(x);continue
        for op in re.findall(r'\|\||&&|\|&|[;&|()]',x):
            pipe=op in('|','|&')
            if cur: out.append([cur,pipe,fed]);cur=[];group=None;fed=False
            elif pipe and group is not None:
                for q in out[group:]: q[1]=True
            if op=='(': stack.append(len(out));continue
            if op==')': group=stack.pop() if stack else None;continue
            fed=pipe;group=None
    r=[]
    for w,p,f in out:
        k=kind(w)
        if k: r.append((k,p,f,tuple(w)))
        if k not in CHECK and edits(w): r.append(('~edit',False,False,()))
    return r
def pipefail(c):
    m=re.findall(r'(?:^|[;&\s(])(?:set\s+([+-])[a-zA-Z]*o\s+pipefail|(setopt)\s+pipefail)',QUOTED.sub("''",c))
    return bool(m) and m[-1][0]!='+'
def kind(w):
    w=list(w)
    while w and (re.match(r'^\w+=',w[0]) or w[0] in('sudo','time','env','nohup','command','exec','timeout','uv','poetry','npx','bunx','pnpx','run','do','then','else','!','{') or re.match(r'^\d+[smh]?$',w[0])): w=w[1:]
    if not w: return None
    a=os.path.basename(w[0]);rest=[x for x in w[1:] if not x.startswith('-')]
    if a in SKIP: return None
    if a in('python','python3') and '-m' in w and w.index('-m')+1<len(w):
        m=w[w.index('-m')+1]
        if m in TEST|TYPE|LINT: a=m
    if a in TEST: return 'test'
    if a in LINT: return 'lint'
    if a in TYPE: return 'typecheck'
    s=rest[0] if rest else ''
    if a in('npm','pnpm','yarn','bun','cargo','go','make','mvn','gradle','deno'):
        s2=rest[1] if s=='run' and len(rest)>1 else s
        for pat,k in((r'^(tests?([:_-].*)?|t|check:?tests?|e2e.*)$','test'),(r'(^|[:_-])(lint|fmt|format|clippy|vet)([:_-]|$)','lint'),(r'(^|[:_-])(type-?check|types?|tsc)([:_-]|$)','typecheck'),(r'^(build|compile)','build'),(r'^(install|i|ci|add|get|mod)$','install')):
            if re.search(pat,s2): return k
        return a
    if a in SUBS: return a+' '+s if s in SUBS[a] else a
    return a if a in KNOWN else 'other'
def load(path):
    st=Counter();calls=[];res={}
    with open(path,encoding='utf-8',errors='replace') as f: L=f.readlines()
    for line in L:
        if not line.strip(): continue
        st['行']+=1
        try:o=json.loads(line)
        except ValueError: st['読めない行']+=1;continue
        m=o.get('message') if isinstance(o,dict) else None
        if not isinstance(m,dict) or not isinstance(m.get('content'),list): continue
        for b in m['content']:
            if not isinstance(b,dict): continue
            if b.get('type')=='tool_use': calls.append((b.get('id'),b.get('name') or '?',b.get('input') or {}))
            elif b.get('type')=='tool_result':
                c=b.get('content');t=c if isinstance(c,str) else '\n'.join(x.get('text','') for x in c or [] if isinstance(x,dict))
                res[b.get('tool_use_id')]=(t,bool(b.get('is_error')))
    seen=set();u=[]
    for i,n,p in calls:
        if i in seen: st['重複した記録']+=1;continue
        seen.add(i);u.append((i,n,p))
    return st,u,res
def analyze(paths):
    T=Counter();n=Counter();ns=defaultdict(set);by=Counter();seqs=Counter();sq=defaultdict(set)
    for si,path in enumerate(paths):
        try: st,calls,res=load(path)
        except OSError: T['読めないファイル']+=1;continue
        T+=st;T['セッション']+=1;steps=[];last={};edit=0
        if calls: T['道具の呼び出しがあるセッション']+=1
        for i,name,p in calls:
            T['道具の呼び出し']+=1;r=res.get(i)
            if r is None: T['結果のない呼び出し']+=1
            size=len(r[0].encode()) if r else 0
            if name in('Edit','Write','MultiEdit','NotebookEdit'): edit+=1
            if name!='Bash':
                k=[(name if name in('Read','Edit','Write','MultiEdit','NotebookEdit','Grep','Glob','Agent','Task','WebFetch','WebSearch','Skill','ToolSearch') else 'MCP' if name.startswith('mcp__') else 'other tool',False,False,())]
            else:
                T['Bash']+=1;c=p.get('command');k=segs(c) if isinstance(c,str) else None
                if k is None: T['解析できないコマンド']+=1;k=[('other',False,False,())]
                if r and SUMM.search(r[0]):
                    T['検査のまとめ行がある結果']+=1
                    f=bool(FAILED.search(r[0]))
                    if f: T['うち失敗あり']+=1
                    if f and not r[1]: T['失敗したのにエラー扱いでない']+=1
                for x,pi,_,w in k:
                    if x=='~edit': edit+=1
                    if x in CHECK:
                        T['検査の実行']+=1
                        if pi:
                            T['検査をパイプでつないだ']+=1
                            if not pipefail(c or ''): T['パイプでpipefailなし']+=1
                        if w in last: T['同じ検査の再実行（編集なし）' if last[w]==edit else '同じ検査の再実行（編集あと）']+=1
                        last[w]=edit
            k=[a for a in k if a[0]!='~edit']
            for x in {a[0] for a in k}: n[x]+=1;ns[x].add(si);by[x]+=size
            for x,_,fed,_ in k:
                if fed: continue  # filters after a pipe are not separate steps
                if not steps or steps[-1]!=x: steps.append(x)
        for L in(3,4):
            for j in range(len(steps)-L+1):
                g=tuple(steps[j:j+L])
                if len(set(g))>=3 and 'other' not in g and 'other tool' not in g: seqs[g]+=1;sq[g].add(si)
    return {'集計':dict(T),
      '単独の作業':[dict(種類=k,回数=v,セッション数=len(ns[k]),結果のKB=round(by[k]/1024)) for k,v in n.most_common(15)],
      '続けて行う手順（3セッション以上）':[dict(手順=' → '.join(g),回数=v,セッション数=len(sq[g])) for g,v in sorted(seqs.items(),key=lambda x:(-len(sq[x[0]]),-x[1])) if len(sq[g])>=3][:12]}
EN={'集計':'Totals','単独の作業':'Single steps','続けて行う手順（3セッション以上）':'Sequences seen in 3+ sessions','行':'lines','読めない行':'unreadable lines','読めないファイル':'unreadable files','重複した記録':'duplicate records','セッション':'sessions','道具の呼び出しがあるセッション':'sessions with tool calls','道具の呼び出し':'tool calls','結果のない呼び出し':'calls without a result','解析できないコマンド':'commands not parsed','検査のまとめ行がある結果':'results with a test summary line','うち失敗あり':'  of those, showing a failure','失敗したのにエラー扱いでない':'  failure shown but not flagged as an error','検査の実行':'check commands (test, lint, typecheck, build)','検査をパイプでつないだ':'  piped into another command','パイプでpipefailなし':'  piped without pipefail','同じ検査の再実行（編集なし）':'same check rerun, no edit in between','同じ検査の再実行（編集あと）':'same check rerun after an edit','種類':'kind','回数':'count','セッション数':'sessions','結果のKB':'result_KB','手順':'steps'}
def en(x): return {EN.get(k,k):en(v) for k,v in x.items()} if isinstance(x,dict) else [en(v) for v in x] if isinstance(x,list) else x
def main(a):
    if not a or a[0].startswith('-'): sys.exit(__doc__)
    o=lambda k,d:int(a[a.index(k)+1]) if k in a else d
    lim=time.time()-o('--days',7)*86400
    D=[]
    for x in a:
        if x.startswith('-'): break
        D.append(x)
    P=sorted((f for d in D for f in glob.glob(os.path.join(glob.escape(d),'*.jsonl')) if os.path.getmtime(f)>=lim),key=os.path.getmtime,reverse=True)[:o('--max',20)]
    if not P: sys.exit('No history files in range. Try --days 30, or check the folder.')
    R=analyze(P)
    if '--ja' not in a: R=en(R)
    if '--json' in a: print(json.dumps(R,ensure_ascii=False,indent=1));return
    for s,v in R.items():
        print('\n■',s)
        for x in (v.items() if isinstance(v,dict) else v): print(' ',': '.join(map(str,x)) if isinstance(x,tuple) else '  '.join(f'{p}={q}' for p,q in x.items()))
    print('\nNote: result size is not tokens or cost. A rerun with no edit may follow a change this script cannot see (your editor, another terminal), so not all of them are waste.' if '--ja' not in a else '\n注意: 結果の大きさはトークン数でも課金額でもない。「編集なしの再実行」は見えない変更（別の端末やエディタ）を含むので、すべてが無駄とは限らない。')
def cli(a):
    try: main(a)
    except (OSError,ValueError,IndexError) as e: sys.exit('Stopped: '+type(e).__name__+' (details hidden because they can contain file names)')
if __name__=='__main__': cli(sys.argv[1:])
