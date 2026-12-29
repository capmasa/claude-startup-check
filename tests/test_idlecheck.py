import unittest,os,sys,json,tempfile
from datetime import datetime,timedelta,timezone
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import idlecheck as I
T0=datetime(2026,12,1,9,0,tzinfo=timezone.utc);M=lambda m:T0+timedelta(minutes=m);S=T0-timedelta(days=1)
z=lambda t:t.isoformat().replace('+00:00','Z')
def req(m,ctx,w,rid,stop='end_turn',ver='2.1.358',entry='cli',five=False,**k):
    c={'ephemeral_5m_input_tokens':w if five else 0,'ephemeral_1h_input_tokens':0 if five else w}
    return dict(type='assistant',timestamp=z(M(m)),requestId=rid,version=ver,entrypoint=entry,message=dict(stop_reason=stop,usage=dict(input_tokens=2,cache_creation_input_tokens=w,cache_read_input_tokens=ctx-w-2,cache_creation=c)),**k)
def comp(m,trig='auto'):return dict(type='system',subtype='compact_boundary',uuid=f'u{m}',timestamp=z(M(m)),compactMetadata=dict(trigger=trig,preTokens=300000))
A=lambda **k:req(0,300000,1000,'a',**k)
COLD=req(120,301000,300000,'b')
class T(unittest.TestCase):
    def g(s,*files,pw=(S,[]),tok=200000):
        d=tempfile.mkdtemp()
        for i,f in enumerate(files):
            os.makedirs(f'{d}/p',exist_ok=True)
            with open(f'{d}/p/{i}.jsonl','w') as o:
                for e in f:o.write((e if isinstance(e,str) else json.dumps(e))+'\n')
        return I.gaps(I.read(d,S),S,60,tok,pw)
    def one(s,*e,**k):
        G=s.g(list(e),**k);s.assertEqual(len(G),1);return G[0]['res'],G[0]['why']
    def test_idle(s):s.assertEqual(s.one(A(),comp(55),req(120,30000,20000,'b')),('idle',None))
    def test_summary_applied_on_return(s):
        c=comp(119);c['compactMetadata']['precomputed']=True;s.assertEqual(s.one(A(),c,req(120,30000,20000,'b')),('idle',None))
    def test_manual_or_late_is_not_idle(s):
        for c in(comp(55,'manual'),comp(119)):s.assertEqual(s.one(A(),c,req(120,30000,20000,'b'))[0],'other')
    def test_rewrite_none_found(s):s.assertEqual(s.one(A(),COLD),('rewrote',None))
    def test_warm(s):s.assertEqual(s.one(A(),req(61,301000,1000,'b'))[0],'kept')
    def test_reasons(s):
        for k,w in((dict(entry='sdk-cli'),'headless'),(dict(ver='2.1.298'),'version'),(dict(five=True),'5-minute'),(dict(stop='tool_use'),'tool call')):s.assertIn(w,s.one(A(**k),COLD)[1])
        s.assertIn('under 200k',s.one(req(0,150000,1000,'a'),req(120,151000,150000,'b'),tok=100000)[1])
    def test_sleep(s):
        s.assertIn('sleep',s.one(A(),COLD,pw=(S,[M(20)]))[1]);s.assertIsNone(s.one(A(),COLD,pw=(S,[M(-5),M(70)]))[1])
        for p in(None,(M(5),[])):s.assertEqual(s.one(A(),COLD,pw=p)[1],'sleep unknown')
    def test_one_request_in_several_lines(s):
        s.assertIn('tool call',s.one(A(stop=None),req(1,300000,1000,'a',stop='tool_use'),COLD)[1])
    def test_short_or_small_is_ignored(s):s.assertEqual(s.g([A(),req(59,300000,300000,'b')]),[]);s.assertEqual(s.g([req(0,199000,1,'a'),COLD]),[])
    def test_copied_history_counted_once(s):s.assertEqual(len(s.g([A(),COLD],[A(),COLD])),1)
    def test_sidechain_and_broken_lines(s):s.assertEqual(s.one(A(),req(60,5000,5000,'x',isSidechain=True),'{"usage" "assistant"','[1,"usage","assistant"]',COLD),('rewrote',None))
if __name__=='__main__':unittest.main()
