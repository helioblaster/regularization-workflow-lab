import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

APP=pathlib.Path(__file__).resolve().parents[1]/"app.py"

class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db=pathlib.Path(self.tmp.name)/"test.sqlite"
    def run_cli(self,*args,code=0):
        p=subprocess.run([sys.executable,str(APP),"--db",str(self.db),*args],
                         capture_output=True,text=True,timeout=10)
        self.assertEqual(p.returncode,code,p.stdout+p.stderr)
        return json.loads(p.stdout)
    def new(self,kind="registration"):
        return self.run_cli("create","FIC-1",kind)
    def doc(self,d):
        return self.run_cli("evidence","FIC-1",d)
    def approval(self,v,code=0):
        return self.run_cli("approve","FIC-1","--reviewer","reviewer-demo","--version",str(v),code=code)
    def complete(self):
        self.new()
        self.doc("form")
        return self.doc("identity")
    def test_initial_pending(self):
        r=self.new()
        self.assertEqual(r["status"],"pending")
        self.assertEqual(r["missing"],["form","identity"])
        self.assertEqual(r["version"],0)
    def test_duplicate_create(self):
        self.new()
        self.run_cli("create","FIC-1","registration",code=2)
        self.assertEqual(len(self.run_cli("audit","FIC-1")),1)
    def test_review_never_auto_approves(self):
        r=self.complete()
        self.assertEqual(r["suggestion"],"human_review")
        self.assertEqual(r["status"],"pending")
    def test_approve_valid(self):
        self.complete()
        self.assertEqual(self.approval(2)["status"],"approved")
        self.assertEqual(self.run_cli("assess","FIC-1")["version"],3)
    def test_incomplete_rejected(self):
        self.new()
        self.doc("identity")
        self.assertIn("incompleta",self.approval(1,2)["error"])
        self.assertEqual(self.run_cli("assess","FIC-1")["version"],1)
    def test_stale_review_rejected(self):
        self.complete()
        self.assertIn("desatualizada",self.approval(1,2)["error"])
    def test_repeated_evidence_no_duplicate_audit(self):
        self.new()
        self.assertEqual(self.doc("form")["version"],1)
        self.assertEqual(self.doc("form")["version"],1)
        self.assertEqual(len(self.run_cli("audit","FIC-1")),2)
    def test_approval_twice(self):
        self.complete()
        self.approval(2)
        self.approval(3,2)
        self.assertEqual(len(self.run_cli("audit","FIC-1")),4)
    def test_approved_frozen(self):
        self.complete()
        self.approval(2)
        self.run_cli("evidence","FIC-1","identity",code=2)
    def test_renewal_checklist(self):
        self.new("renewal")
        self.doc("form")
        self.assertEqual(self.doc("previous_certificate")["missing"],[])
    def test_wrong_document(self):
        self.new("renewal")
        self.run_cli("evidence","FIC-1","identity",code=2)
        self.assertEqual(self.run_cli("assess","FIC-1")["version"],0)
    def test_missing_case(self):
        self.run_cli("assess","missing",code=2)
    def test_review_actor_required(self):
        self.complete()
        self.run_cli("approve","FIC-1","--reviewer"," ","--version","2",code=2)
    def test_audit_content(self):
        self.complete()
        self.approval(2)
        a=self.run_cli("audit","FIC-1")
        self.assertEqual([r["action"] for r in a],["created","evidence_added","evidence_added","approved"])
        self.assertEqual(a[-1]["actor"],"reviewer-demo")
        self.assertEqual(a[-1]["details"],{"reviewed_version":2})
    def test_sql_parameterization(self):
        s="x'); DROP TABLE cases;--"
        self.run_cli("create",s,"registration")
        self.assertEqual(self.run_cli("assess",s)["case_id"],s)
        self.new()

if __name__=="__main__":
    unittest.main()
