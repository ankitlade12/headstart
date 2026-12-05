# The qnx-build container: the Linux x86_64 host the QNX SDP 8.0 tools need, since QNX no longer
# offers them for macOS (spec: Mac setup). The SDP itself is not in the image: scripts/install-sdp.sh installs
# it, with the Linux host tools, into the Mac's ~/qnx800, which the container sees through the Mac's
# home folder, mounted by scripts/container.sh at the same /home/<user> path.
#
# Based on QNX's docker-mac image (gitlab.com/qnx/projects/docker-mac), moved from Ubuntu 20.04,
# which SDP 8.0 no longer supports and whose Python 3.11 PPA is gone, to Ubuntu 24.04, and without
# the ROS 2 and Python 3.11 tooling Headstart does not use.
FROM ubuntu:24.04

ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        bash bc ca-certificates cpio file git locales make perl python3 rsync \
    && rm -rf /var/lib/apt/lists/* \
    && locale-gen en_US.UTF-8
ENV LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8

# A user with the Mac's user and group ids, so files written into the mounted home are the Mac
# user's. Ubuntu 24.04's image has a user "ubuntu" at uid 1000, so a clashing one is removed first.
ARG USER_NAME
ARG USER_ID
ARG GROUP_ID
RUN if getent passwd "$USER_ID" >/dev/null; then userdel -r "$(getent passwd "$USER_ID" | cut -d: -f1)"; fi \
    && if ! getent group "$GROUP_ID" >/dev/null; then groupadd --gid "$GROUP_ID" "$USER_NAME"; fi \
    && useradd --uid "$USER_ID" --gid "$GROUP_ID" --no-create-home --home-dir "/home/$USER_NAME" \
               --shell /bin/bash "$USER_NAME"
USER ${USER_NAME}
WORKDIR /home/${USER_NAME}

# The container idles; scripts/container.sh run sets the SDP environment for each command.
CMD ["/bin/bash", "-c", "exec sleep infinity"]
