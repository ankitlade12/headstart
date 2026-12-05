#!/usr/bin/env bash
# Installs QNX SDP 8.0 into ~/qnx800 with the Linux QNX Software Center, inside the qnx-build
# container (QNX no longer offers Software Center for macOS; spec: Mac setup). It fetches the
# licence deployed to your myQNX account, activates it, installs the SDP with its Linux host
# tools, and checks qcc and mkqnximage.
#
# Run it yourself in a terminal: it asks for your myQNX email and password. This script never
# shows or saves them, but QNX's command-line tool takes them, and the licence key, only as
# arguments: while it runs they are visible to `ps` in the container and to `docker top
# qnx-build`, and the tool writes them, with its session cookies, into its logs under
# ~/.qnx/swupdate. This script deletes those logs when it ends, whether or not the install worked.
#
# Usage: scripts/install-sdp.sh <path to qnx-setup-*-linux.run>
#        To install again, delete ~/qnx800 first.
set -euo pipefail

KEY_PATTERN='[A-Z0-9]{4}(-[A-Z0-9]{4}){4}' # a QNX licence key

# Copies stdin to stdout with the password and any licence key masked. It runs in this shell, so
# no other process is handed the password.
mask() {
  local line
  while IFS= read -r line || [[ -n "$line" ]]; do
    [[ -n "${pass:-}" ]] && line="${line//"$pass"/<password>}"
    while [[ "$line" =~ $KEY_PATTERN ]]; do line="${line//"${BASH_REMATCH[0]}"/<licence key>}"; done
    printf '%s\n' "$line"
  done
}

if [[ "${1:-}" == "--inside" ]]; then  # the part that runs in the container
  installer="$2"
  sdp="$HOME/qnx800" swc="$HOME/qnx-software-center"
  clt="$swc/qnxsoftwarecenter/qnxsoftwarecenter_clt"
  if [[ -f "$sdp/qnxsdp-env.sh" ]]; then
    echo "QNX SDP 8.0 is already installed in ~/qnx800. To install it again, delete ~/qnx800 first."
    exit 0
  fi
  # QNX's tool logs its own arguments, so its logs go however this ends.
  forget_logs() {
    rm -f -- "$HOME"/.qnx/swupdate/qnxsoftwarecenter-[0-9]*.log "$HOME/.qnx/swupdate/.metadata/.log"
  }
  trap forget_logs EXIT
  if [[ ! -x "$clt" ]]; then
    echo "Unpacking Software Center (its own setup script is not run)..."
    mkdir -p "$swc"
    sh "$installer" --noexec --target "$swc" >/dev/null
  fi
  user="" pass=""
  read -rp "myQNX email: " user || true
  read -rsp "myQNX password (not shown): " pass || true
  echo
  [[ -n "$user" && -n "$pass" ]] || { echo "No email or password given: nothing done."; exit 1; }
  auth=(-myqnx.user "$user" -myqnx.password "$pass")
  echo "1/3 Fetching the licence deployed to your account..."
  "$clt" "${auth[@]}" -syncLicenseKeys 2>&1 | mask
  echo "2/3 Activating it on this container..."
  install=(-cleanInstall -mirrorBaseline qnx800 -installBaseline com.qnx.qnx800 -destination "$sdp")
  key=$("$clt" "${auth[@]}" -listLicenseKeys 2>&1 | grep -oE "$KEY_PATTERN" | head -1 || true)
  if [[ -z "$key" ]]; then
    # The sync stores nothing locally, but an install attempt fetches the key deployed to the
    # account and names it when it is not yet activated on this host.
    probe=$("$clt" "${auth[@]}" "${install[@]}" 2>&1 || true)
    key=$(grep -oE "License key check failed: $KEY_PATTERN" <<<"$probe" | grep -oE "$KEY_PATTERN" | head -1 || true)
    if [[ -z "$key" && ! -f "$sdp/qnxsdp-env.sh" ]]; then
      mask <<<"$probe" | tail -5
    fi
  fi
  if [[ -z "$key" && ! -f "$sdp/qnxsdp-env.sh" ]]; then
    echo "Your licence key is in the myQNX License Manager (click the licence's serial number)."
    read -rsp "Licence key, XXXX-XXXX-XXXX-XXXX-XXXX (not shown): " key || true
    echo
    [[ -n "$key" ]] || { echo "No licence key given: nothing installed."; exit 1; }
  fi
  if [[ -n "$key" ]]; then
    "$clt" "${auth[@]}" -addLicenseKey "$key" 2>&1 | mask
  fi
  unset key probe
  if [[ -f "$sdp/qnxsdp-env.sh" ]]; then
    echo "3/3 The SDP is already in ~/qnx800."
  else
    echo "3/3 Installing QNX SDP 8.0 into ~/qnx800 (a few GB; under emulation this takes a while)..."
    "$clt" "${auth[@]}" "${install[@]}" 2>&1 | mask
  fi
  unset pass
  if [[ ! -f "$sdp/qnxsdp-env.sh" ]]; then
    echo "The install did not finish: ~/qnx800 has no qnxsdp-env.sh. A mistyped email or password"
    echo "shows as 'HTTP 401 Unauthorized' above; check them and run this script again."
    exit 1
  fi
  # shellcheck disable=SC1091
  source "$sdp/qnxsdp-env.sh" >/dev/null
  echo "Check:"
  qcc -V 2>&1 | head -3
  command -v mkqnximage
  echo "QNX SDP 8.0 is installed in ~/qnx800."
  exit 0
fi

installer="${1:-}"
if [[ -z "$installer" || ! -f "$installer" ]]; then
  echo "usage: scripts/install-sdp.sh <path to qnx-setup-*-linux.run>" >&2
  exit 2
fi
installer="$(cd "$(dirname "$installer")" && pwd)/$(basename "$installer")"
here="$(cd "$(dirname "$0")" && pwd)"
case "$installer" in
  "$HOME"/*) ;;
  *) echo "The installer must be under $HOME, where the container can see it." >&2; exit 2 ;;
esac
"$here/container.sh" >/dev/null  # make sure qnx-build is up
user_home="/home/$(id -un)"
exec docker exec -it qnx-build bash "$user_home${here#"$HOME"}/install-sdp.sh" --inside \
  "$user_home${installer#"$HOME"}"
