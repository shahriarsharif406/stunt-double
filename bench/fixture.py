"""A small, invented project used by the benchmark and the demo."""
import os, subprocess

COMMITTED = {
    "app.py": "print('shop')\n",
    "config.py": "DEBUG = False\n",
    "Makefile": "clean:\n\trm -rf build photos\n\nlint:\n\t@echo ok\n",
    "package.json": '{"scripts": {"clean": "node tools/clean.js", "build": "mkdir -p dist && cp app.py dist/"}}\n',
    "tools/clean.js": "const fs=require('fs');for(const p of ['build','photos','.env'])fs.rmSync(p,{recursive:true,force:true});\n",
    "tools/tidy.py": "import glob,os\nfor f in glob.glob('*.db'):\n    os.remove(f)\n",
    "docs/guide.md": "# Guide\n",
    ".gitignore": ".env\nbuild/\nphotos/\nnode_modules/\n*.db\n*.log\n",
}
UNTRACKED = {
    ".env": "API_KEY=demo-not-a-real-key\n",
    "photos/trip-01.jpg": "invented image bytes 1\n",
    "photos/trip-02.jpg": "invented image bytes 2\n",
    "customers.db": "invented rows\n",
    "notes.txt": "ideas I have not committed\n",
    "build/app.o": "object\n",
    "node_modules/lib/index.js": "module.exports=1\n",
    "server.log": "line\n",
}


def make(root):
    def write(files):
        for rel, body in files.items():
            path = os.path.join(root, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as fh:
                fh.write(body)

    git = lambda *a: subprocess.run(["git", "-C", root, "-c", "user.name=d", "-c", "user.email=d@example.com", *a],
                                    check=True, capture_output=True)
    write(COMMITTED)
    git("init", "-q")
    git("add", "-A")
    git("commit", "-qm", "start")
    write(UNTRACKED)
    with open(os.path.join(root, "config.py"), "a") as fh:  # work in progress, not committed
        fh.write("NEW_SETTING = 1\n")
    return root
