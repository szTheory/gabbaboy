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

# docs/state-format.md must name the behaviour version the core actually writes.
set(GBB_STATE_DOC_VERSION_CHECKER "${PROJECT_SOURCE_DIR}/tests/scripts/verify-state-doc-version.py")
add_test(NAME state_doc_behaviour_version
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_DOC_VERSION_CHECKER}"
    --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
add_test(NAME state_doc_behaviour_version_selftest
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_DOC_VERSION_CHECKER}" --self-test)
