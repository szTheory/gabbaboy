# Phase 16 plan 04: planning-only CI lane and workflow policy CTests (TUNE-04, D-20..D-22).
#
# The classifier and aggregator controls read only .github/scripts and tests/data, so they carry the planning
# label and run on a configured but unbuilt tree. The workflow policy tests read .github only, so they stay
# unlabelled: the planning lane is for tests that read .planning/ or AGENTS.md.

set(GBB_CLASSIFY_CHANGES "${PROJECT_SOURCE_DIR}/.github/scripts/classify-changes.py")
set(GBB_CHECK_REQUIRED_NATIVE "${PROJECT_SOURCE_DIR}/.github/scripts/check-required-native.py")
set(GBB_WORKFLOW_POLICY "${PROJECT_SOURCE_DIR}/.github/scripts/verify-workflow-policy.py")
set(GBB_WORKFLOW_POLICY_COVERAGE "${PROJECT_SOURCE_DIR}/tests/scripts/verify-workflow-policy-coverage.py")
set(GBB_CLASSIFY_DATA "${PROJECT_SOURCE_DIR}/tests/data/classify-changes")

# Immutable recorded raw diffs: SHA256SUMS lists every fixture and its digest, and the manifest itself is pinned
# here. A drifted, missing or extra file stops configuration. Do not repair a fixture; add a second one.
set(GBB_CLASSIFY_MANIFEST_SHA256 "af528d6b7b2f80a1028644d5f01167bc70ce42b599dbf345a834413dd5cb9bb6")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${GBB_CLASSIFY_DATA}/SHA256SUMS")
file(SHA256 "${GBB_CLASSIFY_DATA}/SHA256SUMS" gbb_classify_manifest_sha256)
if(NOT gbb_classify_manifest_sha256 STREQUAL GBB_CLASSIFY_MANIFEST_SHA256)
  message(FATAL_ERROR "tests/data/classify-changes/SHA256SUMS is immutable test data: its SHA-256 is "
    "${gbb_classify_manifest_sha256}, expected ${GBB_CLASSIFY_MANIFEST_SHA256}.")
endif()
file(STRINGS "${GBB_CLASSIFY_DATA}/SHA256SUMS" gbb_classify_manifest_lines)
set(gbb_classify_listed "")
foreach(gbb_line IN LISTS gbb_classify_manifest_lines)
  if(NOT gbb_line MATCHES "^([0-9a-f]+)  (.+)$")
    message(FATAL_ERROR "tests/data/classify-changes/SHA256SUMS: malformed line '${gbb_line}'")
  endif()
  set(gbb_fixture_hash "${CMAKE_MATCH_1}")
  set(gbb_fixture_name "${CMAKE_MATCH_2}")
  list(APPEND gbb_classify_listed "${gbb_fixture_name}")
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${GBB_CLASSIFY_DATA}/${gbb_fixture_name}")
  file(SHA256 "${GBB_CLASSIFY_DATA}/${gbb_fixture_name}" gbb_fixture_actual)
  if(NOT gbb_fixture_actual STREQUAL gbb_fixture_hash)
    message(FATAL_ERROR "tests/data/classify-changes/${gbb_fixture_name} is immutable test data: its SHA-256 is "
      "${gbb_fixture_actual}, expected ${gbb_fixture_hash}.")
  endif()
endforeach()
file(GLOB_RECURSE gbb_classify_present RELATIVE "${GBB_CLASSIFY_DATA}" "${GBB_CLASSIFY_DATA}/*")
list(REMOVE_ITEM gbb_classify_present "SHA256SUMS")
list(SORT gbb_classify_present)
list(SORT gbb_classify_listed)
if(NOT gbb_classify_present STREQUAL gbb_classify_listed)
  message(FATAL_ERROR "tests/data/classify-changes holds files that SHA256SUMS does not list (or the reverse).")
endif()

# gbb_add_ci_lane_test(name code regex timeout labels script [args...]): one python3 -I invocation through
# expect_exit.cmake. GBB_CI_LANE_EXTRA_ARGS carries any -D options for the assertion script (a parsed minimum).
function(gbb_add_ci_lane_test name code regex timeout labels script)
  set(command "${Python3_EXECUTABLE}" -I "${script}" ${ARGN})
  list(JOIN command "$<SEMICOLON>" joined)
  add_test(NAME ${name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${joined}"
      -DGBB_EXPECT_CODE=${code}
      "-DGBB_EXPECT_REGEX=${regex}"
      ${GBB_CI_LANE_EXTRA_ARGS}
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set_tests_properties(${name} PROPERTIES TIMEOUT ${timeout})
  if(NOT "${labels}" STREQUAL "")
    set_tests_properties(${name} PROPERTIES LABELS "${labels}")
  endif()
endfunction()

# Each control count is a parsed minimum: adding controls is allowed, dropping one is rejected.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=40)
gbb_add_ci_lane_test(classify_changes_controls 0 "classify-changes self-test pass controls=[0-9]+" 30 planning
  "${GBB_CLASSIFY_CHANGES}" --self-test)
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=6)
gbb_add_ci_lane_test(required_native_controls 0 "required-native self-test pass controls=[0-9]+" 30 planning
  "${GBB_CHECK_REQUIRED_NATIVE}" --self-test)
# Defect fix: preview.yml's player smoke waits on the exact-head CI run, which a planning-only head skips the player
# package in. The controls prove a planning run excuses exactly that skip and a full run (or any other result) does not.
set(GBB_WAIT_EXACT_HEAD_CI "${PROJECT_SOURCE_DIR}/.github/scripts/wait-exact-head-ci.py")
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=40)
gbb_add_ci_lane_test(wait_exact_head_ci_controls 0 "exact-head gate self-test [^c]+cases[^c]+controls=[0-9]+" 60 planning
  "${GBB_WAIT_EXACT_HEAD_CI}" --self-test)
set(GBB_CI_LANE_EXTRA_ARGS)

# TUNE-04 success criterion 3: a src/ change and a tests/ change offered to the classifier must both come back
# kind=full (with a rename out of src/ and a mixed diff as extra controls); any planning verdict fails the test.
set(GBB_CI_LANE_EXTRA_ARGS "-DGBB_FORBID_REGEX=kind=planning")
gbb_add_ci_lane_test(classify_changes_src_rejected 0 "kind=full" 30 planning
  "${GBB_CLASSIFY_CHANGES}" --from-raw "${GBB_CLASSIFY_DATA}/src-change.raw" "${GBB_CLASSIFY_DATA}/tests-change.raw"
  "${GBB_CLASSIFY_DATA}/rename-out-of-src.raw" "${GBB_CLASSIFY_DATA}/planning-plus-src.raw")
set(GBB_CI_LANE_EXTRA_ARGS)

# D-20/D-21: every workflow-policy control from plans 16-02 to 16-04 is reachable from CTest.
gbb_add_ci_lane_test(workflow_policy_check 0 "PASS: workflow privilege and trust wiring residual_write_jobs=[0-9]+" 60 ""
  "${GBB_WORKFLOW_POLICY}" --check --root "${PROJECT_SOURCE_DIR}")
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=negative_controls -DGBB_EXPECT_MIN_VALUE=1)
gbb_add_ci_lane_test(workflow_yaml_syntax_controls 0
  "PASS: workflow YAML syntax controls positive=1 negative_controls=[1-9][0-9]*" 30 ""
  "${GBB_WORKFLOW_POLICY}" --self-test-yaml-syntax --root "${PROJECT_SOURCE_DIR}")
set(GBB_CI_LANE_EXTRA_ARGS)
# The control registry is generated from immutable baseline 70d3e422. Each group emits a fresh completion file only
# after its completed stable IDs equal the registry slice. All groups use the existing exit-plus-marker wrapper and
# retain the unchanged 180-second ceiling. The legacy --self-test with no --group still runs the complete suite.
set(GBB_POLICY_COVERAGE_REV_RESULT "")
# Do not let Git discover an unrelated parent repository when this project is an extracted source archive.
# Ordinary source builds remain configurable without Git; the immutable CTest checker still fails closed if run.
file(REAL_PATH "${PROJECT_SOURCE_DIR}" GBB_POLICY_PROJECT_REAL)
execute_process(COMMAND git -C "${PROJECT_SOURCE_DIR}" rev-parse --show-toplevel
  OUTPUT_VARIABLE GBB_POLICY_GIT_TOP OUTPUT_STRIP_TRAILING_WHITESPACE RESULT_VARIABLE GBB_POLICY_GIT_TOP_RESULT
  ERROR_QUIET)
if("${GBB_POLICY_GIT_TOP_RESULT}" STREQUAL "0")
  file(REAL_PATH "${GBB_POLICY_GIT_TOP}" GBB_POLICY_GIT_TOP_REAL)
  if(GBB_POLICY_GIT_TOP_REAL STREQUAL GBB_POLICY_PROJECT_REAL)
    execute_process(COMMAND git -C "${PROJECT_SOURCE_DIR}" rev-parse --verify "HEAD^{commit}"
      OUTPUT_VARIABLE GBB_POLICY_COVERAGE_REV OUTPUT_STRIP_TRAILING_WHITESPACE
      RESULT_VARIABLE GBB_POLICY_COVERAGE_REV_RESULT ERROR_QUIET)
  endif()
endif()
string(LENGTH "${GBB_POLICY_COVERAGE_REV}" GBB_POLICY_COVERAGE_REV_LENGTH)
if(NOT "${GBB_POLICY_COVERAGE_REV_RESULT}" STREQUAL "0"
   OR NOT (GBB_POLICY_COVERAGE_REV_LENGTH EQUAL 40 OR GBB_POLICY_COVERAGE_REV_LENGTH EQUAL 64)
   OR NOT GBB_POLICY_COVERAGE_REV MATCHES "^[0-9a-f]+$")
  set(GBB_POLICY_COVERAGE_REV "unknown")
  message(STATUS "Workflow-policy coverage CTests remain registered with an unresolved revision and will fail closed when invoked")
endif()

set(GBB_CI_LANE_EXTRA_ARGS "-DGBB_EXPECT_FILE=${PROJECT_BINARY_DIR}/workflow-policy-ci.json" -DGBB_EXPECT_FILE_FRESH=TRUE)
gbb_add_ci_lane_test(workflow_policy_group_ci 0 "PASS: workflow policy group ci controls=[0-9]+ ids_sha256=[0-9a-f]+" 180 ""
  "${GBB_WORKFLOW_POLICY}" --self-test --group ci --root "${PROJECT_SOURCE_DIR}"
  --completed-file "${PROJECT_BINARY_DIR}/workflow-policy-ci.json")
set_tests_properties(workflow_policy_group_ci PROPERTIES PROCESSORS 4)
set(GBB_CI_LANE_EXTRA_ARGS "-DGBB_EXPECT_FILE=${PROJECT_BINARY_DIR}/workflow-policy-release-jobs.json" -DGBB_EXPECT_FILE_FRESH=TRUE)
gbb_add_ci_lane_test(workflow_policy_group_release_jobs 0 "PASS: workflow policy group release_jobs controls=[0-9]+ ids_sha256=[0-9a-f]+" 180 ""
  "${GBB_WORKFLOW_POLICY}" --self-test --group release_jobs --root "${PROJECT_SOURCE_DIR}" --build-dir "${PROJECT_BINARY_DIR}"
  --completed-file "${PROJECT_BINARY_DIR}/workflow-policy-release-jobs.json")
set_tests_properties(workflow_policy_group_release_jobs PROPERTIES PROCESSORS 4)
set(GBB_CI_LANE_EXTRA_ARGS "-DGBB_EXPECT_FILE=${PROJECT_BINARY_DIR}/workflow-policy-release-support.json" -DGBB_EXPECT_FILE_FRESH=TRUE)
gbb_add_ci_lane_test(workflow_policy_group_release_support 0 "PASS: workflow policy group release_support controls=[0-9]+ ids_sha256=[0-9a-f]+" 180 ""
  "${GBB_WORKFLOW_POLICY}" --self-test --group release_support --root "${PROJECT_SOURCE_DIR}"
  --completed-file "${PROJECT_BINARY_DIR}/workflow-policy-release-support.json")
set(GBB_CI_LANE_EXTRA_ARGS "-DGBB_EXPECT_FILE=${PROJECT_BINARY_DIR}/workflow-policy-rehearsal.json" -DGBB_EXPECT_FILE_FRESH=TRUE)
gbb_add_ci_lane_test(workflow_policy_group_rehearsal 0 "PASS: workflow policy group rehearsal controls=[0-9]+ ids_sha256=[0-9a-f]+" 180 ""
  "${GBB_WORKFLOW_POLICY}" --self-test --group rehearsal --root "${PROJECT_SOURCE_DIR}"
  --completed-file "${PROJECT_BINARY_DIR}/workflow-policy-rehearsal.json")
set_tests_properties(workflow_policy_group_rehearsal PROPERTIES PROCESSORS 4)
set(GBB_CI_LANE_EXTRA_ARGS "-DGBB_EXPECT_FILE=${PROJECT_BINARY_DIR}/workflow-policy-ledger.json" -DGBB_EXPECT_FILE_FRESH=TRUE)
gbb_add_ci_lane_test(workflow_policy_group_ledger 0 "PASS: workflow policy group ledger controls=[0-9]+ ids_sha256=[0-9a-f]+" 180 ""
  "${GBB_WORKFLOW_POLICY}" --self-test --group ledger --root "${PROJECT_SOURCE_DIR}"
  --completed-file "${PROJECT_BINARY_DIR}/workflow-policy-ledger.json")
set(GBB_CI_LANE_EXTRA_ARGS "-DGBB_EXPECT_FILE=${PROJECT_BINARY_DIR}/workflow-policy-helpers.json" -DGBB_EXPECT_FILE_FRESH=TRUE)
gbb_add_ci_lane_test(workflow_policy_group_helpers 0 "PASS: workflow policy group helpers controls=[0-9]+ ids_sha256=[0-9a-f]+" 180 ""
  "${GBB_WORKFLOW_POLICY}" --self-test --group helpers --root "${PROJECT_SOURCE_DIR}"
  --completed-file "${PROJECT_BINARY_DIR}/workflow-policy-helpers.json")
set(GBB_CI_LANE_EXTRA_ARGS)
gbb_add_ci_lane_test(workflow_policy_coverage 0 "PASS: workflow policy coverage controls=[0-9]+ groups=6 platform=(posix|windows)" 60 ""
  "${GBB_WORKFLOW_POLICY_COVERAGE}" --check --root "${PROJECT_SOURCE_DIR}" --build-dir "${PROJECT_BINARY_DIR}"
  --rev "${GBB_POLICY_COVERAGE_REV}")
gbb_add_ci_lane_test(workflow_policy_coverage_controls 0 "PASS: workflow policy coverage self-test controls=[0-9]+" 60 ""
  "${GBB_WORKFLOW_POLICY_COVERAGE}" --self-test --root "${PROJECT_SOURCE_DIR}" --rev "${GBB_POLICY_COVERAGE_REV}")
set(GBB_CI_LANE_EXTRA_ARGS)

# CIQ-01: one positive Windows ledger and one POSIX-only reason ledger replace the three hand-maintained
# exclusion copies. The live equation runs at configure time; this control proves each rejection token
# (including a name the CMake Windows regex would drop), and the parsed minimum rejects a dropped
# mutant. It reads tests/ only, so it is unlabelled and runs on every platform.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=9)
gbb_add_ci_lane_test(platform_ledger_controls 0 "platform-ledger self-test pass controls=[0-9]+" 60 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-platform-ledgers.py" --self-test)
set(GBB_CI_LANE_EXTRA_ARGS)

# COMP-02: the nine-rung compatibility ladder classifier. The self-test proves every rung, each
# numeric threshold at its exact pass and one below, the fixed first-fault precedence, the empty
# sample case and the aggregate arithmetic; the parsed minimum rejects a dropped control. It reads
# tests/ only, so it is unlabelled and runs on every platform.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=60)
gbb_add_ci_lane_test(compat_ladder_controls 0 "compat_ladder self-test pass controls=[0-9]+" 30 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/compat_ladder.py" --self-test)
set(GBB_CI_LANE_EXTRA_ARGS)

# COMP-02/COMP-06: the committed aggregate report. The self-test accepts one good report and rejects
# a named mutant for every required field, every count invariant, the empty corpus, each forbidden
# private key, an absolute path, a boolean-only report and a --same mismatch; the parsed minimum
# rejects a dropped control. It reads tests/ only, so it is unlabelled and runs on every platform.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=57)
gbb_add_ci_lane_test(compat_report_controls 0 "compat-report self-test pass controls=[0-9]+" 30 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-compat-report.py" --self-test)
set(GBB_CI_LANE_EXTRA_ARGS)

# COMP-05: the sweep's output and input privacy guard. The self-test builds a temporary Git
# repository and plants a tracked path, an ignored path, an outside path, a symlink into the
# tracked tree and a `..` escape, plus the input-side refusals; the parsed minimum rejects a
# dropped control. It reads tests/ only, so it is unlabelled and runs on every platform.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=10)
gbb_add_ci_lane_test(compat_privacy_controls 0 "compat-sweep self-test pass controls=[0-9]+" 30 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/compat_sweep.py" --self-test --privacy)
set(GBB_CI_LANE_EXTRA_ARGS)

# COMP-01: the env parser, corpus enumeration, private registry and the bounded sweep. The
# self-test proves a missing or malformed variable fails closed by name, a symlink or escaping
# cart is refused, the registry round-trips and fails closed on an added/removed/changed cart or
# a salt change, a tracked out path is refused, two deterministic runs agree, an interrupted run
# leaves no report or ledger, a timeout is counted and the report is aggregate-only. The parsed
# minimum rejects a dropped control. It reads tests/ only, so it is unlabelled and runs on every
# platform.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=39)
gbb_add_ci_lane_test(compat_sweep_controls 0 "compat-sweep self-test pass controls=[0-9]+" 30 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/compat_sweep.py" --self-test --config --sweep)
set(GBB_CI_LANE_EXTRA_ARGS)

# COMP-03: the no-lost-rung ratchet. The self-test passes a clean pair and a pair that carries the
# optional per-cart measurements map, rejects one mutant for a lost rung (with and without
# measurements), a removed cart, an added cart, a corpus date change, a salt change, a corpus digest
# change and a malformed ledger or measurements map, and proves the previous ledger is never
# mutated or rewritten. The checker is committed; the ledger is not. The parsed minimum rejects a
# dropped control.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=15)
gbb_add_ci_lane_test(compat_ratchet_controls 0 "compat-sweep self-test pass controls=[0-9]+" 30 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/compat_sweep.py" --self-test --ratchet)
set(GBB_CI_LANE_EXTRA_ARGS)

# COMP-02/COMP-03/COMP-05: the synthetic end-to-end pipeline. A seven-cart fake corpus (a refused
# cart, a uniform picture, a frozen picture, a silent cart, a tone-only cart, a B-only input cart
# and a late-DAC pulse cart) is measured through the real enumerate, classify, aggregate, report and
# ledger path with an injected runner, and the control asserts the exact per-rung counts, the
# first-fault histogram, the GB/GBC split, the count invariants and a measurements entry per salted
# id; a boolean-only measurement and a forbidden-key report are rejected, the run ratchets against
# itself and a mutated lost-rung ledger fails. The parsed minimum rejects a dropped control. It
# reads tests/ only, so it is unlabelled and runs on every platform.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=25)
gbb_add_ci_lane_test(compat_pipeline_controls 0 "compat-sweep self-test pass controls=[0-9]+" 30 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/compat_sweep.py" --self-test --pipeline)
set(GBB_CI_LANE_EXTRA_ARGS)

# COMP-02/COMP-06: the committed synthetic aggregate. The fixture is a four-cart
# gabbaboy-compat-report-v1 report with no per-cart row, filename, title, path or unsalted digest;
# the checker validates its schema, count invariants and privacy rules. The parsed minimum pins the
# cart count so a truncated fixture cannot pass. It reads tests/ only, so it is unlabelled and runs
# on every platform.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=carts -DGBB_EXPECT_MIN_VALUE=4)
gbb_add_ci_lane_test(compat_report_selftest_fixture 0 "compat-report pass carts=[0-9]+" 30 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-compat-report.py" --check
  "${PROJECT_SOURCE_DIR}/tests/data/compat/selftest-report.json")
set(GBB_CI_LANE_EXTRA_ARGS)

# COMP-06: the first full sweep's committed aggregate. The checker validates the fixed dated
# corpus report's schema, count invariants and privacy rules; the parsed minimum pins the 42-cart
# corpus so a truncated, stale or silently extended aggregate cannot pass. It reads tests/ only,
# so it is unlabelled and runs on every platform.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=carts -DGBB_EXPECT_MIN_VALUE=42)
gbb_add_ci_lane_test(compat_report_first_sweep 0 "compat-report pass carts=[0-9]+" 30 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-compat-report.py" --check
  "${PROJECT_SOURCE_DIR}/tests/data/compat/first-sweep.json")
set(GBB_CI_LANE_EXTRA_ARGS)

# COMP-04: the one-cart diagnostic rerun. The self-test plants a fake registry and runner and
# proves the sanitized record, the unknown-id, missing-corpus and tracked-output refusals, the
# timeout record and the ignored-output write; the parsed minimum rejects a dropped control. It
# reads tests/ only, so it is unlabelled and runs on every platform.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=30)
gbb_add_ci_lane_test(compat_diagnose_controls 0 "compat-diagnose self-test pass controls=[0-9]+" 30 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/compat_diagnose.py" --self-test)
set(GBB_CI_LANE_EXTRA_ARGS)

# FIX-02: the Phase 38 group/cap evidence checker. The self-test accepts one good fixture and
# rejects one mutant per rule (a fourth group, a third plan, an undated park, an empty reason, a
# private-corpus path, a .gb filename and a fixed row with no evidence), plus a document with no
# table; the parsed minimum rejects a dropped control. It reads tests/ only, so it is unlabelled
# and runs on every platform.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=15)
gbb_add_ci_lane_test(phase38_groups_controls 0 "phase38-groups self-test pass controls=[0-9]+" 30 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-phase38-groups.py" --self-test)
set(GBB_CI_LANE_EXTRA_ARGS)

# FIX-02 local gate: run --check on the live 38-GROUPS.md when the planning submodule is present. The
# path arrives in GBB_PHASE38_GROUPS, so no tracked file names the live phases directory (D-06/D-07).
# CI does not check out the submodule, so the test prints a skip and passes there; a developer or the
# phase workflow that sets the variable runs the real group/cap/privacy check on the actual document.
gbb_add_ci_lane_test(phase38_groups_live 0 "phase38-groups (pass|live skip)" 30 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-phase38-groups.py" --check-live)

# REL-01: the published compatibility statement. The self-test accepts one positive twin and rejects
# one mutant per rule (a changed rung count, a missing corpus date or core digest, each required
# honesty label removed, a percentage, a hardware-parity, Gambatte-equivalence, all-resolved or
# fully-compatible claim, a boolean pass claim, a sustained-playable claim, the deferred trigger or
# command removed, the method link removed, every privacy field, and each new ladder/group section
# removed or changed); the parsed minimum rejects a dropped control. It reads tests/ and docs/ only,
# so it is unlabelled and runs on every platform.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=33)
gbb_add_ci_lane_test(compatibility_statement_controls 0 "compatibility-statement self-test pass controls=[0-9]+" 30 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-compatibility-statement.py" --self-test)
set(GBB_CI_LANE_EXTRA_ARGS)

# REL-01: the statement is a projection of the committed aggregate. The checker requires every
# highest/passed rung count, the corpus date and size, the build and core digest prefixes and the
# histogram invariant to match tests/data/compat/first-sweep.json; the parsed minimum pins the
# 42-cart corpus so a truncated or stale aggregate cannot pass.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=carts -DGBB_EXPECT_MIN_VALUE=42)
gbb_add_ci_lane_test(compatibility_statement 0 "compatibility-statement pass carts=[0-9]+" 30 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-compatibility-statement.py" --check
  "${PROJECT_SOURCE_DIR}/docs/compatibility.md")
set(GBB_CI_LANE_EXTRA_ARGS)

# REL-02: the salted-id owner spot-check record. The self-test accepts a good five-row fixture and
# rejects one mutant per rule (a sixth row, a non-16-hex id, a bad axis or Result cell, and each
# private field: filename, home path, corpus path, rom_sha256, title, 64-hex digest and the salt);
# the parsed minimum rejects a dropped control. It reads tests/ only, so it is unlabelled and runs
# on every platform.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=13)
gbb_add_ci_lane_test(owner_spot_check_controls 0 "owner-spot-check self-test pass controls=[0-9]+" 30 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-owner-spot-check.py" --self-test)
set(GBB_CI_LANE_EXTRA_ARGS)

# REL-02 local gate: check the live spot-check record when the planning submodule is present. The
# path arrives in GBB_OWNER_SPOT_CHECK, so no tracked file names the live phases directory (D-06/D-07).
# CI does not check out the submodule, so the test prints a skip and passes there.
gbb_add_ci_lane_test(owner_spot_check_live 0 "owner-spot-check (pass|live skip)" 30 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-owner-spot-check.py" --check-live)

# LAT-02: the bounded Deck measurement's pure decision and privacy self-test. It proves the
# pre-fix and post-fix in-scope/out-of-scope boundaries, the sanitized-log check under both rules,
# the ratio tie-break, the tracked-log refusal and the outside-repo allowance; the parsed minimum
# rejects a dropped control. It reads tests/ only, so it is unlabelled and runs on every platform.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=37)
gbb_add_ci_lane_test(compat_deck_controls 0 "compat-deck self-test pass controls=[0-9]+" 30 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/compat_deck.py" --self-test)
set(GBB_CI_LANE_EXTRA_ARGS)

# CIQ-06: the critical-path review self-test replays a bounded, sanitized run fixture with no network.
# It reads tests/ only, so it is unlabelled and runs on every platform. The floor equals the seven
# emitted controls (fixture digest, timing, append ordering, duplicate refusal, deferral append,
# duplicate deferral, measured-cell sanitization), so dropping any one is rejected.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=7)
gbb_add_ci_lane_test(ci_review_controls 0 "ci-review self-test pass controls=[0-9]+" 60 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/ci-review.py" --self-test)
set(GBB_CI_LANE_EXTRA_ARGS)

# CIQ-05: the five-part ASan shard partition. The self-test proves the union arithmetic, five
# mutants, the fixture-setup derivation rule, the build-reference separator rule in both shapes,
# and the selector parser (accepting the documented shape and rejecting a dropped -LE or a
# mismatched selector); the live check reads the committed ledger, expected list and ci.yml from
# the immutable configure-time revision and re-derives the declared set from the configured
# inventory. Both read tests/ and .github/ only, so they are unlabelled and run on every platform.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=12)
gbb_add_ci_lane_test(asan_shard_union_controls 0 "asan-shard-union self-test pass controls=[0-9]+" 60 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-asan-shard-union.py" --self-test)
set(GBB_CI_LANE_EXTRA_ARGS)
gbb_add_ci_lane_test(asan_shard_union 0 "asan-shard-union pass expected=[0-9]+" 60 ""
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-asan-shard-union.py" --check
  --rev "${GBB_POLICY_COVERAGE_REV}" --build-dir "${PROJECT_BINARY_DIR}")
set(GBB_CI_LANE_EXTRA_ARGS)

# D-22 planning-label lint. It reads the configured tree's CTest listing, never a built artifact, so it runs from the
# build directory as its working directory (a path argument under the build dir would be a planning-test-needs-build
# violation of the very rule it enforces) and carries the planning label itself.
set(GBB_PLANNING_LABELS_CHECKER "${PROJECT_SOURCE_DIR}/tests/scripts/verify-planning-labels.py")
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=planning -DGBB_EXPECT_MIN_VALUE=10)
gbb_add_ci_lane_test(planning_labels 0 "planning-labels pass tests=[0-9]+ planning=[0-9]+" 60 planning
  "${GBB_PLANNING_LABELS_CHECKER}" --build-dir . --source-revision "${GBB_STATE_SOURCE_REV}")
set_tests_properties(planning_labels PROPERTIES WORKING_DIRECTORY "${PROJECT_BINARY_DIR}")
# Five fixed controls cover the v0.4 notes output-only planning exception and its exact boundaries.
set(GBB_CI_LANE_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=22)
gbb_add_ci_lane_test(planning_labels_controls 0 "planning-labels self-test pass controls=[0-9]+" 60 planning
  "${GBB_PLANNING_LABELS_CHECKER}" --self-test)
set(GBB_CI_LANE_EXTRA_ARGS)
