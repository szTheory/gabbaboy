# Phase 41: CGB OAM DMA follow-ups. Names registered here are also listed in tests/expected-tests.txt.

# The CGB bus conflict matrix, the overlaps, and the behaviour declared as not modelled.
add_executable(test_cgb_dma "${PROJECT_SOURCE_DIR}/tests/test_cgb_dma.c")
target_link_libraries(test_cgb_dma PRIVATE GabbaBoy::core)
target_compile_features(test_cgb_dma PRIVATE c_std_17)
set_target_properties(test_cgb_dma PROPERTIES C_EXTENSIONS OFF)
foreach(case oam_range cart_source wram_source vram_source high_io
    overlap_gdma overlap_banks overlap_speed overlap_lcdc
    xfail_write_conflict_oam xfail_e0_source xfail_operand_sample_time
    xfail_double_speed xfail_joyp_post_boot)
  add_test(NAME cgb_dma_${case} COMMAND test_cgb_dma ${case})
endforeach()

# The committed guests of fixtures/cgb-dma-bus: the authored cart and the gbc-hw-tests program, whose
# cartridge RAM is compared with the captures from real CGB hardware (Phase 41 D-06). The digest
# tests run first: the ROMs against the manifest's fixtures[] rows, the captures against its
# upstream_files rows.
set(GBB_CGB_DMA_BUS_DIR "${PROJECT_SOURCE_DIR}/fixtures/cgb-dma-bus")
add_test(NAME cgb_dma_fixture_digest
  COMMAND ${CMAKE_COMMAND}
    -DMANIFEST=${GBB_CGB_DMA_BUS_DIR}/manifest.json
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyFixtureManifest.cmake)

set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${GBB_CGB_DMA_BUS_DIR}/manifest.json)
file(READ ${GBB_CGB_DMA_BUS_DIR}/manifest.json gbb_cgb_dma_manifest)
string(JSON gbb_cgb_dma_count LENGTH "${gbb_cgb_dma_manifest}" third_party upstream_files)
math(EXPR gbb_cgb_dma_last "${gbb_cgb_dma_count} - 1")
set(gbb_cgb_dma_captures "")
set(gbb_cgb_dma_capture_regex "")
foreach(i RANGE ${gbb_cgb_dma_last})
  string(JSON kept ERROR_VARIABLE not_kept
    GET "${gbb_cgb_dma_manifest}" third_party upstream_files ${i} vendored_as)
  if(kept MATCHES "[.]sav$")
    string(JSON digest GET "${gbb_cgb_dma_manifest}" third_party upstream_files ${i} sha256)
    list(APPEND gbb_cgb_dma_captures ${kept})
    string(APPEND gbb_cgb_dma_capture_regex "${digest}  ${kept}.*")
  endif()
endforeach()
list(LENGTH gbb_cgb_dma_captures gbb_cgb_dma_count)
if(NOT gbb_cgb_dma_count EQUAL 2)
  message(FATAL_ERROR "fixtures/cgb-dma-bus must record two captures, found ${gbb_cgb_dma_count}")
endif()
add_test(NAME cgb_dma_capture_digest
  COMMAND ${CMAKE_COMMAND} -E sha256sum ${gbb_cgb_dma_captures}
  WORKING_DIRECTORY ${GBB_CGB_DMA_BUS_DIR})
set_tests_properties(cgb_dma_capture_digest PROPERTIES
  PASS_REGULAR_EXPRESSION "${gbb_cgb_dma_capture_regex}")
set_tests_properties(cgb_dma_fixture_digest cgb_dma_capture_digest
  PROPERTIES FIXTURES_SETUP cgb_dma_bus_files)

foreach(case fixture_cgb fixture_compat fixture_dmg_baseline capture_gbc capture_dmg_mode)
  add_test(NAME cgb_dma_${case} COMMAND test_cgb_dma ${case} ${GBB_CGB_DMA_BUS_DIR})
  set_tests_properties(cgb_dma_${case} PROPERTIES FIXTURES_REQUIRED cgb_dma_bus_files)
endforeach()

# Core mutants of the bus rule (Phase 41 D-06), in the shape of gbb_banking_mutant: a configure-time
# copy of the core with one exactly-once anchor rewritten, built as a test-only static library and
# linked to its own test_cgb_dma. A mutant case must exit 1 and print its own failure line, and the
# control case must still pass in the same mutant.
set(GBB_CGB_DMA_CORE_SOURCE ${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${GBB_CGB_DMA_CORE_SOURCE})
file(READ ${GBB_CGB_DMA_CORE_SOURCE} gbb_cgb_dma_core_text)

function(gbb_cgb_dma_mutant name anchor replacement)
  string(FIND "${gbb_cgb_dma_core_text}" "${anchor}" first)
  string(FIND "${gbb_cgb_dma_core_text}" "${anchor}" final REVERSE)
  if(first EQUAL -1 OR NOT first EQUAL final)
    message(FATAL_ERROR "cgb dma mutant ${name}: anchor '${anchor}' must occur exactly once in "
      "${GBB_CGB_DMA_CORE_SOURCE} (first=${first} last=${final})")
  endif()
  # The core text carries semicolons, so it stays quoted and never enters a list operation.
  string(REPLACE "${anchor}" "${replacement}" text "${gbb_cgb_dma_core_text}")
  set(source ${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_cgb_dma_mutant_${name}.c)
  file(WRITE ${source} "${text}")
  set(library gabbaboy_core_cgb_dma_mutant_${name})
  add_library(${library} STATIC ${source})
  target_include_directories(${library} PUBLIC ${PROJECT_SOURCE_DIR}/include)
  target_compile_features(${library} PUBLIC c_std_17)
  set_target_properties(${library} PROPERTIES C_EXTENSIONS OFF)
  target_compile_definitions(${library} PRIVATE
    GBB_BUILD_REVISION="cgb-dma-mutant-${name}" GBB_BUILD_QUALIFIED=0)
  set(target test_cgb_dma_mutant_${name})
  add_executable(${target} "${PROJECT_SOURCE_DIR}/tests/test_cgb_dma.c")
  target_link_libraries(${target} PRIVATE ${library})
  target_compile_features(${target} PRIVATE c_std_17)
  set_target_properties(${target} PROPERTIES C_EXTENSIONS OFF)
endfunction()

# Run `case` in the mutant `name`; the cart and capture cases also get the fixture directory.
function(gbb_cgb_dma_mutant_test test name case code regex)
  set(command "$<TARGET_FILE:test_cgb_dma_mutant_${name}>;${case}")
  if(case MATCHES "^(fixture|capture)_")
    string(APPEND command ";${GBB_CGB_DMA_BUS_DIR}")
  endif()
  add_test(NAME ${test}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${command}"
      -DGBB_EXPECT_CODE=${code}
      "-DGBB_EXPECT_REGEX=${regex}"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set_tests_properties(${test} PROPERTIES FIXTURES_REQUIRED cgb_dma_bus_files)
endfunction()

# Free-bus control: the CGB profile blocks every bus again, as the DMG profile does.
gbb_cgb_dma_mutant(free_bus
  "if (!cgb) return OAM_DMA_LOCKED;"
  "(void)cgb; return OAM_DMA_LOCKED;")
gbb_cgb_dma_mutant_test(cgb_dma_mutant_free_bus free_bus capture_gbc 1
  "free-bus=[1-9][0-9]* remapped=[0-9]+ oam=0")
gbb_cgb_dma_mutant_test(cgb_dma_mutant_free_bus_control free_bus oam_range 0 "ok 1 - cgb_dma_oam_range")

# Same-bus control: no CGB access is blocked at all.
gbb_cgb_dma_mutant(same_bus
  "if (!cgb) return OAM_DMA_LOCKED;"
  "if (!cgb) return OAM_DMA_LOCKED;\n    return OAM_DMA_CLEAR;")
gbb_cgb_dma_mutant_test(cgb_dma_mutant_same_bus same_bus capture_gbc 1
  "unexplained: same-bus=[1-9][0-9]* free-bus=0 ")
gbb_cgb_dma_mutant_test(cgb_dma_mutant_same_bus_cart same_bus fixture_cgb 1
  "cells failed: 5 7 8 9 not run: -")
gbb_cgb_dma_mutant_test(cgb_dma_mutant_same_bus_control same_bus overlap_lcdc 0 "ok 1 - cgb_dma_overlap_lcdc")

# Work RAM keeps its own address bit 12 during a cartridge-sourced transfer.
gbb_cgb_dma_mutant(no_a12_swap
  "if (target_wram && !source_vram)"
  "if (0 && target_wram && !source_vram)")
gbb_cgb_dma_mutant_test(cgb_dma_mutant_no_a12_swap no_a12_swap fixture_cgb 1
  "cells failed: 7 not run: -")
gbb_cgb_dma_mutant_test(cgb_dma_mutant_no_a12_swap_capture no_a12_swap capture_gbc 1
  "unexplained: same-bus=0 free-bus=0 remapped=[1-9][0-9]* oam=0")
gbb_cgb_dma_mutant_test(cgb_dma_mutant_no_a12_swap_control no_a12_swap wram_source 0 "ok 1 - cgb_dma_wram_source")

# The rule keyed on the execution mode instead of the hardware profile.
gbb_cgb_dma_mutant(exec_mode_key
  "if (!cgb) return OAM_DMA_LOCKED;"
  "if (m->exec_mode != GBB_MODE_CGB) { (void)cgb; return OAM_DMA_LOCKED; }")
gbb_cgb_dma_mutant_test(cgb_dma_mutant_exec_mode_key exec_mode_key fixture_compat 1
  "cells failed: 1 4 not run: 2 3 5 6 7 8 9")
gbb_cgb_dma_mutant_test(cgb_dma_mutant_exec_mode_key_control exec_mode_key fixture_cgb 0
  "ok 1 - cgb_dma_fixture_cgb")

# OAM and FEA0-FEFF are classified as any other address.
gbb_cgb_dma_mutant(no_oam_range
  "if (at >= 0xFE00u) return OAM_DMA_LOCKED;"
  ";")
gbb_cgb_dma_mutant_test(cgb_dma_mutant_no_oam_range no_oam_range fixture_cgb 1
  "cells failed: 8 not run: -")
gbb_cgb_dma_mutant_test(cgb_dma_mutant_no_oam_range_control no_oam_range overlap_banks 0
  "ok 1 - cgb_dma_overlap_banks")

# docs/state-format.md must name the behaviour version the core actually writes.
set(GBB_STATE_DOC_VERSION_CHECKER "${PROJECT_SOURCE_DIR}/tests/scripts/verify-state-doc-version.py")
add_test(NAME state_doc_behaviour_version
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_DOC_VERSION_CHECKER}"
    --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
add_test(NAME state_doc_behaviour_version_selftest
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_DOC_VERSION_CHECKER}" --self-test)
