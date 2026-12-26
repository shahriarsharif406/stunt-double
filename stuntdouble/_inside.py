"""Runs as root of a private user+mount+pid+net namespace. Locks the system down, then runs the command."""
import ctypes, json, os, subprocess, sys, time

MS_RDONLY, MS_REMOUNT, MS_BIND, MS_REC, MS_PRIVATE = 1, 32, 4096, 16384, 1 << 18
LINGER = 10  # seconds to wait for background jobs
FLAGS = {"nosuid": 2, "nodev": 4, "noexec": 8, "noatime": 1024, "nodiratime": 2048, "relatime": 1 << 21}
libc = ctypes.CDLL(None, use_errno=True)


def mount(src, dst, fstype=None, flags=0, data=None):
    enc = lambda s: s.encode() if s is not None else None
    if libc.mount(enc(src), enc(dst), enc(fstype), ctypes.c_ulong(flags), enc(data)) != 0:
        err = ctypes.get_errno()
        raise OSError(err, f"mount {dst}: {os.strerror(err)}")


def mounts():
    with open("/proc/self/mountinfo") as fh:
        for line in fh:
            f = line.split()
            yield f[4].encode().decode("unicode_escape"), f[5].split(",")


def main():
    cfg = json.loads(sys.argv[1])
    mount(None, "/", flags=MS_REC | MS_PRIVATE)
    root, upper, work = cfg["root"], cfg["upper"], cfg["work"]
    # The overlay keeps its own handle on upper/work, so later read-only remounts do not affect it.
    mount("overlay", root, "overlay", data=f"lowerdir={root},upperdir={upper},workdir={work},userxattr")
    inside = lambda p, base: p == base or p.startswith(base.rstrip("/") + "/")
    for path, opts in list(mounts()):
        if path == root or "ro" in opts:
            continue
        flags = MS_REMOUNT | MS_BIND | MS_RDONLY
        for o in opts:
            flags |= FLAGS.get(o, 0)
        try:
            mount(None, path, flags=flags)
        except OSError as e:
            # Fail closed: an unprotected writable mount means we do not run the command.
            if not (inside(path, "/proc") or inside(path, "/sys") or inside(path, "/dev")):
                raise SystemExit(f"stuntdouble: cannot protect {path}: {e}")
    for scratch in ("/tmp", "/run", "/dev/shm"):
        # Also hides control sockets such as docker.sock, which work without a network.
        if os.path.isdir(scratch) and not inside(root, scratch):
            mount("tmpfs", scratch, "tmpfs")
    mount("proc", "/proc", "proc")
    os.chdir(cfg["cwd"])
    os.write(cfg["ready"], b"ok")  # locked down: failures from here on belong to the command
    os.close(cfg["ready"])
    # A nested user namespace locks the mounts above: the command cannot remount or unmount them.
    proc = subprocess.Popen(["unshare", "--user", "--map-current-user", "--mount", "--",
                             "bash", "-c", cfg["command"]])
    code = proc.wait()
    # We are pid 1, so background jobs end up as our children. Let them finish, or their
    # damage would be missed when the namespace closes.
    deadline = time.monotonic() + LINGER
    while time.monotonic() < deadline:
        try:
            if os.waitpid(-1, os.WNOHANG) == (0, 0):
                time.sleep(0.05)
        except ChildProcessError:
            break
    else:
        os.write(cfg["left"], b"1")
    sys.exit(code if code >= 0 else 128 - code)


main()
