# Headstart build
#   make test              host build of the plain-C logic and the host tests (macOS or Linux)
#   make tools             host tools the model pipeline and its tests run (build/host/replay_scan)
#   make ARCH=x86_64       QNX 8.0 programs into build/x86_64/, with qcc in the qnx-build
#   make ARCH=aarch64le    container (scripts/build.sh runs it); aarch64le the same way

QNX_ARCHS := x86_64 aarch64le
ifneq ($(ARCH),)
ifeq ($(filter $(ARCH),$(QNX_ARCHS)),)
$(error ARCH=$(ARCH): the QNX targets are x86_64 and aarch64le)
endif
endif

# Sanitizer findings abort the test binary, so a host test with undefined behaviour fails.
HOST_CC     ?= cc
HOST_CFLAGS ?= -std=c11 -Wall -Wextra -Wpedantic -Werror -O1 -g \
               -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer
HOST_BUILD  := build/host

TESTS := test_trigger test_policy test_replay_file test_filter test_shaking test_features \
         test_forecast test_detector test_event_log test_forecast_model_file test_replay_log \
         test_detector_log test_actions test_supervisor_log test_status_text

.PHONY: test tools qnx programs clean
ifeq ($(ARCH),)
.DEFAULT_GOAL := test
else
.DEFAULT_GOAL := qnx
endif

test: $(TESTS:%=$(HOST_BUILD)/%)
	@for t in $^; do echo "== $$t"; $$t || exit 1; done

tools: $(HOST_BUILD)/replay_scan

$(HOST_BUILD)/test_trigger: tests/test_trigger.c src/detectd/trigger.c src/detectd/trigger.h \
                            src/detectd/filter.c src/detectd/filter.h tests/check.h \
                            tests/noise.h | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Itests -o $@ $(filter %.c,$^) -lm

$(HOST_BUILD)/test_policy: tests/test_policy.c src/actiond/policy.c src/actiond/policy.h \
                           src/actiond/policy_config.h tests/check.h | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Itests -o $@ $(filter %.c,$^) -lm

$(HOST_BUILD)/test_replay_file: tests/test_replay_file.c src/common/replay_file.c \
                                src/common/replay_file.h tests/check.h \
                                tests/fixtures/tiny.hsr | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Itests -o $@ $(filter %.c,$^) -lm

$(HOST_BUILD)/test_filter: tests/test_filter.c src/detectd/filter.c src/detectd/filter.h \
                           tests/check.h | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Itests -o $@ $(filter %.c,$^) -lm

$(HOST_BUILD)/test_shaking: tests/test_shaking.c src/detectd/shaking.c src/detectd/shaking.h \
                            tests/check.h | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Itests -o $@ $(filter %.c,$^) -lm

$(HOST_BUILD)/test_features: tests/test_features.c src/detectd/features.c \
                             src/detectd/features.h src/detectd/filter.c src/detectd/filter.h \
                             tests/check.h | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Itests -o $@ $(filter %.c,$^) -lm

$(HOST_BUILD)/test_forecast: tests/test_forecast.c src/detectd/forecast.c \
                             src/detectd/forecast.h src/detectd/features.h \
                             include/generated/forecast_coeffs.h tests/check.h | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Iinclude -Itests -o $@ $(filter %.c,$^) -lm

$(HOST_BUILD)/test_forecast_model_file: tests/test_forecast_model_file.c \
                                        src/tools/forecast_model_file.c \
                                        src/tools/forecast_model_file.h src/detectd/forecast.c \
                                        src/detectd/forecast.h src/detectd/features.h \
                                        include/generated/forecast_coeffs.h tests/check.h \
                                        | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Iinclude -Itests -o $@ $(filter %.c,$^) -lm

$(HOST_BUILD)/test_event_log: tests/test_event_log.c src/common/event_log.c \
                              src/common/event_log.h tests/check.h | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Itests -o $@ $(filter %.c,$^) -lm

DETECTOR_SRC := src/detectd/detector.c src/detectd/trigger.c src/detectd/filter.c \
                src/detectd/shaking.c src/detectd/features.c src/detectd/forecast.c
DETECTOR_HDR := $(DETECTOR_SRC:.c=.h) include/generated/forecast_coeffs.h

$(HOST_BUILD)/test_detector: tests/test_detector.c tests/noise.h tests/check.h \
                             $(DETECTOR_SRC) $(DETECTOR_HDR) | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Iinclude -Itests -o $@ $(filter %.c,$^) -lm

# The trusted path's plain C: what sensord, detectd and actiond decide and log, without their QNX
# main loops. The host replay tool runs it in one process; the QNX programs share it.
TRUSTED_SRC := src/common/event_log.c src/common/replay_file.c src/sensord/replay_log.c \
               $(DETECTOR_SRC) src/detectd/detector_log.c src/actiond/policy.c \
               src/actiond/actions.c
TRUSTED_HDR := $(TRUSTED_SRC:.c=.h) src/actiond/policy_config.h \
               include/generated/forecast_coeffs.h

$(HOST_BUILD)/test_replay_log: tests/test_replay_log.c src/sensord/replay_log.c \
                               src/sensord/replay_log.h src/common/event_log.c \
                               src/common/event_log.h src/common/replay_file.h tests/lines.h \
                               tests/check.h | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Itests -o $@ $(filter %.c,$^) -lm

$(HOST_BUILD)/test_detector_log: tests/test_detector_log.c src/detectd/detector_log.c \
                                 src/detectd/detector_log.h src/common/event_log.c \
                                 src/common/event_log.h $(DETECTOR_SRC) $(DETECTOR_HDR) \
                                 tests/lines.h tests/noise.h tests/check.h | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Iinclude -Itests -o $@ $(filter %.c,$^) -lm

$(HOST_BUILD)/test_actions: tests/test_actions.c src/actiond/actions.c src/actiond/actions.h \
                            src/actiond/policy.c src/actiond/policy.h \
                            src/actiond/policy_config.h src/common/event_log.c \
                            src/common/event_log.h src/detectd/forecast.h tests/lines.h \
                            tests/check.h | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Iinclude -Itests -o $@ $(filter %.c,$^) -lm

$(HOST_BUILD)/test_supervisor_log: tests/test_supervisor_log.c src/supervisor/supervisor_log.c \
                                   src/supervisor/supervisor_log.h src/common/event_log.c \
                                   src/common/event_log.h tests/lines.h tests/check.h \
                                   | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Itests -o $@ $(filter %.c,$^) -lm

$(HOST_BUILD)/test_status_text: tests/test_status_text.c src/statusd/status_text.c \
                                src/statusd/status_text.h src/actiond/policy.c \
                                src/actiond/policy.h tests/check.h | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Itests -o $@ $(filter %.c,$^) -lm

$(HOST_BUILD)/replay_scan: src/tools/replay_scan.c src/tools/forecast_model_file.c \
                           src/tools/forecast_model_file.h $(TRUSTED_SRC) $(TRUSTED_HDR) \
                           | $(HOST_BUILD)
	$(HOST_CC) $(HOST_CFLAGS) -Isrc -Iinclude -o $@ $(filter %.c,$^) -lm

$(HOST_BUILD):
	mkdir -p $@

# QNX targets (spec: Conventions): C11 with -D_QNX_SOURCE, warnings as errors.
QNX_CC       := qcc -Vgcc_nto$(ARCH)
QNX_CFLAGS   := -std=c11 -D_QNX_SOURCE -Wall -Wextra -Werror -O2
QNX_BUILD    := build/$(ARCH)
QNX_PROGRAMS := roundtrip sensord detectd actiond supervisor statusd hsctl
PROCESSES    := sensord detectd actiond supervisor statusd

qnx: $(QNX_PROGRAMS:%=$(QNX_BUILD)/%)

# image/build-image.sh puts these in the image.
programs:
	@echo $(QNX_PROGRAMS)

$(QNX_BUILD)/roundtrip: src/tools/roundtrip.c | $(QNX_BUILD)
	$(QNX_CC) $(QNX_CFLAGS) -o $@ $(filter %.c,$^)

# Each of Headstart's processes: its QNX main loop, the message passing and event log, and the
# trusted path's plain C that the host replay tool runs too.
QNX_COMMON := src/common/ipc.c src/common/ipc.h src/common/log.c src/common/log.h \
              src/common/protocol.h $(TRUSTED_SRC) $(TRUSTED_HDR)

$(PROCESSES:%=$(QNX_BUILD)/%): $(QNX_BUILD)/%: src/%/main.c $(QNX_COMMON) | $(QNX_BUILD)
	$(QNX_CC) $(QNX_CFLAGS) -Isrc -Iinclude -o $@ $(filter %.c,$^) -lslog2 -lm

$(QNX_BUILD)/actiond: src/common/latch_store.c src/common/latch_store.h

$(QNX_BUILD)/supervisor: src/supervisor/supervisor_log.c src/supervisor/supervisor_log.h \
                         src/common/reset.c src/common/reset.h

$(QNX_BUILD)/statusd: src/statusd/status_text.c src/statusd/status_text.h \
                      src/common/latch_store.c src/common/latch_store.h src/common/reset.c \
                      src/common/reset.h

$(QNX_BUILD)/hsctl: src/tools/hsctl.c src/common/ipc.c src/common/ipc.h src/common/reset.c \
                    src/common/reset.h src/common/protocol.h src/detectd/forecast.h | $(QNX_BUILD)
	$(QNX_CC) $(QNX_CFLAGS) -Isrc -Iinclude -o $@ $(filter %.c,$^)

$(QNX_BUILD):
	mkdir -p $@

clean:
	rm -rf build
