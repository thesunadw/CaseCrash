import json
import sys
import tempfile
import unittest
from pathlib import Path
from casecrush.core import Result, classify, shrink, parse_counted, run, main

class CoreTests(unittest.TestCase):
    def test_comparison(self):
        a,b=Result('ok','1\n2','',0),Result('ok','1 2\n','',0)
        self.assertEqual(classify(a,b),'pass')
        self.assertEqual(classify(a,b,'exact'),'wrong_answer')
    def test_status(self):
        a=Result('ok','','',0)
        self.assertEqual(classify(a,Result('timeout','','',1)),'candidate_timeout')
        self.assertEqual(classify(a,Result('error','','',1)),'candidate_error')
        self.assertEqual(classify(Result('error','','',1),a),'reference_error')
    def test_shrink_counted(self):
        data='4\n-18 -4 -8 -3\n'
        result, attempts=shrink(data,'counted_ints',lambda d:max(parse_counted(d))<0,50)
        self.assertEqual(result,'1\n-1\n')
        self.assertLessEqual(attempts,50)
    def test_shrink_lines(self):
        result,_=shrink('a\nbad\nc\n','lines',lambda d:'bad' in d,50)
        self.assertEqual(result,'bad\n')
    def test_budget(self):
        result,n=shrink('3\n4 5 6\n','counted_ints',lambda d:True,0)
        self.assertEqual((result,n),('3\n4 5 6\n',0))
    def test_invalid_counted(self):
        self.assertEqual(shrink('4\n1\n','counted_ints',lambda d:True,100),('4\n1\n',0))
    def test_timeout(self):
        with tempfile.TemporaryDirectory() as d:
            r=run([sys.executable,'-c','import time; time.sleep(2)'],'',.1,d)
            self.assertEqual(r.status,'timeout')
    def test_integration_and_html_escape(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); cfg=root/'config.json'; out=root/'report'
            cfg.write_text(json.dumps({'generator':['{python}','-c','import sys; sys.stdout.buffer.write(b"<script>\\n")'],
                'reference':['{python}','-c','print(1)'], 'candidate':['{python}','-c','print(0)']}))
            self.assertEqual(main([str(cfg),'--cases','1','--out',str(out)]),1)
            self.assertEqual((out/'counterexample.in').read_bytes(),b'<script>\n')
            self.assertIn('&lt;script&gt;', (out/'report.html').read_text())
            self.assertNotIn('<script>', (out/'report.html').read_text())

    def test_crlf_saved_and_replayed_exactly(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); cfg=root/'config.json'; out=root/'report'; replay=root/'replay'
            data=b'line\r\n'
            actual=b'line\n'
            cfg.write_text(json.dumps({
                'generator':['{python}','-c',f'import sys; sys.stdout.buffer.write({data!r})'],
                'reference':['{python}','-c','import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())'],
                'candidate':['{python}','-c',f'import sys; sys.stdout.buffer.write({actual!r})'],
                'compare':'exact'}))
            self.assertEqual(main([str(cfg),'--cases','1','--out',str(out)]),1)
            for name, expected in [('original.in',data),('counterexample.in',data),
                                   ('expected.out',data),('actual.out',actual)]:
                self.assertEqual((out/name).read_bytes(),expected)
            # Normalizing CRLF to LF would make these programs agree and lose the failure.
            self.assertEqual(main([str(cfg),'--replay',str(out/'counterexample.in'),
                                   '--out',str(replay)]),1)
            for name in ('original.in','counterexample.in','expected.out','actual.out'):
                self.assertEqual((replay/name).read_bytes(),(out/name).read_bytes())
    def test_success(self):
        with tempfile.TemporaryDirectory() as d:
            cfg=Path(d)/'config.json'; cmd=['{python}','-c','print(1)']
            cfg.write_text(json.dumps(dict(generator=cmd,reference=cmd,candidate=cmd)))
            self.assertEqual(main([str(cfg),'--cases','1']),0)

if __name__=='__main__': unittest.main()
