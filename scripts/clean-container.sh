# Sourced, not run, by the checks that build in a new container: scripts/check-clean-build.sh and
# scripts/check-codelab.sh. It points scripts/container.sh at a new image, built from scratch with
# a fresh base image, and a new container (QNX_IMAGE, QNX_CONTAINER and QNX_NO_CACHE).
#
# clean_container_setup removes any new image and container that a run cut short left behind, so
# they are never reused, and stops the working qnx-build container meanwhile: the new one takes
# the same hostname and MAC address, which the QNX licence is tied to. So do not build with
# qnx-build during a check. clean_container_teardown removes the new image and container and
# starts qnx-build again if it was running; calling it twice is harmless. Set the EXIT trap that
# calls it before calling clean_container_setup.
export QNX_IMAGE=headstart-qnx-build-clean QNX_CONTAINER=qnx-build-clean QNX_NO_CACHE=1
clean_container_qnx_build_was_running=false

clean_container_remove() {
  docker rm -f "$QNX_CONTAINER" >/dev/null 2>&1 || true
  docker image rm "$QNX_IMAGE" >/dev/null 2>&1 || true
}

clean_container_setup() {
  clean_container_qnx_build_was_running=$(docker inspect -f '{{.State.Running}}' qnx-build 2>/dev/null || echo false)
  clean_container_remove
  if [[ "$clean_container_qnx_build_was_running" == true ]]; then docker stop qnx-build >/dev/null; fi
}

clean_container_teardown() {
  clean_container_remove
  if [[ "$clean_container_qnx_build_was_running" == true ]]; then docker start qnx-build >/dev/null; fi
}
