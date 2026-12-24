import os, shutil, tempfile, unittest
from stuntdouble.engine import rehearse


def snapshot(root):
    out = {}
    for base, dirs, files in os.walk(root):
        for n in files:
            p = os.path.join(base, n)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, root)] = fh.read()
    return out


class EngineTest(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(dir="/var/tmp")
        self.d = os.path.join(self.base, "proj")
        os.makedirs(os.path.join(self.d, "photos"))
        os.makedirs(os.path.join(self.d, "build"))
        for rel, body in {".env": "KEY=1", "photos/a.jpg": "img", "build/x.o": "o", "app.py": "print(1)"}.items():
            with open(os.path.join(self.d, rel), "w") as fh:
                fh.write(body)
        self.before = snapshot(self.base)

    def tearDown(self):
        shutil.rmtree(self.base)

    def run_cmd(self, cmd, **kw):
        r = rehearse(cmd, cwd=self.d, root=self.d, **kw)
        self.assertEqual(snapshot(self.base), self.before, "real files must never change")
        return r, {(c.kind, c.path) for c in r.changes}

    def test_delete_modify_add(self):
        _, got = self.run_cmd("rm -rf photos .env; echo 2 >> app.py; echo n > new.txt")
        self.assertEqual(got, {("deleted", "photos/a.jpg"), ("deleted", ".env"),
                               ("modified", "app.py"), ("added", "new.txt")})

    def test_recreated_directory(self):
        _, got = self.run_cmd("rm -rf build && mkdir build && echo z > build/y.o")
        self.assertEqual(got, {("deleted", "build/x.o"), ("added", "build/y.o")})

    def test_touch_without_change_is_quiet(self):
        _, got = self.run_cmd("touch app.py; chmod 644 app.py")
        self.assertEqual(got, set())

    def test_outside_write_is_blocked(self):
        r, got = self.run_cmd("echo x > ../escape.txt")
        self.assertNotEqual(r.exit_code, 0)
        self.assertEqual(got, set())
        self.assertFalse(os.path.exists(os.path.join(self.base, "escape.txt")))

    def test_cannot_unlock_the_sandbox(self):
        r, _ = self.run_cmd(f"mount -o remount,rw / ; umount {self.d}; echo x > ../escape.txt")
        self.assertFalse(os.path.exists(os.path.join(self.base, "escape.txt")))
        self.assertNotEqual(r.exit_code, 0)

    def test_no_network(self):
        r, _ = self.run_cmd("python3 -c \"import socket; socket.create_connection(('1.1.1.1', 443), 2)\"")
        self.assertNotEqual(r.exit_code, 0)

    def test_timeout(self):
        r, _ = self.run_cmd("rm .env; sleep 30", timeout=2)
        self.assertTrue(r.timed_out)


if __name__ == "__main__":
    unittest.main()
