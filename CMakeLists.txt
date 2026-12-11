cmake_minimum_required(VERSION 3.25)
project(GabbaBoy VERSION 0.4.0 LANGUAGES C) # x-release-please-version

include(cmake/StateVersion.cmake)
gbb_parse_state_release_version(
  "${PROJECT_VERSION}"
  GBB_STATE_RELEASE_MAJOR
  GBB_STATE_RELEASE_MINOR
  GBB_STATE_RELEASE_PATCH)
add_compile_definitions(
  GBB_STATE_RELEASE_MAJOR=${GBB_STATE_RELEASE_MAJOR}
  GBB_STATE_RELEASE_MINOR=${GBB_STATE_RELEASE_MINOR}
  GBB_STATE_RELEASE_PATCH=${GBB_STATE_RELEASE_PATCH})

option(GABBABOY_ENABLE_SANITIZERS
  "Enable AddressSanitizer and UndefinedBehaviorSanitizer on Linux" OFF)
if(GABBABOY_ENABLE_SANITIZERS)
  if(NOT CMAKE_SYSTEM_NAME STREQUAL "Linux")
    message(FATAL_ERROR "GABBABOY_ENABLE_SANITIZERS is supported only on Linux")
  endif()
  if(NOT CMAKE_C_COMPILER_ID MATCHES "GNU|Clang")
    message(FATAL_ERROR "GABBABOY_ENABLE_SANITIZERS requires GCC or Clang")
  endif()
  add_compile_options(-fsanitize=address,undefined -fno-omit-frame-pointer)
  add_link_options(-fsanitize=address,undefined)
endif()

option(GABBABOY_BUILD_PLAYER "Build the optional SDL3 player" OFF)
set(GABBABOY_FIXTURE_BASELINE_OBJECT_ROOT "" CACHE PATH
  "Trusted local Git object store for immutable fixture-baseline reads in isolated source harnesses")

include(CTest)
include(GNUInstallDirs)
include(CMakePackageConfigHelpers)

# New fixture evidence must pass the immutable admission check before any target or test can
# consume fixture bytes. Non-testing source-library builds intentionally avoid a Git dependency.
if(BUILD_TESTING)
  find_package(Python3 COMPONENTS Interpreter REQUIRED)
  set(GBB_FIXTURE_ADMISSION_ARGS --check-repository --repo-root "${PROJECT_SOURCE_DIR}")
  # A Git source archive has no object database for the immutable fixture baseline.
  # Let it configure so source consumers can build, while the phase evidence tests
  # continue to fail closed when their exact source revision cannot be established.
  execute_process(
    COMMAND git rev-parse --show-toplevel
    WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}"
    RESULT_VARIABLE GBB_FIXTURE_GIT_ROOT_RESULT
    OUTPUT_QUIET
    ERROR_QUIET)
  if(GABBABOY_FIXTURE_BASELINE_OBJECT_ROOT)
    list(APPEND GBB_FIXTURE_ADMISSION_ARGS --baseline-object-root "${GABBABOY_FIXTURE_BASELINE_OBJECT_ROOT}")
  endif()
  if(GBB_FIXTURE_GIT_ROOT_RESULT EQUAL 0 OR GABBABOY_FIXTURE_BASELINE_OBJECT_ROOT)
    execute_process(
      COMMAND "${Python3_EXECUTABLE}" -I
        "${PROJECT_SOURCE_DIR}/tests/scripts/verify-fixture-admission.py" ${GBB_FIXTURE_ADMISSION_ARGS}
      RESULT_VARIABLE GBB_FIXTURE_ADMISSION_RESULT
      OUTPUT_VARIABLE GBB_FIXTURE_ADMISSION_OUTPUT
      ERROR_VARIABLE GBB_FIXTURE_ADMISSION_ERROR
      OUTPUT_STRIP_TRAILING_WHITESPACE
      ERROR_STRIP_TRAILING_WHITESPACE)
    if(NOT GBB_FIXTURE_ADMISSION_RESULT EQUAL 0)
      message(FATAL_ERROR
        "Fixture admission rejected the repository before test configuration: ${GBB_FIXTURE_ADMISSION_ERROR}${GBB_FIXTURE_ADMISSION_OUTPUT}")
    endif()
    message(STATUS "${GBB_FIXTURE_ADMISSION_OUTPUT}")
  else()
    message(STATUS
      "Git source archive has no immutable fixture baseline; configuration is allowed, revision-bound evidence checks will fail closed")
  endif()
endif()

add_library(gabbaboy_core STATIC src/core/gabbaboy.c)
add_library(GabbaBoy::core ALIAS gabbaboy_core)
target_include_directories(gabbaboy_core PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}>)
target_compile_features(gabbaboy_core PUBLIC c_std_17)
set_target_properties(gabbaboy_core PROPERTIES C_EXTENSIONS OFF)
set_target_properties(gabbaboy_core PROPERTIES EXPORT_NAME core)

option(GABBABOY_BUILD_LIBRETRO "Build the experimental Linux libretro core" OFF)
if(GABBABOY_BUILD_LIBRETRO)
  if(NOT CMAKE_SYSTEM_NAME STREQUAL "Linux")
    message(FATAL_ERROR "The experimental libretro target is available on Linux")
  endif()
  set_target_properties(gabbaboy_core PROPERTIES POSITION_INDEPENDENT_CODE ON)
  add_library(gabbaboy_libretro MODULE src/libretro/adapter.c)
  target_link_libraries(gabbaboy_libretro PRIVATE GabbaBoy::core)
  target_link_options(gabbaboy_libretro PRIVATE "LINKER:--exclude-libs,ALL")
  set_target_properties(gabbaboy_libretro PROPERTIES
    PREFIX "" C_EXTENSIONS OFF C_VISIBILITY_PRESET hidden)
endif()

# Shared acceptance library (runner and player smoke). Internal: never installed or exported.
# The helpers are compiled once into gabbaboy_accept_bare, which names no core. A normal target links
# gabbaboy_accept, which adds the normal core exactly once. A mutant target links gabbaboy_accept_bare
# and its own mutant core, so no link line ever names two cores (verify-core-linkage.py checks this).
add_library(gabbaboy_accept_bare STATIC
  src/accept/sha256.c
  src/accept/input_script.c
  src/accept/stepper.c
  src/accept/predicate.c
  src/accept/digest.c)
target_include_directories(gabbaboy_accept_bare PUBLIC
  "${CMAKE_CURRENT_SOURCE_DIR}/src/accept" "${CMAKE_CURRENT_SOURCE_DIR}/include")
target_compile_features(gabbaboy_accept_bare PUBLIC c_std_17)
set_target_properties(gabbaboy_accept_bare PROPERTIES C_EXTENSIONS OFF)
add_library(gabbaboy_accept INTERFACE)
target_link_libraries(gabbaboy_accept INTERFACE gabbaboy_accept_bare GabbaBoy::core)

# Case-file parser and acceptance orchestration for the runner. Internal: never installed or exported.
add_library(gabbaboy_runner_support STATIC
  src/runner/cases.c
  src/runner/acceptance.c)
target_include_directories(gabbaboy_runner_support PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/src/runner")
target_link_libraries(gabbaboy_runner_support PUBLIC gabbaboy_accept)
target_compile_features(gabbaboy_runner_support PUBLIC c_std_17)
set_target_properties(gabbaboy_runner_support PROPERTIES C_EXTENSIONS OFF)

# Host-process contract (Phase 18, D-01): SDL-free, public-API-only, names no core. The executable
# that links it supplies GabbaBoy::core exactly once, as with gabbaboy_accept_bare above.
add_library(gabbaboy_host STATIC
  src/host/host_cadence.c
  src/host/host_run.c
  src/host/host_save_format.c
  src/host/host_save_io.c
  src/host/host_signal.c
  src/host/host_basename.c)
target_include_directories(gabbaboy_host PUBLIC
  "${CMAKE_CURRENT_SOURCE_DIR}/src/host" "${CMAKE_CURRENT_SOURCE_DIR}/include")
target_compile_features(gabbaboy_host PUBLIC c_std_17)
set_target_properties(gabbaboy_host PROPERTIES C_EXTENSIONS OFF)

# Player slot engine (Phase 18, D-21..D-25): SDL-free and public-API-only, so it is built on every platform
# and tested without a window. It sits in the root file, outside tests/, so the directory-wide src/core include
# of tests/CMakeLists.txt cannot mask a forbidden include. It links no host library and no core: the
# executable chooses gabbaboy_host (player) or gabbaboy_host_testing (tests) and supplies the core once.
add_library(gabbaboy_player_slots STATIC src/player/slots.c)
target_include_directories(gabbaboy_player_slots PUBLIC
  "${CMAKE_CURRENT_SOURCE_DIR}/src/player" "${CMAKE_CURRENT_SOURCE_DIR}/src/host"
  "${CMAKE_CURRENT_SOURCE_DIR}/include")
target_compile_features(gabbaboy_player_slots PUBLIC c_std_17)
set_target_properties(gabbaboy_player_slots PROPERTIES C_EXTENSIONS OFF)

add_executable(gabbaboy-runner src/runner/main.c)
target_link_libraries(gabbaboy-runner PRIVATE gabbaboy_runner_support gabbaboy_host)
target_compile_features(gabbaboy-runner PRIVATE c_std_17)
set_target_properties(gabbaboy-runner PROPERTIES C_EXTENSIONS OFF)

set(GBB_RUNNER_BUILD_INPUTS
  CMakeLists.txt
  cmake/StateVersion.cmake
  include/gabbaboy/gabbaboy.h
  src/core/gabbaboy.c
  src/core/gbb_accept_input.h
  src/core/gabbaboy_test.h
  src/runner/main.c
  src/runner/acceptance.h
  src/runner/cases.c
  src/runner/acceptance.c
  src/accept/gbb_accept.h
  src/accept/sha256.c
  src/accept/input_script.c
  src/accept/stepper.c
  src/accept/predicate.c
  src/accept/digest.c
  src/host/gbb_host.h
  src/host/host_exit.h
  src/host/host_cadence.c
  src/host/host_run.c
  src/host/host_save_format.c
  src/host/host_save_io.c
  src/host/host_signal.c
  src/host/host_basename.c
)
execute_process(COMMAND git rev-parse --verify HEAD
  WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}"
  OUTPUT_VARIABLE GABBABOY_BUILD_REVISION OUTPUT_STRIP_TRAILING_WHITESPACE
  RESULT_VARIABLE GABBABOY_GIT_RESULT ERROR_QUIET)
string(LENGTH "${GABBABOY_BUILD_REVISION}" GABBABOY_BUILD_REVISION_LENGTH)
if(NOT GABBABOY_GIT_RESULT EQUAL 0 OR
   NOT GABBABOY_BUILD_REVISION MATCHES "^[0-9a-fA-F]+$" OR
   GABBABOY_BUILD_REVISION_LENGTH LESS 40 OR GABBABOY_BUILD_REVISION_LENGTH GREATER 64)
  set(GABBABOY_BUILD_REVISION "unknown")
  set(GABBABOY_BUILD_QUALIFIED 0)
else()
  execute_process(COMMAND git diff --quiet HEAD -- ${GBB_RUNNER_BUILD_INPUTS}
    WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}" RESULT_VARIABLE GABBABOY_SOURCE_DIRTY ERROR_QUIET)
  if(GABBABOY_SOURCE_DIRTY EQUAL 0)
    set(GABBABOY_BUILD_QUALIFIED 1)
  else()
    set(GABBABOY_BUILD_QUALIFIED 0)
  endif()
endif()
target_compile_definitions(gabbaboy_core PRIVATE
  GBB_BUILD_REVISION="${GABBABOY_BUILD_REVISION}"
  GBB_BUILD_QUALIFIED=${GABBABOY_BUILD_QUALIFIED})
target_compile_definitions(gabbaboy-runner PRIVATE
  GBB_BUILD_REVISION="${GABBABOY_BUILD_REVISION}"
  GBB_BUILD_QUALIFIED=${GABBABOY_BUILD_QUALIFIED})

if(BUILD_TESTING)
  set(GBB_RUNNER_QUALIFICATION_PATH
    "${PROJECT_SOURCE_DIR}/build/phase21-evidence/current-runner-qualification.json")
  set(GBB_RUNNER_QUALIFICATION_INPUT_ARGS)
  set(GBB_RUNNER_QUALIFICATION_INPUT_FILES)
  foreach(GBB_RUNNER_INPUT IN LISTS GBB_RUNNER_BUILD_INPUTS)
    list(APPEND GBB_RUNNER_QUALIFICATION_INPUT_ARGS --input-path "${GBB_RUNNER_INPUT}")
    list(APPEND GBB_RUNNER_QUALIFICATION_INPUT_FILES "${PROJECT_SOURCE_DIR}/${GBB_RUNNER_INPUT}")
  endforeach()
  add_custom_target(gabbaboy-runner-qualification ALL
    COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-candidates.py"
      --write-build-qualification
      --repo-root "${PROJECT_SOURCE_DIR}"
      --source-revision "${GABBABOY_BUILD_REVISION}"
      --runner "$<TARGET_FILE:gabbaboy-runner>"
      --qualification "${GBB_RUNNER_QUALIFICATION_PATH}"
      --build-qualified "${GABBABOY_BUILD_QUALIFIED}"
      ${GBB_RUNNER_QUALIFICATION_INPUT_ARGS}
    DEPENDS gabbaboy-runner
      "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-candidates.py"
      ${GBB_RUNNER_QUALIFICATION_INPUT_FILES}
    VERBATIM)
endif()

if(GABBABOY_BUILD_PLAYER)
  find_package(SDL3 3.4.18 EXACT CONFIG REQUIRED)

  add_library(gabbaboy-player-adapter STATIC
    src/player/audio.c
    src/player/catch_up_policy.c
    src/player/input.c
    src/player/presentation.c
    src/player/script_smoke.c
    src/player/session.c)
  target_include_directories(gabbaboy-player-adapter PUBLIC
    "${PROJECT_SOURCE_DIR}/src/player")
  target_link_libraries(gabbaboy-player-adapter PUBLIC gabbaboy_player_slots gabbaboy_host
    GabbaBoy::core gabbaboy_accept SDL3::SDL3)
  target_compile_features(gabbaboy-player-adapter PUBLIC c_std_17)
  set_target_properties(gabbaboy-player-adapter PROPERTIES C_EXTENSIONS OFF)

  # colour.c is compiled here, not into the adapter library, so the D-30 mutant players can
  # substitute a copy of it.
  add_executable(gabbaboy-player src/player/main.c src/player/colour.c)
  target_link_libraries(gabbaboy-player PRIVATE gabbaboy-player-adapter SDL3::SDL3)
  target_compile_features(gabbaboy-player PRIVATE c_std_17)
  target_compile_definitions(gabbaboy-player PRIVATE
    GABBABOY_PLAYER_DEMO_ROM=\"${PROJECT_SOURCE_DIR}/fixtures/visible-demo/demo.gb\"
    GABBABOY_PLAYER_INVALID_ROM=\"${PROJECT_SOURCE_DIR}/fixtures/visible-demo/LICENSE.txt\")
  set_target_properties(gabbaboy-player PROPERTIES C_EXTENSIONS OFF)
endif()

set(GABBABOY_CMAKE_INSTALL_DIR "${CMAKE_INSTALL_LIBDIR}/cmake/GabbaBoy")
configure_package_config_file(
  cmake/GabbaBoyConfig.cmake.in
  "${CMAKE_CURRENT_BINARY_DIR}/GabbaBoyConfig.cmake"
  INSTALL_DESTINATION "${GABBABOY_CMAKE_INSTALL_DIR}")
write_basic_package_version_file(
  "${CMAKE_CURRENT_BINARY_DIR}/GabbaBoyConfigVersion.cmake"
  VERSION "${PROJECT_VERSION}"
  COMPATIBILITY SameMajorVersion)

install(TARGETS gabbaboy_core
  EXPORT GabbaBoyTargets
  ARCHIVE DESTINATION "${CMAKE_INSTALL_LIBDIR}")
install(DIRECTORY include/gabbaboy DESTINATION "${CMAKE_INSTALL_INCLUDEDIR}")
install(TARGETS gabbaboy-runner RUNTIME DESTINATION "${CMAKE_INSTALL_BINDIR}")
# D-16: the machine-readable host contract (exit codes, cadence, save-format ids and sizes) ships with the runner.
install(FILES docs/host-contract.json DESTINATION "${CMAKE_INSTALL_DATADIR}/gabbaboy")
install(FILES LICENSE DESTINATION "${CMAKE_INSTALL_DATADIR}/gabbaboy" RENAME LICENSE.txt)
install(FILES
  fixtures/tracer/tracer.gb
  fixtures/tracer/manifest.json
  fixtures/tracer/LICENSE.txt
  DESTINATION "${CMAKE_INSTALL_DATADIR}/gabbaboy/fixtures/tracer")
install(FILES
  fixtures/visible-demo/demo.gb
  fixtures/visible-demo/manifest.json
  fixtures/visible-demo/LICENSE.txt
  DESTINATION "${CMAKE_INSTALL_DATADIR}/gabbaboy/fixtures/visible-demo")
install(FILES
  fixtures/mbc1-continuation/continuation.asm
  fixtures/mbc1-continuation/continuation.gb
  fixtures/mbc1-continuation/manifest.json
  fixtures/mbc1-continuation/LICENSE.txt
  DESTINATION "${CMAKE_INSTALL_DATADIR}/gabbaboy/fixtures/mbc1-continuation")
install(EXPORT GabbaBoyTargets
  FILE GabbaBoyTargets.cmake
  NAMESPACE GabbaBoy::
  DESTINATION "${GABBABOY_CMAKE_INSTALL_DIR}")
install(FILES
  "${CMAKE_CURRENT_BINARY_DIR}/GabbaBoyConfig.cmake"
  "${CMAKE_CURRENT_BINARY_DIR}/GabbaBoyConfigVersion.cmake"
  DESTINATION "${GABBABOY_CMAKE_INSTALL_DIR}")

if(BUILD_TESTING)
  add_executable(measure_core tests/measure_core.c)
  target_link_libraries(measure_core PRIVATE GabbaBoy::core)
  target_compile_features(measure_core PRIVATE c_std_17)
  set_target_properties(measure_core PROPERTIES C_EXTENSIONS OFF)
  if(WIN32)
    target_link_libraries(measure_core PRIVATE Psapi)
  endif()
  # Test-only copy of the host library with the writer fault seams compiled in (Phase 18, D-09). It is
  # POSIX-only like every user of it, is never linked by gabbaboy-runner and is never installed.
  # host_no_test_seams_shipped proves the shipped archive and runner define no seam symbol.
  if(NOT WIN32)
    get_target_property(GBB_HOST_TESTING_SOURCES gabbaboy_host SOURCES)
    add_library(gabbaboy_host_testing STATIC ${GBB_HOST_TESTING_SOURCES})
    target_compile_definitions(gabbaboy_host_testing PRIVATE GBB_HOST_TESTING)
    target_include_directories(gabbaboy_host_testing PUBLIC
      "${CMAKE_CURRENT_SOURCE_DIR}/src/host" "${CMAKE_CURRENT_SOURCE_DIR}/include")
    target_compile_features(gabbaboy_host_testing PUBLIC c_std_17)
    set_target_properties(gabbaboy_host_testing PROPERTIES C_EXTENSIONS OFF)
  endif()
  add_subdirectory(tests)
endif()
