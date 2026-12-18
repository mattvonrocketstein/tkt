"""A command run as a process with its stdout and stderr handled apart, and its stdout optionally through a filter: a
second command that reads it as a stream and writes what it makes of it, its reply on stdout and its log on stderr. Each
runs in a session of its own, a kill ends both groups, and the pipeline's exit code is the filter's, or the command's
when the filter's is zero."""

import contextlib
import os
import signal
import subprocess
import sys
import threading

PIPE, DEVNULL = subprocess.PIPE, subprocess.DEVNULL


def jq(program) -> list:
    """A filter's argv for a jq program, given as text or a list of its lines: no input read up front, raw output, and
    each output written as it comes."""
    text = "\n".join(program) if isinstance(program, list) else str(program)
    return ["jq", "-nj", "--unbuffered", text]


class Pipeline:
    """A command started, its stdout through filter when one is given. stdin, stdout and stderr each take a file, a
    pipe or nothing, as Popen does; stderr gets the stderr of both. pid is the command's, and stdin, stdout and stderr
    are the pipes asked for, else None."""

    def __init__(self, argv, filter=None, stdin=DEVNULL, stdout=None, stderr=None, cwd=None):
        self.args = argv
        err_r = None
        if stderr is PIPE:
            err_r, err_w = os.pipe()
            stderr = err_w
        try:
            if not filter:
                self.head = self.tail = subprocess.Popen(
                    argv, stdin=stdin, stdout=stdout, stderr=stderr, cwd=cwd, start_new_session=True
                )
            else:
                self.head = subprocess.Popen(
                    argv, stdin=stdin, stdout=PIPE, stderr=stderr, cwd=cwd, start_new_session=True
                )
                try:
                    self.tail = subprocess.Popen(
                        filter, stdin=self.head.stdout, stdout=stdout, stderr=stderr, cwd=cwd, start_new_session=True
                    )
                except OSError:
                    self.tail = self.head
                    self.kill()
                    raise
                finally:
                    self.head.stdout.close()
        finally:
            if err_r is not None:
                os.close(err_w)
        self.pid = self.head.pid
        self.stdin = self.head.stdin
        self.stdout = self.tail.stdout
        self.stderr = os.fdopen(err_r, "rb") if err_r is not None else None

    def wait(self, timeout=None) -> int:
        """The filter's exit code once both have ended, or the command's when the filter's is zero; TimeoutExpired
        while either runs past timeout."""
        rc = self.tail.wait(timeout=timeout)
        if self.head is not self.tail:
            rc = self.head.wait(timeout=timeout) if not rc else rc
        return rc

    def kill(self):
        """Every process in their sessions' groups killed, and waited for."""
        for p in {self.head, self.tail}:
            killpg(p.pid)
        for p in {self.head, self.tail}:
            p.wait()


def killpg(pid):
    """The process group a session leader started is killed; one already gone is no error."""
    try:
        os.killpg(pid, signal.SIGKILL)
    except OSError:
        pass


@contextlib.contextmanager
def ended_with_me(kill):
    """Within it, kill runs when this process ends early: on an exception, an interrupt, or a SIGTERM, which is made
    to raise SystemExit while it lasts, so a stopped caller never leaves its child's session running."""
    old = None
    if threading.current_thread() is threading.main_thread():
        old = signal.signal(signal.SIGTERM, lambda *_: sys.exit(128 + signal.SIGTERM))
    try:
        yield
    except BaseException:
        kill()
        raise
    finally:
        if old is not None:
            signal.signal(signal.SIGTERM, old)


def run(
    argv, filter=None, input: str = "", timeout=None, cwd=None, said=None, said_out=None
) -> subprocess.CompletedProcess:
    """A command run to its end, like subprocess.run with text and capture_output: input on its stdin, its stdout
    through filter when one is given; the group killed and TimeoutExpired raised once timeout passes. With said, a
    function of one line, each line of its stderr is handed over as it is written; said_out does the same for stdout."""
    p = Pipeline(argv, filter, stdin=PIPE, stdout=PIPE, stderr=PIPE, cwd=cwd)
    with ended_with_me(p.kill):
        return _ran(p, argv, input, timeout, said, said_out)


def _ran(p, argv, input, timeout, said=None, said_out=None):
    got = {}
    hear = {"err": said, "out": said_out}

    def drain(name, f):
        lines = []
        for line in f if hear[name] else ():
            lines.append(line)
            hear[name](line.decode(errors="replace").rstrip("\n"))
        got[name] = (b"".join(lines) + f.read()).decode(errors="replace")
        f.close()

    readers = [
        threading.Thread(target=drain, args=(n, f), daemon=True) for n, f in (("out", p.stdout), ("err", p.stderr))
    ]
    for t in readers:
        t.start()
    try:
        p.stdin.write(input.encode())
        p.stdin.close()
    except OSError:
        pass
    try:
        rc = p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        raise
    for t in readers:
        t.join()
    return subprocess.CompletedProcess(argv, rc, got.get("out", ""), got.get("err", ""))
