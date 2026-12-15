# Phase 31 (HALT-01): the address census. Every name registered here must also be listed in
# tests/expected-tests.txt (append-only). The census builds one ROM per address, so each test sets an
# explicit timeout; the sanitizer scaling in tests/CMakeLists.txt then widens it.

add_executable(test_address_census "${PROJECT_SOURCE_DIR}/tests/test_address_census.c")
target_link_libraries(test_address_census PRIVATE GabbaBoy::core)
target_compile_features(test_address_census PRIVATE c_std_17)
set_target_properties(test_address_census PROPERTIES C_EXTENSIONS OFF)

foreach(mode dmg cgb cgb_compat)
  add_test(NAME address_census_${mode} COMMAND test_address_census ${mode})
  set_tests_properties(address_census_${mode} PROPERTIES
    TIMEOUT 60 PASS_REGULAR_EXPRESSION "PASS census ${mode} ")
  foreach(shard RANGE 1 9)
    add_test(NAME address_census_${mode}_shard_${shard} COMMAND test_address_census ${mode} ${shard})
    set_tests_properties(address_census_${mode}_shard_${shard} PROPERTIES
      TIMEOUT 60 PASS_REGULAR_EXPRESSION "PASS census ${mode} shard ${shard} ")
  endforeach()
endforeach()

# gbb_address_census_mutant(name anchor replacement mode test regex): the real core with one edit, built
# as its own static library and linked ALONE into a copy of the census (no executable links two cores).
# The anchor must occur exactly once in src/core/gabbaboy.c. The mutant test must exit 1 with output
# matching regex (always starting "FAIL census"), not crash or fail to build.
function(gbb_address_census_mutant name anchor replacement mode test regex)
  # The mutant core is generated now, so a later edit of the core must re-run configure.
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c")
  file(READ "${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c" text)
  string(FIND "${text}" "${anchor}" first)
  string(FIND "${text}" "${anchor}" last REVERSE)
  if(first EQUAL -1 OR NOT first EQUAL last)
    message(FATAL_ERROR
      "Address census mutant ${name}: anchor must occur exactly once (first=${first}, last=${last})")
  endif()
  string(REPLACE "${anchor}" "${replacement}" text "${text}")
  set(directory "${PROJECT_BINARY_DIR}/address-census-mutants/${name}")
  file(WRITE "${directory}/gabbaboy.c" "${text}")

  add_library(gabbaboy_address_census_mutant_core_${name} STATIC "${directory}/gabbaboy.c")
  target_include_directories(gabbaboy_address_census_mutant_core_${name} PUBLIC
    "${PROJECT_SOURCE_DIR}/include" PRIVATE "${PROJECT_SOURCE_DIR}/src/core")
  target_compile_features(gabbaboy_address_census_mutant_core_${name} PUBLIC c_std_17)
  set_target_properties(gabbaboy_address_census_mutant_core_${name} PROPERTIES C_EXTENSIONS OFF)

  add_executable(test_address_census_${name} "${PROJECT_SOURCE_DIR}/tests/test_address_census.c")
  target_link_libraries(test_address_census_${name} PRIVATE gabbaboy_address_census_mutant_core_${name})
  target_compile_features(test_address_census_${name} PRIVATE c_std_17)
  set_target_properties(test_address_census_${name} PROPERTIES C_EXTENSIONS OFF)

  add_test(NAME ${test}
    COMMAND ${CMAKE_COMMAND} "-DGBB_CMD=$<TARGET_FILE:test_address_census_${name}>;${mode}"
      -DGBB_EXPECT_CODE=1 "-DGBB_EXPECT_REGEX=${regex}"
      -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
  set_tests_properties(${test} PROPERTIES TIMEOUT 60)
endfunction()

# A former refusal restored: the pre-flight map refuses the unused register $FF03 again.
gbb_address_census_mutant(stop_mutant
  [=[    return 1;
}

/* The pre-flight check also records]=]
  [=[    return address != 0xFF03u;
}

/* The pre-flight check also records]=]
  dmg address_census_stop_control "FAIL census")

# A write refusal restored: the CGB profile in CGB mode drops a write to the unused $FF03 and reports it.
gbb_address_census_mutant(write_refusal
  [=[/* P12-M18 */ /* bus-write */]=]
  [=[/* P12-M18 */ /* bus-write */
    if (address == 0xFF03u) { m->bus_unsupported = 1; m->bus_unsupported_address = address; }]=]
  cgb address_census_write_refusal_control "FAIL census: cgb .FF03")

# A VRAM DMA refusal restored: a block whose source is in echo RAM or above is reported instead of admitted.
gbb_address_census_mutant(hdma_refusal
  [=[    m->hdma.pending_hblank = 0u;
    m->hdma.active = 1u;
    m->hdma.byte_index = 0u;]=]
  [=[    if (m->hdma.source_cursor >= 0xE000u) { m->bus_unsupported = 1; m->bus_unsupported_address = 0xFF55u; }
    m->hdma.pending_hblank = 0u;
    m->hdma.active = 1u;
    m->hdma.byte_index = 0u;]=]
  cgb address_census_hdma_refusal_control "FAIL census: cgb hdma")

# A guest that never finishes: high RAM writes are dropped, so the marker is never stored.
gbb_address_census_mutant(lost_marker
  [=[    else if (address >= 0xFF80 && address <= 0xFFFE) m->hram[address - 0xFF80] = value;
}]=]
  [=[    else if (address >= 0xFF80 && address <= 0xFFFE) (void)value;
}]=]
  dmg address_census_guest_ran_control "FAIL census: dmg .* guest did not finish")

# A serial rewrite that is not admitted: SB writes are dropped while the stop reason stays benign.
gbb_address_census_mutant(serial_dropped
  [=[        m->serial_data = value;
    }
    else if (address == 0xFF02) {]=]
  [=[        (void)value;
    }
    else if (address == 0xFF02) {]=]
  dmg address_census_serial_admitted_control "FAIL census: dmg serial rewrite external=0 not admitted")

# A VRAM DMA start that is not admitted: FF55 writes start nothing while the stop reason stays benign.
gbb_address_census_mutant(hdma_dropped
  [=[        m->hdma.mode = (value & 0x80u) != 0u ? 1u : 2u;]=]
  [=[        if (value | 1u) return;
        m->hdma.mode = (value & 0x80u) != 0u ? 1u : 2u;]=]
  cgb address_census_hdma_admitted_control "FAIL census: cgb hdma not admitted")
