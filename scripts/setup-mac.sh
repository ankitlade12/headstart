#!/usr/bin/env bash
#
# A wizard walks a human through a manual procedure, step by step.
#
# Everything above the "STAGES" marker is the wizard library: do not hand-edit
# it. Author the per-step stages below the marker.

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
WRITTEN_SECRET=() # secret NAMEs set this run
SKIPPED=()        # things we couldn't do (e.g. gh missing)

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

# ask_secret KEY "Prompt" is like ask, but input is hidden.
ask_secret() {
  local key="$1" prompt="$2" current input rc=0
  current=$(_existing "$key" || true)
  if [[ -n "$current" ]]; then
    printf '  %s%s%s %s[Enter keeps current]%s ' "$BOLD" "$prompt" "$RESET" "$DIM" "$RESET"
  else
    printf '  %s%s%s ' "$BOLD" "$prompt" "$RESET"
  fi
  read -rs input || rc=1
  printf '\n'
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

# set_secret NAME VALUE sets a GitHub Actions repo secret via gh. Falls back
# to a warning (and records it) if gh is unavailable or unauthenticated.
set_secret() {
  local name="$1" value="$2"
  if command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
    if printf '%s' "$value" | gh secret set "$name" >/dev/null 2>&1; then
      WRITTEN_SECRET+=("$name")
      printf '  %s✓ set%s GitHub secret %s\n' "$GREEN" "$RESET" "$name"
      return
    fi
  fi
  SKIPPED+=("GitHub secret $name (set it manually: gh secret set $name)")
  warn "skipped GitHub secret $name: gh not ready; set it later"
}

# set_var NAME VALUE sets a GitHub Actions repo variable (non-secret).
set_var() {
  local name="$1" value="$2"
  if command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
    if gh variable set "$name" --body "$value" >/dev/null 2>&1; then
      printf '  %s✓ set%s GitHub variable %s\n' "$GREEN" "$RESET" "$name"
      return
    fi
  fi
  SKIPPED+=("GitHub variable $name")
  warn "skipped GitHub variable $name, gh not ready; set it later"
}

# finish clears, then shows a closing summary of everything configured.
finish() {
  _clear
  printf '\n%s%s  ✓ Setup complete%s\n' "$BOLD" "$GREEN" "$RESET"
  (( ${#WRITTEN_ENV[@]} ))    && note "wrote ${#WRITTEN_ENV[@]} value(s) to $ENV_FILE: ${WRITTEN_ENV[*]}"
  (( ${#WRITTEN_SECRET[@]} )) && note "set ${#WRITTEN_SECRET[@]} GitHub secret(s): ${WRITTEN_SECRET[*]}"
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
MAC_GUIDE="https://qnx.software/en/blog/2026/how-to-use-macos-to-develop-for-qnx"

banner "Headstart: QNX SDP 8.0 toolchain on macOS"

# ── 1 ─────────────────────────────────────────────────────────────────────
stage "QNX license (myQNX account)"
say "QNX SDP 8.0 needs the free non-commercial license, tied to a myQNX account."
note "Approval and the SDP download can be slow: start them the night before."
open_url "https://www.qnx.com/getqnx"
step "Sign in to myQNX, or create an account."
step "Request the free non-commercial QNX 8.0 license."
step "Open the QNX License Manager in your account and check the license is listed."
note "Your myQNX password goes into the browser and Software Center only, never here."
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
stage "QNX Software Center for macOS hosts"
say "The QNX guide for macOS links the Software Center download."
open_url "$MAC_GUIDE"
step "From myQNX, download QNX Software Center for macOS Hosts and install it."
step "Open Software Center and log in with your myQNX account."
step "Activate the QNX 8.0 license when Software Center asks."
pause "Press Enter once Software Center is logged in with the license active"

# ── 5 ─────────────────────────────────────────────────────────────────────
stage "QNX SDP 8.0"
step "In Software Center choose Add Installation."
step "Select QNX Software Development Platform 8.0."
step "Install it to $HOME/qnx800 (the path the build scripts expect)."
note "If Software Center reports qnx800/host/darwin/x86_64 is not a directory, ignore it: the QNX guide says so."
ask QNX_SDP_DIR "SDP folder, Enter for $HOME/qnx800:" || true
QNX_SDP_DIR="${QNX_SDP_DIR:-$HOME/qnx800}"
if [[ -f "$QNX_SDP_DIR/qnxsdp-env.sh" ]]; then
  write_env QNX_SDP_DIR "$QNX_SDP_DIR"
else
  warn "No qnxsdp-env.sh in $QNX_SDP_DIR yet. Re-run this wizard once the install finishes."
  SKIPPED+=("SDP 8.0 install at $QNX_SDP_DIR")
fi
pause

# ── 6 ─────────────────────────────────────────────────────────────────────
stage "QNX SDP Host Tools (Linux 64 bit)"
say "The build runs in an Ubuntu container, so it needs the Linux host tools."
step "In Software Center open Manage Installation, then the Available tab."
step "Search for Host Tools and install QNX SDP Host Tools (Linux 64 bit)."
pause "Press Enter once the install finishes"
if [[ -d "$QNX_SDP_DIR/host/linux/x86_64" ]]; then
  say "Found $QNX_SDP_DIR/host/linux/x86_64."
else
  warn "No $QNX_SDP_DIR/host/linux/x86_64 yet."
  SKIPPED+=("Linux host tools under $QNX_SDP_DIR/host/linux/x86_64")
fi
pause

# ── 7 ─────────────────────────────────────────────────────────────────────
stage "Build container (qnx-build)"
say "QNX publishes Docker scripts that build QNX code on a Mac."
ask DOCKER_MAC_DIR "Folder for the docker-mac scripts, outside this repo, Enter for $HOME/qnx-docker-mac:" || true
DOCKER_MAC_DIR="${DOCKER_MAC_DIR:-$HOME/qnx-docker-mac}"
if [[ ! -d "$DOCKER_MAC_DIR/.git" ]]; then
  if confirm "Clone https://gitlab.com/qnx/projects/docker-mac into $DOCKER_MAC_DIR?"; then
    git clone https://gitlab.com/qnx/projects/docker-mac.git "$DOCKER_MAC_DIR"
  fi
fi
[[ -d "$DOCKER_MAC_DIR" ]] && write_env DOCKER_MAC_DIR "$DOCKER_MAC_DIR"
step "Read $DOCKER_MAC_DIR/README.md for the arguments its scripts expect."
step "From that folder run ./docker-build-qnx-image.sh, then ./docker-create-container.sh."
note "On Apple silicon the container emulates an x86 host, so the image build is slow."
warn "Known risk: the docker-mac image is based on Ubuntu 20.04, which SDP 8.0 no longer supports,"
warn "and one report says it no longer builds. If it fails, stop here and note the error: the fallback"
warn "is an Ubuntu 24.04 container with a headless SDP install (docs/research/qnx-8-platform.md, section 12)."
pause "Press Enter once both scripts have finished"
if docker ps --filter "name=^qnx-build$" --format '{{.Names}}' 2>/dev/null | grep -qx qnx-build; then
  say "Container qnx-build is running."
  write_env QNX_BUILD_CONTAINER "qnx-build"
else
  warn "No running container named qnx-build."
  SKIPPED+=("start the qnx-build container (docker-create-container.sh)")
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
