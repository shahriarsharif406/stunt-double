"""Rehearse a shell command on a throwaway overlay and report what it really changed."""
import json, os, shutil, stat, subprocess, sys, tempfile
from dataclasses import asdict, dataclass, field


@dataclass
class Change:
    kind: str  # deleted | modified | added
    path: str  # relative to the overlaid root
    size: int = 0


@dataclass
class Rehearsal:
    command: str
    root: str
    exit_code: int
    output: str
    timed_out: bool = False
    changes: list = field(default_factory=list)
    left_running: bool = False

    def to_dict(self):
        return asdict(self)


class SandboxUnavailable(RuntimeError):
    pass


def _files_under(path):
    if not os.path.isdir(path) or os.path.islink(path):
        yield path
        return
    empty = True
    for base, dirs, files in os.walk(path):
        links = [d for d in dirs if os.path.islink(os.path.join(base, d))]
        for name in files + links:
            empty = False
            yield os.path.join(base, name)
    if empty:
        yield path


def _size(path):
    try:
        return os.lstat(path).st_size
    except OSError:
        return 0


def _is_opaque(path):
    try:
        return os.getxattr(path, "user.overlay.opaque") == b"y"
    except OSError:
        return False


def _same(a, b):
    try:
        if os.path.islink(a) or os.path.islink(b):
            return os.path.islink(a) and os.path.islink(b) and os.readlink(a) == os.readlink(b)
        if os.lstat(a).st_mode != os.lstat(b).st_mode or _size(a) != _size(b):
            return False
        with open(a, "rb") as x, open(b, "rb") as y:
            while True:
                p, q = x.read(65536), y.read(65536)
                if p != q:
                    return False
                if not p:
                    return True
    except OSError:
        return False


def diff(lower, upper, rel=""):
    """Translate overlayfs upper-directory entries into deleted / modified / added files."""
    here = os.path.join(upper, rel)
    for name in sorted(os.listdir(here)):
        r = os.path.join(rel, name)
        up, low = os.path.join(upper, r), os.path.join(lower, r)
        st = os.lstat(up)
        existed = os.path.lexists(low)
        if stat.S_ISCHR(st.st_mode) and st.st_rdev == 0:  # whiteout
            if existed:
                for f in _files_under(low):
                    yield Change("deleted", os.path.relpath(f, lower), _size(f))
        elif stat.S_ISDIR(st.st_mode):
            if existed and not (os.path.isdir(low) and not os.path.islink(low)):
                yield Change("deleted", r, _size(low))
                existed = False
            if existed and _is_opaque(up):  # directory was removed and created again
                for f in _files_under(low):
                    if f != low and not os.path.lexists(os.path.join(upper, os.path.relpath(f, lower))):
                        yield Change("deleted", os.path.relpath(f, lower), _size(f))
            yield from diff(lower, upper, r)
        else:
            if not existed:
                yield Change("added", r, st.st_size)
            elif os.path.isdir(low) and not os.path.islink(low):
                for f in _files_under(low):
                    yield Change("deleted", os.path.relpath(f, lower), _size(f))
                yield Change("added", r, st.st_size)
            elif not _same(up, low):
                yield Change("modified", r, st.st_size)


def pick_root(cwd):
    """Watch the whole home directory when the project lives in it, so damage outside the project shows."""
    cwd = os.path.realpath(cwd)
    home = os.path.realpath(os.path.expanduser("~"))
    if home != "/" and (cwd == home or cwd.startswith(home + os.sep)):
        return home
    return cwd


def rehearse(command, cwd=".", root=None, timeout=60):
    cwd = os.path.realpath(cwd)
    root = os.path.realpath(root) if root else pick_root(cwd)
    if not sys.platform.startswith("linux") or not shutil.which("unshare"):
        raise SandboxUnavailable("needs Linux or WSL2 with util-linux 'unshare'")
    scratch_base = "/var/tmp" if root == "/tmp" or "/tmp".startswith(root + os.sep) else None
    scratch = tempfile.mkdtemp(prefix="stunt-", dir=scratch_base)
    try:
        upper, work = os.path.join(scratch, "upper"), os.path.join(scratch, "work")
        os.mkdir(upper)
        os.mkdir(work)
        if upper.startswith(root + os.sep):
            raise SandboxUnavailable("scratch directory is inside the watched folder; set TMPDIR elsewhere")
        # A pipe, not a file: an open writable file would stop the read-only remount.
        ready_read, ready_write = os.pipe()
        left_read, left_write = os.pipe()
        cfg = json.dumps({"root": root, "cwd": cwd, "upper": upper, "work": work, "command": command,
                          "ready": ready_write, "left": left_write})
        inside = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_inside.py")
        argv = ["unshare", "--user", "--map-root-user", "--mount", "--net", "--pid", "--fork",
                "--kill-child", "--", sys.executable, "-I", inside, cfg]
        timed_out = False
        proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, start_new_session=True, pass_fds=[ready_write, left_write])
        os.close(ready_write)
        os.close(left_write)
        try:
            out, _ = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, _ = proc.communicate()
            timed_out = True
        text = out.decode("utf-8", "replace")
        ready = os.read(ready_read, 2) == b"ok"
        os.close(ready_read)
        left_running = os.read(left_read, 1) == b"1"
        os.close(left_read)
        if not ready:
            raise SandboxUnavailable(text.strip()[-500:])
        return Rehearsal(command, root, proc.returncode, text[-4000:], timed_out, list(diff(root, upper)),
                         left_running)
    finally:
        for base, dirs, _ in os.walk(scratch):
            for d in dirs:
                p = os.path.join(base, d)
                if not os.path.islink(p):
                    try:
                        os.chmod(p, 0o700)
                    except OSError:
                        pass
        shutil.rmtree(scratch, ignore_errors=True)
