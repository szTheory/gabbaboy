option(GABBABOY_BUILD_LIBRETRO "Build the optional Linux libretro module" OFF)

set(GBB_LIBRETRO_INFO_PATH "${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_libretro.info")
configure_file(
  "${PROJECT_SOURCE_DIR}/src/libretro/gabbaboy_libretro.info"
  "${GBB_LIBRETRO_INFO_PATH}"
  @ONLY)

if(GABBABOY_BUILD_LIBRETRO)
  if(NOT CMAKE_SYSTEM_NAME STREQUAL "Linux")
    message(FATAL_ERROR "GABBABOY_BUILD_LIBRETRO is supported only on Linux")
  endif()
  if(NOT CMAKE_C_COMPILER_ID MATCHES "GNU|Clang")
    message(FATAL_ERROR "GABBABOY_BUILD_LIBRETRO requires GCC or Clang")
  endif()

  # The installed native archive keeps its normal build settings. The module has a private
  # PIC copy so its Linux-specific flags cannot leak into default native consumers.
  add_library(gabbaboy_libretro_core STATIC
    "${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c")
  target_include_directories(gabbaboy_libretro_core PRIVATE
    "${PROJECT_SOURCE_DIR}/include"
    "${PROJECT_SOURCE_DIR}/src/core")
  target_compile_features(gabbaboy_libretro_core PRIVATE c_std_17)
  target_compile_definitions(gabbaboy_libretro_core PRIVATE
    GBB_BUILD_REVISION="${GABBABOY_BUILD_REVISION}"
    GBB_BUILD_QUALIFIED=${GABBABOY_BUILD_QUALIFIED})
  set_target_properties(gabbaboy_libretro_core PROPERTIES
    C_EXTENSIONS OFF
    C_VISIBILITY_PRESET hidden
    POSITION_INDEPENDENT_CODE ON)

  add_library(gabbaboy_libretro MODULE
    "${PROJECT_SOURCE_DIR}/src/libretro/adapter.c"
    "${PROJECT_SOURCE_DIR}/src/player/catch_up_policy.c")
  target_include_directories(gabbaboy_libretro PRIVATE
    "${PROJECT_SOURCE_DIR}/include"
    "${PROJECT_SOURCE_DIR}/src/libretro"
    "${PROJECT_SOURCE_DIR}/src/player")
  target_link_libraries(gabbaboy_libretro PRIVATE gabbaboy_libretro_core)
  target_compile_features(gabbaboy_libretro PRIVATE c_std_17)
  target_compile_definitions(gabbaboy_libretro PRIVATE
    GABBABOY_LIBRETRO_VERSION="${PROJECT_VERSION}")
  target_compile_options(gabbaboy_libretro PRIVATE -fvisibility=hidden)
  target_link_options(gabbaboy_libretro PRIVATE
    -Wl,--no-undefined
    -Wl,-z,relro
    -Wl,-z,now
    -Wl,-z,noexecstack)
  set_target_properties(gabbaboy_libretro PROPERTIES
    C_EXTENSIONS OFF
    PREFIX ""
    SUFFIX ".so"
    OUTPUT_NAME "gabbaboy_libretro")
endif()

# The portable, test-only module. The owner's private corpus lives on macOS but the release module
# above is a Linux-only ELF, so measurement needs a loadable module on the host running the sweep.
# This target compiles the same adapter with the test seams and the core source directly. It is
# never a release artifact: it carries none of the release-only linker flags, and the release
# target and its Linux guard are unchanged.
option(GABBABOY_BUILD_LIBRETRO_TEST "Build the portable test-only libretro module" OFF)

if(GABBABOY_BUILD_LIBRETRO_TEST)
  if(WIN32)
    message(FATAL_ERROR "GABBABOY_BUILD_LIBRETRO_TEST is not supported on Windows")
  endif()
  if(APPLE)
    set(GBB_LIBRETRO_TEST_SUFFIX ".dylib")
  else()
    set(GBB_LIBRETRO_TEST_SUFFIX ".so")
  endif()

  add_library(gabbaboy_libretro_test MODULE
    "${PROJECT_SOURCE_DIR}/src/libretro/adapter.c"
    "${PROJECT_SOURCE_DIR}/src/player/catch_up_policy.c"
    "${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c"
    "${PROJECT_SOURCE_DIR}/tests/libretro-lane/test_module_stubs.c")
  target_include_directories(gabbaboy_libretro_test PRIVATE
    "${PROJECT_SOURCE_DIR}/include"
    "${PROJECT_SOURCE_DIR}/src/libretro"
    "${PROJECT_SOURCE_DIR}/src/player"
    "${PROJECT_SOURCE_DIR}/src/core")
  target_compile_features(gabbaboy_libretro_test PRIVATE c_std_17)
  target_compile_definitions(gabbaboy_libretro_test PRIVATE
    GABBABOY_LIBRETRO_TEST=1
    GABBABOY_LIBRETRO_VERSION="${PROJECT_VERSION}")
  set_target_properties(gabbaboy_libretro_test PROPERTIES
    C_EXTENSIONS OFF
    POSITION_INDEPENDENT_CODE ON
    PREFIX ""
    SUFFIX "${GBB_LIBRETRO_TEST_SUFFIX}"
    OUTPUT_NAME "gabbaboy_libretro_test")
endif()
