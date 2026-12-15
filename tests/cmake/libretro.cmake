# Libretro adapter, driven through its retro_* entry points by a fake frontend on every host.
#
# Every name registered here must also be listed in tests/expected-tests.txt. The adapter is compiled into
# the test executable; the loadable module is a separate, Linux-only packaging concern.

function(gbb_libretro_adapter_executable target adapter_source)
  add_executable(${target} "${PROJECT_SOURCE_DIR}/tests/test_libretro_adapter.c" "${adapter_source}")
  target_include_directories(${target} PRIVATE "${PROJECT_SOURCE_DIR}/src/libretro")
  target_link_libraries(${target} PRIVATE GabbaBoy::core)
  target_compile_features(${target} PRIVATE c_std_17)
  target_compile_definitions(${target} PRIVATE GABBABOY_LIBRETRO_VERSION="${PROJECT_VERSION}")
  set_target_properties(${target} PROPERTIES C_EXTENSIONS OFF)
endfunction()

gbb_libretro_adapter_executable(test_libretro_adapter "${PROJECT_SOURCE_DIR}/src/libretro/adapter.c")

foreach(case unmapped_read halt_frames)
  add_test(NAME libretro_adapter_${case} COMMAND test_libretro_adapter ${case})
  set_tests_properties(libretro_adapter_${case} PROPERTIES PASS_REGULAR_EXPRESSION "PASS ${case}")
endforeach()
