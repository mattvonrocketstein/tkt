"""The tkt command a pip install puts on PATH: it runs the tkt script the package ships, under bash, with its arguments."""

import errno
import os
import shutil
import sys

from libtkt import SCRIPT


def main():
    bash = shutil.which("bash")
    if not bash:
        sys.exit("tkt: bash is not on PATH; the tkt script needs it")
    try:
        os.execv(bash, [bash, SCRIPT, *sys.argv[1:]])
    except OSError as e:
        if e.errno != errno.ENOEXEC:
            raise
        # an omnibus bash is an ape binary, which only a shell starts
        os.execv("/bin/sh", ["/bin/sh", "-c", 'exec "$0" "$@"', bash, SCRIPT, *sys.argv[1:]])
