# Headstart build
#   make test    host build of the plain-C logic and the host tests (macOS or Linux)
#   make tools   host tools the model pipeline and its tests run (build/host/trigger_scan)
# QNX 8.0 targets (make ARCH=x86_64 | aarch64le) arrive with the first QNX process.

ifneq ($(ARCH),)
$(error ARCH=$(ARCH): the QNX targets are not written yet; "make test" runs the host tests)
endif

# Sanitizer findings abort the test binary, so a host test with undefined behaviour fails.
HOST_CC     ?= cc
HOST_CFLAGS ?= -std=c11 -Wall -Wextra -Wpedantic -Werror -O1 -g \
               -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer
HOST_BUILD  := build/host

TESTS := test_trigger test_policy test_replay_file

.PHONY: test tools clean
.DEFAULT_GOAL := test

test: $(TESTS:%=$(HOST_BUILD)/%)
	@for t in $^; do echo "== $$t"; $$t || exit 1; done

tools: $(HOST_BUILD)/trigger_scan

$(HOST_BUILD)/test_trigger: tests/test_trigger.c src/detectd/trigger.c src/detectd/trigger.h \
                            tests/check.h | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Itests -o $@ $(filter %.c,$^) -lm

$(HOST_BUILD)/test_policy: tests/test_policy.c src/actiond/policy.c src/actiond/policy.h \
                           src/actiond/policy_config.h tests/check.h | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Itests -o $@ $(filter %.c,$^) -lm

$(HOST_BUILD)/test_replay_file: tests/test_replay_file.c src/common/replay_file.c \
                                src/common/replay_file.h tests/check.h \
                                tests/fixtures/tiny.hsr | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Itests -o $@ $(filter %.c,$^) -lm

$(HOST_BUILD)/trigger_scan: src/detectd/trigger_scan.c src/detectd/trigger.c \
                            src/detectd/trigger.h src/common/replay_file.c \
                            src/common/replay_file.h | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -o $@ $(filter %.c,$^) -lm

$(HOST_BUILD):
	mkdir -p $@

clean:
	rm -rf build
