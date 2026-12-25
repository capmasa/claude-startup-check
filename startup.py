#!/usr/bin/env python3
"""How many tokens does Claude Code load before you type anything, and how much of it could you leave out?

Runs Claude Code's own `/context` command under a few startup settings and prints the difference.
`/context` and `/skill-doctor` make no model call. If one ever reports a cost, this stops. It changes no settings.

  python3 startup.py                     run it inside the project you want to check
  python3 startup.py --ja                Japanese output
  python3 startup.py --tools Bash,Read   the tools your job really needs (default: Bash,Read,Edit,Write,Grep,Glob)
  python3 startup.py --compare "PROMPT"  also run PROMPT twice, once per setup, in THIS folder (this DOES use your plan).
                                         Use a read-only prompt with no secrets in it, or a throwaway copy of the project
"""
import glob,json,os,re,shutil,subprocess,sys
CORE='Bash,Read,Edit,Write,Grep,Glob'
def num(s):
    m=re.match(r'^~?(\d[\d,]*(?:\.\d+)?)\s*([kKmM]?)$',s.strip())
    return int(float(m.group(1).replace(',',''))*{'':1,'k':1e3,'m':1e6}[m.group(2).lower()]) if m else 0
def parse(text):
    """(total, {category: tokens}) from the Markdown that /context prints; None if the format is not recognised"""
    m=re.search(r'\*\*Tokens:\*\*\s*(\S+)',text or '')
    if not m: return None
    part=text.split('Estimated usage by category')[-1].split('\n### ')[0]
    cats={a.strip():num(b) for a,b in re.findall(r'^\|\s*([A-Z][^|]*?)\s*\|\s*(~?[\d.,]+[kKmM]?)\s*\|',part,re.M)}
    if not num(m.group(1)): return None
    return num(m.group(1)),{k:v for k,v in cats.items() if not re.search(r'(?i)free space|buffer|deferred',k)}
def claude(exe,prompt,extra,timeout=90):
    try: p=subprocess.run([exe,'-p',prompt,'--output-format','json','--no-session-persistence',*extra],capture_output=True,text=True,timeout=timeout,stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired: return None
    try: o=json.loads(p.stdout)
    except ValueError: return None
    return o if isinstance(o,dict) and not o.get('is_error') else None
def skills_here(d):
    """does this folder, or one above it up to the repository root, have project skills?"""
    d=os.path.abspath(d)
    while True:
        if d!=os.path.expanduser('~') and glob.glob(os.path.join(glob.escape(d),'.claude','skills','*','SKILL.md')): return True
        if os.path.exists(os.path.join(d,'.git')) or os.path.dirname(d)==d: return False
        d=os.path.dirname(d)
def unused(text):
    """(skills listed at startup, of those never used) from /skill-doctor; names are not kept"""
    rows=re.findall(r'~(\d+)\s+\S+\s+(\d+)×',text or '')
    return len(rows),sum(b=='0' for _,b in rows)
T={'en':dict(h='Loaded before you type anything (Claude Code\'s own estimate)',d='your normal setup',p='project settings only (no personal skills, plugins or hooks)',l='only {} tools and project settings, no MCP servers',big='Biggest parts of your normal setup',sk='Skills listed at startup: {}. Never used, as far as this computer knows: {}.',
  s='For a repeated job run from a script or a schedule, try:',w=['Compare answers on your own task before you switch. A leaner setup can lose rules it needed: skills, personal CLAUDE.md, MCP tools.',
  'Keep --strict-mcp-config when you use --tools. A tool list without ToolSearch can load every MCP tool in full and cost more.',
  'In long sessions the startup part is a smaller share, so the saving is smaller too.','MCP servers that connect late may be missing from these numbers.'],
  k='This project has skills, so the Skill tool is kept. Without it, rules that live only in a skill are silently skipped.',no='Could not read /context. Update Claude Code, or run  claude -p "/context"  to see the error.',nf='Claude Code (the `claude` command) was not found.',cost='Stopped: Claude Code reported a cost for a command that should be free.',m='Warning: this project has skills, but your tool list leaves out Skill. Rules that live only in a skill will be silently skipped.',c='Same prompt, one run each, in this folder. If the first run changed files, the second did not start from the same state. One run is not proof; repeat it.',more='less'),
 'ja':dict(h='入力する前に読み込まれる量（Claude Code自身の見積もり）',d='普段の設定',p='プロジェクトの設定だけ（個人のスキル・プラグイン・フックなし）',l='道具{}個とプロジェクトの設定だけ、MCPなし',big='普段の設定で大きいもの',sk='起動時に載るスキル：{}個。このパソコンで使った記録がないもの：{}個',
  s='スクリプトや定期実行でくり返す仕事なら、次を試せます：',w=['切り替える前に、自分の仕事で答えを比べてください。スキル、個人のCLAUDE.md、MCPの道具など、必要な決まりが抜けることがあります。',
  '--tools を使うときは --strict-mcp-config も付けてください。ToolSearchのない道具の一覧は、MCPの道具をすべて読み込み、かえって増えることがあります。',
  '長い作業では、起動時の分の割合が小さくなり、効果も小さくなります。','接続の遅いMCPサーバーは、この数字に入らないことがあります。'],
  k='このプロジェクトにはスキルがあるので、Skillの道具を残しました。外すと、スキルにだけ書いた決まりが、気づかないまま抜けます。',no='/context を読めませんでした。Claude Codeを更新するか、 claude -p "/context" で表示を確かめてください。',nf='Claude Code（claude コマンド）が見つかりません。',cost='停止しました。無料のはずのコマンドで費用が報告されました。',m='注意：このプロジェクトにはスキルがありますが、指定の道具に Skill がありません。スキルにだけ書いた決まりが、気づかないまま抜けます。',c='このフォルダで同じ依頼を1回ずつ。1回目がファイルを変えていれば、2回目は同じ状態から始まっていません。1回では判断できないので、くり返してください。',more='減')}
def main(a):
    if '-h' in a or '--help' in a: return print(__doc__)
    t=T['ja' if '--ja' in a else 'en'];opt=lambda k,d:a[a.index(k)+1] if k in a and a.index(k)+1<len(a) else d
    tools=opt('--tools',CORE);has=skills_here('.');keep=has and '--tools' not in a;tools+=',Skill' if keep else '';exe=shutil.which('claude')
    if not re.match(r'^[A-Za-z,]+$',tools): sys.exit('--tools: letters and commas only')
    if not exe: sys.exit(t['nf'])
    lean=['--setting-sources','project','--strict-mcp-config','--tools',tools]
    R=[]
    for name,x in((t['d'],[]),(t['p'],['--setting-sources','project']),(t['l'].format(len(tools.split(','))),lean)):
        o=claude(exe,'/context',x);r=parse(o.get('result')) if o else None
        if not r: sys.exit(t['no'])
        if o.get('total_cost_usd'): sys.exit(t['cost'])
        R.append((name,*r))
    base=R[0][1] or 1;print('\n'+t['h']+'\n')
    for n,v,_ in R: print(f"  {v/1000:6.1f}k  {'█'*max(1,round(v/max(x[1] for x in R)*24)):<24}  {n}"+(f"  ({(1-v/base)*100:.0f}% {t['more']})" if v<base else ''))
    print('\n'+t['big']+': '+', '.join(f'{k} {v/1000:.1f}k' for k,v in sorted(R[0][2].items(),key=lambda x:-x[1])[:4] if v))
    o=claude(exe,'/skill-doctor',[])
    if o and o.get('total_cost_usd'): sys.exit(t['cost'])
    n,z=unused(o.get('result')) if o else (0,0)
    if n: print(t['sk'].format(n,z))
    if keep: print(t['k'])
    elif has and 'Skill' not in tools.split(','): print(t['m'])
    print('\n'+t['s']+'\n\n  claude -p "..." '+' '.join(lean)+'\n');[print('- '+x) for x in t['w']]
    if '--compare' in a:
        q=opt('--compare','')
        if not q: sys.exit('--compare "PROMPT"')
        print('\n'+t['c'])
        for n,x in((R[0][0],[]),(R[2][0],lean)):
            o=claude(exe,q,x,600)
            if not o: print(f'\n== {n}: failed');continue
            u=o.get('usage') or {};k=sum(u.get(i) or 0 for i in('input_tokens','cache_creation_input_tokens','cache_read_input_tokens','output_tokens'))
            print(f"\n== {n}\n   {k} tokens in total, {(o.get('duration_ms') or 0)/1000:.0f}s, {o.get('num_turns')} turns\n{(o.get('result') or '').strip()[:3000]}")
if __name__=='__main__': main(sys.argv[1:])
