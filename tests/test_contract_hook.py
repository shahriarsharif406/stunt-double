import json, os, shutil, tempfile, unittest
from unittest import mock
from stuntdouble import contract, hook
from stuntdouble.engine import Change, Rehearsal


class ContractTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(dir="/var/tmp")
        self.r = Rehearsal("x", self.d, 0, "", changes=[Change("deleted", "build/a.o"), Change("deleted", "notes.txt")])
        self.base = {"level": "safe", "findings": []}

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_flags_what_the_request_did_not_cover(self):
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test-only"}):
            c = contract.draft("clean the build", "x", self.d, call=lambda p, k: (json.dumps(
                {"summary": "clean build", "may_delete": ["build/*"]}), "stand-in"))
        v = contract.enforce(c, self.r, self.d, self.base)
        self.assertEqual((v["level"], [f["path"] for f in v["findings"]]), ("danger", ["notes.txt"]))

    def test_model_cannot_lower_the_verdict(self):
        worst = {"level": "danger", "findings": [{"level": "danger", "reason": "r", "path": "p"}]}
        v = contract.enforce({"summary": "", "may_delete": ["build/*", "notes.txt"], "may_modify": []}, self.r, self.d, worst)
        self.assertEqual(v["level"], "danger")

    def test_wildcard_everything_is_ignored(self):
        v = contract.enforce({"summary": "", "may_delete": ["*", "**/*"], "may_modify": []}, self.r, self.d, self.base)
        self.assertEqual(len(v["findings"]), 2)

    def test_bad_reply_or_no_key_means_no_contract(self):
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "test-only"}):
            self.assertIsNone(contract.draft("t", "c", self.d, call=lambda p, k: ("not json", "stand-in")))
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(contract.draft("t", "c", self.d))


class HookTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(dir="/var/tmp")
        with open(os.path.join(self.d, ".env"), "w") as fh:
            fh.write("K=1")

    def tearDown(self):
        shutil.rmtree(self.d)

    def event(self, cmd):
        return {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": self.d}

    def test_danger_asks_with_the_real_effect(self):
        out = hook.respond(self.event("rm .env"))["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "ask")
        self.assertIn(".env", out["permissionDecisionReason"])
        self.assertTrue(os.path.exists(os.path.join(self.d, ".env")))

    def test_safe_stays_silent_and_never_auto_approves(self):
        self.assertIsNone(hook.respond(self.event("ls")))


if __name__ == "__main__":
    unittest.main()
