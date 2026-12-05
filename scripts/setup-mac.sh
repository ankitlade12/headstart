#!/usr/bin/env bash
#
# A wizard walks a human through a manual procedure, step by step.
#
# Everything above the "STAGES" marker is the wizard library, trimmed to the
# helpers this wizard uses. The per-step stages are below the marker.

set -euo pipefail

# ──────────────────────────────────────────────────────────────────────────
# Wizard library: delightful, consistent UX, identical across every wizard.
# ──────────────────────────────────────────────────────────────────────────

if [[ -t 1 ]] && command -v tput >/dev/null 2>&1 && [[ "$(tput colors 2>/dev/null || echo 0)" -ge 8 ]]; then
  BOLD=$(tput bold); DIM=$(tput dim); RESET=$(tput sgr0)
  BLUE=$(tput setaf 4); GREEN=$(tput setaf 2); YELLOW=$(tput setaf 3)
else
  BOLD=""; DIM=""; RESET=""; BLUE=""; GREEN=""; YELLOW=""
fi

# Author sets this at the top of the stages section.
TOTAL_STAGES=0

_STAGE_INDEX=0
ENV_FILE="${ENV_FILE:-.env}"
WRITTEN_ENV=()    # KEYs written to ENV_FILE this run
SKIPPED=()        # things we couldn't do, listed again at the end

# _clear wipes the terminal so only the current step is on screen. No-op when
# output isn't a terminal, so piped logs stay readable.
_clear() {
  [[ -t 1 ]] || return 0
  if command -v tput >/dev/null 2>&1 && tput clear 2>/dev/null; then return 0; fi
  printf '\033[2J\033[3J\033[H'
}

# banner "Title" shows the opening frame: what this wizard does.
banner() {
  _clear
  printf '\n%s%s  %s%s\n' "$BOLD" "$BLUE" "$1" "$RESET"
  printf '%s  %s stages%s\n\n' "$DIM" "$TOTAL_STAGES" "$RESET"
  printf '%s  You drive the browser; this wizard tells you exactly what to do and\n' "$DIM"
  printf '  captures the values you copy back. Stop any time with Ctrl-C and re-run\n'
  printf '  later, since it remembers values already saved.%s\n' "$RESET"
  pause "Ready to start?"
}

# stage "Name" clears the screen, then announces a stage and shows progress.
# Clearing keeps only the current step on screen.
stage() {
  _clear
  _STAGE_INDEX=$((_STAGE_INDEX + 1))
  printf '\n%s%s▸ Stage %s/%s · %s%s\n' \
    "$BOLD" "$BLUE" "$_STAGE_INDEX" "$TOTAL_STAGES" "$1" "$RESET"
}

# say "..." prints a plain instruction line.
say()  { printf '  %s\n' "$1"; }
# step "..." is a numbered-feeling action the human takes in the browser.
step() { printf '  %s•%s %s\n' "$BLUE" "$RESET" "$1"; }
note() { printf '  %s%s%s\n' "$DIM" "$1" "$RESET"; }
warn() { printf '  %s⚠ %s%s\n' "$YELLOW" "$1" "$RESET"; }

# open_url URL opens it in the human's browser, cross-platform incl. WSL.
open_url() {
  local url="$1"
  printf '  %s↗ opening%s %s\n' "$GREEN" "$RESET" "$url"
  { if   command -v wslview     >/dev/null 2>&1; then wslview "$url"
    elif command -v explorer.exe >/dev/null 2>&1; then explorer.exe "$url"
    elif command -v xdg-open    >/dev/null 2>&1; then xdg-open "$url"
    elif command -v open        >/dev/null 2>&1; then open "$url"
    else false; fi
  } >/dev/null 2>&1 || warn "couldn't open a browser, so visit it manually: $url"
}

# pause "msg" waits for the human to confirm they've done the manual part.
pause() {
  printf '  %s%s%s ' "$DIM" "${1:-Press Enter to continue}" "$RESET"
  read -r _ || true
}

# confirm "question" is a y/N gate; returns success on yes.
confirm() {
  local reply=""
  printf '  %s? %s [y/N] ' "$YELLOW" "$1"
  read -r reply || true
  [[ "$reply" =~ ^[Yy] ]]
}

# _existing KEY: current value of KEY in ENV_FILE, if any, with write_env's single
# quotes or a plain dotenv double-quoted value undone.
_existing() {
  [[ -f "$ENV_FILE" ]] || return 1
  local line value sq="'\\''"; line=$(grep -E "^${1}=" "$ENV_FILE" | tail -n1) || return 1
  value="${line#*=}"
  if [[ "$value" == \'*\' ]]; then value="${value:1:${#value}-2}"; value="${value//"$sq"/\'}"
  elif [[ "$value" == \"*\" ]]; then
    value="${value:1:${#value}-2}"
    [[ "$value" == *[\\\$\"]* ]] && return 1   # escapes, $ or ": can't decode safely; ask again
  fi
  printf '%s' "$value"
}

# ask KEY "Prompt" reads a value into $KEY. Offers the existing .env value as
# a default on re-runs (Enter keeps it). Visible input (non-secret), edited
# with Readline. Fails at EOF with no input.
ask() {
  local key="$1" prompt="$2" current input s=$'\001' e=$'\002' p rc=0
  current=$(_existing "$key" || true)
  # Readline needs the colour codes wrapped in \001..\002 to place the cursor.
  p="  $s$BOLD$e$prompt$s$RESET$e "
  [[ -n "$current" ]] && p+="$s$DIM$e[Enter keeps current]$s$RESET$e "
  read -e -r -p "$p" input || rc=1
  if (( rc )) && [[ -z "$input" ]]; then return 1; fi
  [[ -z "$input" && -n "$current" ]] && input="$current"
  printf -v "$key" '%s' "$input"
}

# write_env KEY VALUE upserts KEY='VALUE' into ENV_FILE (replaces any existing
# line) and sets $KEY. Idempotent. Creates ENV_FILE at mode 0600; writes through
# a symlink and keeps an existing file's mode.
write_env() {
  local key="$1" value="$2" tmp sq="'\\''"
  [[ -e "$ENV_FILE" ]] || (umask 077 && : > "$ENV_FILE")
  tmp=$(mktemp)
  grep -vE "^${key}=" "$ENV_FILE" > "$tmp" || true
  printf "%s='%s'\n" "$key" "${value//\'/$sq}" >> "$tmp"
  cat "$tmp" > "$ENV_FILE"
  rm -f "$tmp"
  printf -v "$key" '%s' "$value"
  WRITTEN_ENV+=("$key")
  printf '  %s✓ wrote%s %s → %s\n' "$GREEN" "$RESET" "$key" "$ENV_FILE"
}

# finish clears, then shows a closing summary of everything configured.
finish() {
  _clear
  printf '\n%s%s  ✓ Setup complete%s\n' "$BOLD" "$GREEN" "$RESET"
  (( ${#WRITTEN_ENV[@]} ))    && note "wrote ${#WRITTEN_ENV[@]} value(s) to $ENV_FILE: ${WRITTEN_ENV[*]}"
  if (( ${#SKIPPED[@]} )); then
    printf '\n'; warn "still to do by hand:"
    for s in "${SKIPPED[@]}"; do note "  - $s"; done
  fi
  printf '\n'
}

# ──────────────────────────────────────────────────────────────────────────
# STAGES: author this section. One stage() per step the human takes.
# Replace the example below. Set TOTAL_STAGES to match the stages you write.
# Keep every stage inside run_wizard and the last line as is: bash then parses
# the whole file before the first prompt, so an edit mid-run can't break it.
# ──────────────────────────────────────────────────────────────────────────

run_wizard() {

TOTAL_STAGES=8

# Values land in the repo's .env (gitignored), whatever folder this runs from.
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$REPO_ROOT/.env"
QSC_DOWNLOAD="https://www.qnx.com/download/group.html?programid=29178" # myQNX: QNX Software Center

banner "Headstart: QNX SDP 8.0 toolchain on macOS"

# ── 1 ─────────────────────────────────────────────────────────────────────
stage "QNX license (myQNX account)"
say "QNX SDP 8.0 needs the free non-commercial license, tied to a myQNX account."
note "Approval and the SDP download can be slow: start them the night before."
open_url "https://www.qnx.com/getqnx"
step "Sign in to myQNX, or create an account."
step "Request the free non-commercial QNX 8.0 license."
step "Open the QNX License Manager in your account and check the license is listed."
note "Your myQNX password goes only into the browser and, in stage 6, a hidden prompt for QNX's installer."
pause "Press Enter once the license shows in the License Manager"

# ── 2 ─────────────────────────────────────────────────────────────────────
stage "Docker Desktop"
if docker info >/dev/null 2>&1; then
  say "Docker is installed and running, so there is nothing to do here."
  note "$(docker --version)"
  pause
else
  open_url "https://www.docker.com/products/docker-desktop/"
  step "Install Docker Desktop for Mac and start it."
  step "In a terminal, run: docker run hello-world"
  warn "If macOS flags Docker components as malware, see issue 7520 in the docker/for-mac repo."
  pause "Press Enter once hello-world printed its greeting"
  docker info >/dev/null 2>&1 || SKIPPED+=("Docker is still not answering: fix it before the build container stage")
fi

# ── 3 ─────────────────────────────────────────────────────────────────────
stage "QEMU from Homebrew"
if command -v qemu-system-x86_64 >/dev/null 2>&1; then
  say "QEMU is already installed: $(qemu-system-x86_64 --version | head -n1)"
  pause
elif confirm "Run 'brew install qemu' now?"; then
  brew install qemu
else
  SKIPPED+=("brew install qemu")
fi

# ── 4 ─────────────────────────────────────────────────────────────────────
stage "Build container (qnx-build)"
say "The QNX tools run on Linux x86_64 only, so they run in a container that sees your home folder."
note "QNX's docker-mac image is based on Ubuntu 20.04, which SDP 8.0 no longer supports, and it no"
note "longer builds (its Python 3.11 PPA dropped 20.04). scripts/container.sh builds an Ubuntu 24.04"
note "image from scripts/container/Dockerfile instead, and starts the qnx-build container."
note "On Apple silicon the container emulates an x86 host, so the first build takes a few minutes."
if confirm "Build the image and start the qnx-build container now?"; then
  "$REPO_ROOT/scripts/container.sh" || warn "scripts/container.sh failed: read its output above."
fi
if docker ps --filter "name=^qnx-build$" --format '{{.Names}}' 2>/dev/null | grep -qx qnx-build; then
  say "Container qnx-build is running."
  write_env QNX_BUILD_CONTAINER "qnx-build"
else
  warn "No running container named qnx-build."
  SKIPPED+=("start the qnx-build container (scripts/container.sh)")
fi
pause

# ── 5 ─────────────────────────────────────────────────────────────────────
stage "QNX Software Center for Linux"
say "QNX no longer offers Software Center for macOS. Its Linux version runs in the container."
open_url "$QSC_DOWNLOAD"
step "Log in to myQNX and download QNX Software Center for Linux Hosts (qnx-setup-*-linux.run)."
note "Save it anywhere under $HOME, so the container can see it. Do not run it on the Mac."
ask QSC_INSTALLER "Path to the qnx-setup-*-linux.run file:" || true
QSC_INSTALLER="${QSC_INSTALLER/#\~/$HOME}" # a typed ~ is not expanded by read
pause

# ── 6 ─────────────────────────────────────────────────────────────────────
stage "QNX SDP 8.0"
say "scripts/install-sdp.sh installs the SDP, with its Linux host tools, into $HOME/qnx800 from the"
say "container: it fetches the licence deployed to your myQNX account and activates it first."
note "It asks for your myQNX email and password, which go only to QNX's installer in the container."
note "The download is a few GB; under emulation the install takes about an hour."
if [[ -f "$HOME/qnx800/qnxsdp-env.sh" ]]; then
  say "QNX SDP 8.0 is already installed in $HOME/qnx800."
elif [[ -n "${QSC_INSTALLER:-}" ]] && confirm "Install QNX SDP 8.0 now?"; then
  "$REPO_ROOT/scripts/install-sdp.sh" "$QSC_INSTALLER" || warn "scripts/install-sdp.sh failed: read its output above."
fi
if [[ -f "$HOME/qnx800/qnxsdp-env.sh" && -d "$HOME/qnx800/host/linux/x86_64" ]]; then
  say "Found the SDP and its Linux host tools in $HOME/qnx800."
  write_env QNX_SDP_DIR "$HOME/qnx800"
else
  warn "No complete SDP in $HOME/qnx800 yet."
  SKIPPED+=("install QNX SDP 8.0 with scripts/install-sdp.sh")
fi
pause

# ── 7 ─────────────────────────────────────────────────────────────────────
stage "Build and boot check"
say "scripts/build.sh compiles for QNX in the container and builds the QEMU image;"
say "scripts/boot.sh --check boots it headless and checks a message round trip."
if [[ -f "$HOME/qnx800/qnxsdp-env.sh" ]] && confirm "Build and boot-check now?"; then
  if "$REPO_ROOT/scripts/build.sh" && "$REPO_ROOT/scripts/boot.sh" --check; then
    say "QNX builds and boots on this Mac."
  else
    warn "The build or the boot check failed: read the output above."
    SKIPPED+=("scripts/build.sh and scripts/boot.sh --check")
  fi
fi
pause

# ── 8 ─────────────────────────────────────────────────────────────────────
stage "Optional: Visual Studio Code with the QNX Toolkit"
step "In VS Code, install the QNX Toolkit extension if you want IDE integration."
note "Nothing in the build depends on it."
pause

finish
}

run_wizard "$@"; exit
