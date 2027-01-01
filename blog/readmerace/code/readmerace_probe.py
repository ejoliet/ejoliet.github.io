"""Optional import probe. Requires a disposable Debian 13 runner with Bubblewrap."""

import ctypes as C
import errno
import re
import subprocess
import tempfile
from pathlib import Path


def policy(file):
    lib = C.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = C.c_void_p
    handle = C.c_void_p(lib.seccomp_init(0x7FFF0000))
    if not handle:
        raise RuntimeError("seccomp_init failed")
    try:
        for call in "socket socketpair connect io_uring_setup io_uring_enter io_uring_register bpf ptrace mount umount2 unshare setns keyctl add_key request_key clone clone3 fork vfork perf_event_open userfaultfd".split():
            ident = lib.seccomp_syscall_resolve_name(call.encode())
            if (
                ident < 0
                or lib.seccomp_rule_add(handle, 0x50000 | errno.EPERM, ident, 0) != 0
            ):
                raise RuntimeError("Cannot deny " + call)
        if lib.seccomp_export_bpf(handle, file.fileno()) != 0:
            raise RuntimeError("Cannot export seccomp filter")
        file.seek(0)
    finally:
        lib.seccomp_release(handle)


SCRIPT = """
import socket,sys,importlib,os
try:
    socket.socket()
except PermissionError:
    pass
else:
    sys.exit(42)
if os.path.exists('/etc/passwd') or os.getenv('PATH'):
    sys.exit(42)
sys.path.append('/packages')
m=importlib.import_module(sys.argv[1])
if not any(p.startswith('/packages/') for p in getattr(m,'__path__',[])) and not str(getattr(m,'__file__','')).startswith('/packages/'):
    sys.exit(43)
os.write(1,b'READMERACE_OK')
"""


def probe(site, module):
    if not re.fullmatch("[a-zA-Z_][a-zA-Z_0-9]*", module):
        raise ValueError("Expected module name")
    if site.is_symlink() or not site.is_dir():
        raise ValueError("Invalid site-packages")
    with tempfile.TemporaryFile() as rules, tempfile.TemporaryFile() as log:
        policy(rules)
        command = [
            "prlimit",
            "--as=1610612736",
            "--cpu=8",
            "--fsize=1048576",
            "--nofile=128",
            "--",
            "bwrap",
            "--unshare-user",
            "--disable-userns",
            "--unshare-pid",
            "--unshare-ipc",
            "--unshare-uts",
            "--new-session",
            "--die-with-parent",
            "--clearenv",
            "--ro-bind",
            "/usr/lib",
            "/usr/lib",
            "--ro-bind",
            "/usr/bin/python3.13",
            "/usr/bin/python3.13",
            "--symlink",
            "usr/lib",
            "/lib",
            "--ro-bind",
            "/usr/lib64",
            "/usr/lib64",
            "--symlink",
            "usr/lib64",
            "/lib64",
            "--ro-bind",
            str(site),
            "/packages",
            "--dev",
            "/dev",
            "--size",
            "33554432",
            "--tmpfs",
            "/tmp",
            "--chdir",
            "/tmp",
            "--setenv",
            "HOME",
            "/tmp",
            "--setenv",
            "OPENBLAS_NUM_THREADS",
            "1",
            "--cap-drop",
            "ALL",
            "--seccomp",
            str(rules.fileno()),
            "/usr/bin/python3.13",
            "-ISB",
            "-c",
            SCRIPT,
            module,
        ]
        try:
            completed = subprocess.run(
                command,
                env={"PATH": "/usr/bin:/bin"},
                timeout=12,
                pass_fds=(rules.fileno(),),
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return "timeout"
        log.seek(0)
        data = log.read()
        if completed.returncode == 42 or b"bwrap:" in data:
            raise RuntimeError("Sandbox preflight failed")
        return (
            "passed"
            if completed.returncode == 0 and b"READMERACE_OK" in data
            else "failed"
        )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        Path(d, "testmodule.py").write_text("x=1")
        assert probe(Path(d), "testmodule") == "passed"
        assert probe(Path(d), "missingmodule") == "failed"
        print("Probe self-test passed")
