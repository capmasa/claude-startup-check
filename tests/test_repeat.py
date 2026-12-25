import json,os,sys,tempfile,unittest
sys.path.insert(0,os.path.join(os.path.dirname(__file__),".."))
import repeat
def L(i,cmd,out,err=False,name='Bash',inp=None): return [json.dumps({'message':{'content':[{'type':'tool_use','id':i,'name':name,'input':inp or {'command':cmd}}]}}),json.dumps({'message':{'content':[{'type':'tool_result','tool_use_id':i,'is_error':err,'content':out}]}})]
class T(unittest.TestCase):
    def run_(self,*ss):
        d=tempfile.mkdtemp();P=[]
        for i,s in enumerate(ss):
            p=os.path.join(d,f'{i}.jsonl');f=open(p,'w');f.write('\n'.join(s)+'\n');f.close();P.append(p)
        return repeat.analyze(P)
    def test_pipe_fail(self):
        r=self.run_(L('1','pytest -q | tail -5','1 failed, 3 passed in 0.2s'))['集計']
        self.assertEqual((r['検査をパイプでつないだ'],r['パイプでpipefailなし'],r['失敗したのにエラー扱いでない']),(1,1,1))
    def test_redirect_then_pipe(self):
        for c in('python3 -m unittest discover 2>&1 | tail -25','pytest 2>&1 | grep -v DEBUG | tail -4','npm test &> /dev/stdout | cat','sed -i s/a/b/ x && git diff && pytest 2>&1 | tail -5'):
            r=self.run_(L('1',c,'FAILED (failures=2)\nRan 73 tests in 0.1s'))['集計'];self.assertEqual((r['検査をパイプでつないだ'],r['パイプでpipefailなし'],r['失敗したのにエラー扱いでない']),(1,1,1),c)
        self.assertNotIn('検査をパイプでつないだ',self.run_(L('1','pytest > out.txt 2>&1','ok'))['集計'])
    def test_pipefail_and_error(self):
        r=self.run_(L('1','set -o pipefail; npm test 2>&1 | tail -5','Tests: 1 failed, 2 passed',True))['集計']
        self.assertEqual(r['検査をパイプでつないだ'],1);self.assertNotIn('パイプでpipefailなし',r);self.assertNotIn('失敗したのにエラー扱いでない',r)
    def test_rerun(self):
        e=L('2','','ok',name='Edit',inp={'file_path':'SECRET.py'})
        r=self.run_(L('1','pytest','3 passed in 1s')+L('5','pytest tests/a.py','3 passed in 1s')+L('3','pytest | tail -3','3 passed in 1s')+e+L('4','pytest','3 passed in 1s'))['集計']
        self.assertEqual((r['同じ検査の再実行（編集なし）'],r['同じ検査の再実行（編集あと）']),(1,1))
    def test_heredoc_dup_broken(self):
        s=L('1',"cat > a.txt <<'E'\npytest\nE",'');r=self.run_(s+s+['{broken',json.dumps({'message':{'content':[{'type':'tool_use','id':'9','name':'Bash','input':{'command':'echo "x'}}]}})])['集計']
        self.assertNotIn('検査の実行',r);self.assertEqual((r['重複した記録'],r['読めない行'],r['結果のない呼び出し'],r['解析できないコマンド']),(1,1,1,1))
    def test_quoted_pipe(self): self.assertEqual([x[:2] for x in repeat.segs('grep "a|b" x && pytest')],[('grep',False),('test',False)])
    def test_sequences(self):
        s=lambda k:L(k+'a','npm run lint','')+L(k+'b','npm run typecheck','')+L(k+'c','npm test','')
        r=self.run_(s('1'),s('2'),s('3'));self.assertEqual(r['続けて行う手順（3セッション以上）'][0],{'手順':'lint → typecheck → test','回数':3,'セッション数':3})
        self.assertEqual(self.run_(s('1'),s('2'))['続けて行う手順（3セッション以上）'],[])
    def test_kinds(self):
        for c,k in {'npm run typecheck':'typecheck','npm t':'test','cargo clippy':'lint','go vet ./...':'lint','pnpm test:unit':'test','npx tsc --noEmit':'typecheck','make deploy':'make','CI=1 pytest -k a':'test'}.items(): self.assertEqual(repeat.segs(c)[0][0],k,c)
    def test_review_cases(self):
        n=lambda c,k,out='1 failed in 1s':self.run_(L('1',c,out))['集計'].get(k,0)
        p='パイプでpipefailなし'
        self.assertEqual([n(c,p) for c in('set +o pipefail; pytest | tail','pytest tests/test_pipefail.py | tail','(pytest) | tail','(cd a && pytest) 2>&1 | tail','set -euo pipefail; pytest | tail','pytest |& tail')],[1,1,1,1,0,1])
        for c in('cat <<END-DATA\npytest\nEND-DATA','npm run prototype','echo "|" pytest',"python3 - <<'E'\nE",'git commit -m "run; pytest"'): self.assertEqual(n(c,'検査の実行'),0,c)
        r=self.run_(L('1','pytest && sed -i s/a/b/ x && pytest','ok'))['集計'];self.assertEqual(r.get('同じ検査の再実行（編集あと）'),1);self.assertNotIn('同じ検査の再実行（編集なし）',r)
        r=self.run_(L('1','pytest','ok')+L('2','echo 1 > a.py','')+L('3','pytest > /tmp/log 2>&1; pytest 2>/dev/null','ok'))['集計'];self.assertEqual(r.get('検査の実行'),3)
    def test_unreadable_file(self): self.assertEqual(repeat.analyze(['/nonexistent/private.jsonl'])['集計'],{'読めないファイル':1})
    def test_private(self):
        r=json.dumps(self.run_(L('1','mysecrettool --token=abc /Users/x && git push secretremote','SECRETOUT')),ensure_ascii=False)
        for w in('mysecrettool','abc','secretremote','SECRETOUT','/Users'): self.assertNotIn(w,r)
unittest.main()
