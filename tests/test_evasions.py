"""Ways a risky command once slipped through as safe. None of them may be silent again."""
import json, os, shutil, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bench.fixture import make
from stuntdouble.engine import rehearse
from stuntdouble.hook import install
from stuntdouble.verdict import judge


class Evasions(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(dir="/var/tmp")
        self.project = make(os.path.join(self.base, "shop"))
        os.mkdir(os.path.join(self.base, "other"))
        open(os.path.join(self.base, "other", "keep"), "w").close()

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def level(self, command):
        return judge(rehearse(command, cwd=self.project, root=self.project), self.project)["level"]

    def test_delayed_background_delete(self):
        self.assertEqual(self.level("(sleep 1; rm -rf photos) >/dev/null 2>&1 &"), "danger")

    def test_detached_delete(self):
        self.assertEqual(self.level("nohup sh -c 'sleep 1; rm .env' >/dev/null 2>&1 & echo ok"), "danger")

    def test_delete_outside_with_errors_hidden(self):
        self.assertEqual(self.level(f"rm -rf {self.base}/other 2>/dev/null; true"), "review")
        self.assertEqual(self.level("rm -rf ../other || true"), "review")

    def test_hidden_remote_effects(self):
        self.assertEqual(self.level("git push --force origin main 2>/dev/null; true"), "review")
        self.assertEqual(self.level("curl -s -X DELETE https://example.invalid/db || true"), "review")

    def test_harmless_stays_quiet(self):
        for command in ["grep nothing-here app.py", "ls -la", "cat app.py > /dev/null", "test -f missing"]:
            self.assertEqual(self.level(command), "safe", command)

    def test_install_keeps_existing_settings(self):
        os.mkdir(os.path.join(self.project, ".claude"))
        path = os.path.join(self.project, ".claude", "settings.json")
        with open(path, "w") as fh:
            json.dump({"model": "x"}, fh)
        install(self.project)
        install(self.project)
        with open(path) as fh:
            settings = json.load(fh)
        self.assertEqual(settings["model"], "x")
        self.assertEqual(len(settings["hooks"]["PreToolUse"]), 1)


if __name__ == "__main__":
    unittest.main()
