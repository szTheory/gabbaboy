file(STRINGS "${PROJECT_SOURCE_DIR}/tests/expected-tests.txt"
  GABBABOY_EXPECTED_TESTS)
if(NOT GABBABOY_EXPECTED_TESTS)
  message(FATAL_ERROR "The required CTest inventory must not be empty")
endif()

# CIQ-01: one positive Windows ledger and one POSIX-only reason ledger replace the three
# hand-maintained exclusion copies. The equation is checked before any test is registered, so a
# removed Windows name or an undeclared POSIX-only name fails in seconds, before a build.
execute_process(
  COMMAND "${Python3_EXECUTABLE}" -I
    "${PROJECT_SOURCE_DIR}/tests/scripts/verify-platform-ledgers.py" --check
    --repo-root "${PROJECT_SOURCE_DIR}"
  RESULT_VARIABLE GBB_PLATFORM_LEDGER_RESULT
  OUTPUT_VARIABLE GBB_PLATFORM_LEDGER_OUTPUT
  ERROR_VARIABLE GBB_PLATFORM_LEDGER_ERROR
  OUTPUT_STRIP_TRAILING_WHITESPACE
  ERROR_STRIP_TRAILING_WHITESPACE)
if(NOT GBB_PLATFORM_LEDGER_RESULT EQUAL 0)
  message(FATAL_ERROR
    "platform ledgers rejected the repository before test configuration: "
    "${GBB_PLATFORM_LEDGER_ERROR}${GBB_PLATFORM_LEDGER_OUTPUT}")
endif()

function(gabbaboy_verify_registered_tests)
  get_property(registered_tests DIRECTORY PROPERTY TESTS)
  list(SORT registered_tests)
  # The Windows ledger is the positive inventory for that lane; every other platform uses the
  # append-only POSIX inventory. Comment lines are skipped so the ledger header stays documentation.
  if(WIN32)
    file(STRINGS "${PROJECT_SOURCE_DIR}/tests/expected-tests-windows.txt" expected_tests
      REGEX "^[A-Za-z0-9_-]+$")
    set(gbb_expected_ledger "tests/expected-tests-windows.txt")
  else()
    set(expected_tests "${GABBABOY_EXPECTED_TESTS}")
    set(gbb_expected_ledger "tests/expected-tests.txt")
  endif()
  if(NOT GBB_TEST_INSTALL_PREFIX OR NOT EXISTS "${GBB_TEST_INSTALL_PREFIX}")
    list(REMOVE_ITEM expected_tests
      installed_runner_smoke installed_consumer_c installed_consumer_cpp
      installed_consumer_phase2_c installed_consumer_phase2_cpp installed_host_smoke)
  endif()
  list(SORT expected_tests)
  if(NOT registered_tests STREQUAL expected_tests)
    message(FATAL_ERROR
      "Registered CTest cases differ from ${gbb_expected_ledger}.\n"
      "Expected: ${expected_tests}\nRegistered: ${registered_tests}")
  endif()
endfunction()
