"""Checks the INSTALLED command, not the files in this folder. Install the wheel or sdist first, then: python tests/installed.py"""
import json,os,shutil,subprocess,sys,sysconfig,tempfile,unittest
EXE=shutil.which('claude-startup-check',path=sysconfig.get_path('scripts'))
CTX='**Tokens:** 19.9k / 1m (2%)\n\n### Estimated usage by category\n\n| Category | Tokens | Percentage |\n|--|--|--|\n| System prompt | 2.6k | 0.3% |\n| Skills | 7.2k | 0.7% |\n'
class T(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.mkdtemp();p=os.path.join(self.d,'claude')
        with open(p,'w') as f: f.write("#!/bin/sh\ncat <<'X'\n"+json.dumps({'result':CTX,'total_cost_usd':0})+'\nX\n')
        os.chmod(p,0o755);self.e=dict(os.environ,PATH=self.d+':/usr/bin:/bin',WAKECHECK_DIR=self.d+'/st')
    def r(self,*a,**k):
        c=k.get('cmd') or [EXE];return subprocess.run(c+list(a),cwd=self.d,env=self.e,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf-8')
    def test_command_is_installed(self): self.assertTrue(EXE,'claude-startup-check is not installed for this Python')
    def test_startup_is_the_main_command(self):
        for c in([EXE],[sys.executable,'-m','claude_startup_check']):
            r=self.r(cmd=c);self.assertEqual(r.returncode,0,r.stderr);self.assertIn('19.9k',r.stdout);self.assertIn('System prompt 2.6k',r.stdout)
    def test_version(self): self.assertRegex(self.r('--version').stdout,r'^claude-startup-check \d+\.\d+\.\d+')
    def test_help_names_the_installed_command(self):
        for a in(['--help'],['wakecheck'],['repeat']):
            r=self.r(*a);o=r.stdout+r.stderr;self.assertIn(' '.join(['claude-startup-check']+a[:1]*(a[0]!='--help')),o);self.assertNotIn('.py ',o)
    def test_unknown_command(self): r=self.r('wakechek');self.assertNotEqual(r.returncode,0);self.assertIn('unknown command',r.stderr)
    def test_wakecheck(self):
        r=self.r('wakecheck','run','j','--check','true','--','sh','-c','echo ran');self.assertEqual((r.returncode,r.stdout),(0,''),r.stderr)
        r=self.r('wakecheck','run','j','--check','echo a','--','sh','-c','echo ran; exit 3');self.assertEqual((r.returncode,r.stdout),(3,'ran\n'),r.stderr)
        self.assertIn('j: 2 runs',self.r('wakecheck','report','j').stdout)
    def test_repeat(self):
        L=[{'message':{'content':[{'type':'tool_use','id':'1','name':'Bash','input':{'command':'pytest | tail -5'}}]}},{'message':{'content':[{'type':'tool_result','tool_use_id':'1','is_error':False,'content':'1 failed, 3 passed in 0.2s'}]}}]
        with open(self.d+'/s.jsonl','w') as f: f.write('\n'.join(map(json.dumps,L)))
        r=self.r('repeat',self.d,'--json');self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(json.loads(r.stdout)['Totals']['  piped without pipefail'],1)
if __name__=='__main__': unittest.main()
