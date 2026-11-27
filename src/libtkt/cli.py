"""The tkt command a pip install puts on PATH: it runs the tkt script the package ships, under bash, with its arguments."""

import os
import shutil
import sys

from libtkt import SCRIPT


def main():
    bash = shutil.which("bash")
    if not bash:
        sys.exit("tkt: bash is not on PATH; the tkt script needs it")
    os.execv(bash, [bash, SCRIPT, *sys.argv[1:]])
