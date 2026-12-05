#!/usr/bin/env bash
# Builds the qnx-build image (scripts/container/Dockerfile) and creates and starts the qnx-build
# container, with the Mac's home folder mounted at the same /home/<user> path, so the SDP in
# ~/qnx800, the QNX licence in ~/.qnx and this repo are all where the tools expect them.
#
# Usage: scripts/container.sh          build the image if needed, then create and start the container
#        scripts/container.sh run CMD  run CMD in the container with the SDP environment set
set -euo pipefail

IMAGE=headstart-qnx-build
NAME=qnx-build
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/.." && pwd)"
USER_NAME="$(id -un)"

case "$REPO" in
  "$HOME"/*) ;;
  *) echo "The repo must live under $HOME: the container sees only the home folder." >&2; exit 1 ;;
esac

if [[ "${1:-}" == "run" ]]; then
  shift
  # The repo's path inside the container: the same path under /home/<user>.
  inside="/home/$USER_NAME${REPO#"$HOME"}"
  exec docker exec -i -w "$inside" "$NAME" bash -c \
    'source "$HOME/qnx800/qnxsdp-env.sh" >/dev/null && exec "$@"' bash "$@"
fi

if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  docker build --platform linux/amd64 -t "$IMAGE" \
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
