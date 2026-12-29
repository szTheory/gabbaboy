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

# docs/state-format.md must name the behaviour version the core actually writes.
set(GBB_STATE_DOC_VERSION_CHECKER "${PROJECT_SOURCE_DIR}/tests/scripts/verify-state-doc-version.py")
add_test(NAME state_doc_behaviour_version
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_DOC_VERSION_CHECKER}"
    --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
add_test(NAME state_doc_behaviour_version_selftest
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_DOC_VERSION_CHECKER}" --self-test)
