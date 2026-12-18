#!/bin/bash
# the suite in ubuntu:24.04 as omni-test.yml runs it, on this tree's omni/tkt; WITH_DOCKER=1 gives it its own docker
set -euo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd)
[ -f "$repo/omni/tkt" ] || { echo "no omni/tkt; run make install" >&2; exit 1; }
# its docker keeps its images and build cache in a volume between runs; the one name keeps a second run off that volume
docker run --rm -e PYTEST_ARGS="$*" -e WITH_DOCKER="${WITH_DOCKER:-}" \
  ${WITH_DOCKER:+--privileged --name tkt-linux-suite -v tkt-linux-suite-docker:/var/lib/docker} \
  -v "$repo:/src:ro" \
  -v "$repo/omni/tkt:/omni/tkt:ro" \
  -v "$repo/tools/linux-suite/in-ubuntu.sh:/in-ubuntu.sh:ro" \
  ubuntu:24.04 bash /in-ubuntu.sh
