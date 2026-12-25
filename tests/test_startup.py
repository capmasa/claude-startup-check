import os,subprocess,sys,unittest
sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..'))
import startup as s
CTX='''## Context Usage

**Model:** claude-x  
**Tokens:** 19.9k / 1m (2%)

### Estimated usage by category

| Category | Tokens | Percentage |
|----------|--------|------------|
| System prompt | 2.6k | 0.3% |
| Skills | 7.2k | 0.7% |
| MCP tools (deferred) | 224 | 0.0% |
| Free space | 947.1k | 94.7% |
| Autocompact buffer | 33k | 3.3% |

### Skills

| Skill | Source | Tokens |
|-------|--------|--------|
| Private-name | User | ~290 |
'''
class T(unittest.TestCase):
    def test_parse(self): self.assertEqual(s.parse(CTX),(19900,{'System prompt':2600,'Skills':7200}))
    def test_unknown_format(self): self.assertIsNone(s.parse('hello'));self.assertIsNone(s.parse(None))
    def test_broken_number_is_not_zero(self): self.assertIsNone(s.parse('**Tokens:** N/A'));self.assertIsNone(s.parse('**Tokens:** 1.2.3k'))
    def test_finds_project_skills_from_a_subfolder(self):
        import tempfile
        d=tempfile.mkdtemp();os.makedirs(d+'/.git');os.makedirs(d+'/a/b');self.assertFalse(s.skills_here(d+'/a/b'))
        os.makedirs(d+'/.claude/skills/x');open(d+'/.claude/skills/x/SKILL.md','w').close();self.assertTrue(s.skills_here(d+'/a/b'))
    def test_num(self): self.assertEqual([s.num(x) for x in('1m','~290','1,200','3.2k','x')],[1000000,290,1200,3200,0])
    def test_unused(self): self.assertEqual(s.unused('  a  user  ~290  -  0×  never\n  b  user  ~50  1.2k  3×  today\n  c  user  -  -  0×  never'),(2,1))
    def fake(self,body,*args):
        import tempfile
        d=tempfile.mkdtemp();p=os.path.join(d,'claude');open(p,'w').write('#!/bin/sh\necho "$@" >> '+d+'/log\n'+body);os.chmod(p,0o755)
        r=subprocess.run([sys.executable,os.path.abspath(s.__file__),*args],cwd=d,env=dict(os.environ,PATH=d+':/usr/bin:/bin'),capture_output=True,text=True)
        return r,(open(d+'/log').read() if os.path.exists(d+'/log') else '')
    def test_runs_only_free_commands_by_default(self):
        import json
        r,log=self.fake("cat <<'X'\n"+json.dumps({'result':CTX,'total_cost_usd':0})+"\nX\n")
        self.assertEqual(r.returncode,0,r.stderr);self.assertNotIn('Private-name',r.stdout)
        self.assertTrue(all(l.startswith(('-p /context','-p /skill-doctor')) for l in log.strip().split('\n')),log)
    def test_stops_if_context_costs_money(self):
        import json
        r,_=self.fake("cat <<'X'\n"+json.dumps({'result':CTX,'total_cost_usd':0.1})+"\nX\n");self.assertNotEqual(r.returncode,0)
    def test_bad_tools(self): r,log=self.fake('exit 0\n','--tools','Bash;rm');self.assertNotEqual(r.returncode,0);self.assertEqual(log,'')
if __name__=='__main__': unittest.main()
