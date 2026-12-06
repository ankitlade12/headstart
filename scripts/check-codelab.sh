#!/usr/bin/env bash
# Tests the codelab (docs/codelab/README.md; ticket 17) by following it as a reader on a Mac does,
# in build/codelab-check (gitignored, under the home folder, which the container sees), with a new
# container (scripts/clean-container.sh):
# - In the container, through the page's `scripts/container.sh shell`, opened in an empty start
#   folder that stands in for the home folder: What you need's qcc check, step 1's commands, then,
#   once each file the page shows in a block that names it (```c counter.c) is saved in the
#   folder step 1 made, the commands of steps 5 and 6. The text before each such block must name
#   its file, and each step's commands must end with status 0.
# - On the Mac: What you need's QEMU check, then step 7's QEMU command, unchanged, in that folder.
#   At the console it types the page's commands: `slay counter`, `slay ticker`, its pidin check
#   for each program, and Ctrl-A, then X. After each, the lines the page shows must follow, with
#   any pids and counts, and mean what the page says: new pids, the count starting again from 1,
#   the new ticker counting on, the priorities, QEMU quitting.
# The shell and QEMU run in pseudo-terminals, as in a reader's terminal (script(1)). The page must
# have no other command or code block. The working qnx-build container is stopped meanwhile. The
# summary goes to docs/evidence/checks/codelab.txt as well as the terminal.
#
# Usage: scripts/check-codelab.sh
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
PAGE="$REPO/docs/codelab/README.md"
TEST="$REPO/build/codelab-check"
FROM_PAGE="$TEST/page" # the commands, files and console lines taken from the page
START="$TEST/start"    # stands in for the home folder the reader starts in
DIR="$START/pipeline"  # the folder step 1 makes
SUMMARY="$REPO/docs/evidence/checks/codelab.txt"

rm -rf "$TEST"
mkdir -p "$FROM_PAGE/files" "$START" "$(dirname "$SUMMARY")"
changed=$(git -C "$REPO" status --porcelain -- docs/codelab scripts/check-codelab.sh \
  scripts/container.sh scripts/clean-container.sh scripts/container)
{
  echo "the codelab (docs/codelab/README.md) followed in a new container and QEMU, $(date '+%Y-%m-%d %H:%M %Z')"
  echo "commit $(git -C "$REPO" log --oneline -1)${changed:+, with uncommitted changes to the page or its scripts}"
} > "$SUMMARY"
failed=0
check() { # status, description: a failure is recorded, and the rest still run
  local line="ok   $2"
  if [[ "$1" != 0 ]]; then line="FAIL $2"; failed=1; fi
  echo "$line" | tee -a "$SUMMARY"
}

# Takes from the page: need.sh, step1.sh, build.sh (steps 5 and 6), boot.sh (step 7), files/*,
# shown-1.txt to shown-3.txt (each step 7 output block's lines, as patterns with any numbers, a
# tab, and the line) and pidin.txt. Prints a FAIL line for each way the page is not as expected.
python3 -I - "$PAGE" "$FROM_PAGE" <<'EOF_PY' | tee -a "$SUMMARY"
import re, sys
page, out = open(sys.argv[1], encoding="utf-8").read(), sys.argv[2]
commands = {"need.sh": [], "step1.sh": [], "build.sh": [], "boot.sh": []}
where = {"What you need": "need.sh", "1": "step1.sh", "5": "build.sh", "6": "build.sh", "7": "boot.sh"}
shown, problems, followed = [], [], 0

def pattern(line):
    """An extended regular expression for a console line, with any number where it has one."""
    escape = lambda part: re.sub(r"([.\[\]()*+?{}|^$\\])", r"\\\1", part)
    return "^" + "[0-9]+".join(escape(part) for part in re.split(r"[0-9]+", line)) + "$"

for heading, body in re.findall(r"^## ([^\n]*)\n(.*?)(?=^## |\Z)", page, re.M | re.S):
    section = heading.split(".")[0]
    text_from = 0
    for block in re.finditer(r"^```([^\n]*)\n(.*?)^```$", body, re.M | re.S):
        info, code, before = block[1].split(), block[2], body[text_from:block.start()]
        text_from = block.end()
        followed += 1
        if len(info) == 2:
            if f"`{info[1]}`" not in before:
                problems.append(f"the text before {info[1]}'s block does not name it")
            open(f"{out}/files/{info[1]}", "w", encoding="utf-8").write(code)
        elif info == ["sh"] and section in where and not (section == "7" and commands["boot.sh"]):
            commands[where[section]].append(code)
        elif info == ["text"] and section == "7":
            shown.append([line for line in code.splitlines() if line])
        else:
            problems.append(f"section {heading!r} has a block this test does not follow: "
                            f"```{block[1]}")
    if section == "7":
        if re.findall(r"`(slay [a-z]+)`", body) != ["slay counter", "slay ticker"]:
            problems.append("step 7 does not kill the counter, then the ticker, with slay")
        pidin = re.findall(r"`(pidin [^`]*)`", body)
        if len(pidin) != 1 or " keeper " not in pidin[0]:
            problems.append("step 7 does not have one pidin command, for the keeper")
        open(f"{out}/pidin.txt", "w", encoding="utf-8").write("".join(pidin[:1]))
        if "Ctrl-A, then X" not in body:
            problems.append("step 7 does not quit QEMU with Ctrl-A, then X")
if followed != len(re.findall(r"^```[^\n]*\n.*?^```$", page, re.M | re.S)):
    problems.append("a block outside the page's sections, which this test does not follow")
if len(shown) != 3:
    problems.append(f"step 7 shows {len(shown)} outputs, not 3: the boot's and each slay's")
for number, lines in enumerate(shown, 1):
    open(f"{out}/shown-{number}.txt", "w", encoding="utf-8").write(
        "".join(f"{pattern(line)}\t{line}\n" for line in lines))
for name, blocks in commands.items():
    if not blocks:
        problems.append(f"no commands for {name}")
    open(f"{out}/{name}", "w", encoding="utf-8").write("".join(blocks))
for problem in problems:
    print(f"FAIL the page: {problem}")
sys.exit(1 if problems else 0)
EOF_PY
echo "from the page: $(cd "$FROM_PAGE/files" && ls | tr '\n' ' ')"

# A session: a command in a pseudo-terminal, its output in $LOG, typed into through fd 3.
session_pid="" LOG="" mark=0
start_session() { # log, command...
  LOG=$1
  shift
  rm -f "$TEST/typed"
  mkfifo "$TEST/typed"
  : > "$LOG"
  # On macOS script(1) cannot read a FIFO, which is a socket there, so cat passes it on.
  cat "$TEST/typed" | script -q /dev/null "$@" > "$LOG" 2>&1 &
  session_pid=$!
  exec 3<> "$TEST/typed"
  mark=0
}
stop_session() {
  if [[ -n "$session_pid" ]]; then
    kill "$session_pid" 2>/dev/null || true
    exec 3>&- # first, so cat reaches the end of its input: wait waits for it too
    wait "$session_pid" 2>/dev/null || true
    session_pid=""
  fi
}
session_ends() { # seconds: the session ends by itself within them
  local i
  for ((i = 0; i < $1; i++)); do
    kill -0 "$session_pid" 2>/dev/null || return 0
    sleep 1
  done
  return 1
}
session_alive() { kill -0 "$session_pid" 2>/dev/null; }
type_text() { mark=$(($(wc -c < "$LOG"))); printf '%s' "$1" >&3; } # sets the mark first
type_line() { type_text "$1"$'\r'; }
# The session's output since the mark, without escape sequences or the guest's shell prompt.
since_mark() { tail -c +"$((mark + 1))" "$LOG" | perl -pe 's/\e\[[0-9;?]*[A-Za-z]//g; s/\r//g; s/^# //'; }
has() { since_mark | grep -qE "$1"; }
has_after() { since_mark | first="$1" awk 'seen; $0 ~ ENVIRON["first"] { seen = 1 }' | grep -qE "$2"; }
expect() { # seconds, description, test...: runs the test each second until it passes
  local seconds=$1 description=$2 i
  shift 2
  for ((i = 0; i < seconds; i++)); do
    if "$@"; then check 0 "$description"; return; fi
    session_alive || break
    sleep 1
  done
  check 1 "$description"
}

finish() {
  stop_session
  clean_container_teardown
}
source "$REPO/scripts/clean-container.sh"
trap finish EXIT
clean_container_setup
"$REPO/scripts/container.sh" > "$TEST/container.log" 2>&1 || { tail -20 "$TEST/container.log"; exit 1; }

# Steps 1 to 6, in a shell in the container.
step() { # seconds, description, commands: types them, then checks that the last one ends with 0
  type_line "$3"$'\n''echo "== status $?"'
  local i status="" outcome=1
  for ((i = 0; i < $1; i++)); do
    status=$(since_mark | sed -nE 's/^== status ([0-9]+)$/\1/p' | tail -1)
    if [[ -n "$status" ]] || ! session_alive; then break; fi
    sleep 1
  done
  if [[ "$status" == 0 ]]; then outcome=0; fi
  check "$outcome" "$2${status:+, status $status}"
}
start_session "$TEST/shell.log" "$REPO/scripts/container.sh" shell "$START"
inside="/home/$(id -un)${START#"$HOME"}"
type_line pwd
# The summary is published, so it names the folder from the repo, not the home folder's path.
expect 60 "\`scripts/container.sh shell\` opens in the start folder, ${START#"$REPO"/}" has "^$inside\$"
while IFS= read -r line; do
  case "$line" in
    qcc*) step 30 "What you need: \`$line\` runs in the container" "$line"
          check "$(has gcc_ntox86_64; echo $?)" "  and lists gcc_ntox86_64" ;;
    qemu-system*) out=$(bash -c "$line" </dev/null 2>&1) || true
          check "$(grep -q '^QEMU emulator version' <<<"$out"; echo $?)" \
            "What you need: \`$line\` on the Mac prints QEMU's version" ;;
    *) check 1 "What you need: this test does not know where to run \`$line\`" ;;
  esac
done < "$FROM_PAGE/need.sh"
step 30 "step 1 makes the folder" "$(< "$FROM_PAGE/step1.sh")"
check "$([[ -d "$DIR" ]]; echo $?)" "  and it is there, on the Mac too"
[[ "$failed" == 0 ]] || exit 1
cp "$FROM_PAGE"/files/* "$DIR"/
step 300 "steps 5 and 6 build the programs and the image" "$(< "$FROM_PAGE/build.sh")"
built=0
for file in counter ticker keeper image/output/ifs.bin image/output/disk-qemu; do
  [[ -s "$DIR/$file" ]] || built=1
done
check "$built" "  and the programs and the image are there"
type_line exit
session_ends 15 || true
stop_session
clean_container_teardown # the container is needed no more
[[ "$failed" == 0 ]] || exit 1

# Step 7, on the Mac.
CONSOLE="$TEST/console.log"
if command -v caffeinate >/dev/null; then caffeinate -i -s -w $$ & fi
cd "$DIR"
start_session "$CONSOLE" bash "$FROM_PAGE/boot.sh"
# The pid in the keeper's last line that says this, since the mark.
pid_in_keeper_line() { since_mark | sed -nE "s|^keeper: $1, pid ([0-9]+)\$|\\1|p" | tail -1; }
counts_of() { since_mark | sed -nE "s/^ticker: pid $1, count ([0-9]+)\$/\\1/p"; }
first_count_above() { # ticker, count
  local first
  first=$(counts_of "$1" | head -1)
  [[ -n "$first" && -n "$2" && "$first" -gt "$2" ]]
}
page_lines() { # n: the lines the page shows for step 7's nth output follow, with any numbers
  local pattern line
  while IFS=$'\t' read -r pattern line; do
    expect 15 "the page's line: $line" has "$pattern"
  done < "$FROM_PAGE/shown-$1.txt"
}

expect 300 "QEMU boots the image, and the ticker counts" has '^ticker: pid [0-9]+, count 2$'
[[ "$failed" == 0 ]] || exit 1
page_lines 1
counter=$(pid_in_keeper_line "started /system/bin/counter")
ticker=$(pid_in_keeper_line "started /system/bin/ticker")
check "$(has "^counter: pid $counter serving\$"; echo $?)" "the counter the keeper started ($counter) serves"
check "$([[ "$(counts_of "$ticker" | head -1)" == 1 ]]; echo $?)" \
  "the ticker the keeper started ($ticker) counts from 1"

type_line 'slay counter'
page_lines 2
new_counter=$(pid_in_keeper_line "/system/bin/counter died; started it again")
check "$([[ -n "$new_counter" && "$new_counter" != "$counter" ]]; echo $?)" \
  "the keeper starts a new counter ($new_counter, was $counter)"
check "$(has "^counter: pid $new_counter serving\$"; echo $?)" "  and it serves"
lost='^ticker: lost the counter \((Bad file descriptor|No such process)\), finding it again$'
check "$(has "$lost"; echo $?)" "the ticker's next MsgSend() fails with EBADF or ESRCH"
expect 15 "  then it finds the new counter, and the count starts again from 1" \
  has_after "$lost" "^ticker: pid $ticker, count 1\$"

last=$(counts_of "$ticker" | tail -1)
type_line 'slay ticker'
page_lines 3
new_ticker=$(pid_in_keeper_line "/system/bin/ticker died; started it again")
check "$([[ -n "$new_ticker" && "$new_ticker" != "$ticker" ]]; echo $?)" \
  "the keeper starts a new ticker ($new_ticker, was $ticker)"
expect 15 "  and its count goes on from the old ticker's last, $last" \
  first_count_above "$new_ticker" "$last"
check "$(! has '^keeper: /system/bin/counter died'; echo $?)" "  from the same counter"

pidin=$(< "$FROM_PAGE/pidin.txt")
check_priority() { # program, priority: the page's pidin command for it shows it, FIFO
  local command=${pidin/ keeper / $1 }
  type_line "$command"
  expect 15 "\`$command\`: priority $2, FIFO" has "^$1 +$2f\$"
}
check_priority keeper 30
check_priority counter 20
check_priority ticker 15

type_text $'\001x'
check "$(session_ends 15; echo $?)" "Ctrl-A, then X quits QEMU"
exit "$failed"
