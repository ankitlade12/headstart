#!/usr/bin/env bash
# Builds the qnx-build image (scripts/container/Dockerfile) and creates and starts the qnx-build
# container, with the Mac's home folder mounted at the same /home/<user> path, so the SDP in
# ~/qnx800, the QNX licence in ~/.qnx and this repo are all where the tools expect them.
#
# Usage: scripts/container.sh                     build the image if needed, then create and start
#                                                 the container
#        scripts/container.sh run [--in DIR] CMD  run CMD in the container with the SDP environment
#                                                 set, in the repo or in DIR
#        scripts/container.sh shell [DIR]         an interactive shell in the container, with the
#                                                 SDP environment set, in DIR or the current folder
# DIR is a folder on the Mac under the home folder; inside, it is the same path under /home/<user>.
# run and shell start the container if it is stopped. QNX_IMAGE and QNX_CONTAINER name another
# image and container, and QNX_NO_CACHE=1 builds that image from scratch, with a fresh base image:
# scripts/clean-container.sh sets them for the checks that build in a new container.
set -euo pipefail

IMAGE="${QNX_IMAGE:-headstart-qnx-build}"
NAME="${QNX_CONTAINER:-qnx-build}"
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/.." && pwd)"
USER_NAME="$(id -un)"

# A Mac folder's path inside the container: the same path under /home/<user>.
container_path() {
  local dir
  dir="$(cd "$1" && pwd)" || exit 2
  case "$dir" in
    "$HOME"|"$HOME"/*) echo "/home/$USER_NAME${dir#"$HOME"}" ;;
    *) echo "$dir is not under $HOME: the container sees only the home folder." >&2; exit 2 ;;
  esac
}
container_path "$REPO" >/dev/null

start_container() {
  docker start "$NAME" >/dev/null || { echo "No $NAME container: run scripts/container.sh first." >&2; exit 1; }
}
if [[ "${1:-}" == "run" ]]; then
  shift
  dir="$REPO"
  if [[ "${1:-}" == "--in" ]]; then dir="$2"; shift 2; fi
  workdir="$(container_path "$dir")"
  start_container
  exec docker exec -i -w "$workdir" "$NAME" bash -c \
    'source "$HOME/qnx800/qnxsdp-env.sh" >/dev/null && exec "$@"' bash "$@"
fi
if [[ "${1:-}" == "shell" ]]; then
  workdir="$(container_path "${2:-.}")"
  start_container
  # Ubuntu's shell settings, not the Mac's ~/.bashrc, which the home folder brings along.
  exec docker exec -it -w "$workdir" "$NAME" bash -c \
    'source "$HOME/qnx800/qnxsdp-env.sh" >/dev/null && exec bash --rcfile /etc/bash.bashrc -i'
fi

if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  fresh=()
  if [[ "${QNX_NO_CACHE:-}" == 1 ]]; then fresh=(--no-cache --pull); fi
  docker build ${fresh[@]+"${fresh[@]}"} --platform linux/amd64 -t "$IMAGE" \
    --build-arg USER_NAME="$USER_NAME" --build-arg USER_ID="$(id -u)" \
    --build-arg GROUP_ID="$(id -g)" "$HERE/container"
  docker rm -f "$NAME" >/dev/null 2>&1 || true
fi

if ! docker container inspect "$NAME" >/dev/null 2>&1; then
  # A fixed hostname and MAC address keep the host the QNX licence is activated on the same when
  # the container is recreated.
  docker create --name "$NAME" --platform linux/amd64 \
    --hostname qnx-build --mac-address 02:42:ac:11:00:2a \
    -v "$HOME:/home/$USER_NAME" -e HOME="/home/$USER_NAME" "$IMAGE" >/dev/null
fi
docker start "$NAME" >/dev/null
echo "container $NAME is running (image $IMAGE); the Mac's $HOME is /home/$USER_NAME inside"
