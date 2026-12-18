#!/bin/bash
# run.sh's side inside ubuntu:24.04, with the checkout at /src and the omnibus at /omni/tkt
# root sets up the machine as the runner image has it; the suite runs as an ordinary user, as on the runner
set -euo pipefail

if [ "$(id -u)" = 0 ]; then
  apt-get update -qq
  apt-get install -y -qq python3 python3-venv make jq git curl xz-utils ca-certificates sudo >/dev/null
  arch=$(uname -m); case "$arch" in x86_64) arch=x64 ;; aarch64) arch=arm64 ;; esac
  curl -fsSL "https://nodejs.org/dist/v22.23.0/node-v22.23.0-linux-$arch.tar.xz" | tar -xJ -C /opt
  ln -s "/opt/node-v22.23.0-linux-$arch/bin/node" /usr/local/bin/node
  useradd -m runner
  if [ -n "${WITH_DOCKER:-}" ]; then
    apt-get install -y -qq docker.io docker-compose-v2 >/dev/null
    (dockerd >/var/log/dockerd.log 2>&1 &)
    for _ in $(seq 60); do docker info >/dev/null 2>&1 && break; sleep 1; done
    # the volume keeps images between runs, and nothing else: an earlier run's containers, networks and volumes go
    docker ps -aq | xargs -r docker rm -fv >/dev/null
    docker network prune -f >/dev/null
    docker volume prune -af >/dev/null
    usermod -aG docker runner
  fi
  echo 'runner ALL=(ALL) NOPASSWD:ALL' >/etc/sudoers.d/runner
  mkdir -p /work && chown runner /work
  exec sudo -u runner -E PYTEST_ARGS="${PYTEST_ARGS:-}" bash "$0"
fi

export USER=runner HOME=/home/runner
node --version
tar -C /src --exclude=./.venv --exclude=./scratch --exclude=./omni/build --exclude=./.tkt -cf - . | tar -C /work -xf -
cd /work

sh /omni/tkt --version | grep -x "$(bash ./tkt --version)"
# --platform=slim tests the checkout's script, so the omnibus is named as the tkt under test only otherwise
case " ${PYTEST_ARGS:-} " in *" --platform=slim "*) ;; *) export TKT_CMD="sh /omni/tkt" ;; esac

! command -v fossil
tools=$(echo "$HOME"/.cache/amk/*/bin)
[ -x "$tools/fossil" ]
export TKT_FOSSIL="sh $tools/fossil" OMNI_TOOLS="$tools"

sudo mkdir -p /usr/local/bin
for tool in fossil ctags; do
  printf '#!/bin/sh\nexec sh "%s/%s" "$@"\n' "$OMNI_TOOLS" "$tool" | sudo tee /usr/local/bin/$tool >/dev/null
  sudo chmod +x /usr/local/bin/$tool
done
fossil version
ctags --version | head -1

make init
# the plugins' images built once, as a cold daemon here outlasts a test's time limit
[ -z "${WITH_DOCKER:-}" ] || (mkdir -p /tmp/warm && cd /tmp/warm && TKT_DB=/tmp/warm/tracker.fossil sh /omni/tkt init >/dev/null 2>&1 || echo "the warm-up init failed; the suite builds what it lacks")
status=0
if [ -n "${PYTEST_ARGS:-}" ]; then
  .venv/bin/pytest -q --basetemp=/tmp/bt $PYTEST_ARGS || status=$?
else
  # omni-test.yml's two passes, the system tier run whatever the first gives
  .venv/bin/pytest -q --basetemp=/tmp/bt -m "not system" tests/ || status=$?
  .venv/bin/pytest -q --basetemp=/tmp/bt -m system tests/ || status=$?
fi
exit $status
