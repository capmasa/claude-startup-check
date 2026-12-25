import unittest,subprocess,os,tempfile,json,sys
W=[sys.executable,os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'wakecheck.py')]
class T(unittest.TestCase):
    def setUp(s):s.d=tempfile.mkdtemp();s.e={**os.environ,'WAKECHECK_DIR':s.d+'/st'}
    def r(s,check,agent='echo x >> ran',*o):
        p=subprocess.run(W+['run','j',*o,'--check',check,'--','sh','-c',agent],cwd=s.d,env=s.e,capture_output=True,text=True);return p.returncode
    def n(s):
        try:return len(open(s.d+'/ran').readlines())
        except OSError:return 0
    def last(s):return json.loads(open(s.d+'/st/j.log').readlines()[-1])
    def test_empty_skips(s):s.r('true');s.assertEqual(s.n(),0);s.assertEqual(s.last()['why'],'empty')
    def test_work_then_seen(s):C='echo x >> ran','--changes';s.r('echo a',*C);s.r('echo a',*C);s.assertEqual(s.n(),1);s.r('echo b',*C);s.assertEqual(s.n(),2)
    def test_same_name_again_is_work_by_default(s):s.r('echo a');s.r('echo a');s.assertEqual(s.n(),2)
    def test_broken_check_starts(s):
        for c in('exit 1','no_such_command_x'):s.r(c)
        s.assertEqual(s.n(),2);s.assertEqual(s.last()['why'],'check-failed')
    def test_timeout_starts(s):s.r('sleep 5','echo x >> ran','--check-timeout','1');s.assertEqual(s.n(),1)
    def test_failed_agent_is_offered_again(s):
        s.assertEqual(s.r('echo a','echo x >> ran; exit 3','--changes'),3);s.r('echo a','echo x >> ran','--changes');s.assertEqual(s.n(),2);s.r('echo a','echo x >> ran','--changes');s.assertEqual(s.n(),2)
    def test_arrival_during_run(s):
        open(s.d+'/q','w').write('1\n');s.r('cat q','echo x >> ran; echo 2 >> q','--changes');s.r('cat q','echo x >> ran','--changes');s.assertEqual(s.n(),2)
    def test_max_skips(s):
        for _ in range(4):s.r('true','echo x >> ran','--max-skips','3')
        s.assertEqual(s.n(),1)
    def test_corrupt_state_starts(s):s.r('echo a','echo x >> ran','--changes');open(s.d+'/st/j.json','w').write('{');s.r('echo a','echo x >> ran','--changes');s.assertEqual(s.n(),2)
    def test_shadow_never_skips_and_grades(s):
        s.r('true','echo x >> ran','--shadow','--did','cat ran 2>/dev/null; true');s.r('true','true','--shadow','--did','cat ran');s.assertEqual(s.n(),1)
        o=subprocess.run(W+['report','j'],env=s.e,capture_output=True,text=True).stdout
        s.assertIn('MISS 1/1',o);s.assertIn('skip 1/1',o)
    def test_same_work_after_empty_is_new(s):
        for c in('echo a','true','echo a'):s.r(c,'echo x >> ran','--max-skips','0','--changes')
        s.assertEqual(s.n(),2)
    def test_crashed_shadow_run_is_not_graded(s):s.r('true','exit 1','--shadow','--did','echo');s.assertIsNone(s.last()['did'])
    def test_signal_exit_code(s):s.assertEqual(s.r('echo a','kill -TERM $$'),143)
    def test_log_has_no_text(s):s.r('echo SECRET');s.assertNotIn('SECRET',open(s.d+'/st/j.log').read()+open(s.d+'/st/j.json').read())
unittest.main()
