# Core-backed tests for the portable, test-only libretro module.
#
# This is an optional child directory: it is included only when GABBABOY_BUILD_LIBRETRO_TEST is ON,
# so its tests stay out of tests/expected-tests.txt and the main platform-ledger equation. The
# directory keeps its own inventory and repeats the parent's default-timeout sweep because the
# parent scope cannot reach child-directory test properties at the CMake 3.25 floor.
file(STRINGS "${CMAKE_CURRENT_SOURCE_DIR}/expected-tests.txt"
  GABBABOY_LIBRETRO_LANE_EXPECTED_TESTS)
find_package(Python3 COMPONENTS Interpreter REQUIRED)
if(NOT GABBABOY_LIBRETRO_LANE_EXPECTED_TESTS)
  message(FATAL_ERROR "The optional libretro lane CTest inventory must not be empty")
endif()

add_test(NAME libretro_lane_selftest
  COMMAND ${Python3_EXECUTABLE} -I
    "${PROJECT_SOURCE_DIR}/tests/scripts/test-libretro-startup-lane.py"
    $<TARGET_FILE:gabbaboy_libretro_test>)
set_tests_properties(libretro_lane_selftest PROPERTIES
  PASS_REGULAR_EXPRESSION "PASS startup lane"
  TIMEOUT 60)

add_test(NAME compat_log_controls
  COMMAND ${Python3_EXECUTABLE} -I
    "${PROJECT_SOURCE_DIR}/tests/scripts/test-compat-log-controls.py"
    $<TARGET_FILE:gabbaboy_libretro_test>)
set_tests_properties(compat_log_controls PROPERTIES
  PASS_REGULAR_EXPRESSION "PASS compat log controls"
  TIMEOUT 120)

add_test(NAME compat_latency_controls
  COMMAND ${Python3_EXECUTABLE} -I
    "${PROJECT_SOURCE_DIR}/tests/scripts/test-compat-latency-controls.py"
    $<TARGET_FILE:gabbaboy_libretro_test>)
set_tests_properties(compat_latency_controls PROPERTIES
  PASS_REGULAR_EXPRESSION "PASS compat latency controls"
  TIMEOUT 60)

add_test(NAME compat_line72_controls
  COMMAND ${Python3_EXECUTABLE} -I
    "${PROJECT_SOURCE_DIR}/tests/scripts/test-compat-line72-controls.py"
    $<TARGET_FILE:gabbaboy_libretro_test>)
set_tests_properties(compat_line72_controls PROPERTIES
  PASS_REGULAR_EXPRESSION "PASS compat line72 controls"
  TIMEOUT 60)

add_test(NAME compat_audio_controls
  COMMAND ${Python3_EXECUTABLE} -I
    "${PROJECT_SOURCE_DIR}/tests/scripts/test-compat-audio-controls.py"
    --expect after
    $<TARGET_FILE:gabbaboy_libretro_test>)
set_tests_properties(compat_audio_controls PROPERTIES
  PASS_REGULAR_EXPRESSION "PASS compat audio controls"
  TIMEOUT 120)

add_test(NAME compat_input_controls
  COMMAND ${Python3_EXECUTABLE} -I
    "${PROJECT_SOURCE_DIR}/tests/scripts/test-compat-input-controls.py"
    $<TARGET_FILE:gabbaboy_libretro_test>)
set_tests_properties(compat_input_controls PROPERTIES
  PASS_REGULAR_EXPRESSION "PASS compat input controls"
  TIMEOUT 120)

get_property(registered_libretro_lane_tests DIRECTORY PROPERTY TESTS)
list(SORT registered_libretro_lane_tests)
list(SORT GABBABOY_LIBRETRO_LANE_EXPECTED_TESTS)
if(NOT registered_libretro_lane_tests STREQUAL GABBABOY_LIBRETRO_LANE_EXPECTED_TESTS)
  message(FATAL_ERROR
    "Optional libretro lane tests differ from their inventory. Expected: ${GABBABOY_LIBRETRO_LANE_EXPECTED_TESTS}; registered: ${registered_libretro_lane_tests}")
endif()

# Default budget (Phase 16 D-18): the parent's sweep cannot reach this directory scope, so repeat it
# with the base TIMEOUT inherited from tests/CMakeLists.txt. Unset tests would otherwise keep
# CTest's 1500 s.
include("${PROJECT_SOURCE_DIR}/cmake/ScaleSanitizerTimeouts.cmake")
get_property(gbb_default_budget_tests DIRECTORY PROPERTY TESTS)
foreach(gbb_default_budget_test IN LISTS gbb_default_budget_tests)
  get_test_property(${gbb_default_budget_test} TIMEOUT gbb_default_budget_timeout)
  if(NOT gbb_default_budget_timeout)
    set_tests_properties(${gbb_default_budget_test}
      PROPERTIES TIMEOUT ${GBB_DEFAULT_TEST_TIMEOUT_SECONDS})
  endif()
endforeach()

gbb_scale_sanitizer_test_timeouts()
