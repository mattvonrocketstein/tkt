"""planner's json-rpc methods, which the jsonrpc plugin publishes as planner.<method>: one per tool of its library and
its concerns, each taking an instruction, as harness's are, and each concern's own methods. Bare, it lists them."""

import sys

from libtkt.harness import rpc

if __name__ == "__main__":
    rpc.main(sys.argv[1:], plugin="planner")
