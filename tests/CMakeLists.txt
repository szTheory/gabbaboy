set(GBB_TEST_INSTALL_PREFIX "" CACHE STRING "Relocated install prefix used by installed-package smoke tests")
# PATH cache entries are normalized against CMake's process cwd before project code sees them.
set_property(CACHE GBB_TEST_INSTALL_PREFIX PROPERTY TYPE STRING)
# Resolve relative prefixes against the build tree before optional tests are filtered and
# ExpectedTests.cmake compares the complete registered inventory.
if(GBB_TEST_INSTALL_PREFIX)
  set(GBB_TEST_INSTALL_PREFIX_INPUT "${GBB_TEST_INSTALL_PREFIX}")
  get_filename_component(GBB_TEST_INSTALL_PREFIX_ABSOLUTE
    "${GBB_TEST_INSTALL_PREFIX_INPUT}" ABSOLUTE BASE_DIR "${CMAKE_BINARY_DIR}")
  set(GBB_TEST_INSTALL_PREFIX "${GBB_TEST_INSTALL_PREFIX_ABSOLUTE}")
endif()
include(${PROJECT_SOURCE_DIR}/cmake/ExpectedTests.cmake)
# Pin the public historical evidence. The local planning gate reads the submodule.
file(STRINGS "${PROJECT_SOURCE_DIR}/tests/data/published-planning-revision.txt" GBB_PUBLISHED_PLANNING_REV)
string(LENGTH "${GBB_PUBLISHED_PLANNING_REV}" GBB_PUBLISHED_PLANNING_REV_LENGTH)
if(NOT GBB_PUBLISHED_PLANNING_REV_LENGTH EQUAL 40 OR NOT GBB_PUBLISHED_PLANNING_REV MATCHES "^[0-9a-f]+$")
  message(FATAL_ERROR "Published planning evidence must name one full Git commit")
endif()
set(GBB_PUBLISHED_PLANNING_CHECKER "${PROJECT_SOURCE_DIR}/tests/scripts/check-published-planning.py")
# Internal core test-seam header (src/core/gabbaboy_test.h). Directory-scoped so the mutant copies of
# gabbaboy.c, which are compiled from the build tree, resolve the same include as the real core.
include_directories("${PROJECT_SOURCE_DIR}/src/core")

add_executable(test_api test_api.c)
target_link_libraries(test_api PRIVATE GabbaBoy::core)
target_compile_features(test_api PRIVATE c_std_17)
set_target_properties(test_api PROPERTIES C_EXTENSIONS OFF)
add_test(NAME instance_lifecycle COMMAND test_api instance_lifecycle ${PROJECT_SOURCE_DIR}/fixtures/tracer/tracer.gb)
add_test(NAME independent_instances COMMAND test_api independent_instances ${PROJECT_SOURCE_DIR}/fixtures/tracer/tracer.gb)
add_test(NAME reset_idempotency COMMAND test_api reset_idempotency ${PROJECT_SOURCE_DIR}/fixtures/tracer/tracer.gb)
add_test(NAME run_bounds COMMAND test_api run_bounds ${PROJECT_SOURCE_DIR}/fixtures/tracer/tracer.gb)
add_test(NAME trace_capacity COMMAND test_api trace_capacity ${PROJECT_SOURCE_DIR}/fixtures/tracer/tracer.gb)
add_test(NAME illegal_lockup_api COMMAND test_api illegal_lockup ${PROJECT_SOURCE_DIR}/fixtures/tracer/tracer.gb)

find_package(Threads REQUIRED)
add_executable(test_instance_concurrency test_instance_concurrency.c)
target_link_libraries(test_instance_concurrency PRIVATE GabbaBoy::core Threads::Threads)
target_compile_features(test_instance_concurrency PRIVATE c_std_17)
set_target_properties(test_instance_concurrency PROPERTIES C_EXTENSIONS OFF)
add_test(NAME concurrent_independent_instances COMMAND test_instance_concurrency
  ${PROJECT_SOURCE_DIR}/fixtures/tracer/tracer.gb)
add_test(NAME cgb_instance_isolation COMMAND test_instance_concurrency
  ${PROJECT_SOURCE_DIR}/fixtures/tracer/tracer.gb cgb_instance_isolation)

add_executable(test_cartridge test_cartridge.c)
target_link_libraries(test_cartridge PRIVATE GabbaBoy::core)
target_compile_features(test_cartridge PRIVATE c_std_17)
set_target_properties(test_cartridge PROPERTIES C_EXTENSIONS OFF)
add_test(NAME cartridge_tracer COMMAND test_cartridge cartridge_tracer)
add_test(NAME cartridge_bank_matrix COMMAND test_cartridge cartridge_bank_matrix)
add_test(NAME cartridge_ram_banks COMMAND test_cartridge cartridge_ram_banks)
add_test(NAME cartridge_no_ram_reads COMMAND test_cartridge cartridge_no_ram_reads)

add_executable(test_mbc2 test_mbc2.c)
target_link_libraries(test_mbc2 PRIVATE GabbaBoy::core)
target_compile_features(test_mbc2 PRIVATE c_std_17)
set_target_properties(test_mbc2 PROPERTIES C_EXTENSIONS OFF)
foreach(case tracer header_matrix register_decode ram_echo reset
  battery_image battery_import battery_idempotent battery_errors battery_no_battery
  two_instance_roundtrip)
  add_test(NAME mbc2_${case} COMMAND test_mbc2 mbc2_${case})
endforeach()

add_executable(test_mbc3 test_mbc3.c)
target_link_libraries(test_mbc3 PRIVATE GabbaBoy::core)
target_compile_features(test_mbc3 PRIVATE c_std_17)
set_target_properties(test_mbc3 PROPERTIES C_EXTENSIONS OFF)
foreach(case tracer header_matrix rom_banking ram_banking ram_gate unmapped_select
  absent_ram reset battery_generation)
  add_test(NAME mbc3_${case} COMMAND test_mbc3 mbc3_${case})
endforeach()

add_executable(test_mbc3_rtc test_mbc3_rtc.c)
target_link_libraries(test_mbc3_rtc PRIVATE GabbaBoy::core)
target_compile_features(test_mbc3_rtc PRIVATE c_std_17)
set_target_properties(test_mbc3_rtc PROPERTIES C_EXTENSIONS OFF)
foreach(case tracer gate_and_select load_fresh)
  add_test(NAME rtc_${case} COMMAND test_mbc3_rtc rtc_${case})
endforeach()

# White-box: includes src/core/gabbaboy.c (or a mutant copy named by GBB_CORE_SOURCE_PATH),
# so it must not link the core library (duplicate definitions).
add_executable(test_mbc3_rtc_internal test_mbc3_rtc_internal.c)
target_include_directories(test_mbc3_rtc_internal PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_mbc3_rtc_internal PRIVATE c_std_17)
set_target_properties(test_mbc3_rtc_internal PROPERTIES C_EXTENSIONS OFF)
foreach(case closed_form_differential add_composes rate_exact prescaler_rules write_masks out_of_range_rollover day_carry_sticky halt_freezes latch_edges generation_rules time_near_max reset_rebase slice_invariance cpu_independence)
  add_test(NAME rtc_${case} COMMAND test_mbc3_rtc_internal rtc_${case})
endforeach()

# RTC mutation controls (D-12). Each mutant is a copy of src/core/gabbaboy.c written into the build
# tree with one plausible RTC mistake, built into the white-box test through GBB_CORE_SOURCE_PATH.
# Every anchor is the full tagged statement line from Plan 09-09 and must occur exactly once; the
# mutant must then fail its named original case (exit 1, REQUIRE text) while an unrelated case
# still passes inside the same mutant (exit 0), so a mutant that is merely broken cannot pass.
# GBB_CORE_SOURCE_PATH is the only channel: test_mbc3_rtc_internal.c includes whatever file it names,
# so each mutant executable differs from the real white-box test by that one definition.
# Test-only: nothing here is installed or exported.
set(GBB_RTC_CORE_SOURCE ${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${GBB_RTC_CORE_SOURCE})
file(READ ${GBB_RTC_CORE_SOURCE} gbb_rtc_core_text)

set(GBB_ANCHOR_SEC_WRITE
  "c->rtc_sub = 0u; /* rtc: a seconds write restarts the sub-second prescaler */")
set(GBB_ANCHOR_OTHER_WRITES
  "if (reg >= 1u && reg <= 3u) c->rtc_sub = sub_before; /* rtc: other register writes keep the prescaler */")
set(GBB_ANCHOR_HALT_TOGGLE
  "if (reg == 4u) c->rtc_sub = sub_before; /* rtc: a halt toggle keeps the prescaler */")
set(GBB_ANCHOR_STORE_S
  "c->rtc_s = (uint8_t)(value & 0x3Fu); /* rtc: out-of-range fields are stored as written */")
set(GBB_ANCHOR_STORE_M "case 1u: c->rtc_m = (uint8_t)(value & 0x3Fu); break;")
set(GBB_ANCHOR_STORE_H "case 2u: c->rtc_h = (uint8_t)(value & 0x1Fu); break;")
set(GBB_ANCHOR_LATCH
  "const int latch_now = c->rtc_latch_prev == 0x00u && value == 0x01u; /* rtc: latch only on 00 then 01 */")

# gbb_rtc_mutant(<name> <failing-case> <regex> <control-case> <anchor1> <replacement1> [<anchor2> <replacement2> ...])
# Arguments are read through ARGV so the semicolons in the C text never become list separators.
function(gbb_rtc_mutant name failing_case failing_regex control_case)
  set(text "${gbb_rtc_core_text}")
  math(EXPR last "${ARGC} - 1")
  foreach(i RANGE 4 ${last} 2)
    math(EXPR j "${i} + 1")
    set(anchor "${ARGV${i}}")
    set(replacement "${ARGV${j}}")
    string(FIND "${text}" "${anchor}" first)
    string(FIND "${text}" "${anchor}" final REVERSE)
    if(first EQUAL -1 OR NOT first EQUAL final)
      message(FATAL_ERROR "RTC mutant ${name}: anchor '${anchor}' must occur exactly once in "
        "${GBB_RTC_CORE_SOURCE} (first=${first} last=${final})")
    endif()
    string(REPLACE "${anchor}" "${replacement}" text "${text}")
  endforeach()
  set(source ${CMAKE_CURRENT_BINARY_DIR}/rtc_mutant_${name}.c)
  file(WRITE ${source} "${text}")
  set(target test_rtc_mutant_${name})
  add_executable(${target} test_mbc3_rtc_internal.c)
  target_include_directories(${target} PRIVATE "${PROJECT_SOURCE_DIR}/include")
  target_compile_features(${target} PRIVATE c_std_17)
  set_target_properties(${target} PROPERTIES C_EXTENSIONS OFF)
  # The absolute build-tree path of this mutant's source, quoted for the preprocessor.
  # (GBB_CORE_SOURCE_PATH)
  target_compile_definitions(${target} PRIVATE GBB_CORE_SOURCE_PATH="${source}")
  add_test(NAME rtc_mutant_${name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=$<TARGET_FILE:${target}>;${failing_case}"
      -DGBB_EXPECT_CODE=1
      "-DGBB_EXPECT_REGEX=${failing_regex}"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  add_test(NAME rtc_mutant_${name}_control
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=$<TARGET_FILE:${target}>;${control_case}"
      -DGBB_EXPECT_CODE=0
      "-DGBB_EXPECT_REGEX=.*"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
endfunction()

gbb_rtc_mutant(prescaler_kept rtc_prescaler_rules "rreg.m, 0u. == 0u" rtc_write_masks
  "${GBB_ANCHOR_SEC_WRITE}"
  "c->rtc_sub = sub_before; /* mutant: a seconds write keeps the prescaler */")
gbb_rtc_mutant(prescaler_reset_every_write rtc_prescaler_rules "rreg.m, 0u. == 1u" rtc_write_masks
  "${GBB_ANCHOR_OTHER_WRITES}"
  "if (reg >= 1u && reg <= 3u) c->rtc_sub = 0u; /* mutant: M, H and DL writes restart the prescaler */"
  "${GBB_ANCHOR_HALT_TOGGLE}"
  "if (reg == 4u) c->rtc_sub = 0u; /* mutant: a halt toggle restarts the prescaler */")
gbb_rtc_mutant(prescaler_reset_on_halt rtc_prescaler_rules "rreg.m, 0u. == 1u" rtc_write_masks
  "${GBB_ANCHOR_HALT_TOGGLE}"
  "if (reg == 4u) c->rtc_sub = 0u; /* mutant: a halt toggle restarts the prescaler */")
gbb_rtc_mutant(out_of_range_clamped rtc_out_of_range_rollover ".out.[[]1[]] == .5u." rtc_rate_exact
  "${GBB_ANCHOR_STORE_S}"
  "c->rtc_s = (uint8_t)((value & 0x3Fu) > 59u ? 59u : (value & 0x3Fu)); /* mutant: clamp */"
  "${GBB_ANCHOR_STORE_M}"
  "case 1u: c->rtc_m = (uint8_t)((value & 0x3Fu) > 59u ? 59u : (value & 0x3Fu)); break;"
  "${GBB_ANCHOR_STORE_H}"
  "case 2u: c->rtc_h = (uint8_t)((value & 0x1Fu) > 23u ? 23u : (value & 0x1Fu)); break;")
gbb_rtc_mutant(latch_any_write rtc_latch_edges "rreg.m, 0u. == cases.i..expect" rtc_write_masks
  "${GBB_ANCHOR_LATCH}"
  "const int latch_now = 1; /* mutant: latch on any write */")

add_executable(test_rtc_battery test_rtc_battery.c)
target_link_libraries(test_rtc_battery PRIVATE GabbaBoy::core)
target_compile_features(test_rtc_battery PRIVATE c_std_17)
set_target_properties(test_rtc_battery PROPERTIES C_EXTENSIONS OFF)
foreach(case block_roundtrip catch_up_basic catch_up_zero catch_up_negative catch_up_int64_max
  catch_up_halted catch_up_carry_sticky catch_up_composes catch_up_preserves catch_up_errors
  import_never_advances block_corruption_matrix block_reset_roundtrip block_generation
  battery_size_types)
  add_test(NAME rtc_${case} COMMAND test_rtc_battery rtc_${case})
endforeach()

# Pure host policy compiled directly; no player library, SDL or clock (D-21).
add_executable(test_catch_up_policy test_catch_up_policy.c
  "${PROJECT_SOURCE_DIR}/src/player/catch_up_policy.c")
target_include_directories(test_catch_up_policy PRIVATE "${PROJECT_SOURCE_DIR}/src/player")
target_compile_features(test_catch_up_policy PRIVATE c_std_17)
set_target_properties(test_catch_up_policy PROPERTIES C_EXTENSIONS OFF)
add_test(NAME catch_up_policy_table COMMAND test_catch_up_policy catch_up_policy_table)

add_executable(test_mbc5 test_mbc5.c)
target_link_libraries(test_mbc5 PRIVATE GabbaBoy::core)
target_compile_features(test_mbc5 PRIVATE c_std_17)
set_target_properties(test_mbc5 PROPERTIES C_EXTENSIONS OFF)
foreach(case tracer header_matrix rom_banking ram_enable ram_banking no_ram_window
  battery rom_bound cgb_flag_ignored cross_mapper_control
  rumble_state rumble_errors rumble_reset_load reset_preserves_ram)
  add_test(NAME mbc5_${case} COMMAND test_mbc5 mbc5_${case})
endforeach()

# White-box: the test includes src/core/gabbaboy.c itself, so it must not link
# the core library (duplicate definitions).
add_executable(test_mbc5_internal test_mbc5_internal.c)
target_include_directories(test_mbc5_internal PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_mbc5_internal PRIVATE c_std_17)
set_target_properties(test_mbc5_internal PROPERTIES C_EXTENSIONS OFF)
add_test(NAME mbc5_rumble_saturation COMMAND test_mbc5_internal mbc5_rumble_saturation)

# White-box banking checks (D-19): single TU including the core source, so no GabbaBoy::core link.
add_executable(test_banking_internal test_banking_internal.c)
target_include_directories(test_banking_internal PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_banking_internal PRIVATE c_std_17)
set_target_properties(test_banking_internal PROPERTIES C_EXTENSIONS OFF)
foreach(case dmg_flat_reference cgb_diverges_from_flat dmg_bank_pins_after_reset)
  add_test(NAME banking_${case} COMMAND test_banking_internal banking_${case})
endforeach()
# The reshape must not move the DMG correctness digest of the tracer fixture.
add_test(NAME banking_tracer_digest_unchanged
  COMMAND measure_core --no-trace ${PROJECT_SOURCE_DIR}/fixtures/tracer/tracer.gb)
set_tests_properties(banking_tracer_digest_unchanged PROPERTIES
  PASS_REGULAR_EXPRESSION "correctness_digest_fnv1a64=4c7a57ff3d50d228")

# Public-API banking, echo and OAM DMA source cases (Plan 10-12; D-15, D-16, D-17).
add_executable(test_banking test_banking.c)
target_link_libraries(test_banking PRIVATE GabbaBoy::core)
target_compile_features(test_banking PRIVATE c_std_17)
set_target_properties(test_banking PROPERTIES C_EXTENSIONS OFF)
foreach(case dma_wram_bank vbk_independence svbk_readback echo_follows_bank dma_vram_bank
  dma_rom_page dma_high_pages dma_cart_ram dmg_banks_frozen bus_conflict_cgb_pin
  cgb_dma_wait_loop)
  add_test(NAME banking_${case} COMMAND test_banking ${case})
endforeach()

# Original CGB banking fixture (Plan 10-13; D-18). The guests are checked-in, digest-verified ROMs.
set(GBB_CGB_BANKING_DIR "${PROJECT_SOURCE_DIR}/fixtures/cgb-banking")
add_test(NAME cgb_banking_fixture_digest
  COMMAND ${CMAKE_COMMAND}
    -DMANIFEST=${GBB_CGB_BANKING_DIR}/manifest.json
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyFixtureManifest.cmake)
foreach(case cgb_banking_guest_cgb cgb_banking_guest_compat cgb_banking_guest_dmg
  cgb_banking_patched_expected cgb_banking_cgb_on_dmg cgb_banking_skip_svbk)
  add_test(NAME ${case} COMMAND test_banking ${case} ${GBB_CGB_BANKING_DIR})
endforeach()

# Core mutants for the banking cases (D-19). Each is a configure-time copy of the core with one
# exactly-once source anchor rewritten, built as a test-only STATIC library (never installed or
# exported) and linked to its own copy of test_banking. The failing case must exit 1 at its named
# REQUIRE, and an unrelated case must still exit 0 in the same mutant so the mutant is shown to be
# otherwise functional. The anchor is checked forward and in reverse so a drifted core fails the
# configure step instead of silently disabling the control.
set(GBB_BANKING_CORE_SOURCE ${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${GBB_BANKING_CORE_SOURCE})
file(READ ${GBB_BANKING_CORE_SOURCE} gbb_banking_core_text)
function(gbb_banking_mutant name fail_test control_test anchor replacement failing_case failing_regex control_case)
  string(FIND "${gbb_banking_core_text}" "${anchor}" first)
  string(FIND "${gbb_banking_core_text}" "${anchor}" final REVERSE)
  if(first EQUAL -1 OR NOT first EQUAL final)
    message(FATAL_ERROR "banking mutant ${name}: anchor '${anchor}' must occur exactly once in "
      "${GBB_BANKING_CORE_SOURCE} (first=${first} last=${final})")
  endif()
  # The core text carries semicolons, so it stays quoted and never enters a list operation.
  string(REPLACE "${anchor}" "${replacement}" text "${gbb_banking_core_text}")
  set(source ${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_banking_mutant_${name}.c)
  file(WRITE ${source} "${text}")
  set(library gabbaboy_core_banking_mutant_${name})
  add_library(${library} STATIC ${source})
  target_include_directories(${library} PUBLIC ${PROJECT_SOURCE_DIR}/include)
  target_compile_features(${library} PUBLIC c_std_17)
  set_target_properties(${library} PROPERTIES C_EXTENSIONS OFF)
  target_compile_definitions(${library} PRIVATE
    GBB_BUILD_REVISION="banking-mutant-${name}" GBB_BUILD_QUALIFIED=0)
  set(target test_banking_mutant_${name})
  add_executable(${target} test_banking.c)
  target_link_libraries(${target} PRIVATE ${library})
  target_compile_features(${target} PRIVATE c_std_17)
  set_target_properties(${target} PROPERTIES C_EXTENSIONS OFF)
  add_test(NAME ${fail_test}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=$<TARGET_FILE:${target}>;${failing_case}"
      -DGBB_EXPECT_CODE=1
      "-DGBB_EXPECT_REGEX=${failing_regex}"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  add_test(NAME ${control_test}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=$<TARGET_FILE:${target}>;${control_case}"
      -DGBB_EXPECT_CODE=0
      "-DGBB_EXPECT_REGEX=.*"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
endfunction()

# Echo mutant: F000-FDFF ignores SVBK and always lands in bank 1, while D000-DFFF stays banked.
gbb_banking_mutant(echo banking_mutant_echo_ignores_bank banking_mutant_echo_control
  "unsigned bank = offset < GBB_WRAM_BANK_SIZE ? 0u : m->wram_bank;"
  "unsigned bank = offset < GBB_WRAM_BANK_SIZE ? 0u : (address >= 0xF000u ? 1u : m->wram_bank);"
  echo_follows_bank "echo_reads_match" vbk_independence)
# DMA mutant: the shared OAM DMA D0-DF page reads bank 1 whatever SVBK says; the CPU path is untouched.
gbb_banking_mutant(dma banking_mutant_dma_wrong_bank banking_mutant_dma_control
  "    if (address >= 0xC000u && address <= 0xDFFFu)\n        return *wram_byte(m, address);\n    return 0xFFu;"
  "    if (address >= 0xC000u && address <= 0xDFFFu)\n        return m->wram[address < 0xD000u ? 0u : 1u][address & (GBB_WRAM_BANK_SIZE - 1u)];\n    return 0xFFu;"
  dma_wram_bank "oam_is_pattern.m, 0x20." svbk_readback)
# CGB bus mutant: the CGB profile locks the whole bus during OAM DMA as the DMG profile does, so the
# ROM wait loop never returns there.
gbb_banking_mutant(dma_blanket_cgb banking_mutant_dma_blanket_cgb banking_mutant_dma_blanket_cgb_control
  "if (!cgb) return OAM_DMA_LOCKED;"
  "(void)cgb; return OAM_DMA_LOCKED;"
  cgb_dma_wait_loop "not ok 1 - cgb_completed" dma_wram_bank)

# Original banking guest (D-33): the committed 64 KiB ROM is run through the real CPU and bus.
add_test(NAME mbc5_banking_guest
  COMMAND test_mbc5 mbc5_banking_guest ${PROJECT_SOURCE_DIR}/fixtures/mbc5-banking/banking.gb)
# In-memory variants (never written to disk): $1B non-rumble type, and the 8 MiB bank $1FF inflation.
add_test(NAME mbc5_banking_guest_1b
  COMMAND test_mbc5 mbc5_banking_guest_1b ${PROJECT_SOURCE_DIR}/fixtures/mbc5-banking/banking.gb)
add_test(NAME mbc5_bank_1ff
  COMMAND test_mbc5 mbc5_bank_1ff ${PROJECT_SOURCE_DIR}/fixtures/mbc5-banking/banking.gb)

# Ninth-bit core mutant (D-29, amended): a copy of the core whose MBC5 ROM bank composition keeps
# `& 0u` of the high bank register instead of `& 1u`, so banks $100 and above alias $00-$FF. The
# Mooneye mbc5 harness stops at bank $FF and cannot see this, so the discriminator is the original
# mbc5_bank_1ff case. Same configure-time, exactly-once anchor discipline as the JOYP mutant in
# tests/acceptance; the library and executable are test-only and never installed or exported.
set(GBB_NINTH_SOURCE ${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c)
set(GBB_NINTH_PATTERN "& 1u) << 8")
set(GBB_NINTH_REPLACEMENT "& 0u) << 8")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${GBB_NINTH_SOURCE})
file(READ ${GBB_NINTH_SOURCE} gbb_ninth_core_text)
string(FIND "${gbb_ninth_core_text}" "${GBB_NINTH_PATTERN}" gbb_ninth_first)
string(FIND "${gbb_ninth_core_text}" "${GBB_NINTH_PATTERN}" gbb_ninth_last REVERSE)
if(gbb_ninth_first EQUAL -1 OR NOT gbb_ninth_first EQUAL gbb_ninth_last)
  message(FATAL_ERROR "ninth-bit mutant pattern '${GBB_NINTH_PATTERN}' must occur exactly once in "
    "${GBB_NINTH_SOURCE} (first=${gbb_ninth_first} last=${gbb_ninth_last})")
endif()
# The core text carries semicolons, so it stays quoted and never enters a list operation.
string(REPLACE "${GBB_NINTH_PATTERN}" "${GBB_NINTH_REPLACEMENT}" gbb_ninth_text "${gbb_ninth_core_text}")
file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_ninth_bit_mutant.c "${gbb_ninth_text}")

add_library(gabbaboy_core_ninth_bit_mutant STATIC ${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_ninth_bit_mutant.c)
target_include_directories(gabbaboy_core_ninth_bit_mutant PUBLIC ${PROJECT_SOURCE_DIR}/include)
target_compile_features(gabbaboy_core_ninth_bit_mutant PUBLIC c_std_17)
set_target_properties(gabbaboy_core_ninth_bit_mutant PROPERTIES C_EXTENSIONS OFF)
target_compile_definitions(gabbaboy_core_ninth_bit_mutant PRIVATE
  GBB_BUILD_REVISION="ninth-bit-mutant" GBB_BUILD_QUALIFIED=0)

add_executable(test_mbc5_ninth_bit_mutant test_mbc5.c)
target_link_libraries(test_mbc5_ninth_bit_mutant PRIVATE gabbaboy_core_ninth_bit_mutant)
target_compile_features(test_mbc5_ninth_bit_mutant PRIVATE c_std_17)
set_target_properties(test_mbc5_ninth_bit_mutant PROPERTIES C_EXTENSIONS OFF)

# The mutant must be caught at the C005 bank $1FF assertion specifically (exit 1, the REQUIRE text).
add_test(NAME mbc5_ninth_bit_mutant_bank_1ff
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_mbc5_ninth_bit_mutant>;mbc5_bank_1ff;${PROJECT_SOURCE_DIR}/fixtures/mbc5-banking/banking.gb"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=r.3. == 0x01u"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
# In-mutant control: the same guest on its committed 64 KiB image never selects a bank at or above
# $100, so the mutant core still passes it (exit 0), which shows the mutant is not simply broken.
add_test(NAME mbc5_ninth_bit_mutant_control_below_100
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_mbc5_ninth_bit_mutant>;mbc5_banking_guest;${PROJECT_SOURCE_DIR}/fixtures/mbc5-banking/banking.gb"
    -DGBB_EXPECT_CODE=0
    "-DGBB_EXPECT_REGEX=.*"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)

# Loader contradiction matrix (CART-05, D-27): independent expected-result oracle, guard instance
# and untouched twin checked after every rejection.
add_executable(test_loader_matrix test_loader_matrix.c)
target_link_libraries(test_loader_matrix PRIVATE GabbaBoy::core)
target_compile_features(test_loader_matrix PRIVATE c_std_17)
set_target_properties(test_loader_matrix PROPERTIES C_EXTENSIONS OFF)
foreach(case contradiction_mbc2 contradiction_mbc3 contradiction_mbc5 mbc30_variant type_byte_sweep bad_checksum)
  add_test(NAME loader_${case} COMMAND test_loader_matrix loader_${case})
endforeach()
add_test(NAME cgb_loader_matrix COMMAND test_loader_matrix cgb_loader_matrix)

add_executable(test_battery test_battery.c)
target_link_libraries(test_battery PRIVATE GabbaBoy::core)
target_compile_features(test_battery PRIVATE c_std_17)
set_target_properties(test_battery PROPERTIES C_EXTENSIONS OFF)
foreach(case roundtrip8 roundtrip32 errors no_battery lifecycle instances)
  add_test(NAME battery_${case} COMMAND test_battery battery_${case})
endforeach()

add_executable(test_battery_fuzz test_battery_fuzz.c)
target_link_libraries(test_battery_fuzz PRIVATE GabbaBoy::core)
target_compile_features(test_battery_fuzz PRIVATE c_std_17)
set_target_properties(test_battery_fuzz PROPERTIES C_EXTENSIONS OFF)
add_test(NAME battery_api_fuzz COMMAND test_battery_fuzz)

add_executable(test_bus test_bus.c)
target_link_libraries(test_bus PRIVATE GabbaBoy::core)
target_compile_features(test_bus PRIVATE c_std_17)
set_target_properties(test_bus PROPERTIES C_EXTENSIONS OFF)
foreach(case wram_guest echo_hram absent_cart preflight unsupported_reads unsupported_stack unsupported_fetch halt_bug_fetch)
  add_test(NAME bus_${case} COMMAND test_bus ${case})
endforeach()

add_executable(test_cgb_visibility test_cgb_visibility.c)
target_link_libraries(test_cgb_visibility PRIVATE GabbaBoy::core)
target_compile_features(test_cgb_visibility PRIVATE c_std_17)
set_target_properties(test_cgb_visibility PROPERTIES C_EXTENSIONS OFF)
foreach(case vbk_tracer svbk_select unmapped_cgb boundaries deferred_stop ie_gate
     matrix_compat flip_control matrix_cgb matrix_dmg cross_column_control sweep_control)
  add_test(NAME cgb_visibility_${case} COMMAND test_cgb_visibility ${case})
endforeach()
foreach(case ir_tracer ir_controls ir_modes ir_interrupt_continuation)
  add_test(NAME cgb_${case} COMMAND test_cgb_visibility ${case})
endforeach()
add_test(NAME cgb_hdma_visibility COMMAND test_cgb_visibility hdma_visibility)
add_test(NAME cgb_hdma_visibility_controls COMMAND test_cgb_visibility hdma_visibility_controls)
# Plan 10-11: STOP/KEY1 fail-closed and the KEY0 lock keep their plan-named CTests.
foreach(case stop_armed_cgb stop_unarmed_cgb stop_compat_ignores_key1 stop_dmg_control
     key0_lock_cgb key0_lock_compat key0_lock_cross_column key0_lock_reset_idempotent)
  add_test(NAME cgb_${case} COMMAND test_cgb_visibility ${case})
endforeach()

# Phase 13 plan 13-01: private real-transfer seam tracer. This source includes
# the core to place a deterministic PPU collision inside guest instructions.
include(${PROJECT_SOURCE_DIR}/cmake/P13Mutants.cmake)
set(GBB_P13_MUTANT_CORE ${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_p13_mutants.c)
gbb_p13_make_mutant_core(${GBB_P13_MUTANT_CORE})
add_library(gabbaboy_core_p13_mutants STATIC ${GBB_P13_MUTANT_CORE})
target_include_directories(gabbaboy_core_p13_mutants PUBLIC "${PROJECT_SOURCE_DIR}/include")
target_compile_features(gabbaboy_core_p13_mutants PUBLIC c_std_17)
target_compile_definitions(gabbaboy_core_p13_mutants PRIVATE
  GBB_BUILD_REVISION="p13-mutants" GBB_BUILD_QUALIFIED=0)
set_target_properties(gabbaboy_core_p13_mutants PROPERTIES C_EXTENSIONS OFF)

add_executable(test_cgb_hdma_internal test_cgb_hdma_internal.c fuzz_core.c)
target_include_directories(test_cgb_hdma_internal PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_cgb_hdma_internal PRIVATE c_std_17)
target_compile_definitions(test_cgb_hdma_internal PRIVATE
  GBB_FUZZ_STANDALONE_TEST=1 GBB_P12_MUTANT_BUILD=1
  "GBB_P12_CORE_SOURCE=\"${GBB_P13_MUTANT_CORE}\""
  GBB_BUILD_REVISION="p13-mutants" GBB_BUILD_QUALIFIED=0)
set_target_properties(test_cgb_hdma_internal PROPERTIES C_EXTENSIONS OFF)
foreach(case ld_sp cb controls partition outputs)
  add_test(NAME cgb_hdma_tracer_${case} COMMAND test_cgb_hdma_internal ${case})
endforeach()
foreach(case state_matrix trigger_matrix trigger_controls timing_policy address_matrix overflow_policy
             lifecycle resource_bounds hostile_seeds)
  add_test(NAME cgb_hdma_${case} COMMAND test_cgb_hdma_internal ${case})
endforeach()
add_test(NAME cgb_hdma_timing_sensitivity COMMAND test_cgb_hdma_internal timing_sensitivity)
foreach(case lifecycle resource_bounds hostile_seeds)
  add_test(NAME cgb_hdma_${case}_controls
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=$<TARGET_FILE:test_cgb_hdma_internal>;${case}_controls"
      -DGBB_EXPECT_CODE=1
      -DGBB_EXPECT_REGEX=hdma-${case}-control-detected
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
endforeach()
add_test(NAME cgb_hdma_state_matrix_controls
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_hdma_internal>;state_matrix;--flip-cancel"
    -DGBB_EXPECT_CODE=1
    -DGBB_EXPECT_REGEX=guest\ cancel\ readback\ expected=80\ actual=81
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
add_test(NAME cgb_hdma_timing_policy_controls
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_hdma_internal>;timing_flip"
    -DGBB_EXPECT_CODE=1
    -DGBB_EXPECT_REGEX=timing\ policy:\ byte\ 0\ committed\ early
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
add_test(NAME cgb_hdma_trigger_matrix_controls
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_hdma_internal>;trigger_flip"
    -DGBB_EXPECT_CODE=1
    -DGBB_EXPECT_REGEX=trigger\ matrix:\ injected\ repeated-mode\ event\ detected
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
add_test(NAME cgb_hdma_address_matrix_controls
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_hdma_internal>;address_flip"
    -DGBB_EXPECT_CODE=1
    -DGBB_EXPECT_REGEX=address\ matrix:\ invalid-block\ byte\ mutated
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
add_test(NAME cgb_hdma_overflow_policy_controls
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_hdma_internal>;overflow_flip"
    -DGBB_EXPECT_CODE=1
    -DGBB_EXPECT_REGEX=overflow\ policy:\ destination\ did\ not\ fold\ into\ the\ selected\ VRAM\ bank
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)

# Public-API guest wake/steal cases use original inline CGB ROMs and the installed core API.
add_executable(test_cgb_hdma test_cgb_hdma.c)
target_link_libraries(test_cgb_hdma PRIVATE gabbaboy_core_p13_mutants)
target_compile_features(test_cgb_hdma PRIVATE c_std_17)
target_compile_definitions(test_cgb_hdma PRIVATE GBB_P12_MUTANT_BUILD=1)
set_target_properties(test_cgb_hdma PROPERTIES
  C_EXTENSIONS OFF RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}")
add_test(NAME cgb_hdma_guest_halt COMMAND test_cgb_hdma guest_halt)
add_test(NAME cgb_hdma_guest_steal COMMAND test_cgb_hdma guest_steal)
add_test(NAME cgb_hdma_guest_controls COMMAND test_cgb_hdma guest_controls)
add_test(NAME cgb_hdma_guest_banks COMMAND test_cgb_hdma guest_banks)
# Plan 13-08 Task 1: the public API must execute the original CPU-programmed
# HBlank DMA guest and verify its own marker and source-derived RGB555 frame.
add_test(NAME cgb_hdma_original_fixture COMMAND test_cgb_hdma --fixture
  ${PROJECT_SOURCE_DIR}/fixtures/cgb-hdma/hblank.gb --check-controls)

# Reuses the explicit private-state hash from the speed-switch partition tests.
add_executable(test_cgb_hdma_partition test_cgb_hdma_partition.c)
target_include_directories(test_cgb_hdma_partition PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_cgb_hdma_partition PRIVATE c_std_17)
target_compile_definitions(test_cgb_hdma_partition PRIVATE
  GBB_P12_MUTANT_BUILD=1
  "GBB_P12_CORE_SOURCE=\"${GBB_P13_MUTANT_CORE}\""
  GBB_BUILD_REVISION="p13-mutants" GBB_BUILD_QUALIFIED=0)
set_target_properties(test_cgb_hdma_partition PROPERTIES C_EXTENSIONS OFF)
add_test(NAME cgb_hdma_partition_midbyte COMMAND test_cgb_hdma_partition midbyte)
add_test(NAME cgb_hdma_partition_windows COMMAND test_cgb_hdma_partition windows)
add_test(NAME cgb_hdma_partition_multicut COMMAND test_cgb_hdma_partition multicut)
add_test(NAME cgb_hdma_partition_outputs COMMAND test_cgb_hdma_partition outputs)
add_test(NAME cgb_hdma_partition_lost_remainder_control
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_hdma_partition>;lost_remainder_control"
    -DGBB_EXPECT_CODE=1
    -DGBB_EXPECT_REGEX=hdma-partition-control-detected
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
add_test(NAME cgb_hdma_partition_order_control
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_hdma_partition>;order_control"
    -DGBB_EXPECT_CODE=1
    -DGBB_EXPECT_REGEX=hdma-partition-control-detected
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)


# Plan 13-03 reserves Task 2's exact tests before that harness expands.
foreach(case competing_stalls stop_policy oam_order)
  add_test(NAME cgb_hdma_${case} COMMAND test_cgb_hdma_internal ${case})
  add_test(NAME cgb_hdma_${case}_controls COMMAND test_cgb_hdma_internal ${case}_controls)
endforeach()

# Preserve the Phase 13-03 compatibility names while routing both through the
# single shared runtime-mask core introduced by this plan.
math(EXPR GBB_P13_NO_STEAL_MASK "1 << 40" OUTPUT_FORMAT HEXADECIMAL)
add_test(NAME cgb_hdma_guest_steal_no_steal_mutant
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_hdma>;guest_steal;--mutants;${GBB_P13_NO_STEAL_MASK}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=guest steal: CPU timing predicate"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
add_test(NAME cgb_hdma_guest_steal_no_steal_control
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_hdma>;guest_steal_data;--mutants;0"
    -DGBB_EXPECT_CODE=0
    -DGBB_EXPECT_REGEX=.*
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)

# Reserve every narrow Phase 13 source mutation and mask-zero twin here so the
# inventory has one owner before the case predicates arrive in plan 13-05 Task 2.
gbb_p13_mutant_test(test_cgb_hdma no_steal 40 guest_steal "guest steal: CPU timing predicate")
gbb_p13_mutant_test(test_cgb_hdma_internal no_copy 41 mutant_no_copy "hdma mutant no_copy detected")
gbb_p13_mutant_test(test_cgb_hdma_internal duplicate_copy 42 mutant_duplicate_copy "hdma mutant duplicate_copy detected")
gbb_p13_mutant_test(test_cgb_hdma_internal wrong_vbk 43 mutant_wrong_vbk "hdma mutant wrong_vbk detected")
gbb_p13_mutant_test(test_cgb_hdma_internal unmasked_address 44 mutant_unmasked_address "hdma mutant unmasked_address detected")
gbb_p13_mutant_test(test_cgb_hdma_internal wrong_count 45 mutant_wrong_count "hdma mutant wrong_count detected")
gbb_p13_mutant_test(test_cgb_hdma_internal wrong_cancel 46 mutant_wrong_cancel "hdma mutant wrong_cancel detected")
gbb_p13_mutant_test(test_cgb_hdma_internal speed_scaled 47 timing_policy "timing policy: byte")
gbb_p13_mutant_test(test_cgb_hdma_internal halt_admission 48 mutant_halt_admission "hdma mutant halt_admission detected")
gbb_p13_mutant_test(test_cgb_hdma_internal false_trigger 49 mutant_false_trigger "hdma mutant false_trigger detected")
gbb_p13_mutant_test(test_cgb_hdma_internal lost_dma_irq 50 mutant_lost_dma_irq "hdma mutant lost_dma_irq detected")
gbb_p13_mutant_test(test_cgb_hdma_internal dma_realign 51 mutant_dma_realign "hdma mutant dma_realign detected")
gbb_p13_mutant_test(test_cgb_hdma_internal shifted_order 52 mutant_shifted_order "hdma mutant shifted_order detected")
gbb_p13_mutant_test(test_cgb_hdma_partition lost_phase 53 mutant_lost_phase "hdma mutant lost_phase detected")
add_test(NAME cgb_hdma_mutant_anchor_guard
  COMMAND ${CMAKE_COMMAND} -DGBB_P13_SCRIPT_ANCHOR_GUARD=1
    "-DGBB_P13_GUARD_DIR=${CMAKE_CURRENT_BINARY_DIR}"
    -P ${PROJECT_SOURCE_DIR}/cmake/P13Mutants.cmake)

add_executable(test_cgb_postboot test_cgb_postboot.c)
target_link_libraries(test_cgb_postboot PRIVATE GabbaBoy::core)
target_compile_features(test_cgb_postboot PRIVATE c_std_17)
set_target_properties(test_cgb_postboot PROPERTIES C_EXTENSIONS OFF)
add_test(NAME cgb_postboot_dmg_pin COMMAND test_cgb_postboot dmg_pin)
add_test(NAME cgb_postboot_dmg_pin_checksum_zero COMMAND test_cgb_postboot dmg_pin_checksum_zero)
# Negative controls: one flipped CPU field (F, index 1) and one flipped I/O field
# (NR12, index 10 + 12); each must fail with exit 1 naming the field.
add_test(NAME cgb_postboot_dmg_pin_flipped
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_postboot>;dmg_pin;--flip;1"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=post-boot mismatch: F "
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
add_test(NAME cgb_postboot_dmg_pin_flipped_io
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_postboot>;dmg_pin;--flip;22"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=post-boot mismatch: NR12 "
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)

foreach(case cgb_cpu_tracer compat_cpu compat_no_rom compat_title_sum compat_io cgb_io ch1_silent)
  add_test(NAME cgb_postboot_${case} COMMAND test_cgb_postboot ${case})
endforeach()
# White-box: includes src/core/gabbaboy.c itself, so it must not link GabbaBoy::core.
add_executable(test_cgb_postboot_internal test_cgb_postboot_internal.c)
target_include_directories(test_cgb_postboot_internal PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_cgb_postboot_internal PRIVATE c_std_17)
set_target_properties(test_cgb_postboot_internal PROPERTIES C_EXTENSIONS OFF)
foreach(case div_phase_sweep div_compat_default)
  add_test(NAME cgb_postboot_${case} COMMAND test_cgb_postboot_internal ${case})
endforeach()
# A1: the same DIV-phase sweep on the real derived boot_div-cgbABCDE ROM (callback and result PCs from the
# manifest). White-box like the sweep above, so it must not link GabbaBoy::core either.
add_executable(test_mooneye_cgb_div_sweep test_mooneye_cgb_div_sweep.c)
target_include_directories(test_mooneye_cgb_div_sweep PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_mooneye_cgb_div_sweep PRIVATE c_std_17)
set_target_properties(test_mooneye_cgb_div_sweep PROPERTIES C_EXTENSIONS OFF)
add_test(NAME cgb_postboot_div_real_rom_sweep
  COMMAND test_mooneye_cgb_div_sweep ${PROJECT_SOURCE_DIR}/fixtures/mooneye-cgb/boot_div-cgbABCDE.gb 4000 4327)
set_tests_properties(cgb_postboot_div_real_rom_sweep PROPERTIES TIMEOUT 60
  PASS_REGULAR_EXPRESSION "ok 2 - passing set is exactly 0x2678..0x267B for both divider phases")
# Negative control: asserting the window one counter later must fail naming the observed set, so a drifted
# table cell cannot pass silently.
add_test(NAME cgb_postboot_div_real_rom_sweep_shifted
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_mooneye_cgb_div_sweep>;${PROJECT_SOURCE_DIR}/fixtures/mooneye-cgb/boot_div-cgbABCDE.gb;4000;4327;--expect-first;2679"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=passing set mismatch: phase 0 observed mask 0xF00"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(cgb_postboot_div_real_rom_sweep_shifted PROPERTIES TIMEOUT 60)
# Negative controls: a flipped NR52 expectation (index 8) must fail naming the field.
foreach(case compat_io cgb_io)
  add_test(NAME cgb_postboot_${case}_flipped
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=$<TARGET_FILE:test_cgb_postboot>;${case};--flip;8"
      -DGBB_EXPECT_CODE=1
      "-DGBB_EXPECT_REGEX=post-boot mismatch: NR52 "
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
endforeach()

# CGB profile API (CGB-01): probe/info contract, the $143 x profile matrix, the PGB rejection and
# probe/load parity with a skewed-validator negative control.
add_library(gabbaboy_core_probe_parity STATIC EXCLUDE_FROM_ALL
  "${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c")
target_include_directories(gabbaboy_core_probe_parity PUBLIC "${PROJECT_SOURCE_DIR}/include")
target_compile_features(gabbaboy_core_probe_parity PUBLIC c_std_17)
set_target_properties(gabbaboy_core_probe_parity PROPERTIES C_EXTENSIONS OFF)
target_compile_definitions(gabbaboy_core_probe_parity PRIVATE
  GBB_BUILD_REVISION="${GABBABOY_BUILD_REVISION}"
  GBB_BUILD_QUALIFIED=${GABBABOY_BUILD_QUALIFIED})
# The parity matrix loads every accepted multi-megabyte case so the real loader and probe remain
# compared for the complete matrix. Build this exact core source with normal release optimization
# in Debug trees; repeated production SHA-256 and ROM-copy work must fit the normal test budget.
if(CMAKE_C_COMPILER_ID MATCHES "GNU|Clang|IntelLLVM")
  target_compile_options(gabbaboy_core_probe_parity PRIVATE "$<$<CONFIG:Debug>:-O2>")
elseif(MSVC)
  target_compile_options(gabbaboy_core_probe_parity PRIVATE "$<$<CONFIG:Debug>:/O2>")
endif()
add_executable(test_cgb_profile test_cgb_profile.c)
target_link_libraries(test_cgb_profile PRIVATE gabbaboy_core_probe_parity)
target_compile_features(test_cgb_profile PRIVATE c_std_17)
set_target_properties(test_cgb_profile PROPERTIES C_EXTENSIONS OFF)
foreach(case probe_tracer info_no_rom info_after_load info_reset_constant info_failed_load_unchanged
             info_struct_size cgb_only_on_dmg probe_matrix probe_pgb profile_unknown probe_args
             profile_create copy_frame_cgb)
  add_test(NAME cgb_${case} COMMAND test_cgb_profile ${case})
endforeach()
foreach(gbb_parity_case IN ITEMS
    "probe_parity_dmg|parity partition pass model=DMG-CPU-B"
    "probe_parity_cgb|parity partition pass model=CGB-CPU-E"
    "probe_parity_partition_contract|parity partition contract pass models=2 matrix=complete omitted=refused duplicate=refused wrong_model=refused")
  string(REPLACE "|" ";" gbb_parity_fields "${gbb_parity_case}")
  list(GET gbb_parity_fields 0 gbb_parity_name)
  list(GET gbb_parity_fields 1 gbb_parity_regex)
  add_test(NAME cgb_${gbb_parity_name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=$<TARGET_FILE:test_cgb_profile>;${gbb_parity_name}"
      -DGBB_EXPECT_CODE=0
      "-DGBB_EXPECT_REGEX=${gbb_parity_regex}"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
endforeach()
set_tests_properties(cgb_probe_parity_dmg cgb_probe_parity_cgb PROPERTIES RUN_SERIAL TRUE)

add_executable(test_timer test_timer.c)
target_link_libraries(test_timer PRIVATE GabbaBoy::core)
target_compile_features(test_timer PRIVATE c_std_17)
set_target_properties(test_timer PROPERTIES C_EXTENSIONS OFF)
foreach(case guest_overflow mid_instruction selectors div_write tac_write tima_collision tma_collision)
  add_test(NAME timer_${case} COMMAND test_timer ${case})
endforeach()

add_executable(test_audio test_audio.c)
target_link_libraries(test_audio PRIVATE GabbaBoy::core)
target_compile_features(test_audio PRIVATE c_std_17)
set_target_properties(test_audio PROPERTIES C_EXTENSIONS OFF)
foreach(case tracer capacity signal fractional_edges boundary_edges partition filter
             rounding saturation api_edges volume full_mix_state
             pitch_pulse1 pitch_pulse2 pitch_wave pitch_noise pitch_rewrite pitch_sweep
             trigger_phase sweep_period sweep_zero_shift model_highpass post_boot_routing
             late_dac_state_same_time late_dac_enable sweep_overflow_dac_on deferred_state_same_time
             dmg_length_clock wave_first_sample noise_shift_14_15 envelope_zombie)
  add_test(NAME audio_${case} COMMAND test_audio audio_${case})
endforeach()

add_test(NAME audio_step_table COMMAND "${Python3_EXECUTABLE}" -I
  "${PROJECT_SOURCE_DIR}/tests/scripts/generate-audio-step.py" --check "${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c")
set_tests_properties(audio_step_table PROPERTIES TIMEOUT 30)

# Plan 38-06: one planted mutant per deferred APU fix. Each is a configure-time copy
# of the core with exactly one rule reverted, linked into test_audio; the named case
# must fail at its intended assertion (exit 1) while an unrelated case still passes
# in the same mutant (exit 0), so a merely broken mutant cannot pass.
set(GBB_AUDIO_MUTANT_CORE ${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${GBB_AUDIO_MUTANT_CORE})
file(READ ${GBB_AUDIO_MUTANT_CORE} gbb_audio_core_text)

# gbb_audio_mutant(<name> <failing-case> <failing-regex> <control-case> <anchor> <replacement>)
function(gbb_audio_mutant name failing_case failing_regex control_case anchor replacement)
  string(FIND "${gbb_audio_core_text}" "${anchor}" first)
  string(FIND "${gbb_audio_core_text}" "${anchor}" final REVERSE)
  if(first EQUAL -1 OR NOT first EQUAL final)
    message(FATAL_ERROR "audio mutant ${name}: anchor '${anchor}' must occur exactly once in "
      "${GBB_AUDIO_MUTANT_CORE} (first=${first} last=${final})")
  endif()
  string(REPLACE "${anchor}" "${replacement}" text "${gbb_audio_core_text}")
  set(source ${CMAKE_CURRENT_BINARY_DIR}/audio_mutant_${name}.c)
  file(WRITE ${source} "${text}")
  set(library gabbaboy_core_audio_mutant_${name})
  add_library(${library} STATIC ${source})
  target_include_directories(${library} PUBLIC "${PROJECT_SOURCE_DIR}/include")
  target_compile_features(${library} PUBLIC c_std_17)
  target_compile_definitions(${library} PRIVATE
    GBB_BUILD_REVISION="audio-mutant-${name}" GBB_BUILD_QUALIFIED=0)
  set_target_properties(${library} PROPERTIES C_EXTENSIONS OFF)
  set(target test_audio_mutant_${name})
  add_executable(${target} test_audio.c)
  target_link_libraries(${target} PRIVATE ${library})
  target_compile_features(${target} PRIVATE c_std_17)
  set_target_properties(${target} PROPERTIES C_EXTENSIONS OFF)
  add_test(NAME audio_mutant_${name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=$<TARGET_FILE:${target}>;${failing_case}"
      -DGBB_EXPECT_CODE=1
      "-DGBB_EXPECT_REGEX=${failing_regex}"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  add_test(NAME audio_mutant_${name}_control
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=$<TARGET_FILE:${target}>;${control_case}"
      -DGBB_EXPECT_CODE=0
      "-DGBB_EXPECT_REGEX=.*"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
endfunction()

gbb_audio_mutant(length_clock audio_dmg_length_clock "window_swing.extra, 700u"
  audio_envelope_zombie
  "if ((m->apu_sequencer_step & 1u) == 0u ||"
  "if (!model_is_cgb(m) || (m->apu_sequencer_step & 1u) == 0u ||")
gbb_audio_mutant(wave_first_sample audio_wave_first_sample "low < -2000"
  audio_envelope_zombie
  "} else packed = wave->sample_buffer;"
  "} else packed = wave->ram[wave->position >> 1];")
gbb_audio_mutant(noise_shift_gate audio_noise_shift_14_15 "rising_hz"
  audio_envelope_zombie
  "if ((m->apu_noise.polynomial >> 4) < 14u) {"
  "if (1) {")
gbb_audio_mutant(envelope_zombie audio_envelope_zombie "after > before"
  audio_dmg_length_clock
  "        const int zombie = apu_envelope_zombie_write(
            m->apu_pulse[0].enabled, m->apu_pulse[0].envelope, value,
            &m->apu_pulse[0].volume, &m->apu_pulse[0].envelope_timer);"
  "        const int zombie = 0;")
# Plan 38-02: the late-DAC re-enable is its own rule, so it gets its own mutant. Removing the pulse
# and wave re-enable makes audio_late_dac_enable fail at its first (pulse) and second (wave) peak
# assertion on the pre-fix core.
gbb_audio_mutant(late_dac audio_late_dac_enable "4800u, PITCH_FRAMES"
  audio_dmg_length_clock
  "    if (dac_was_off && pulse->timer != 0u &&"
  "    if (0 && pulse->timer != 0u &&")
gbb_audio_mutant(late_dac_wave audio_late_dac_enable "4800u, PITCH_FRAMES"
  audio_dmg_length_clock
  "        else if (previous_dac == 0u && m->apu_wave.timer != 0u &&"
  "        else if (0 && m->apu_wave.timer != 0u &&")

add_library(gabbaboy_core_alloc_probe OBJECT "${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c")
target_include_directories(gabbaboy_core_alloc_probe PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(gabbaboy_core_alloc_probe PRIVATE c_std_17)
target_compile_definitions(gabbaboy_core_alloc_probe PRIVATE
  malloc=gbb_test_malloc calloc=gbb_test_calloc
  realloc=gbb_test_realloc free=gbb_test_free)
set_target_properties(gabbaboy_core_alloc_probe PROPERTIES C_EXTENSIONS OFF)
add_executable(test_audio_no_alloc test_audio_no_alloc.c
  $<TARGET_OBJECTS:gabbaboy_core_alloc_probe>)
target_include_directories(test_audio_no_alloc PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_audio_no_alloc PRIVATE c_std_17)
set_target_properties(test_audio_no_alloc PROPERTIES C_EXTENSIONS OFF)
add_test(NAME audio_no_alloc COMMAND test_audio_no_alloc)

add_executable(test_apu test_apu.c)
target_link_libraries(test_apu PRIVATE GabbaBoy::core)
target_compile_features(test_apu PRIVATE c_std_17)
set_target_properties(test_apu PROPERTIES C_EXTENSIONS OFF)
foreach(case pulse mixer sequencer timeline wave noise envelope sweep power)
  add_test(NAME apu_${case} COMMAND test_apu apu_${case})
endforeach()

# Phase 14 plans 14-01/14-03: CGB guests sample digital PCM and CH3 fetch state through the timed bus path.
add_executable(test_cgb_apu test_cgb_apu.c)
target_link_libraries(test_cgb_apu PRIVATE GabbaBoy::core)
target_compile_features(test_cgb_apu PRIVATE c_std_17)
set_target_properties(test_cgb_apu PROPERTIES C_EXTENSIONS OFF)
add_test(NAME cgb_apu_wave_latch COMMAND test_cgb_apu cgb_apu_wave_latch)
add_test(NAME cgb_apu_wave_fetch COMMAND test_cgb_apu cgb_apu_wave_fetch)
add_test(NAME cgb_apu_power COMMAND test_cgb_apu cgb_apu_power)
add_test(NAME cgb_apu_off_writes COMMAND test_cgb_apu cgb_apu_off_writes)
add_test(NAME cgb_apu_wave_access COMMAND test_cgb_apu cgb_apu_wave_access)
add_test(NAME cgb_apu_div_stop COMMAND test_cgb_apu cgb_apu_div_stop)
add_test(NAME cgb_apu_transition_controls COMMAND test_cgb_apu cgb_apu_transition_controls)
add_test(NAME cgb_apu_trigger_length_sweep COMMAND test_cgb_apu cgb_apu_trigger_length_sweep)
add_test(NAME cgb_apu_output_pressure COMMAND test_cgb_apu cgb_apu_output_pressure)
add_test(NAME cgb_pcm_tracer COMMAND test_cgb_apu cgb_pcm_tracer)
foreach(case channels power_dac readonly host_invariance controls)
  add_test(NAME cgb_pcm_${case} COMMAND test_cgb_apu cgb_pcm_${case})
endforeach()

# Phase 14 plan 14-04: deterministic bounded hostile APU inputs use the same offline fuzz adapter.
add_executable(test_cgb_apu_hostile test_cgb_apu.c fuzz_core.c)
target_link_libraries(test_cgb_apu_hostile PRIVATE GabbaBoy::core)
target_compile_features(test_cgb_apu_hostile PRIVATE c_std_17)
target_compile_definitions(test_cgb_apu_hostile PRIVATE
  GBB_FUZZ_STANDALONE_TEST=1 GBB_CGB_APU_HOSTILE_TEST=1)
set_target_properties(test_cgb_apu_hostile PROPERTIES C_EXTENSIONS OFF)
add_test(NAME cgb_apu_hostile_seeds
  COMMAND test_cgb_apu_hostile cgb_apu_hostile_seeds)

# Compile-time-only mutant core: production instances have no runtime mutation selector or state.
add_library(gabbaboy_core_cgb_pcm_nibble_mutant STATIC ${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c)
target_include_directories(gabbaboy_core_cgb_pcm_nibble_mutant PUBLIC "${PROJECT_SOURCE_DIR}/include")
target_compile_features(gabbaboy_core_cgb_pcm_nibble_mutant PRIVATE c_std_17)
target_compile_definitions(gabbaboy_core_cgb_pcm_nibble_mutant PRIVATE GBB_TEST_CGB_PCM_SWAP_NIBBLES=1)
set_target_properties(gabbaboy_core_cgb_pcm_nibble_mutant PROPERTIES C_EXTENSIONS OFF)
add_executable(test_cgb_apu_nibble_mutant test_cgb_apu.c)
target_link_libraries(test_cgb_apu_nibble_mutant PRIVATE gabbaboy_core_cgb_pcm_nibble_mutant)
target_compile_features(test_cgb_apu_nibble_mutant PRIVATE c_std_17)
target_compile_definitions(test_cgb_apu_nibble_mutant PRIVATE GBB_CGB_APU_CONTROL_MUTANT=1)
set_target_properties(test_cgb_apu_nibble_mutant PROPERTIES C_EXTENSIONS OFF)
add_test(NAME cgb_pcm_tracer_control COMMAND test_cgb_apu_nibble_mutant cgb_pcm_tracer_control)

# Negative controls are separate compile-time cores: no production runtime selector or API.
foreach(kind routing writable)
  add_library(gabbaboy_core_cgb_pcm_${kind}_mutant STATIC ${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c)
  target_include_directories(gabbaboy_core_cgb_pcm_${kind}_mutant PUBLIC "${PROJECT_SOURCE_DIR}/include")
  target_compile_features(gabbaboy_core_cgb_pcm_${kind}_mutant PRIVATE c_std_17)
  set_target_properties(gabbaboy_core_cgb_pcm_${kind}_mutant PROPERTIES C_EXTENSIONS OFF)
  add_executable(test_cgb_apu_${kind}_mutant test_cgb_apu.c)
  target_link_libraries(test_cgb_apu_${kind}_mutant PRIVATE gabbaboy_core_cgb_pcm_${kind}_mutant)
  target_compile_features(test_cgb_apu_${kind}_mutant PRIVATE c_std_17)
  set_target_properties(test_cgb_apu_${kind}_mutant PROPERTIES C_EXTENSIONS OFF)
endforeach()
target_compile_definitions(gabbaboy_core_cgb_pcm_routing_mutant PRIVATE GBB_TEST_CGB_PCM_ROUTING_COUPLED=1)
target_compile_definitions(test_cgb_apu_routing_mutant PRIVATE GBB_CGB_APU_CONTROL_MUTANT=2)
add_test(NAME cgb_pcm_routing_control COMMAND test_cgb_apu_routing_mutant cgb_pcm_controls)
target_compile_definitions(gabbaboy_core_cgb_pcm_writable_mutant PRIVATE GBB_TEST_CGB_PCM_WRITABLE=1)
target_compile_definitions(test_cgb_apu_writable_mutant PRIVATE GBB_CGB_APU_CONTROL_MUTANT=3)
add_test(NAME cgb_pcm_writable_control COMMAND test_cgb_apu_writable_mutant cgb_pcm_controls)

add_library(gabbaboy_core_cgb_apu_direct_ram_mutant STATIC ${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c)
target_include_directories(gabbaboy_core_cgb_apu_direct_ram_mutant PUBLIC "${PROJECT_SOURCE_DIR}/include")
target_compile_features(gabbaboy_core_cgb_apu_direct_ram_mutant PRIVATE c_std_17)
target_compile_definitions(gabbaboy_core_cgb_apu_direct_ram_mutant PRIVATE GBB_TEST_CGB_APU_DIRECT_RAM=1)
set_target_properties(gabbaboy_core_cgb_apu_direct_ram_mutant PROPERTIES C_EXTENSIONS OFF)
add_executable(test_cgb_apu_direct_ram_mutant test_cgb_apu.c)
target_link_libraries(test_cgb_apu_direct_ram_mutant PRIVATE gabbaboy_core_cgb_apu_direct_ram_mutant)
target_compile_features(test_cgb_apu_direct_ram_mutant PRIVATE c_std_17)
target_compile_definitions(test_cgb_apu_direct_ram_mutant PRIVATE GBB_CGB_APU_CONTROL_MUTANT=4)
set_target_properties(test_cgb_apu_direct_ram_mutant PROPERTIES C_EXTENSIONS OFF)
add_test(NAME cgb_apu_wave_direct_ram_control COMMAND test_cgb_apu_direct_ram_mutant cgb_apu_wave_direct_ram_control)

add_executable(test_serial test_serial.c)
target_link_libraries(test_serial PRIVATE GabbaBoy::core)
target_compile_features(test_serial PRIVATE c_std_17)
set_target_properties(test_serial PROPERTIES C_EXTENSIONS OFF)
foreach(case internal_disconnected external_pending unqualified_overlap)
  add_test(NAME serial_${case} COMMAND test_serial ${case})
endforeach()

add_executable(test_cpu test_cpu.c)
target_link_libraries(test_cpu PRIVATE GabbaBoy::core)
target_compile_features(test_cpu PRIVATE c_std_17)
set_target_properties(test_cpu PROPERTIES C_EXTENSIONS OFF)
foreach(case call_stack return_phases conditional_budget base_matrix base_semantic_tracer base_conditional_paths base_arithmetic_edges base_address_effects illegal_lockup flags_edges timed_access address_wrap stack_wrap cb_wram cb_budget cb_matrix cb_flags_edges cb_timed_access)
  add_test(NAME cpu_${case} COMMAND test_cpu ${case})
endforeach()

add_executable(test_control test_control.c)
target_link_libraries(test_control PRIVATE GabbaBoy::core)
target_compile_features(test_control PRIVATE c_std_17)
set_target_properties(test_control PROPERTIES C_EXTENSIONS OFF)
add_test(NAME interrupt_entry COMMAND test_control interrupt_entry)
add_test(NAME interrupt_budget COMMAND test_control interrupt_budget)
foreach(case interrupt_ei_delay interrupt_ei_chain interrupt_diagnostic_order interrupt_priority halt_idle halt_timer_partition halt_bug stop_wait reset_profile reset_header_flags reset_lockup)
  add_test(NAME ${case} COMMAND test_control ${case})
endforeach()

add_executable(test_events test_events.c)
target_link_libraries(test_events PRIVATE GabbaBoy::core)
target_compile_features(test_events PRIVATE c_std_17)
set_target_properties(test_events PROPERTIES C_EXTENSIONS OFF)
foreach(case event_stop_wake event_boundary event_queue_order event_queue_atomic event_queue_failure_precedence event_partition
             event_deadline_inside event_external_serial_edges event_time_overflow run_output_capacity)
  add_test(NAME ${case} COMMAND test_events ${case})
endforeach()

add_executable(test_joypad test_joypad.c)
target_link_libraries(test_joypad PRIVATE GabbaBoy::core)
target_compile_features(test_joypad PRIVATE c_std_17)
set_target_properties(test_joypad PROPERTIES C_EXTENSIONS OFF)
foreach(case joypad_selection joypad_queue_atomic joypad_equal_time joypad_partition joypad_interrupt)
  add_test(NAME ${case} COMMAND test_joypad ${case})
endforeach()

add_executable(test_loader test_loader.c)
target_link_libraries(test_loader PRIVATE GabbaBoy::core)
target_compile_features(test_loader PRIVATE c_std_17)
set_target_properties(test_loader PROPERTIES C_EXTENSIONS OFF)
foreach(case truncated oversized invalid_header unsupported_cartridge unsupported_rom_size unsupported_declared_size unsupported_ram_size length_mismatch excess_actual null_arguments non_destructive mbc1_matrix mbc1m_variant)
  add_test(NAME loader_${case} COMMAND test_loader ${case} ${PROJECT_SOURCE_DIR}/fixtures/tracer/tracer.gb)
endforeach()

add_executable(test_loader_fuzz test_loader_fuzz.c)
target_link_libraries(test_loader_fuzz PRIVATE GabbaBoy::core)
target_compile_features(test_loader_fuzz PRIVATE c_std_17)
set_target_properties(test_loader_fuzz PROPERTIES C_EXTENSIONS OFF)
add_test(NAME loader_boundary_fuzz
  COMMAND test_loader_fuzz ${PROJECT_SOURCE_DIR}/fixtures/tracer/tracer.gb)
add_test(NAME cgb_loader_fuzz_parity
  COMMAND test_loader_fuzz ${PROJECT_SOURCE_DIR}/fixtures/tracer/tracer.gb cgb_loader_fuzz_parity)

add_executable(test_fuzz_core test_fuzz_core.c fuzz_core.c)
target_link_libraries(test_fuzz_core PRIVATE GabbaBoy::core)
target_compile_features(test_fuzz_core PRIVATE c_std_17)
target_compile_definitions(test_fuzz_core PRIVATE GBB_FUZZ_STANDALONE_TEST=1)
set_target_properties(test_fuzz_core PROPERTIES C_EXTENSIONS OFF)
add_test(NAME fuzz_core_regressions COMMAND test_fuzz_core)
add_executable(test_state_fuzz fuzz_core.c)
target_link_libraries(test_state_fuzz PRIVATE GabbaBoy::core)
target_compile_features(test_state_fuzz PRIVATE c_std_17)
target_compile_definitions(test_state_fuzz PRIVATE
  GBB_FUZZ_STANDALONE_TEST=1 GBB_STATE_FUZZ_STANDALONE_MAIN=1)
set_target_properties(test_state_fuzz PROPERTIES C_EXTENSIONS OFF)
add_test(NAME state_load_fuzz COMMAND test_state_fuzz)
set_tests_properties(state_load_fuzz PROPERTIES TIMEOUT 60)
add_test(NAME cgb_fuzz_io_regressions COMMAND test_fuzz_core cgb)
add_test(NAME cgb_fuzz_profile_select COMMAND test_fuzz_core cgb_profile_select)
add_test(NAME cgb_fuzz_palette_regressions COMMAND test_fuzz_core cgb_palette)
add_test(NAME cgb_fuzz_speed_regressions COMMAND test_fuzz_core cgb_speed)
set_tests_properties(cgb_fuzz_speed_regressions PROPERTIES TIMEOUT 60)
# Plan 15.1-03: DMG scenario 3 holds RIGHT, retires STOP through the explicit STOP_WAKE seam event and
# must show post-wake guest progress without any KEY1 access. The mutation controls reject a wrong route,
# a missing held observation, a missing wake observation, a profile twin, and empty or truncated input,
# each with its own named diagnostic inside the harness bounds. This does not model physical button wake.
add_test(NAME cgb_fuzz_dmg_held COMMAND test_fuzz_core cgb_speed_dmg_held)
add_test(NAME cgb_fuzz_dmg_held_mutation_controls COMMAND test_fuzz_core cgb_speed_dmg_held_mutation_controls)
set_tests_properties(cgb_fuzz_dmg_held cgb_fuzz_dmg_held_mutation_controls PROPERTIES TIMEOUT 60)
set_tests_properties(cgb_fuzz_dmg_held PROPERTIES PASS_REGULAR_EXPRESSION "ok 1 - cgb_speed_dmg_held")
set_tests_properties(cgb_fuzz_dmg_held_mutation_controls PROPERTIES
  PASS_REGULAR_EXPRESSION "ok 1 - cgb_speed_dmg_held_mutation_controls")

# Invert only the speed harness's guest KEY1 consistency oracle. The speed seed must make it fail,
# while an existing CGB seed that never selects cgb_speed stays quiet in the same executable.
add_executable(test_fuzz_core_speed_oracle_mutant test_fuzz_core.c fuzz_core.c)
target_link_libraries(test_fuzz_core_speed_oracle_mutant PRIVATE GabbaBoy::core)
target_compile_features(test_fuzz_core_speed_oracle_mutant PRIVATE c_std_17)
target_compile_definitions(test_fuzz_core_speed_oracle_mutant PRIVATE
  GBB_FUZZ_STANDALONE_TEST=1 GBB_FUZZ_SPEED_ORACLE_INVERTED=1)
set_target_properties(test_fuzz_core_speed_oracle_mutant PROPERTIES C_EXTENSIONS OFF)
add_test(NAME cgb_fuzz_speed_oracle_mutant
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_fuzz_core_speed_oracle_mutant>;cgb_speed"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=KEY1 consistency oracle inverted"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
add_test(NAME cgb_fuzz_speed_oracle_mutant_control
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_fuzz_core_speed_oracle_mutant>;cgb"
    -DGBB_EXPECT_CODE=0
    "-DGBB_EXPECT_REGEX=.*"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(cgb_fuzz_speed_oracle_mutant PROPERTIES ENVIRONMENT "ASAN_OPTIONS=detect_leaks=0")

if(CMAKE_C_COMPILER_ID MATCHES "Clang")
  include(CheckCSourceCompiles)
  set(_gbb_saved_required_flags "${CMAKE_REQUIRED_FLAGS}")
  set(CMAKE_REQUIRED_FLAGS "${CMAKE_REQUIRED_FLAGS} -fsanitize=fuzzer,address,undefined")
  check_c_source_compiles(
    "#include <stdint.h>\n#include <stddef.h>\nint LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) { (void)data; (void)size; return 0; }"
    GBB_HAS_CLANG_LIBFUZZER_RUNTIME)
  set(CMAKE_REQUIRED_FLAGS "${_gbb_saved_required_flags}")
  unset(_gbb_saved_required_flags)
  if(GBB_HAS_CLANG_LIBFUZZER_RUNTIME)
    add_executable(fuzz_core fuzz_core.c ${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c)
    target_include_directories(fuzz_core PRIVATE ${PROJECT_SOURCE_DIR}/include)
    target_compile_features(fuzz_core PRIVATE c_std_17)
    target_compile_options(fuzz_core PRIVATE -fsanitize=fuzzer,address,undefined -fno-omit-frame-pointer)
    target_link_options(fuzz_core PRIVATE -fsanitize=fuzzer,address,undefined)
    set_target_properties(fuzz_core PROPERTIES C_EXTENSIONS OFF)
    message(STATUS "Bounded compiler-integrated libFuzzer target enabled")
  else()
    message(STATUS "Matching Clang libFuzzer runtime unavailable; deterministic sanitizer regressions remain enabled")
  endif()
endif()

add_executable(test_tracer test_tracer.c)
target_link_libraries(test_tracer PRIVATE GabbaBoy::core)
target_compile_features(test_tracer PRIVATE c_std_17)
set_target_properties(test_tracer PROPERTIES C_EXTENSIONS OFF)
foreach(case success failure unsupported timeout trace)
  add_test(NAME tracer_${case} COMMAND test_tracer ${case} ${PROJECT_SOURCE_DIR}/fixtures/tracer/tracer.gb)
endforeach()
foreach(case frame_composition_tracer joypad_gameplay_tracer)
  add_test(NAME ${case} COMMAND test_tracer ${case} ${PROJECT_SOURCE_DIR}/fixtures/visible-demo/demo.gb)
endforeach()

add_executable(test_ppu test_ppu.c)
target_link_libraries(test_ppu PRIVATE GabbaBoy::core)
target_compile_features(test_ppu PRIVATE c_std_17)
set_target_properties(test_ppu PROPERTIES C_EXTENSIONS OFF)
foreach(case ppu_fetch_tracer ppu_fetch_fifo ppu_fetch_isolation ppu_fetch_lifecycle
             ppu_fetch_map ppu_fetch_planes ppu_fetch_registers ppu_fetch_palette
             ppu_fetch_window ppu_fetch_startup ppu_fetch_partition
             ppu_window_restart ppu_window_object
             ppu_object_tracer ppu_object_progress ppu_output_160 ppu_object_latch_controls
             ppu_object_composition ppu_object_composition_controls
             ppu_object_palette ppu_object_palette_controls
             frame_composition_bg frame_composition_window frame_composition_sprites frame_composition_priority
             ppu_timing_modes ppu_shared_boundary ppu_stall_cadence
             ppu_timing_stat ppu_timing_lcd ppu_timing_fetch
             ppu_timing_partition frame_copy_failures frame_generation_lifecycle)
  add_test(NAME ${case} COMMAND test_ppu ${case})
endforeach()
set_tests_properties(ppu_fetch_tracer ppu_fetch_fifo ppu_fetch_isolation ppu_fetch_lifecycle
                     ppu_fetch_map ppu_fetch_planes ppu_fetch_registers
                     ppu_fetch_palette ppu_fetch_window ppu_fetch_startup ppu_fetch_partition
                     ppu_window_restart ppu_window_object
                     ppu_object_tracer ppu_object_progress ppu_output_160 ppu_object_latch_controls
                     ppu_object_composition ppu_object_composition_controls
                     ppu_object_palette ppu_object_palette_controls
  PROPERTIES TIMEOUT 60)
add_test(NAME ppu_fetch_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-fetch-controls --ppu-runner "$<TARGET_FILE:test_ppu>")
set_tests_properties(ppu_fetch_controls PROPERTIES TIMEOUT 60 LABELS "ppu;fixture-controls")
add_test(NAME ppu_protocol_admission_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py" --self-test-admission)
set_tests_properties(ppu_protocol_admission_controls PROPERTIES TIMEOUT 60 LABELS "ppu;fixture-controls")
add_test(NAME ppu_protocol_packaging_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-packaging --build-dir "${PROJECT_BINARY_DIR}")
set_tests_properties(ppu_protocol_packaging_controls PROPERTIES TIMEOUT 60 LABELS "ppu;fixture-controls")
add_test(NAME ppu_protocol_offline_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-offline --planning-revision "${GBB_PUBLISHED_PLANNING_REV}")
add_test(NAME ppu_protocol_offline_build_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-offline-build)
add_test(NAME ppu_protocol_boundary_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-boundaries --planning-revision "${GBB_PUBLISHED_PLANNING_REV}")
set_tests_properties(ppu_protocol_offline_controls ppu_protocol_offline_build_controls
                     ppu_protocol_boundary_controls
  PROPERTIES TIMEOUT 60 LABELS "ppu;fixture-controls")
# Each offline stage gets the CTest worker pool alone and keeps the existing
# 60-second cap: test-enabled configure, build-only configure/runner build.
set_tests_properties(ppu_protocol_offline_controls ppu_protocol_offline_build_controls
  PROPERTIES RUN_SERIAL TRUE)
add_test(NAME ppu_fixed_inventory
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --check-inventory --candidate-root "${PROJECT_SOURCE_DIR}")
set_tests_properties(ppu_fixed_inventory PROPERTIES TIMEOUT 30 LABELS "ppu;fixture-controls")

# Build-only bounded runner: the external Mooneye corpus is invoked explicitly by its
# evidence workflow and is intentionally not registered as an ordinary CTest.
add_executable(test_ppu_corpus test_ppu_corpus.c)
target_link_libraries(test_ppu_corpus PRIVATE GabbaBoy::core)
target_compile_features(test_ppu_corpus PRIVATE c_std_17)
set_target_properties(test_ppu_corpus PROPERTIES C_EXTENSIONS OFF)
add_test(NAME ppu_protocol_runner_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-runner-tracer --runner "$<TARGET_FILE:test_ppu_corpus>")
add_test(NAME ppu_protocol_outcome_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-outcomes --runner "$<TARGET_FILE:test_ppu_corpus>")
add_test(NAME ppu_protocol_parser_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-protocol --protocol-scope parser)
add_test(NAME ppu_protocol_report_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-protocol --protocol-scope report)
add_test(NAME ppu_protocol_evidence_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-evidence --candidate-root "${PROJECT_SOURCE_DIR}"
          --planning-revision "${GBB_PUBLISHED_PLANNING_REV}")
add_test(NAME ppu_protocol_baseline_evidence_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-baseline-evidence --planning-revision "${GBB_PUBLISHED_PLANNING_REV}")
add_test(NAME ppu_owned_pixel_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-owned-controls --owned-scope pixel --ppu-runner "$<TARGET_FILE:test_ppu>")
add_test(NAME ppu_owned_boundary_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-owned-controls --owned-scope boundary --ppu-runner "$<TARGET_FILE:test_ppu>")
add_test(NAME ppu_shared_boundary_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-owned-controls --owned-scope shared-boundary --ppu-runner "$<TARGET_FILE:test_ppu>")
add_test(NAME ppu_stall_cadence_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-owned-controls --owned-scope cadence --ppu-runner "$<TARGET_FILE:test_ppu>")
set_tests_properties(ppu_protocol_runner_controls ppu_protocol_outcome_controls
                     ppu_protocol_parser_controls ppu_protocol_report_controls
                     ppu_protocol_evidence_controls ppu_protocol_baseline_evidence_controls
                     ppu_owned_pixel_controls ppu_owned_boundary_controls
                     ppu_shared_boundary_controls ppu_stall_cadence_controls
  PROPERTIES TIMEOUT 60 LABELS "ppu;fixture-controls")
set_tests_properties(ppu_protocol_offline_controls
                     ppu_protocol_boundary_controls
                     ppu_protocol_evidence_controls ppu_protocol_baseline_evidence_controls
  PROPERTIES LABELS "ppu;fixture-controls;planning")

add_executable(test_dma test_dma.c)
target_link_libraries(test_dma PRIVATE GabbaBoy::core)
target_compile_features(test_dma PRIVATE c_std_17)
set_target_properties(test_dma PROPERTIES C_EXTENSIONS OFF)
foreach(case dma_progress dma_start dma_restart dma_register_readback dma_source_mapping dmg_dma_cart_ram_source dmg_dma_rom_source dmg_dma_source_bounds dma_hram dma_interrupt_stack dma_partition
             dma_vram_lock dma_oam_lock dma_contention dma_ppu_overlap dma_oam_entry39 dma_oam_entry39_reset
             dma_active_mode_matrix dma_ppu_cpu_collision dma_ppu_word_boundaries
             dma_ppu_shifted_boundary dma_ppu_shifted_boundary_controls)
  add_test(NAME ${case} COMMAND test_dma ${case})
endforeach()

# Shared OAM DMA source-map negative control (D-355): a configure-time copy of the core whose shared
# cartridge read is replaced by $FF. It must fail the first ROM-source REQUIRE in dma_source_mapping
# and still pass dma_progress, whose source page is $C0. The anchor must occur exactly once.
set(GBB_DMA_SOURCE_CORE ${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${GBB_DMA_SOURCE_CORE})
file(READ ${GBB_DMA_SOURCE_CORE} gbb_dma_source_core_text)
set(GBB_DMA_SOURCE_ANCHOR "    if (address < 0x8000u || (address >= 0xA000u && address <= 0xBFFFu)) {\n        return cart_read(m, address);")
set(GBB_DMA_SOURCE_REPLACEMENT "    if (address < 0x8000u || (address >= 0xA000u && address <= 0xBFFFu)) {\n        return 0xFFu;")
string(FIND "${gbb_dma_source_core_text}" "${GBB_DMA_SOURCE_ANCHOR}" gbb_dma_source_first)
string(FIND "${gbb_dma_source_core_text}" "${GBB_DMA_SOURCE_ANCHOR}" gbb_dma_source_last REVERSE)
if(gbb_dma_source_first EQUAL -1 OR NOT gbb_dma_source_first EQUAL gbb_dma_source_last)
  message(FATAL_ERROR "dma source mutant anchor must occur exactly once in "
    "${GBB_DMA_SOURCE_CORE} (first=${gbb_dma_source_first} last=${gbb_dma_source_last})")
endif()
string(REPLACE "${GBB_DMA_SOURCE_ANCHOR}" "${GBB_DMA_SOURCE_REPLACEMENT}"
       gbb_dma_source_text "${gbb_dma_source_core_text}")
file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_dma_source_mutant.c "${gbb_dma_source_text}")
add_library(gabbaboy_core_dma_source_mutant STATIC
            ${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_dma_source_mutant.c)
target_include_directories(gabbaboy_core_dma_source_mutant PUBLIC ${PROJECT_SOURCE_DIR}/include)
target_compile_features(gabbaboy_core_dma_source_mutant PUBLIC c_std_17)
set_target_properties(gabbaboy_core_dma_source_mutant PROPERTIES C_EXTENSIONS OFF)
target_compile_definitions(gabbaboy_core_dma_source_mutant PRIVATE
  GBB_BUILD_REVISION="dma-source-mutant" GBB_BUILD_QUALIFIED=0)
add_executable(test_dma_mutant test_dma.c)
target_link_libraries(test_dma_mutant PRIVATE gabbaboy_core_dma_source_mutant)
target_compile_features(test_dma_mutant PRIVATE c_std_17)
set_target_properties(test_dma_mutant PROPERTIES C_EXTENSIONS OFF)
add_test(NAME dmg_dma_source_legacy_mutant
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_dma_mutant>;dma_source_mapping"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=assertion at line [0-9]+: events.1..value == 16u"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
# This negative control is expected to fail its assertion and return before freeing the instance,
# so a sanitizer leak at exit would replace the assertion output the regex checks.
set_tests_properties(dmg_dma_source_legacy_mutant PROPERTIES ENVIRONMENT "ASAN_OPTIONS=detect_leaks=0")
add_test(NAME dmg_dma_source_legacy_control
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_dma_mutant>;dma_progress"
    -DGBB_EXPECT_CODE=0
    "-DGBB_EXPECT_REGEX=.*"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)

add_test(NAME tracer_smoke COMMAND gabbaboy-runner ${PROJECT_SOURCE_DIR}/fixtures/tracer/tracer.gb)
add_test(NAME fixture_digest
  COMMAND ${CMAKE_COMMAND}
    -DROM=${PROJECT_SOURCE_DIR}/fixtures/tracer/tracer.gb
    -DMANIFEST=${PROJECT_SOURCE_DIR}/fixtures/tracer/manifest.json
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyFixture.cmake)
add_test(NAME visible_fixture_digest
  COMMAND ${CMAKE_COMMAND}
    -DROM=${PROJECT_SOURCE_DIR}/fixtures/visible-demo/demo.gb
    -DMANIFEST=${PROJECT_SOURCE_DIR}/fixtures/visible-demo/manifest.json
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyFixture.cmake)
add_test(NAME mbc1_continuation_fixture_digest
  COMMAND ${CMAKE_COMMAND}
    -DROM=${PROJECT_SOURCE_DIR}/fixtures/mbc1-continuation/continuation.gb
    -DMANIFEST=${PROJECT_SOURCE_DIR}/fixtures/mbc1-continuation/manifest.json
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyFixture.cmake)
add_test(NAME mbc3_rtc_continuation_fixture_digest
  COMMAND ${CMAKE_COMMAND}
    -DROM=${PROJECT_SOURCE_DIR}/fixtures/mbc3-rtc-continuation/continuation.gb
    -DMANIFEST=${PROJECT_SOURCE_DIR}/fixtures/mbc3-rtc-continuation/manifest.json
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyFixture.cmake)
add_test(NAME mbc2_continuation_fixture_digest
  COMMAND ${CMAKE_COMMAND}
    -DROM=${PROJECT_SOURCE_DIR}/fixtures/mbc2-continuation/continuation.gb
    -DMANIFEST=${PROJECT_SOURCE_DIR}/fixtures/mbc2-continuation/manifest.json
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyFixture.cmake)
add_test(NAME mbc5_continuation_fixture_digest
  COMMAND ${CMAKE_COMMAND}
    -DROM=${PROJECT_SOURCE_DIR}/fixtures/mbc5-continuation/continuation.gb
    -DMANIFEST=${PROJECT_SOURCE_DIR}/fixtures/mbc5-continuation/manifest.json
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyFixture.cmake)
# Core-level continuation of the original timer/MBC2/MBC5 guests across fresh instances (D-24).
add_executable(test_continuation_guests test_continuation_guests.c)
target_link_libraries(test_continuation_guests PRIVATE GabbaBoy::core)
target_compile_features(test_continuation_guests PRIVATE c_std_17)
set_target_properties(test_continuation_guests PROPERTIES C_EXTENSIONS OFF)
foreach(guest mbc3_rtc:mbc3-rtc mbc3_rtc_halted:mbc3-rtc mbc3_rtc_carry:mbc3-rtc mbc2:mbc2 mbc5:mbc5)
  string(REPLACE ":" ";" guest_parts "${guest}")
  list(GET guest_parts 0 guest_case)
  list(GET guest_parts 1 guest_dir)
  add_test(NAME continuation_guest_${guest_case}
    COMMAND test_continuation_guests continuation_guest_${guest_case}
      ${PROJECT_SOURCE_DIR}/fixtures/${guest_dir}-continuation/continuation.gb)
endforeach()
add_test(NAME mbc5_banking_fixture_digest
  COMMAND ${CMAKE_COMMAND}
    -DROM=${PROJECT_SOURCE_DIR}/fixtures/mbc5-banking/banking.gb
    -DMANIFEST=${PROJECT_SOURCE_DIR}/fixtures/mbc5-banking/manifest.json
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyFixture.cmake)
# MagenTests mbc_oob_sram screen oracle (D-05). Public API only; repository fixtures, never installed.
set(GBB_MAGENTESTS_DIR "${PROJECT_SOURCE_DIR}/fixtures/magentests")
add_executable(test_magentests test_magentests.c)
target_link_libraries(test_magentests PRIVATE gabbaboy_accept)
target_compile_features(test_magentests PRIVATE c_std_17)
set_target_properties(test_magentests PROPERTIES C_EXTENSIONS OFF)
add_test(NAME magentests_fixture_digest
  COMMAND ${CMAKE_COMMAND}
    -DMANIFEST=${GBB_MAGENTESTS_DIR}/manifest.json
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyFixtureManifest.cmake)
add_test(NAME magentests_manifest_self_check
  COMMAND bash ${PROJECT_SOURCE_DIR}/tests/scripts/reproduce-magentests.sh --self-check)
add_test(NAME magentests_repro_self_test
  COMMAND bash ${PROJECT_SOURCE_DIR}/tests/scripts/reproduce-magentests.sh --self-test)
add_test(NAME magentests_oob_sram_mbc3
  COMMAND test_magentests magentests_oob_sram_mbc3 ${GBB_MAGENTESTS_DIR}/mbc_oob_sram_mbc3.gbc)
add_test(NAME magentests_oob_sram_mbc1
  COMMAND test_magentests magentests_oob_sram_mbc1 ${GBB_MAGENTESTS_DIR}/mbc_oob_sram_mbc1.gbc)
add_test(NAME magentests_oob_sram_mbc5
  COMMAND test_magentests magentests_oob_sram_mbc5 ${GBB_MAGENTESTS_DIR}/mbc_oob_sram_mbc5.gbc)
add_test(NAME magentests_cgb_ppu_disabled_state
  COMMAND test_magentests magentests_cgb_ppu_disabled_state ${GBB_MAGENTESTS_DIR}/ppu_disabled_state.gbc)
add_test(NAME magentests_cgb_ppu_disabled_state_compat
  COMMAND test_magentests magentests_cgb_ppu_disabled_state_compat ${GBB_MAGENTESTS_DIR}/ppu_disabled_state.gbc)
add_test(NAME magentests_cgb_oam_internal_priority
  COMMAND test_magentests magentests_cgb_oam_internal_priority ${GBB_MAGENTESTS_DIR}/oam_internal_priority.gbc)
add_test(NAME magentests_cgb_bg_oam_priority
  COMMAND test_magentests magentests_cgb_bg_oam_priority ${GBB_MAGENTESTS_DIR}/bg_oam_priority.gbc)
add_test(NAME magentests_oob_sram_negative_control
  COMMAND test_magentests magentests_oob_sram_negative_control
    ${GBB_MAGENTESTS_DIR}/mbc_oob_sram_mbc1.gbc
    ${GBB_MAGENTESTS_DIR}/mbc_oob_sram_mbc3.gbc
    ${GBB_MAGENTESTS_DIR}/mbc_oob_sram_mbc5.gbc)
# Phase 13 D-17/D-19/D-21/D-22: source-derived Magen HDMA guest evidence and
# runtime-mask controls. This in-tree target includes the P13 mutant core TU;
# no test core behavior or public API changes are required.
add_executable(test_magentests_hdma test_magentests.c
  ${PROJECT_SOURCE_DIR}/src/accept/sha256.c
  ${PROJECT_SOURCE_DIR}/src/accept/digest.c)
target_include_directories(test_magentests_hdma PRIVATE
  "${PROJECT_SOURCE_DIR}/include" "${PROJECT_SOURCE_DIR}/src/accept")
target_compile_features(test_magentests_hdma PRIVATE c_std_17)
target_compile_definitions(test_magentests_hdma PRIVATE
  GBB_P12_MUTANT_BUILD=1
  "GBB_P13_CORE_SOURCE=\"${GBB_P13_MUTANT_CORE}\""
  GBB_BUILD_REVISION="p13-mutants" GBB_BUILD_QUALIFIED=0)
set_target_properties(test_magentests_hdma PROPERTIES C_EXTENSIONS OFF)
add_test(NAME magentests_hblank_vram_dma
  COMMAND test_magentests_hdma magentests_hblank_vram_dma
    ${GBB_MAGENTESTS_DIR}/hblank_vram_dma.gbc)
add_test(NAME cgb_hdma_magen_controls
  COMMAND test_magentests_hdma cgb_hdma_magen_controls
    ${GBB_MAGENTESTS_DIR}/hblank_vram_dma.gbc)
set_tests_properties(magentests_hblank_vram_dma cgb_hdma_magen_controls PROPERTIES TIMEOUT 60)

# Phase 14 plan 14-07: qualify the pinned SameSuite APU membership on the
# selected CGB-CPU-E model; one suite run emits the per-case receipts.
find_package(Python3 COMPONENTS Interpreter REQUIRED)
# Phase 28 workload: bind the executable to the exact authored ROM generator.
set(GBB_PPU_COST_GENERATOR "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-cost.py")
set(GBB_PPU_COST_HARNESS "${PROJECT_SOURCE_DIR}/tests/measure_ppu.c")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
  "${GBB_PPU_COST_GENERATOR}" "${GBB_PPU_COST_HARNESS}")
execute_process(
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_PPU_COST_GENERATOR}" --generator-sha256
  RESULT_VARIABLE GBB_PPU_COST_GENERATOR_RESULT
  OUTPUT_VARIABLE GBB_PPU_COST_GENERATOR_SHA256
  ERROR_VARIABLE GBB_PPU_COST_GENERATOR_ERROR
  OUTPUT_STRIP_TRAILING_WHITESPACE)
string(LENGTH "${GBB_PPU_COST_GENERATOR_SHA256}" GBB_PPU_COST_GENERATOR_SHA256_LENGTH)
if(NOT GBB_PPU_COST_GENERATOR_RESULT EQUAL 0 OR
   NOT GBB_PPU_COST_GENERATOR_SHA256_LENGTH EQUAL 64 OR
   NOT GBB_PPU_COST_GENERATOR_SHA256 MATCHES "^[0-9a-f]+$")
  message(FATAL_ERROR "Could not bind PPU workload generator digest: ${GBB_PPU_COST_GENERATOR_ERROR}")
endif()
add_executable(measure_ppu measure_ppu.c)
file(SHA256 "${GBB_PPU_COST_HARNESS}" GBB_PPU_COST_HARNESS_SHA256)
target_link_libraries(measure_ppu PRIVATE GabbaBoy::core)
target_compile_features(measure_ppu PRIVATE c_std_17)
target_compile_definitions(measure_ppu PRIVATE
  "GBB_PPU_GENERATOR_SHA256=\"${GBB_PPU_COST_GENERATOR_SHA256}\""
  "GBB_PPU_SOURCE_SHA256=\"${GBB_PPU_COST_HARNESS_SHA256}\"")
set_target_properties(measure_ppu PROPERTIES C_EXTENSIONS OFF)
set(GBB_CGB_APU_DISPOSITIONS_VERIFIER
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-apu-dispositions.py")
add_test(NAME cgb_samesuite_apu_membership
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/test_samesuite_apu_membership.py")
set_tests_properties(cgb_samesuite_apu_membership PROPERTIES TIMEOUT 30
  ENVIRONMENT "GBB_TEST_BUILD_DIR=${PROJECT_BINARY_DIR};GBB_CTEST_COMMAND=${CMAKE_CTEST_COMMAND}")
add_test(NAME cgb_samesuite_apu_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_CGB_APU_DISPOSITIONS_VERIFIER}" --self-test
    --build-dir "${PROJECT_BINARY_DIR}" --ctest-command "${CMAKE_CTEST_COMMAND}")
set_tests_properties(cgb_samesuite_apu_controls PROPERTIES TIMEOUT 30
  PASS_REGULAR_EXPRESSION "cgb-apu-dispositions self-test pass")
add_test(NAME cgb_samesuite_apu_source_eol_controls
  COMMAND "${Python3_EXECUTABLE}" -I
    "${PROJECT_SOURCE_DIR}/tests/scripts/test-cgb-apu-source-eol.py")
set_tests_properties(cgb_samesuite_apu_source_eol_controls PROPERTIES TIMEOUT 30
  PASS_REGULAR_EXPRESSION "cgb-apu-source-eol controls pass pinned=2 checkout=lf autocrlf-negative=crlf")
add_executable(test_samesuite_apu test_samesuite_apu.c)
target_sources(test_samesuite_apu PRIVATE "${PROJECT_SOURCE_DIR}/src/accept/sha256.c")
target_include_directories(test_samesuite_apu PRIVATE "${PROJECT_SOURCE_DIR}/src/accept")
target_link_libraries(test_samesuite_apu PRIVATE GabbaBoy::core)
target_compile_features(test_samesuite_apu PRIVATE c_std_17)
set_target_properties(test_samesuite_apu PROPERTIES C_EXTENSIONS OFF)
add_test(NAME cgb_samesuite_apu_tracer
  COMMAND test_samesuite_apu --tracer
    "${PROJECT_SOURCE_DIR}/fixtures/samesuite/apu/channel_3/channel_3_first_sample.gb")
add_test(NAME cgb_samesuite_apu_tracer_controls
  COMMAND test_samesuite_apu --controls
    "${PROJECT_SOURCE_DIR}/fixtures/samesuite/apu/channel_3/channel_3_first_sample.gb")
file(READ "${PROJECT_SOURCE_DIR}/fixtures/samesuite/manifest.json" GBB_SAMESUITE_MANIFEST_JSON)
file(READ "${PROJECT_SOURCE_DIR}/tests/external/cgb-apu-dispositions.json"
  GBB_SAMESUITE_APU_DISPOSITIONS_JSON)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
  "${PROJECT_SOURCE_DIR}/fixtures/samesuite/manifest.json"
  "${PROJECT_SOURCE_DIR}/tests/external/cgb-apu-dispositions.json"
  "${PROJECT_SOURCE_DIR}/tests/data/samesuite-apu-current.json")
# The receipt above is frozen evidence; this overlay holds what the current core observes instead.
file(READ "${PROJECT_SOURCE_DIR}/tests/data/samesuite-apu-current.json" GBB_SAMESUITE_APU_CURRENT_JSON)
string(JSON GBB_SAMESUITE_APU_CURRENT_COUNT LENGTH "${GBB_SAMESUITE_APU_CURRENT_JSON}" cases)
set(GBB_SAMESUITE_APU_CURRENT_USED 0)
string(JSON GBB_SAMESUITE_FIXTURE_COUNT LENGTH "${GBB_SAMESUITE_MANIFEST_JSON}" fixtures)
string(JSON GBB_SAMESUITE_APU_DISPOSITION_COUNT LENGTH
  "${GBB_SAMESUITE_APU_DISPOSITIONS_JSON}" cases)
if(NOT GBB_SAMESUITE_APU_DISPOSITION_COUNT EQUAL 70)
  message(FATAL_ERROR "SameSuite APU disposition roster must contain exactly 70 cases")
endif()
file(SHA256 "${PROJECT_SOURCE_DIR}/fixtures/samesuite/manifest.json"
  GBB_SAMESUITE_MANIFEST_SHA256)
file(SHA256 "${PROJECT_SOURCE_DIR}/tests/external/cgb-apu-dispositions.json"
  GBB_SAMESUITE_DISPOSITIONS_SHA256)
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/tests")
set(GBB_SAMESUITE_APU_CASE_HEADER
  "${PROJECT_BINARY_DIR}/tests/samesuite_apu_cases.h")
file(WRITE "${GBB_SAMESUITE_APU_CASE_HEADER}"
  "#define GBB_SAMESUITE_MANIFEST_SHA256 \"${GBB_SAMESUITE_MANIFEST_SHA256}\"\n#define GBB_SAMESUITE_DISPOSITIONS_SHA256 \"${GBB_SAMESUITE_DISPOSITIONS_SHA256}\"\n")
set(GBB_SAMESUITE_APU_CASE_ENTRIES "")
set(GBB_SAMESUITE_APU_CASE_INDEX 0)
if(GBB_SAMESUITE_FIXTURE_COUNT GREATER 0)
  math(EXPR GBB_SAMESUITE_FIXTURE_LAST "${GBB_SAMESUITE_FIXTURE_COUNT} - 1")
  foreach(GBB_SAMESUITE_FIXTURE_INDEX RANGE 0 ${GBB_SAMESUITE_FIXTURE_LAST})
    string(JSON GBB_SAMESUITE_ALIAS GET "${GBB_SAMESUITE_MANIFEST_JSON}"
      fixtures ${GBB_SAMESUITE_FIXTURE_INDEX} alias)
    if(GBB_SAMESUITE_ALIAS MATCHES "^apu/")
      string(JSON GBB_SAMESUITE_FILE GET "${GBB_SAMESUITE_MANIFEST_JSON}"
        fixtures ${GBB_SAMESUITE_FIXTURE_INDEX} file)
      string(JSON GBB_SAMESUITE_ROM_SHA GET "${GBB_SAMESUITE_MANIFEST_JSON}"
        fixtures ${GBB_SAMESUITE_FIXTURE_INDEX} sha256)
      string(JSON GBB_SAMESUITE_SOURCE_PATH GET "${GBB_SAMESUITE_MANIFEST_JSON}"
        fixtures ${GBB_SAMESUITE_FIXTURE_INDEX} source_path)
      string(JSON GBB_SAMESUITE_SOURCE_SHA GET "${GBB_SAMESUITE_MANIFEST_JSON}"
        fixtures ${GBB_SAMESUITE_FIXTURE_INDEX} source_sha256)
      string(JSON GBB_SAMESUITE_RESULT_ADDRESS GET "${GBB_SAMESUITE_MANIFEST_JSON}"
        fixtures ${GBB_SAMESUITE_FIXTURE_INDEX} author_result_start)
      string(JSON GBB_SAMESUITE_RESULT_COUNT LENGTH "${GBB_SAMESUITE_MANIFEST_JSON}"
        fixtures ${GBB_SAMESUITE_FIXTURE_INDEX} author_expected_results)
      if(GBB_SAMESUITE_RESULT_COUNT LESS 1 OR GBB_SAMESUITE_RESULT_COUNT GREATER 144)
        message(FATAL_ERROR "SameSuite APU result count is outside the bounded runner at ${GBB_SAMESUITE_ALIAS}")
      endif()
      math(EXPR GBB_SAMESUITE_RESULT_LAST "${GBB_SAMESUITE_RESULT_COUNT} - 1")
      if(GBB_SAMESUITE_APU_CASE_INDEX GREATER_EQUAL GBB_SAMESUITE_APU_DISPOSITION_COUNT)
        message(FATAL_ERROR "SameSuite APU disposition roster is missing ${GBB_SAMESUITE_ALIAS}")
      endif()
      string(JSON GBB_SAMESUITE_DISPOSITION_ID GET "${GBB_SAMESUITE_APU_DISPOSITIONS_JSON}"
        cases ${GBB_SAMESUITE_APU_CASE_INDEX} id)
      string(JSON GBB_SAMESUITE_DISPOSITION_STATUS GET "${GBB_SAMESUITE_APU_DISPOSITIONS_JSON}"
        cases ${GBB_SAMESUITE_APU_CASE_INDEX} evaluator_disposition status)
      string(JSON GBB_SAMESUITE_DISPOSITION_SIGNATURE GET "${GBB_SAMESUITE_APU_DISPOSITIONS_JSON}"
        cases ${GBB_SAMESUITE_APU_CASE_INDEX} evaluator_disposition signature_sha256)
      string(JSON GBB_SAMESUITE_DISPOSITION_FIXTURE GET "${GBB_SAMESUITE_APU_DISPOSITIONS_JSON}"
        cases ${GBB_SAMESUITE_APU_CASE_INDEX} fixture_path)
      string(JSON GBB_SAMESUITE_DISPOSITION_ROM_SHA GET "${GBB_SAMESUITE_APU_DISPOSITIONS_JSON}"
        cases ${GBB_SAMESUITE_APU_CASE_INDEX} rom_sha256)
      string(JSON GBB_SAMESUITE_DISPOSITION_SOURCE_SHA GET "${GBB_SAMESUITE_APU_DISPOSITIONS_JSON}"
        cases ${GBB_SAMESUITE_APU_CASE_INDEX} source_sha256)
      string(JSON GBB_SAMESUITE_DISPOSITION_RESULT_START GET "${GBB_SAMESUITE_APU_DISPOSITIONS_JSON}"
        cases ${GBB_SAMESUITE_APU_CASE_INDEX} author_expectation result_start)
      string(JSON GBB_SAMESUITE_DISPOSITION_ASSERTION_COUNT GET "${GBB_SAMESUITE_APU_DISPOSITIONS_JSON}"
        cases ${GBB_SAMESUITE_APU_CASE_INDEX} author_expectation assertion_count)
      string(JSON GBB_SAMESUITE_DISPOSITION_ASSERTIONS LENGTH "${GBB_SAMESUITE_APU_DISPOSITIONS_JSON}"
        cases ${GBB_SAMESUITE_APU_CASE_INDEX} author_expectation assertions)
      string(JSON GBB_SAMESUITE_AUTHOR_EXPECTATION GET "${GBB_SAMESUITE_MANIFEST_JSON}"
        fixtures ${GBB_SAMESUITE_FIXTURE_INDEX} author_expectation result)
      if(NOT GBB_SAMESUITE_DISPOSITION_ID STREQUAL "samesuite:${GBB_SAMESUITE_SOURCE_PATH}")
        message(FATAL_ERROR "SameSuite APU disposition order/identity differs at ${GBB_SAMESUITE_ALIAS}")
      endif()
      if(NOT "${GBB_SAMESUITE_DISPOSITION_FIXTURE}" STREQUAL "fixtures/samesuite/${GBB_SAMESUITE_FILE}" OR
         NOT "${GBB_SAMESUITE_DISPOSITION_ROM_SHA}" STREQUAL "${GBB_SAMESUITE_ROM_SHA}" OR
         NOT "${GBB_SAMESUITE_DISPOSITION_SOURCE_SHA}" STREQUAL "${GBB_SAMESUITE_SOURCE_SHA}" OR
         NOT "${GBB_SAMESUITE_DISPOSITION_RESULT_START}" STREQUAL "${GBB_SAMESUITE_RESULT_ADDRESS}" OR
         NOT GBB_SAMESUITE_DISPOSITION_ASSERTION_COUNT EQUAL GBB_SAMESUITE_RESULT_COUNT OR
         NOT GBB_SAMESUITE_DISPOSITION_ASSERTIONS EQUAL GBB_SAMESUITE_RESULT_COUNT OR
         NOT "${GBB_SAMESUITE_AUTHOR_EXPECTATION}" STREQUAL "pass" OR
         NOT "${GBB_SAMESUITE_DISPOSITION_STATUS}" MATCHES "^(pass|xfail)$")
        message(FATAL_ERROR "SameSuite APU source/disposition contract differs at ${GBB_SAMESUITE_ALIAS}")
      endif()
      string(JSON GBB_SAMESUITE_CURRENT_STATUS ERROR_VARIABLE GBB_SAMESUITE_CURRENT_ERROR
        GET "${GBB_SAMESUITE_APU_CURRENT_JSON}" cases "${GBB_SAMESUITE_ALIAS}" status)
      set(GBB_SAMESUITE_CURRENT_MISMATCHES -1)
      if(GBB_SAMESUITE_CURRENT_ERROR STREQUAL "NOTFOUND")
        string(JSON GBB_SAMESUITE_CURRENT_MISMATCHES GET "${GBB_SAMESUITE_APU_CURRENT_JSON}"
          cases "${GBB_SAMESUITE_ALIAS}" mismatched_bytes)
        string(JSON GBB_SAMESUITE_DISPOSITION_SIGNATURE GET "${GBB_SAMESUITE_APU_CURRENT_JSON}"
          cases "${GBB_SAMESUITE_ALIAS}" signature_sha256)
        set(GBB_SAMESUITE_DISPOSITION_STATUS "${GBB_SAMESUITE_CURRENT_STATUS}")
        math(EXPR GBB_SAMESUITE_APU_CURRENT_USED "${GBB_SAMESUITE_APU_CURRENT_USED} + 1")
      endif()
      set(GBB_SAMESUITE_EXPECTED_INITIALIZER "")
      foreach(GBB_SAMESUITE_RESULT_INDEX RANGE 0 ${GBB_SAMESUITE_RESULT_LAST})
        string(JSON GBB_SAMESUITE_RESULT_BYTE GET "${GBB_SAMESUITE_MANIFEST_JSON}"
          fixtures ${GBB_SAMESUITE_FIXTURE_INDEX} author_expected_results ${GBB_SAMESUITE_RESULT_INDEX})
        if(GBB_SAMESUITE_RESULT_INDEX GREATER 0)
          string(APPEND GBB_SAMESUITE_EXPECTED_INITIALIZER ",")
        endif()
        string(APPEND GBB_SAMESUITE_EXPECTED_INITIALIZER "0x${GBB_SAMESUITE_RESULT_BYTE}u")
      endforeach()
      file(APPEND "${GBB_SAMESUITE_APU_CASE_HEADER}"
        "static const uint8_t gbb_apu_expected_${GBB_SAMESUITE_APU_CASE_INDEX}[] = {${GBB_SAMESUITE_EXPECTED_INITIALIZER}};\n")
      string(APPEND GBB_SAMESUITE_APU_CASE_ENTRIES
        "  {\"${GBB_SAMESUITE_ALIAS}\", \"${GBB_SAMESUITE_ROM_SHA}\", (uint16_t)${GBB_SAMESUITE_RESULT_ADDRESS}, gbb_apu_expected_${GBB_SAMESUITE_APU_CASE_INDEX}, ${GBB_SAMESUITE_RESULT_COUNT}u, \"${GBB_SAMESUITE_FILE}\", \"${GBB_SAMESUITE_DISPOSITION_STATUS}\", \"${GBB_SAMESUITE_DISPOSITION_SIGNATURE}\", ${GBB_SAMESUITE_CURRENT_MISMATCHES}},\n")
      math(EXPR GBB_SAMESUITE_APU_CASE_INDEX "${GBB_SAMESUITE_APU_CASE_INDEX} + 1")
      string(REGEX REPLACE "^apu/" "" GBB_SAMESUITE_TEST_SUFFIX "${GBB_SAMESUITE_ALIAS}")
      string(REPLACE "/" "_" GBB_SAMESUITE_TEST_SUFFIX "${GBB_SAMESUITE_TEST_SUFFIX}")
      string(REPLACE "-" "_" GBB_SAMESUITE_TEST_SUFFIX "${GBB_SAMESUITE_TEST_SUFFIX}")
      add_test(NAME "cgb_samesuite_apu_${GBB_SAMESUITE_TEST_SUFFIX}"
        COMMAND test_samesuite_apu --membership "${GBB_SAMESUITE_ALIAS}"
          "${PROJECT_SOURCE_DIR}/fixtures/samesuite/manifest.json"
          "${PROJECT_SOURCE_DIR}/tests/external/cgb-apu-dispositions.json")
      set_tests_properties("cgb_samesuite_apu_${GBB_SAMESUITE_TEST_SUFFIX}"
        PROPERTIES TIMEOUT 60)
    endif()
  endforeach()
endif()
if(NOT GBB_SAMESUITE_APU_CURRENT_USED EQUAL GBB_SAMESUITE_APU_CURRENT_COUNT)
  message(FATAL_ERROR "SameSuite APU current observations name an unknown case")
endif()
if(NOT GBB_SAMESUITE_APU_CASE_INDEX EQUAL GBB_SAMESUITE_APU_DISPOSITION_COUNT)
  message(FATAL_ERROR "SameSuite APU disposition roster contains unbound cases")
endif()
file(APPEND "${GBB_SAMESUITE_APU_CASE_HEADER}"
  "static const apu_case samesuite_apu_cases[] = {\n${GBB_SAMESUITE_APU_CASE_ENTRIES}};\n#define GBB_SAMESUITE_APU_CASE_COUNT (sizeof(samesuite_apu_cases) / sizeof(samesuite_apu_cases[0]))\n")
target_include_directories(test_samesuite_apu PRIVATE "${PROJECT_BINARY_DIR}/tests")
add_test(NAME cgb_samesuite_apu_suite
  COMMAND test_samesuite_apu --suite
    "${PROJECT_SOURCE_DIR}/fixtures/samesuite/manifest.json"
    "${PROJECT_SOURCE_DIR}/tests/external/cgb-apu-dispositions.json"
    "${PROJECT_SOURCE_DIR}/fixtures/samesuite")
set_tests_properties(cgb_samesuite_apu_suite PROPERTIES TIMEOUT 600 LABELS "cgb-corpus")

add_executable(test_samesuite_hdma test_samesuite_hdma.c)
target_include_directories(test_samesuite_hdma PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_samesuite_hdma PRIVATE c_std_17)
target_compile_definitions(test_samesuite_hdma PRIVATE
  "GBB_P13_CORE_SOURCE=\"${GBB_P13_MUTANT_CORE}\""
  GBB_BUILD_REVISION="p13-mutants" GBB_BUILD_QUALIFIED=0)
set_target_properties(test_samesuite_hdma PROPERTIES C_EXTENSIONS OFF)
set(GBB_SAMESUITE_DIR "${PROJECT_SOURCE_DIR}/fixtures/samesuite")
add_test(NAME samesuite_hdma_gbc_dma_cont
  COMMAND test_samesuite_hdma gbc_dma_cont "${GBB_SAMESUITE_DIR}/gbc_dma_cont.gb")
add_test(NAME samesuite_hdma_gdma_addr_mask
  COMMAND test_samesuite_hdma gdma_addr_mask "${GBB_SAMESUITE_DIR}/gdma_addr_mask.gb")
add_test(NAME samesuite_hdma_hdma_lcd_off
  COMMAND test_samesuite_hdma hdma_lcd_off "${GBB_SAMESUITE_DIR}/hdma_lcd_off.gb")
add_test(NAME samesuite_hdma_hdma_mode0
  COMMAND test_samesuite_hdma hdma_mode0 "${GBB_SAMESUITE_DIR}/hdma_mode0.gb")
set_tests_properties(samesuite_hdma_gbc_dma_cont samesuite_hdma_gdma_addr_mask
  samesuite_hdma_hdma_lcd_off samesuite_hdma_hdma_mode0 PROPERTIES TIMEOUT 60)
add_test(NAME samesuite_hdma_gbc_dma_cont_control
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_samesuite_hdma>;gbc_dma_cont;${GBB_SAMESUITE_DIR}/gbc_dma_cont.gb;--mutants;0x20000000000"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=samesuite-hdma guest-result: expected pass sentinel"
    -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
set_tests_properties(samesuite_hdma_gbc_dma_cont_control PROPERTIES TIMEOUT 60)
add_test(NAME samesuite_hdma_gbc_dma_cont_corrupted_result_control
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_samesuite_hdma>;gbc_dma_cont;${GBB_SAMESUITE_DIR}/gbc_dma_cont.gb;--corrupt-result"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=samesuite-hdma data: corrupted-result mismatch"
    -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
set_tests_properties(samesuite_hdma_gbc_dma_cont_corrupted_result_control PROPERTIES TIMEOUT 60)

set(GBB_CGB_HDMA_DISPOSITIONS_VERIFIER
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-hdma-dispositions.py")
add_test(NAME cgb_hdma_dispositions
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_CGB_HDMA_DISPOSITIONS_VERIFIER}" --complete)
set_tests_properties(cgb_hdma_dispositions PROPERTIES TIMEOUT 30
  PASS_REGULAR_EXPRESSION "cgb-hdma-dispositions pass")
add_test(NAME cgb_hdma_dispositions_selftest
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_CGB_HDMA_DISPOSITIONS_VERIFIER}" --self-test)
set_tests_properties(cgb_hdma_dispositions_selftest PROPERTIES TIMEOUT 30
  PASS_REGULAR_EXPRESSION "cgb-hdma-dispositions self-test pass")

# Plan 13-12 keeps recurring claim, inventory and receipt-shape contracts Python-only so the
# native and sanitizer lanes do not depend on Node or the local OpenGSD runtime.
set(GBB_CGB_HDMA_CLAIMS_VERIFIER
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-hdma-claims.py")
set(GBB_HDMA_LANE_CHECKER
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-hdma-lane.py")
set(GBB_HDMA_REMOTE_EVIDENCE_TEST
  "${PROJECT_SOURCE_DIR}/tests/scripts/test_hdma_remote_evidence.py")
add_test(NAME cgb_hdma_claims_contract
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_CGB_HDMA_CLAIMS_VERIFIER}")
add_test(NAME cgb_hdma_claims_contract_native
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_CGB_HDMA_CLAIMS_VERIFIER}" --native-player)
add_test(NAME cgb_hdma_claims_contract_selftest
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_CGB_HDMA_CLAIMS_VERIFIER}" --self-test)
add_test(NAME cgb_hdma_lane_contract
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_HDMA_LANE_CHECKER}" --lane)
add_test(NAME cgb_hdma_lane_contract_selftest
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_HDMA_LANE_CHECKER}" --lane-self-test)
add_test(NAME cgb_hdma_remote_evidence_selftest
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_HDMA_REMOTE_EVIDENCE_TEST}")
set_tests_properties(
  cgb_hdma_claims_contract cgb_hdma_claims_contract_native
  cgb_hdma_claims_contract_selftest cgb_hdma_lane_contract
  cgb_hdma_lane_contract_selftest cgb_hdma_remote_evidence_selftest PROPERTIES TIMEOUT 30)
find_program(GBB_SAMESUITE_REPRO_BASH bash REQUIRED)
add_test(NAME samesuite_repro_selfcheck
  COMMAND "${GBB_SAMESUITE_REPRO_BASH}" "${PROJECT_SOURCE_DIR}/tests/scripts/reproduce-samesuite.sh" --self-test)
# This self-check launches many short subprocesses; keep parallel test load from consuming its timeout.
set_tests_properties(samesuite_repro_selfcheck PROPERTIES
  TIMEOUT 30
  RUN_SERIAL TRUE
  ENVIRONMENT "GBB_SAMESUITE_BASH=${GBB_SAMESUITE_REPRO_BASH}")

# rtc3test v004 screen oracle (D-11). White-box single TU: it includes the core and the acceptance
# sources it needs, so it must not link GabbaBoy::core or gabbaboy_accept (duplicate definitions).
set(GBB_RTC3TEST_DIR "${PROJECT_SOURCE_DIR}/fixtures/rtc3test")
set(GBB_RTC3TEST_CASES "${PROJECT_SOURCE_DIR}/tests/rtc3test")
add_executable(test_rtc3test test_rtc3test.c)
target_include_directories(test_rtc3test PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_rtc3test PRIVATE c_std_17)
set_target_properties(test_rtc3test PROPERTIES C_EXTENSIONS OFF)
add_test(NAME rtc3test_fixture_digest
  COMMAND ${CMAKE_COMMAND}
    -DMANIFEST=${GBB_RTC3TEST_DIR}/manifest.json
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyFixtureManifest.cmake)
foreach(suite basic range subsecond)
  add_test(NAME rtc3test_${suite}
    COMMAND test_rtc3test rtc3test_${suite} ${GBB_RTC3TEST_DIR}/rtc3test.gb
      ${GBB_RTC3TEST_CASES}/${suite}.input ${GBB_RTC3TEST_CASES}/expected-${suite}.txt)
  set_tests_properties(rtc3test_${suite} PROPERTIES TIMEOUT 300)
endforeach()
# Negative control: the Basic script with its tap removed must never show the end marker in 60 s.
add_test(NAME rtc3test_negative_control
  COMMAND test_rtc3test rtc3test_negative_control ${GBB_RTC3TEST_DIR}/rtc3test.gb
    ${GBB_RTC3TEST_CASES}/basic.input)
set_tests_properties(rtc3test_negative_control PROPERTIES TIMEOUT 300)
add_test(NAME mooneye_fixture_digest
  COMMAND ${CMAKE_COMMAND}
    -DGBB_MOONEYE_DIR=${PROJECT_SOURCE_DIR}/fixtures/mooneye
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyMooneye.cmake)
add_test(NAME mooneye_eligible_inventory
  COMMAND ${CMAKE_COMMAND}
    -DGBB_MOONEYE_DIR=${PROJECT_SOURCE_DIR}/fixtures/mooneye
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyMooneye.cmake)
# Phase 8 sibling set: mbc2/mbc5 derivatives (D-23, D-24, D-26). Digest, inventory and pc-table modes.
add_test(NAME mooneye_mbc_fixture_digest
  COMMAND ${CMAKE_COMMAND}
    -DGBB_MODE=digest
    -DGBB_MOONEYE_DIR=${PROJECT_SOURCE_DIR}/fixtures/mooneye-mbc
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyMooneyeMbc.cmake)
add_test(NAME mooneye_mbc_eligible_inventory
  COMMAND ${CMAKE_COMMAND}
    -DGBB_MODE=inventory
    -DGBB_MOONEYE_DIR=${PROJECT_SOURCE_DIR}/fixtures/mooneye-mbc
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyMooneyeMbc.cmake)
add_test(NAME mooneye_mbc_pc_table
  COMMAND ${CMAKE_COMMAND}
    -DGBB_MODE=pc-table
    -DGBB_MOONEYE_DIR=${PROJECT_SOURCE_DIR}/fixtures/mooneye-mbc
    -DGBB_RUNNER_SOURCE=${PROJECT_SOURCE_DIR}/src/runner/main.c
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyMooneyeMbc.cmake)
# Negative control: a manifest whose first result_pc was changed must fail the pc-table check with exit code 1.
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/mooneye-mbc-tamper")
file(READ "${PROJECT_SOURCE_DIR}/fixtures/mooneye-mbc/manifest.json" GBB_MBC_MANIFEST_JSON)
string(JSON GBB_MBC_TAMPERED_JSON SET "${GBB_MBC_MANIFEST_JSON}" fixtures 0 result_pc "\"0x407f\"")
file(WRITE "${PROJECT_BINARY_DIR}/mooneye-mbc-tamper/manifest.json" "${GBB_MBC_TAMPERED_JSON}")
add_test(NAME mooneye_mbc_pc_table_tamper
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_MODE=pc-table;-DGBB_MANIFEST=${PROJECT_BINARY_DIR}/mooneye-mbc-tamper/manifest.json;-DGBB_MOONEYE_DIR=${PROJECT_SOURCE_DIR}/fixtures/mooneye-mbc;-DGBB_RUNNER_SOURCE=${PROJECT_SOURCE_DIR}/src/runner/main.c;-P;${PROJECT_SOURCE_DIR}/cmake/VerifyMooneyeMbc.cmake"
    -DGBB_EXPECT_CODE=1
    -DGBB_EXPECT_REGEX=pc-table-mismatch
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
# Phase 14 Mooneye CGB qualification: digest and inventory modes of the fail-closed verifier,
# plus the pc-table mode that ties the runner's cgb_cases[] to the manifest.
add_test(NAME cgb_mooneye_fixture_digest
  COMMAND ${CMAKE_COMMAND}
    -DGBB_MODE=digest
    -DGBB_MOONEYE_DIR=${PROJECT_SOURCE_DIR}/fixtures/mooneye-cgb
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyMooneyeCgb.cmake)
set_tests_properties(cgb_mooneye_fixture_digest PROPERTIES
  PASS_REGULAR_EXPRESSION "Verified 9 eligible Mooneye-cgb ROM\\(s\\)")
add_test(NAME cgb_mooneye_inventory
  COMMAND ${CMAKE_COMMAND}
    -DGBB_MODE=inventory
    -DGBB_MOONEYE_DIR=${PROJECT_SOURCE_DIR}/fixtures/mooneye-cgb
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyMooneyeCgb.cmake)
set_tests_properties(cgb_mooneye_inventory PROPERTIES
  PASS_REGULAR_EXPRESSION "Verified Mooneye-cgb inventory: 9 fixtures")
add_test(NAME cgb_corpus_inventory_selection
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-corpus-inventory.py" --selection-only)
set_tests_properties(cgb_corpus_inventory_selection PROPERTIES TIMEOUT 30
  PASS_REGULAR_EXPRESSION "cgb-corpus-inventory pass mode=selection-only")
add_test(NAME cgb_corpus_inventory
  COMMAND "${Python3_EXECUTABLE}" -I
    "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-corpus-inventory.py" --bindings)
set_tests_properties(cgb_corpus_inventory PROPERTIES TIMEOUT 30
  PASS_REGULAR_EXPRESSION "cgb-corpus-inventory pass mode=bindings")
add_test(NAME cgb_corpus_inventory_selftest
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-corpus-inventory.py" --self-test)
set_tests_properties(cgb_corpus_inventory_selftest PROPERTIES TIMEOUT 30
  PASS_REGULAR_EXPRESSION "cgb-corpus-inventory self-test pass")
add_test(NAME cgb_corpus_inventory_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-corpus-inventory.py" --self-test)
set_tests_properties(cgb_corpus_inventory_controls PROPERTIES TIMEOUT 30
  PASS_REGULAR_EXPRESSION "cgb-corpus-inventory self-test pass")
set(GBB_CGB_CORPUS_REPORT_TEST
  "${PROJECT_SOURCE_DIR}/tests/scripts/test-cgb-corpus-report.py")
set(GBB_CGB_CORPUS_REPORT_VERIFIER
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-corpus-report.py")
add_test(NAME cgb_corpus_report_tracer
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_CGB_CORPUS_REPORT_TEST}"
    CorpusReportTracerTests.test_tracer_single_case_receipt)
add_test(NAME cgb_corpus_report_tracer_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_CGB_CORPUS_REPORT_TEST}"
    CorpusReportTracerTests.test_tracer_controls)
add_test(NAME cgb_corpus_report_contract
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_CGB_CORPUS_REPORT_TEST}"
    CorpusReportCorpusTests.test_contract)
add_test(NAME cgb_corpus_ci_contract
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_CGB_CORPUS_REPORT_TEST}"
    CorpusReportCorpusTests.test_native_full_ctest_receipt_contract)
add_test(NAME cgb_corpus_artifact_privacy_controls
  COMMAND "${Python3_EXECUTABLE}" -I
    "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-corpus-artifacts.py" --self-test)
add_test(NAME cgb_corpus_report_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_CGB_CORPUS_REPORT_TEST}"
    CorpusReportControlsTests.test_controls)
add_test(NAME cgb_corpus_report_platform_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_CGB_CORPUS_REPORT_TEST}"
    CorpusReportNativeExecutableTests CorpusReportBoundedProcessTests)
set(GBB_CGB_CORPUS_CLAIMS_VERIFIER
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-corpus-claims.py")
set(GBB_CGB_RED_PRIVACY_TEST
  "${PROJECT_SOURCE_DIR}/tests/scripts/run-cgb-red-evidence-privacy-test.py")
add_test(NAME cgb_corpus_claims
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_CGB_CORPUS_CLAIMS_VERIFIER}")
add_test(NAME cgb_corpus_claims_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_CGB_CORPUS_CLAIMS_VERIFIER}" --self-test)
# The wrapper compiles the unittest with its repository-relative filename so failed RED traces stay private.
add_test(NAME cgb_corpus_red_evidence_privacy
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_CGB_RED_PRIVACY_TEST}"
    --published-rev "${GBB_PUBLISHED_PLANNING_REV}")
set_tests_properties(cgb_corpus_report_tracer cgb_corpus_report_tracer_controls
  cgb_corpus_report_contract cgb_corpus_artifact_privacy_controls cgb_corpus_report_controls
  cgb_corpus_report_platform_controls
  PROPERTIES TIMEOUT 45)
set_tests_properties(cgb_corpus_report_tracer cgb_corpus_report_tracer_controls
  cgb_corpus_report_contract cgb_corpus_report_controls cgb_corpus_report_platform_controls PROPERTIES
  ENVIRONMENT "GBB_TEST_BUILD_DIR=${PROJECT_BINARY_DIR};GBB_CTEST_COMMAND=${CMAKE_CTEST_COMMAND}")
set_tests_properties(cgb_corpus_claims cgb_corpus_claims_controls
  cgb_corpus_red_evidence_privacy PROPERTIES TIMEOUT 60)
set_tests_properties(cgb_corpus_red_evidence_privacy PROPERTIES LABELS "planning")

# Phase 15 recurring v0.2 contracts. Each runs its production checker (or the checker's own positive and
# negative controls) through expect_exit.cmake, which requires exit code 0 AND a success line with nonzero
# positive and rejected-control counts, so a checker that silently selects nothing cannot pass.
# The receipt-bound support-ledger check (--check-current) needs the complete corpus receipt that the
# full CTest stream itself produces, so it runs after that stream in the release corpus job.
function(gbb_add_v02_contract name timeout regex script)
  set(command "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/${script}" ${ARGN})
  add_test(NAME ${name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${command}"
      -DGBB_EXPECT_CODE=0
      "-DGBB_EXPECT_REGEX=${regex}"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set(environment "GBB_TEST_BUILD_DIR=${PROJECT_BINARY_DIR}")
  if(GABBABOY_ENABLE_SANITIZERS)
    list(APPEND environment "GBB_SANITIZER_LINK_OPTIONS=-fsanitize=address,undefined")
  endif()
  set_tests_properties(${name} PROPERTIES TIMEOUT ${timeout} LABELS "v02"
    ENVIRONMENT "${environment}")
endfunction()

# Phase 20 D-01/D-02: the real admission CLI checks one synthetic candidate plus a coherent rewrite
# negative, while the repository gate preserves legacy fixture identities and rejects new evidence
# before any fixture-consuming target is configured.
gbb_add_v02_contract(fixture_admission_controls 90
  [=[PASS: fixture admission self-test positives=[1-9][0-9]* negative_controls=[1-9][0-9]*]=]
  verify-fixture-admission.py --self-test)
set_tests_properties(fixture_admission_controls PROPERTIES PROCESSORS 4)
gbb_add_v02_contract(fixture_admission_repository 30
  [=[PASS: fixture admission repository legacy_files=[1-9][0-9]* admitted_changes=5 baseline=[0-9a-f]+]=]
  verify-fixture-admission.py --check-repository --repo-root "${PROJECT_SOURCE_DIR}")
gbb_add_v02_contract(fixture_product_core_controls 120
  [=[PASS: fixture admission product layout=core positive=1 negative_controls=[1-9][0-9]*]=]
  verify-fixture-admission.py --self-test-packages --layout core)
set_tests_properties(fixture_product_core_controls PROPERTIES PROCESSORS 4)
gbb_add_v02_contract(fixture_product_player_controls 120
  [=[PASS: fixture admission product layout=player positive=1 negative_controls=[1-9][0-9]*]=]
  verify-fixture-admission.py --self-test-packages --layout player)
set_tests_properties(fixture_product_player_controls PROPERTIES PROCESSORS 4)

gbb_add_v02_contract(v02_game_claims 60
  [=["checks": [1-9][0-9]*, "mode": "check".*"positive_success": true.*"target": "game"]=]
  verify-v02-adoption.py --check game)
gbb_add_v02_contract(v02_game_claims_controls 60
  [=["mode": "self-test", "negative_controls": [1-9][0-9]*, "positive_success": true, "rejected_controls": [1-9][0-9]*, "target": "game"]=]
  verify-v02-adoption.py --self-test game)
# Phase 17 pre-codec state gate. Capture one immutable source revision before registering
# the docs and release-note controls that consume it.
execute_process(
  COMMAND git rev-parse HEAD
  WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}"
  RESULT_VARIABLE GBB_STATE_REV_RESULT
  OUTPUT_VARIABLE GBB_STATE_SOURCE_REV
  ERROR_VARIABLE GBB_STATE_REV_ERROR
  OUTPUT_STRIP_TRAILING_WHITESPACE)
string(LENGTH "${GBB_STATE_SOURCE_REV}" GBB_STATE_SOURCE_REV_LENGTH)
if(NOT GBB_STATE_REV_RESULT EQUAL 0 OR NOT GBB_STATE_SOURCE_REV_LENGTH EQUAL 40 OR
   NOT GBB_STATE_SOURCE_REV MATCHES "^[0-9a-f]+$")
  set(GBB_STATE_SOURCE_REV "unknown")
  message(STATUS
    "State evidence CTests remain registered with an unresolved revision and will fail closed when invoked")
endif()
add_test(NAME ppu_cost_workload
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_PPU_COST_GENERATOR}"
    --check-workload --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}"
    --probe "$<TARGET_FILE:measure_ppu>")
add_test(NAME ppu_cost_workload_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_PPU_COST_GENERATOR}"
    --self-test --controls --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}"
    --probe "$<TARGET_FILE:measure_ppu>")
set_tests_properties(ppu_cost_workload ppu_cost_workload_controls
  PROPERTIES TIMEOUT 60 LABELS "ppu;workload-controls")
add_test(NAME ppu_fetch_mutant_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-fetch-mutants --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
set_tests_properties(ppu_fetch_mutant_controls PROPERTIES TIMEOUT 60 LABELS "ppu;fixture-controls")
add_test(NAME ppu_window_restart_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-window-restart-mutants --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
add_test(NAME ppu_window_object_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-window-object-mutants --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
set_tests_properties(ppu_window_restart ppu_window_object ppu_window_restart_controls
                     ppu_window_object_controls
  PROPERTIES TIMEOUT 60 LABELS "ppu;window;mutation")
add_test(NAME ppu_object_progress_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-object-progress-mutants --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
add_test(NAME ppu_output_160_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-output-160-mutants --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
set_tests_properties(ppu_object_progress_controls ppu_output_160_controls
  PROPERTIES TIMEOUT 60 LABELS "ppu;fixture-controls")
add_test(NAME ppu_fetch_evidence_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-fetch-evidence)
set_tests_properties(ppu_fetch_evidence_controls PROPERTIES TIMEOUT 60 LABELS "ppu;fixture-controls;planning")
add_test(NAME ppu_object_evidence_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-ppu-fixtures.py"
          --self-test-object-evidence)
set_tests_properties(ppu_object_evidence_controls
  PROPERTIES TIMEOUT 120 LABELS "ppu;fixture-controls;planning")
gbb_add_v02_contract(v02_adoption_docs 60
  [=["checks": [1-9][0-9]*, "mode": "check".*"positive_success": true.*"target": "docs"]=]
  verify-v02-adoption.py --check docs)
# The complete docs self-test runs every production CLI case, each reading the full public-doc set and
# multi-megabyte support ledger. Keep every case, but distribute calls deterministically so each CTest
# stays within the existing per-test timeout budget. Hosted four-worker runs showed the 32-shard split
# still reached the 90-second ceiling, so use 200 shards with separately balanced positive/negative calls.
# The release-note controls run once in shard 0; each shard reserves two of the four CTest slots so two
# independent shards can progress at once without changing the per-test timeout.
set(gbb_docs_control_shard_count 200)
math(EXPR gbb_docs_control_shard_max "${gbb_docs_control_shard_count} - 1")
gbb_add_v02_contract(v02_adoption_docs_controls 90
  [=["mode": "self-test", "negative_controls": [1-9][0-9]*, "positive_success": true, "rejected_controls": [1-9][0-9]*, "shard": "0/200", "target": "docs"]=]
  verify-v02-adoption.py --self-test docs --shard 0 ${gbb_docs_control_shard_count}
  --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
foreach(gbb_docs_control_shard RANGE 1 ${gbb_docs_control_shard_max})
  if(gbb_docs_control_shard LESS 10)
    set(gbb_docs_control_shard_suffix "0${gbb_docs_control_shard}")
  else()
    set(gbb_docs_control_shard_suffix "${gbb_docs_control_shard}")
  endif()
  set(gbb_docs_control_shard_regex
    "\"mode\": \"self-test\", \"negative_controls\": [1-9][0-9]*, \"positive_success\": true, \"rejected_controls\": [1-9][0-9]*, \"shard\": \"${gbb_docs_control_shard}/${gbb_docs_control_shard_count}\", \"target\": \"docs\"")
  gbb_add_v02_contract(phase23_docs_controls_shard_${gbb_docs_control_shard_suffix} 90
    "${gbb_docs_control_shard_regex}"
    verify-v02-adoption.py --self-test docs --shard ${gbb_docs_control_shard} ${gbb_docs_control_shard_count}
    --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
  set_tests_properties(phase23_docs_controls_shard_${gbb_docs_control_shard_suffix} PROPERTIES PROCESSORS 2)
endforeach()
# Four-worker runs produced stalls in different docs shards when they competed without reservations,
# while every affected shard passed in isolation. Each docs shard reserves two CTest slots, preserving
# the global four-worker budget and allowing at most two docs shards to run together.
set_tests_properties(v02_adoption_docs_controls PROPERTIES PROCESSORS 2)
gbb_add_v02_contract(v02_support_ledger 60
  [=[support-ledger static pass version=0\.[0-9]+\.[0-9]+ cases=[1-9][0-9]* source-inputs=[1-9][0-9]*]=]
  verify-support-ledger.py --check-ledger)
gbb_add_v02_contract(v02_support_ledger_controls 120
  [=[support ledger static self-test passed: positive=1 rejected_controls=5 controls=changed-covered-input,missing-covered-input,added-case-inventory,removed-case-inventory,unparseable-ledger]=]
  verify-support-ledger.py --self-test)
set_tests_properties(v02_support_ledger v02_support_ledger_controls PROPERTIES LABELS "v02;planning")
# Phase 16 D-28/D-29 (16-06): the v0.2.0 ledger is frozen to the tag blob plus the one disclosed #93 block, and README links the
# ledger that this tree's version selects. The version in the binding regex comes from the project VERSION at configure time, so
# the same test follows the tree to v0.2.1 without an edit; the freeze reads the v0.2.0 tag, which every full-suite job fetches.
string(REPLACE "." "\\." gbb_version_regex "${PROJECT_VERSION}")
function(gbb_add_ledger_contract name regex)
  add_test(NAME ${name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${Python3_EXECUTABLE};-I;${PROJECT_SOURCE_DIR}/tests/scripts/verify-support-ledger.py;${ARGN}"
      -DGBB_EXPECT_CODE=0
      "-DGBB_EXPECT_REGEX=${regex}"
      ${GBB_LEDGER_MIN}
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set_tests_properties(${name} PROPERTIES TIMEOUT 60 LABELS "v02")
endfunction()
set(GBB_LEDGER_MIN "")
gbb_add_ledger_contract(ledger_freeze
  [=[ledger-freeze pass tag=a542a5c01e236246f83d4f1b67aba20f2a9200e74e5ffe70b930daf9f3af2b8f working=c47ff12b089fd386ebe1dd1a16d4ceaefc9fd60d072acdce510267c3dff19a9e appended_lines=12]=]
  --check-freeze)
gbb_add_ledger_contract(support_ledger_binding
  "support-ledger binding pass version=${gbb_version_regex} ledger=docs/support/v0\\.[0-9]+\\.[0-9]+\\.md"
  --check-binding)
set(GBB_LEDGER_MIN -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=4)
gbb_add_ledger_contract(ledger_freeze_controls
  [=[ledger-freeze self-test pass controls=[0-9]+]=]
  --self-test-freeze)
gbb_add_ledger_contract(support_ledger_binding_controls
  [=[support-ledger binding self-test pass controls=[0-9]+]=]
  --self-test-binding)
unset(GBB_LEDGER_MIN)
# Phase 17 RM-028 / D-19 (17-08): the historical performance disclosure is generator output rendered from the validated,
# source-bound tests/data/release-disclosure.json. The generator test requires the tagged ledgers to be unchanged tag
# bytes, exact generator fixed points and accepted by the adoption verifier; the controls reject input omission, a
# rewritten historical value, unbound sources, a handwritten-success bypass and rewriting a tagged ledger (both read
# the v0.2.0/v0.2.1/v0.3.0 tags the full-suite jobs fetch).
if(PROJECT_VERSION STREQUAL "0.3.0")
  set(gbb_release_disclosure_expected_ledgers 3)
elseif(PROJECT_VERSION STREQUAL "0.4.0")
  set(gbb_release_disclosure_expected_ledgers 4)
elseif(PROJECT_VERSION MATCHES "^0\\.(5\\.0|6\\.[012]|7\\.[01])$")
  # These releases check the three retained ledgers and the current tree ledger.
  set(gbb_release_disclosure_expected_ledgers 4)
else()
  message(FATAL_ERROR "release-disclosure generator count needs an exact expectation for project version ${PROJECT_VERSION}")
endif()
gbb_add_ledger_contract(release_disclosure_generator
  "release-disclosure generator pass ledgers=${gbb_release_disclosure_expected_ledgers} tagged=2"
  --check-disclosure)
set(GBB_LEDGER_MIN -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=20)
gbb_add_ledger_contract(release_disclosure_controls
  [=[release-disclosure controls pass positives=[1-9][0-9]* controls=[1-9][0-9]*]=]
  --self-test-disclosure)
unset(GBB_LEDGER_MIN)
# After v0.4, exercise its exact-version controls on the published source.
set(GBB_V04_RELEASE_TEST_REV "${GBB_STATE_SOURCE_REV}")
if(NOT PROJECT_VERSION STREQUAL "0.4.0")
  set(GBB_V04_RELEASE_TEST_REV "3de1b0e427f37a202be4469dd818266f359c8b20")
endif()
# Phase 23 D-01/D-03: the existing release-notes judge must reject copy that omits either
# source-bound candidate reason, even when the old disclosure checks still pass.
gbb_add_v02_contract(release_notes_v04_controls 90
  [=[release-notes-v04 controls pass positives=[1-9][0-9]* controls=[1-9][0-9]*]=]
  verify-v02-adoption.py --self-test-release-notes-v04 --rev "${GBB_V04_RELEASE_TEST_REV}" --repo "${PROJECT_SOURCE_DIR}")
# Phase 39 REL-01/REL-03: the v0.7.0 release-notes branch requires the compatibility statement link
# and its four labels, and the control rejects each omission.
gbb_add_v02_contract(release_notes_v070_controls 60
  [=[release-notes-v070 controls pass positives=[1-9][0-9]* controls=[1-9][0-9]*]=]
  verify-v02-adoption.py --self-test-release-notes-v070 --repo "${PROJECT_SOURCE_DIR}")
# Phase 17 RM-028 / D-19 (17-08): the version-PR content window. The contract test checks the tracked record is a
# well-formed inactive (or statically valid active) record and that every generator input the window digests exists in
# the tree; the controls run the checker over disposable repositories (body overwrite, stale head/input, a changed
# relevant path, mismatch after regeneration, a valid revalidation) and read only Git objects, never the live tree.
# A window is a content/event rule: no clock appears in the record or in any proof.
gbb_add_v02_contract(release_window_contract 60
  [=[version-window contract pass state=(inactive|active) rev=[0-9a-f]+ inputs=[1-9][0-9]*]=]
  verify-version-window.py --check-tracked)
gbb_add_v02_contract(release_window_controls 60
  [=[version-window controls pass positives=[1-9][0-9]* controls=([2-9][0-9]|[1-9][0-9][0-9]+)]=]
  verify-version-window.py --self-test)
# Phase 34-10: the package smoke must fail without Flatpak, and promotion must refuse every unqualified input.
# POSIX only: the promotion controls drive a script stub of the gh CLI.
if(NOT WIN32)
  gbb_add_v02_contract(libretro_release_gates 60
    [=[PASS: libretro release gates smoke=fail-closed release_notes_controls=1]=]
    verify-libretro-release-gates.py)
endif()
gbb_add_v02_contract(release_version_v04_controls 90
  [=[release-version-v04 controls pass positives=[1-9][0-9]* controls=[1-9][0-9]*]=]
  verify-version-window.py --self-test-version-v04)
# Phase 19 D-19: local and hosted rehearsal outcomes share this message-key rule. The checker
# refuses empty, ambiguous and cross-job log evidence instead of manufacturing a comparable result.
add_test(NAME judge_outcome_controls
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${PROJECT_SOURCE_DIR}/tests/scripts/verify-judge-outcome.py;--self-test"
    -DGBB_EXPECT_CODE=0
    "-DGBB_EXPECT_REGEX=judge-outcome controls pass controls=[0-9]+"
    -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=22
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(judge_outcome_controls PROPERTIES TIMEOUT 60)
# Phase 16 D-19: the consumer controls run as two halves (static controls plus half of the relocated builds each)
# so a parallel lane runs them side by side; the partition is checked in verify-v02-consumers.py.
gbb_add_v02_contract(v02_consumer_controls_c 600
  [=["consumer": "c", "negative_controls": [1-9][0-9]*, "positive_successes": [1-9][0-9]*, "status": "passed"]=]
  verify-v02-consumers.py --self-test --consumer c)
gbb_add_v02_contract(v02_consumer_controls_cpp 600
  [=["consumer": "cpp", "negative_controls": [1-9][0-9]*, "positive_successes": [1-9][0-9]*, "status": "passed"]=]
  verify-v02-consumers.py --self-test --consumer cpp)
# Start these four-slot tests first. Sanitizer instrumentation expands their timeout budget by 3x;
# reflect that in CTest's schedule cost so neither begins near the end of the full inventory.
if(GABBABOY_ENABLE_SANITIZERS)
  set_tests_properties(v02_consumer_controls_c v02_consumer_controls_cpp PROPERTIES COST 1800 PROCESSORS 4)
else()
  set_tests_properties(v02_consumer_controls_c v02_consumer_controls_cpp PROPERTIES COST 600 PROCESSORS 4)
endif()
gbb_add_v02_contract(v02_performance_controls 90
  [=["negative_controls": [1-9][0-9]*, "positive_successes": [1-9][0-9]*, "status": "passed"]=]
  verify-v02-performance.py --self-test)
gbb_add_v02_contract(v02_fuzz_controls 180
  [=[self-test=pass positive_controls=[1-9][0-9]* negative_controls=[1-9][0-9]*]=]
  verify-v02-fuzz.py --self-test)
set_tests_properties(v02_fuzz_controls PROPERTIES PROCESSORS 4)
gbb_add_v02_contract(v02_source_archive_controls 90
  [=[PASS: source archive checker accepted [1-9][0-9]* cases and rejected [1-9][0-9]* negative controls]=]
  verify-v02-source-archive.py --self-test)
set_tests_properties(v02_source_archive_controls PROPERTIES PROCESSORS 4)
gbb_add_v02_contract(v02_delivery_controls 90
  [=[PASS: delivery checker positives=[1-9][0-9]* rejected_controls=[1-9][0-9]* real_owner_rejections=[1-9]]=]
  verify-v02-delivery.py --self-test)
# SCAN-LINK: every acceptance-linked executable must name exactly one intended core. The checker reads
# the generated Ninja link lines and the finished binaries; its self-test feeds it duplicate-core and
# wrong-core link lines and swapped binaries and requires the intended diagnostics. Link-line and
# debug-record inspection is implemented for Ninja on ELF and Mach-O only, so it is not registered on
# Windows rather than being counted as a pass there (declared in tests/posix-only-tests.txt).
if(NOT WIN32)
  set(GBB_CORE_LINKAGE_CHECKER "${PROJECT_SOURCE_DIR}/tests/scripts/verify-core-linkage.py")
  add_test(NAME core_linkage_links
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${Python3_EXECUTABLE};-I;${GBB_CORE_LINKAGE_CHECKER};--check;--build-dir;${PROJECT_BINARY_DIR}"
      -DGBB_EXPECT_CODE=0
      "-DGBB_EXPECT_REGEX=core-linkage pass targets=[1-9][0-9]* mutant_targets=[1-9][0-9]* identity_normal=[1-9][0-9]* identity_mutant=[1-9][0-9]*"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  add_test(NAME core_linkage_controls
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${Python3_EXECUTABLE};-I;${GBB_CORE_LINKAGE_CHECKER};--self-test;--build-dir;${PROJECT_BINARY_DIR}"
      -DGBB_EXPECT_CODE=0
      "-DGBB_EXPECT_REGEX=core-linkage self-test pass targets=[1-9][0-9]* .* behavioural=3 rejected_controls=[1-9][0-9]*"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set_tests_properties(core_linkage_links PROPERTIES TIMEOUT 60)
  set_tests_properties(core_linkage_controls PROPERTIES TIMEOUT 180)
endif()
# P7-03 / P12-01 / P7-02: fresh evidence must never claim to recover a missing historic red run or M7
# diagnostic, nor a hosted run that did not happen. The self-test mutates valid records one fact at a
# time and rejects each defect with its own diagnostic, and proves a failing attempt keeps its diagnostic.
add_test(NAME historical_limitations_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-historical-limitations.py" --self-test)
set_tests_properties(historical_limitations_controls PROPERTIES TIMEOUT 60 LABELS "planning"
  PASS_REGULAR_EXPRESSION "historical-limitations self-test pass positives=2 rejected_controls=[1-9][0-9]* retention_fixture=1")
# Plan 15.1-17: every scope ID keeps an individual disposition bound to the immutable audit commit. The
# self-test drives the real CLI over a private fixture repository and rejects each named defect (dropped ID,
# changed original text, fabricated historic pass, receipt-only hosted identity, mismatched source, skipped
# required check, altered shipped release) with its own diagnostic and no success line. Fixtures are not
# hosted, hardware or historical proof.
add_test(NAME closeout_dispositions_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_PUBLISHED_PLANNING_CHECKER}"
    --rev "${GBB_PUBLISHED_PLANNING_REV}" closeout-controls)
set_tests_properties(closeout_dispositions_controls PROPERTIES TIMEOUT 120 LABELS "planning"
  PASS_REGULAR_EXPRESSION "closeout-dispositions self-test pass positives=3 rejected_controls=[1-9][0-9]*")
# Phase 16 D-33 (16-06): the v0.3 carry-over record. Release-linked rows sit in pending-release until the post-release planning
# commit closes them with tag-bound receipts; the checker reads the archived record, so it needs no build.
set(GBB_V03_PHASES_DIR ".planning/milestones/v0.3-phases")
set(GBB_V03_DISPOSITIONS "${GBB_V03_PHASES_DIR}/GB-16-tune-up-and-v0-2-debt-closure/16-DISPOSITIONS.json")
add_test(NAME v03_dispositions
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${PROJECT_SOURCE_DIR}/tests/scripts/verify-v03-dispositions.py;--check;${GBB_V03_DISPOSITIONS};--rev;${GBB_PUBLISHED_PLANNING_REV}"
    -DGBB_EXPECT_CODE=0
    "-DGBB_EXPECT_REGEX=v03-dispositions pass rows=[0-9]+ pending=[0-9]+ closed=[0-9]+ owner_accepted=[0-9]+"
    -DGBB_EXPECT_MIN_KEY=rows -DGBB_EXPECT_MIN_VALUE=21
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(v03_dispositions PROPERTIES TIMEOUT 60 LABELS "planning")
add_test(NAME v03_dispositions_controls
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${PROJECT_SOURCE_DIR}/tests/scripts/verify-v03-dispositions.py;--self-test"
    -DGBB_EXPECT_CODE=0
    "-DGBB_EXPECT_REGEX=v03-dispositions self-test pass controls=[0-9]+"
    -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=51
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(v03_dispositions_controls PROPERTIES TIMEOUT 60 LABELS "planning")
set_tests_properties(v03_dispositions_controls PROPERTIES PROCESSORS 4)
# D-23 (19-05): the v0.3 readback is checked against tag objects and its embedded pre-publish artifact;
# this fixture shares a module with planning readers and is the executable contract for 19-07.
add_test(NAME v03_readback_controls
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${PROJECT_SOURCE_DIR}/tests/scripts/verify-v03-dispositions.py;--self-test-readback"
    -DGBB_EXPECT_CODE=0
    "-DGBB_EXPECT_REGEX=v03-readback controls pass controls=[0-9]+"
    -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=120
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(v03_readback_controls PROPERTIES TIMEOUT 60 LABELS planning)
set_tests_properties(v03_readback_controls PROPERTIES PROCESSORS 4)
# The v0.2 checker asserts owner_accepted=0 for the archived 15.1-17 record only. Pointed at the new record it must reject on its plan
# id, which proves that expectation is scoped and is never asserted on the v0.3 record (verify-closeout-dispositions.py is unedited).
add_test(NAME closeout_dispositions_scope_v03
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${GBB_PUBLISHED_PLANNING_CHECKER};--rev;${GBB_PUBLISHED_PLANNING_REV};v03-dispositions-scope"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=REJECT schema-malformed: not a version 1 plan 15.1-17 disposition record"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(closeout_dispositions_scope_v03 PROPERTIES TIMEOUT 30 LABELS "planning")
set(GBB_AGE_PHASE14_CONTRACT "${PROJECT_SOURCE_DIR}/tests/scripts/verify-age-phase14-contract.py")
set(GBB_AGE_PHASE14_GUEST_TIMEOUT 15)
if(GABBABOY_ENABLE_SANITIZERS)
  # Match ScaleSanitizerTimeouts.cmake's factor for the adapter's child deadline.
  set(GBB_AGE_PHASE14_GUEST_TIMEOUT 45)
endif()
add_test(NAME cgb_age_assertion_identity
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_AGE_PHASE14_CONTRACT}" --assertions
    --runner $<TARGET_FILE:test_age> --guest-timeout-seconds "${GBB_AGE_PHASE14_GUEST_TIMEOUT}")
set_tests_properties(cgb_age_assertion_identity PROPERTIES TIMEOUT 60
  PASS_REGULAR_EXPRESSION "cgb-age-assertion-identity pass cases=13 rows=142 mode0-semantic=105 age-identities=19")
add_test(NAME cgb_age_assertion_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_AGE_PHASE14_CONTRACT}" --assertions-controls)
set_tests_properties(cgb_age_assertion_controls PROPERTIES TIMEOUT 30
  PASS_REGULAR_EXPRESSION "cgb-age-assertion-controls pass controls=")
add_test(NAME cgb_phase14_inherited_contract_unit
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/test_age_phase14_inherited_contract.py")
set_tests_properties(cgb_phase14_inherited_contract_unit PROPERTIES TIMEOUT 30)

add_test(NAME cgb_research14_dispositions
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_AGE_PHASE14_CONTRACT}" --research14)
set_tests_properties(cgb_research14_dispositions PROPERTIES TIMEOUT 30
  PASS_REGULAR_EXPRESSION "cgb-research14-dispositions pass gates=31 unknown=27")
add_test(NAME cgb_research14_dispositions_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_AGE_PHASE14_CONTRACT}" --research14-controls)
set_tests_properties(cgb_research14_dispositions_controls PROPERTIES TIMEOUT 30
  PASS_REGULAR_EXPRESSION "cgb-research14-dispositions-controls pass controls=")
# Configure-time mutants (exact exit code 1 plus a named token): a flipped ROM digest and a
# duplicated fixture id. Each differs from the committed manifest by exactly one fact.
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/mooneye-cgb-tamper/digest" "${PROJECT_BINARY_DIR}/mooneye-cgb-tamper/dup-id")
file(READ "${PROJECT_SOURCE_DIR}/fixtures/mooneye-cgb/manifest.json" GBB_CGB_MANIFEST_JSON)
string(JSON GBB_CGB_FIRST_DIGEST GET "${GBB_CGB_MANIFEST_JSON}" fixtures 0 sha256)
string(JSON GBB_CGB_FIRST_ID GET "${GBB_CGB_MANIFEST_JSON}" fixtures 0 id)
string(SUBSTRING "${GBB_CGB_FIRST_DIGEST}" 0 1 GBB_CGB_FIRST_NIBBLE)
if(GBB_CGB_FIRST_NIBBLE STREQUAL "0")
  set(GBB_CGB_FLIPPED_NIBBLE "1")
else()
  set(GBB_CGB_FLIPPED_NIBBLE "0")
endif()
string(SUBSTRING "${GBB_CGB_FIRST_DIGEST}" 1 -1 GBB_CGB_DIGEST_TAIL)
string(JSON GBB_CGB_DIGEST_TAMPERED SET "${GBB_CGB_MANIFEST_JSON}" fixtures 0 sha256
  "\"${GBB_CGB_FLIPPED_NIBBLE}${GBB_CGB_DIGEST_TAIL}\"")
file(WRITE "${PROJECT_BINARY_DIR}/mooneye-cgb-tamper/digest/manifest.json" "${GBB_CGB_DIGEST_TAMPERED}")
string(JSON GBB_CGB_DUP_TAMPERED SET "${GBB_CGB_MANIFEST_JSON}" fixtures 1 id "\"${GBB_CGB_FIRST_ID}\"")
file(WRITE "${PROJECT_BINARY_DIR}/mooneye-cgb-tamper/dup-id/manifest.json" "${GBB_CGB_DUP_TAMPERED}")
function(gbb_add_cgb_mooneye_tamper_test name mode manifest regex)
  add_test(NAME ${name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_MODE=${mode};-DGBB_MANIFEST=${manifest};-DGBB_MOONEYE_DIR=${PROJECT_SOURCE_DIR}/fixtures/mooneye-cgb;-P;${PROJECT_SOURCE_DIR}/cmake/VerifyMooneyeCgb.cmake"
      -DGBB_EXPECT_CODE=1
      "-DGBB_EXPECT_REGEX=${regex}"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
endfunction()
gbb_add_cgb_mooneye_tamper_test(cgb_mooneye_digest_tamper digest
  "${PROJECT_BINARY_DIR}/mooneye-cgb-tamper/digest/manifest.json" "Fixture mooneye-misc-boot-regs-cgb mismatch")
gbb_add_cgb_mooneye_tamper_test(cgb_mooneye_inventory_tamper inventory
  "${PROJECT_BINARY_DIR}/mooneye-cgb-tamper/dup-id/manifest.json" "Duplicate fixture id: mooneye-misc-boot-regs-cgb")
add_test(NAME cgb_mooneye_pc_table
  COMMAND ${CMAKE_COMMAND}
    -DGBB_MODE=pc-table
    -DGBB_MOONEYE_DIR=${PROJECT_SOURCE_DIR}/fixtures/mooneye-cgb
    -DGBB_RUNNER_SOURCE=${PROJECT_SOURCE_DIR}/src/runner/main.c
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyMooneyeCgb.cmake)
set_tests_properties(cgb_mooneye_pc_table PROPERTIES
  PASS_REGULAR_EXPRESSION "Verified pc-table: 9 manifest rows agree with the compiled cgb_cases")
# Negative control: a manifest whose first result_pc was changed must fail the pc-table check, naming the field.
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/mooneye-cgb-tamper/pc")
string(JSON GBB_CGB_PC_TAMPERED SET "${GBB_CGB_MANIFEST_JSON}" fixtures 0 result_pc "\"0x4328\"")
file(WRITE "${PROJECT_BINARY_DIR}/mooneye-cgb-tamper/pc/manifest.json" "${GBB_CGB_PC_TAMPERED}")
add_test(NAME cgb_mooneye_pc_table_tamper
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_MODE=pc-table;-DGBB_MANIFEST=${PROJECT_BINARY_DIR}/mooneye-cgb-tamper/pc/manifest.json;-DGBB_MOONEYE_DIR=${PROJECT_SOURCE_DIR}/fixtures/mooneye-cgb;-DGBB_RUNNER_SOURCE=${PROJECT_SOURCE_DIR}/src/runner/main.c;-P;${PROJECT_SOURCE_DIR}/cmake/VerifyMooneyeCgb.cmake"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=pc-table-mismatch: mooneye-misc-boot-regs-cgb result_pc"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
# Negative control (D-28): an edited sibling manifest is refused with invalid-manifest and exactly exit code 2.
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/mooneye-mbc-unknown")
configure_file("${PROJECT_SOURCE_DIR}/fixtures/mooneye-mbc/manifest.json"
  "${PROJECT_BINARY_DIR}/mooneye-mbc-unknown/manifest.json" COPYONLY)
file(APPEND "${PROJECT_BINARY_DIR}/mooneye-mbc-unknown/manifest.json" " ")
add_test(NAME mooneye_mbc_unknown_manifest
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:gabbaboy-runner>;--manifest;${PROJECT_BINARY_DIR}/mooneye-mbc-unknown/manifest.json;--suite"
    -DGBB_EXPECT_CODE=2
    -DGBB_EXPECT_REGEX=invalid-manifest
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)

add_executable(test_diagnostics test_diagnostics.c)
target_link_libraries(test_diagnostics PRIVATE GabbaBoy::core)
target_compile_features(test_diagnostics PRIVATE c_std_17)
set_target_properties(test_diagnostics PROPERTIES C_EXTENSIONS OFF)
foreach(case zero exact short null canary)
  add_test(NAME diagnostics_${case} COMMAND test_diagnostics diagnostics_${case})
endforeach()

add_executable(test_runner test_runner.c)
# test_runner embeds src/runner/main.c, which dispatches host mode, so it links the host library too.
target_link_libraries(test_runner PRIVATE gabbaboy_runner_support gabbaboy_host)
target_compile_features(test_runner PRIVATE c_std_17)
set_target_properties(test_runner PROPERTIES C_EXTENSIONS OFF)
add_test(NAME runner_help
  COMMAND ${CMAKE_COMMAND}
    -DGBB_RUNNER=$<TARGET_FILE:gabbaboy-runner>
    -P ${PROJECT_SOURCE_DIR}/tests/verify_runner_help.cmake)
foreach(case pass fail wrong_breakpoint timeout unsupported zero_eligible)
  add_test(NAME runner_${case} COMMAND test_runner runner_${case})
endforeach()
add_test(NAME runner_guest_failure
  COMMAND test_runner runner_guest_failure ${PROJECT_SOURCE_DIR}/fixtures/mooneye/daa.gb)
# D-29: a wrong mapper type byte must turn the admitted MBC5 derivative from pass into something else.
add_test(NAME mooneye_mbc_type_mutation
  COMMAND test_runner mooneye_mbc_type_mutation ${PROJECT_SOURCE_DIR}/fixtures/mooneye-mbc/mbc5_rom_512kb.gb)
set_tests_properties(mooneye_mbc_type_mutation PROPERTIES TIMEOUT 30)
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/runner-missing-fixture")
configure_file("${PROJECT_SOURCE_DIR}/fixtures/mooneye/manifest.json"
  "${PROJECT_BINARY_DIR}/runner-missing-fixture/manifest.json" COPYONLY)
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/runner-bad-digest")
configure_file("${PROJECT_SOURCE_DIR}/fixtures/mooneye/manifest.json"
  "${PROJECT_BINARY_DIR}/runner-bad-digest/manifest.json" COPYONLY)
string(REPEAT "A" 32768 GBB_INVALID_ROM_BYTES)
file(WRITE "${PROJECT_BINARY_DIR}/runner-bad-digest/daa.gb" "${GBB_INVALID_ROM_BYTES}")
add_test(NAME runner_missing_fixture
  COMMAND ${CMAKE_COMMAND}
    -DGBB_RUNNER=$<TARGET_FILE:gabbaboy-runner>
    -DGBB_MANIFEST=${PROJECT_BINARY_DIR}/runner-missing-fixture/manifest.json
    -DGBB_MODE=missing -P ${PROJECT_SOURCE_DIR}/tests/expect_runner_failure.cmake)
add_test(NAME runner_bad_digest
  COMMAND ${CMAKE_COMMAND}
    -DGBB_RUNNER=$<TARGET_FILE:gabbaboy-runner>
    -DGBB_MANIFEST=${PROJECT_BINARY_DIR}/runner-bad-digest/manifest.json
    -DGBB_MODE=digest -P ${PROJECT_SOURCE_DIR}/tests/expect_runner_failure.cmake)
file(WRITE "${PROJECT_BINARY_DIR}/runner-bad-manifest.json" "{}")
file(READ "${PROJECT_SOURCE_DIR}/fixtures/mooneye/manifest.json" GBB_TAMPERED_MANIFEST)
string(REPLACE "\"model\": \"DMG-CPU-B\"" "\"model\": \"CGB-E\"" GBB_TAMPERED_MANIFEST "${GBB_TAMPERED_MANIFEST}")
string(REPLACE "\"boot\": \"Skipped; bootless DMG-CPU-B profile starts at the cartridge entry point 0x0100.\""
  "\"boot\": \"Booted profile.\"" GBB_TAMPERED_MANIFEST "${GBB_TAMPERED_MANIFEST}")
file(WRITE "${PROJECT_BINARY_DIR}/runner-wrong-metadata.json" "${GBB_TAMPERED_MANIFEST}")
add_test(NAME runner_bad_manifest
  COMMAND ${CMAKE_COMMAND}
    -DGBB_RUNNER=$<TARGET_FILE:gabbaboy-runner>
    -DGBB_MANIFEST=${PROJECT_BINARY_DIR}/runner-bad-manifest.json
    -DGBB_MODE=manifest -P ${PROJECT_SOURCE_DIR}/tests/expect_runner_failure.cmake)
add_test(NAME runner_bad_metadata
  COMMAND ${CMAKE_COMMAND}
    -DGBB_RUNNER=$<TARGET_FILE:gabbaboy-runner>
    -DGBB_MANIFEST=${PROJECT_BINARY_DIR}/runner-wrong-metadata.json
    -DGBB_MODE=manifest -P ${PROJECT_SOURCE_DIR}/tests/expect_runner_failure.cmake)
add_test(NAME mooneye_required_suite
  COMMAND gabbaboy-runner --manifest ${PROJECT_SOURCE_DIR}/fixtures/mooneye/manifest.json --suite --receipt)
foreach(case daa tim00 tim00-div-trigger)
  add_test(NAME mooneye_case_${case}
    COMMAND gabbaboy-runner --manifest ${PROJECT_SOURCE_DIR}/fixtures/mooneye/manifest.json --case ${case} --receipt)
endforeach()
# Bound guest-runner test processes in host wall time as well as emulated half-dots.
# CTest terminates a stalled process and reports a failed case instead of hanging CI.
set_tests_properties(
  tracer_success tracer_failure tracer_unsupported tracer_timeout tracer_trace
  frame_composition_tracer joypad_gameplay_tracer tracer_smoke
  runner_pass runner_help runner_fail runner_wrong_breakpoint runner_timeout runner_unsupported
  runner_zero_eligible runner_guest_failure runner_missing_fixture runner_bad_digest
  runner_bad_manifest runner_bad_metadata
  concurrent_independent_instances cgb_instance_isolation
  mooneye_required_suite mooneye_case_daa mooneye_case_tim00 mooneye_case_tim00-div-trigger
  PROPERTIES TIMEOUT 30)
set_tests_properties(mooneye_case_daa PROPERTIES PASS_REGULAR_EXPRESSION
  "status=pass.*source_revision=31510e12eea6286d36eea060a6adde755e1067aa.*report_patch_sha256=c3679ab53b59da14a0f6af1fdd552316ba922762c3a91988f7f8ac4440516e5d.*fixture_origin=derived-headless-report-closure upstream_assertions=unchanged.*protocol_stage=callback-then-ld-b-b callback_result=pass callback_pc=0166 result_pc=409a")
set_tests_properties(mooneye_case_tim00 PROPERTIES PASS_REGULAR_EXPRESSION
  "status=pass.*source_revision=31510e12eea6286d36eea060a6adde755e1067aa.*report_patch_sha256=c3679ab53b59da14a0f6af1fdd552316ba922762c3a91988f7f8ac4440516e5d.*fixture_origin=derived-headless-report-closure upstream_assertions=unchanged.*protocol_stage=callback-then-ld-b-b callback_result=pass callback_pc=4000 result_pc=4327")
set_tests_properties(mooneye_case_tim00-div-trigger PROPERTIES PASS_REGULAR_EXPRESSION
  "status=pass.*source_revision=31510e12eea6286d36eea060a6adde755e1067aa.*report_patch_sha256=c3679ab53b59da14a0f6af1fdd552316ba922762c3a91988f7f8ac4440516e5d.*fixture_origin=derived-headless-report-closure upstream_assertions=unchanged.*protocol_stage=callback-then-ld-b-b callback_result=pass callback_pc=4000 result_pc=4327")
# Phase 8 sibling suite: the manifest's 15 derivatives, one CTest per alias (callback_pc and result_pc per Pitfall P13).
set(GBB_MBC_MANIFEST ${PROJECT_SOURCE_DIR}/fixtures/mooneye-mbc/manifest.json)
add_test(NAME mooneye_mbc_required_suite
  COMMAND gabbaboy-runner --manifest ${GBB_MBC_MANIFEST} --suite --receipt)
# The ASan/UBSan leg runs the 15 cases back to back in about 35 s (hosted Linux), so the suite bound is 120 s.
set_tests_properties(mooneye_mbc_required_suite PROPERTIES TIMEOUT 120 PASS_REGULAR_EXPRESSION
  "suite eligible=15 executed=15 status=pass.*suite categories mbc2=7/7 mbc5=8/8")
set(GBB_MBC_CASES
  mbc2_bits_ramg:01d7:407e mbc2_bits_romb:01c0:407e mbc2_bits_unused:018d:407e mbc2_ram:029c:4071
  mbc2_rom_512kb:0207:4071 mbc2_rom_1Mb:0207:4071 mbc2_rom_2Mb:0207:4071
  mbc5_rom_512kb:0216:4072 mbc5_rom_1Mb:0216:4072 mbc5_rom_2Mb:0216:4072 mbc5_rom_4Mb:0216:4072
  mbc5_rom_8Mb:0216:4072 mbc5_rom_16Mb:0216:4072 mbc5_rom_32Mb:0216:4072 mbc5_rom_64Mb:0216:4072)
foreach(entry IN LISTS GBB_MBC_CASES)
  string(REPLACE ":" ";" parts "${entry}")
  list(GET parts 0 alias)
  list(GET parts 1 callback_pc)
  list(GET parts 2 result_pc)
  add_test(NAME mooneye_mbc_case_${alias}
    COMMAND gabbaboy-runner --manifest ${GBB_MBC_MANIFEST} --case ${alias} --receipt)
  # Unsanitized wall time is at most 1.9 s per case (Plan 08-05); the hosted ASan/UBSan leg measured 15.4 s
  # for mbc2_bits_ramg under parallel load, so the bound is 60 s.
  set_tests_properties(mooneye_mbc_case_${alias} PROPERTIES TIMEOUT 60 PASS_REGULAR_EXPRESSION
    "status=pass.*source_revision=31510e12eea6286d36eea060a6adde755e1067aa.*fixture_origin=derived-headless-report-closure upstream_assertions=unchanged.*protocol_stage=callback-then-ld-b-b callback_result=pass callback_pc=${callback_pc} result_pc=${result_pc}")
endforeach()
# Phase 14 CGB-CPU-E Mooneye qualification. Each exact case has one CTest binding; source author
# expectations remain pass while the three exact software-model failures are reported as xfail.
set(GBB_CGB_MOONEYE_MANIFEST ${PROJECT_SOURCE_DIR}/fixtures/mooneye-cgb/manifest.json)
set(GBB_CGB_MOONEYE_CASES
  boot_regs-cgb:cgb_corpus_mooneye_boot_regs_cgb:pass:4000:4327
  boot_div-cgbABCDE:cgb_corpus_mooneye_boot_div_cgbABCDE:pass:4000:4327
  boot_hwio-C:cgb_corpus_mooneye_boot_hwio_C:xfail:01f5:4067
  unused_hwio-C:cgb_corpus_mooneye_unused_hwio_C:xfail:1a31:4070
  daa:cgb_corpus_mooneye_daa:pass:0166:409a
  div_write:cgb_corpus_mooneye_div_write:pass:0175:4051
  tim00:cgb_corpus_mooneye_tim00:pass:4000:4327
  tim00_div_trigger:cgb_corpus_mooneye_tim00_div_trigger:pass:4000:4327
  vblank_stat_intr-C:cgb_corpus_mooneye_vblank_stat_intr_C:xfail:4000:4327)
foreach(entry IN LISTS GBB_CGB_MOONEYE_CASES)
  string(REPLACE ":" ";" parts "${entry}")
  list(GET parts 0 alias)
  list(GET parts 1 test_name)
  list(GET parts 2 expected_status)
  list(GET parts 3 callback_pc)
  list(GET parts 4 result_pc)
  add_test(NAME ${test_name}
    COMMAND gabbaboy-runner --manifest ${GBB_CGB_MOONEYE_MANIFEST} --case ${alias} --profile cgb --receipt)
  if(expected_status STREQUAL "xfail")
    set_tests_properties(${test_name} PROPERTIES TIMEOUT 30
      PASS_REGULAR_EXPRESSION "author_expect=pass observed_disposition=expected-failure status=xfail observed=fail reason=declared-failure-signature callback_result=fail callback_pc=${callback_pc} result_pc=${result_pc}.*profile=CGB-CPU-E"
      FAIL_REGULAR_EXPRESSION "DMG-CPU-B|status=pass|status=unexpected-pass|status=unexpected-failure")
  else()
    set_tests_properties(${test_name} PROPERTIES TIMEOUT 30
      PASS_REGULAR_EXPRESSION "status=pass.*profile=CGB-CPU-E.*callback_result=pass callback_pc=${callback_pc} result_pc=${result_pc}"
      FAIL_REGULAR_EXPRESSION "DMG-CPU-B|status=xfail|status=unexpected-pass|status=unexpected-failure")
  endif()
endforeach()
add_test(NAME cgb_corpus_mooneye_controls
  COMMAND ${CMAKE_COMMAND}
    -DGBB_MODE=controls
    -DGBB_MOONEYE_DIR=${PROJECT_SOURCE_DIR}/fixtures/mooneye-cgb
    -DGBB_CONTROL_DIR=${PROJECT_BINARY_DIR}/mooneye-cgb-controls
    -DGBB_RUNNER=$<TARGET_FILE:gabbaboy-runner>
    -DGBB_TEST_RUNNER=$<TARGET_FILE:test_runner>
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyMooneyeCgb.cmake)
set_tests_properties(cgb_corpus_mooneye_controls PROPERTIES TIMEOUT 60
  PASS_REGULAR_EXPRESSION "control=missing-required-rom rejected: missing-fixture.*control=wrong-model rejected: invalid-manifest.*control=wrong-mode rejected: invalid-manifest.*control=changed-expected-signature rejected")
add_test(NAME cgb_mooneye_required_suite
  COMMAND gabbaboy-runner --manifest ${GBB_CGB_MOONEYE_MANIFEST} --suite --receipt)
set_tests_properties(cgb_mooneye_required_suite PROPERTIES TIMEOUT 30
  PASS_REGULAR_EXPRESSION "suite eligible=9 executed=9 status=pass-with-expected-failure.*suite categories post-boot-registers=1/1 post-boot-div=1/1 post-boot-hwio=0/1 post-boot-hwio.expected-failure=1 unused-hwio=0/1 unused-hwio.expected-failure=1 instruction=1/1 timer=3/3 ppu=0/1 ppu.expected-failure=1.*expected-failure=3/3"
  FAIL_REGULAR_EXPRESSION "DMG-CPU-B|post-boot-hwio=1/1|unused-hwio=1/1|ppu=1/1")
# D-25 / D-05: --observe prints the not-applicable token for a CGB row and no DMG-labelled line.
add_test(NAME cgb_mooneye_observe_not_applicable
  COMMAND gabbaboy-runner --manifest ${GBB_CGB_MOONEYE_MANIFEST} --case boot_regs-cgb --observe)
set_tests_properties(cgb_mooneye_observe_not_applicable PROPERTIES TIMEOUT 30
  PASS_REGULAR_EXPRESSION "mooneye[.]boot_regs-cgb[.]frame\tnot-applicable"
  FAIL_REGULAR_EXPRESSION "frame_generation|ldbb_half_dots|not-ready")
# WR-03: reproduce-mooneye-cgb.sh --compare refuses a fixture directory without its manifest before any
# network work (offline; bash-only).
if(NOT WIN32)
  find_program(GBB_BASH_REPRO bash REQUIRED)
  add_test(NAME cgb_mooneye_repro_requires_manifest
    COMMAND "${GBB_BASH_REPRO}" ${PROJECT_SOURCE_DIR}/tests/scripts/test-reproduce-mooneye-cgb-guard.sh ${PROJECT_SOURCE_DIR})
  set_tests_properties(cgb_mooneye_repro_requires_manifest PROPERTIES TIMEOUT 60
    PASS_REGULAR_EXPRESSION "reproduce-mooneye-cgb guard ok")
endif()
# Negative control (D-28): a one-byte-longer manifest is refused with invalid-manifest and exactly exit code 2.
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/mooneye-cgb-unknown")
configure_file("${PROJECT_SOURCE_DIR}/fixtures/mooneye-cgb/manifest.json"
  "${PROJECT_BINARY_DIR}/mooneye-cgb-unknown/manifest.json" COPYONLY)
file(APPEND "${PROJECT_BINARY_DIR}/mooneye-cgb-unknown/manifest.json" " ")
add_test(NAME cgb_mooneye_unknown_manifest
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:gabbaboy-runner>;--manifest;${PROJECT_BINARY_DIR}/mooneye-cgb-unknown/manifest.json;--suite"
    -DGBB_EXPECT_CODE=2
    -DGBB_EXPECT_REGEX=invalid-manifest
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set(GBB_TEST_SANITIZER_LINK_OPTIONS "")
if(GABBABOY_ENABLE_SANITIZERS)
  set(GBB_TEST_SANITIZER_LINK_OPTIONS "-fsanitize=address,undefined")
endif()
add_test(NAME preview_package_smoke
  COMMAND ${CMAKE_COMMAND}
    -DGBB_SOURCE_DIR=${PROJECT_SOURCE_DIR}
    -DGBB_BINARY_DIR=${PROJECT_BINARY_DIR}
    -DGBB_CMAKE_COMMAND=${CMAKE_COMMAND}
    -DGBB_GENERATOR=${CMAKE_GENERATOR}
    -DGBB_EXECUTABLE_SUFFIX=${CMAKE_EXECUTABLE_SUFFIX}
    -DGBB_SANITIZER_LINK_OPTIONS=${GBB_TEST_SANITIZER_LINK_OPTIONS}
    -DGBB_CONFIGURATION=$<CONFIG>
    -P ${PROJECT_SOURCE_DIR}/cmake/PreviewPackageSmoke.cmake)
# This smoke builds several isolated packages; reserve the test runner to avoid local full-suite contention.
set_tests_properties(preview_package_smoke PROPERTIES TIMEOUT 180 PROCESSORS 4)

# Phase 16 D-18: the base TIMEOUT for tests that set none. The player child scope inherits it and
# applies the same sweep, because this directory's pass cannot reach child-directory tests.
set(GBB_DEFAULT_TEST_TIMEOUT_SECONDS 60)

if(GABBABOY_BUILD_PLAYER)
  add_subdirectory(player)
endif()

if(GABBABOY_BUILD_LIBRETRO_TEST)
  add_subdirectory(libretro-lane)
endif()

if(GBB_TEST_INSTALL_PREFIX AND EXISTS "${GBB_TEST_INSTALL_PREFIX}")
  get_filename_component(GBB_TEST_INSTALL_PREFIX_ABSOLUTE
    "${GBB_TEST_INSTALL_PREFIX}" ABSOLUTE BASE_DIR "${PROJECT_BINARY_DIR}")
  add_test(NAME installed_runner_smoke
    COMMAND ${CMAKE_COMMAND}
      -DGBB_INSTALL_PREFIX=${GBB_TEST_INSTALL_PREFIX_ABSOLUTE}
      -DGBB_EXECUTABLE_SUFFIX=${CMAKE_EXECUTABLE_SUFFIX}
      -DGBB_RUNNER_WORKDIR=${PROJECT_BINARY_DIR}/installed-runner-cwd
      -P ${PROJECT_SOURCE_DIR}/cmake/VerifyInstalledPackage.cmake)
  foreach(language IN ITEMS c cpp)
    add_test(NAME installed_consumer_${language}
      COMMAND ${CMAKE_COMMAND}
        -DGBB_INSTALL_PREFIX=${GBB_TEST_INSTALL_PREFIX_ABSOLUTE}
      -DGBB_CONSUMER_SOURCE=${PROJECT_SOURCE_DIR}/tests/consumers/${language}
      -DGBB_CONSUMER_BINARY=${PROJECT_BINARY_DIR}/consumer-${language}
      -DGBB_LANGUAGE=${language}
      -DGBB_EXECUTABLE_SUFFIX=${CMAKE_EXECUTABLE_SUFFIX}
      -DGBB_CONFIGURATION=$<CONFIG>
      -P ${PROJECT_SOURCE_DIR}/cmake/RunInstalledConsumer.cmake)
    add_test(NAME installed_consumer_phase2_${language}
      COMMAND ${CMAKE_COMMAND}
        -DGBB_INSTALL_PREFIX=${GBB_TEST_INSTALL_PREFIX_ABSOLUTE}
        -DGBB_CONSUMER_SOURCE=${PROJECT_SOURCE_DIR}/tests/consumers/${language}
        -DGBB_CONSUMER_BINARY=${PROJECT_BINARY_DIR}/consumer-phase2-${language}
        -DGBB_LANGUAGE=${language}
        -DGBB_EXECUTABLE_SUFFIX=${CMAKE_EXECUTABLE_SUFFIX}
        -DGBB_CONFIGURATION=$<CONFIG>
        -P ${PROJECT_SOURCE_DIR}/cmake/RunInstalledConsumer.cmake)
  endforeach()
endif()

# The stamp is built after the project and every test target so it binds the exact
# executables, source/config/toolchain inputs, fixture bytes, and CTest membership.
# Real file dependencies make it stale whenever any covered input changes.
file(GLOB_RECURSE GBB_CGB_BUILD_CODE_INPUTS CONFIGURE_DEPENDS
  "${PROJECT_SOURCE_DIR}/include/*.h"
  "${PROJECT_SOURCE_DIR}/src/*.c" "${PROJECT_SOURCE_DIR}/src/*.h"
  "${PROJECT_SOURCE_DIR}/tests/*.c" "${PROJECT_SOURCE_DIR}/tests/*.h"
  "${PROJECT_SOURCE_DIR}/tests/*.cmake" "${PROJECT_SOURCE_DIR}/tests/*.py")
file(GLOB_RECURSE GBB_CGB_BUILD_FIXTURE_INPUTS CONFIGURE_DEPENDS
  "${PROJECT_SOURCE_DIR}/fixtures/age/*.gb"
  "${PROJECT_SOURCE_DIR}/fixtures/age/references/*.png"
  "${PROJECT_SOURCE_DIR}/fixtures/samesuite/*.gb"
  "${PROJECT_SOURCE_DIR}/fixtures/mooneye-cgb/*.gb"
  "${PROJECT_SOURCE_DIR}/fixtures/magentests/*.gb")
set(GBB_CGB_BUILD_CONTRACT_INPUTS
  "${PROJECT_SOURCE_DIR}/CMakeLists.txt"
  "${PROJECT_SOURCE_DIR}/CMakePresets.json"
  "${PROJECT_SOURCE_DIR}/tests/CMakeLists.txt"
  "${PROJECT_SOURCE_DIR}/tests/expected-tests.txt"
  "${PROJECT_SOURCE_DIR}/tests/external/cgb-corpus-inventory.json"
  "${PROJECT_SOURCE_DIR}/tests/external/cgb-apu-dispositions.json"
  "${PROJECT_SOURCE_DIR}/tests/external/cgb-ppu-dispositions.json"
  "${PROJECT_SOURCE_DIR}/tests/external/cgb-speed-dispositions.json"
  "${PROJECT_SOURCE_DIR}/fixtures/age/manifest.json"
  "${PROJECT_SOURCE_DIR}/fixtures/samesuite/manifest.json"
  "${PROJECT_SOURCE_DIR}/fixtures/mooneye-cgb/manifest.json"
  "${PROJECT_SOURCE_DIR}/fixtures/magentests/manifest.json"
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-corpus-report.py"
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-corpus-inventory.py"
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-corpus-artifacts.py"
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-age-m3-pixels.py"
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-age-phase14-contract.py"
  "${PROJECT_SOURCE_DIR}/.github/workflows/ci.yml")
set(GBB_CGB_CORPUS_BUILD_STAMP "${PROJECT_BINARY_DIR}/cgb-corpus-build-stamp.json")
add_custom_target(cgb_corpus_build_stamp ALL
  COMMAND "${CMAKE_COMMAND}" -E env
    "GBB_CTEST_COMMAND=${CMAKE_CTEST_COMMAND}"
    "${Python3_EXECUTABLE}" -I
    "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-corpus-report.py"
    --write-build-stamp --build-dir "${PROJECT_BINARY_DIR}"
  DEPENDS ${GBB_CGB_BUILD_CODE_INPUTS} ${GBB_CGB_BUILD_FIXTURE_INPUTS}
    ${GBB_CGB_BUILD_CONTRACT_INPUTS}
  WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}"
  COMMENT "Stamping the exact CGB corpus build inputs"
  VERBATIM)

# Libbet admission (GAME-01, gate G5). The verifier is stdlib-only Python run with -I; every
# negative control goes through expect_exit.cmake so it must exit with exactly the expected code
# and reason, never merely "non-zero".
find_package(Python3 COMPONENTS Interpreter REQUIRED)
set(GBB_LIBBET_VERIFIER "${PROJECT_SOURCE_DIR}/tests/scripts/verify-libbet-admission.py")
set(GBB_LIBBET_MANIFEST "${PROJECT_SOURCE_DIR}/fixtures/libbet/manifest.json")
set(GBB_LIBBET_DIR "${PROJECT_BINARY_DIR}/libbet-admission")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
  "${GBB_LIBBET_MANIFEST}" "${PROJECT_SOURCE_DIR}/fixtures/libbet/libbet.gb")

# add_test with a verifier command line: GBB_CMD travels as a list, so semicolons are spelled
# with $<SEMICOLON> to survive the add_test argument split.
function(gbb_add_expect_exit_test name code regex)
  set(command "${Python3_EXECUTABLE}" -I "${GBB_LIBBET_VERIFIER}" ${ARGN})
  list(JOIN command "$<SEMICOLON>" joined)
  add_test(NAME ${name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${joined}"
      -DGBB_EXPECT_CODE=${code}
      "-DGBB_EXPECT_REGEX=${regex}"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set_tests_properties(${name} PROPERTIES TIMEOUT 30)
endfunction()

# Five mutated manifest copies of the committed manifest. Each differs by one fact; the ROM stays
# the committed one because the verifier resolves rom.path against the repository root.
file(MAKE_DIRECTORY "${GBB_LIBBET_DIR}")
file(READ "${GBB_LIBBET_MANIFEST}" GBB_LIBBET_JSON)
string(JSON GBB_LIBBET_ASSETS_EMPTY SET "${GBB_LIBBET_JSON}" rights embedded_assets "[]")
string(JSON GBB_LIBBET_ASSETS_MISSING REMOVE "${GBB_LIBBET_JSON}" rights embedded_assets 0)
string(JSON GBB_LIBBET_LICENCE_UNKNOWN SET "${GBB_LIBBET_JSON}" rights embedded_assets 0 licence "\"unknown\"")
string(JSON GBB_LIBBET_ROM_DIGEST GET "${GBB_LIBBET_JSON}" rom sha256)
string(SUBSTRING "${GBB_LIBBET_ROM_DIGEST}" 0 1 GBB_LIBBET_FIRST_DIGIT)
string(SUBSTRING "${GBB_LIBBET_ROM_DIGEST}" 1 -1 GBB_LIBBET_DIGEST_REST)
if(GBB_LIBBET_FIRST_DIGIT STREQUAL "0")
  set(GBB_LIBBET_FIRST_DIGIT "1")
else()
  set(GBB_LIBBET_FIRST_DIGIT "0")
endif()
string(JSON GBB_LIBBET_BAD_DIGEST SET "${GBB_LIBBET_JSON}" rom sha256
  "\"${GBB_LIBBET_FIRST_DIGIT}${GBB_LIBBET_DIGEST_REST}\"")
string(JSON GBB_LIBBET_BAD_HEADER SET "${GBB_LIBBET_JSON}" rom header cartridge_type 1)
foreach(mutation IN ITEMS ASSETS_EMPTY ASSETS_MISSING LICENCE_UNKNOWN BAD_DIGEST BAD_HEADER)
  string(TOLOWER "${mutation}" mutation_file)
  file(WRITE "${GBB_LIBBET_DIR}/${mutation_file}.json" "${GBB_LIBBET_${mutation}}\n")
endforeach()

gbb_add_expect_exit_test(libbet_admission_pass 0 "libbet admission verified" --manifest "${GBB_LIBBET_MANIFEST}")
gbb_add_expect_exit_test(libbet_admission_empty_assets 1 "embedded-assets-empty"
  --manifest "${GBB_LIBBET_DIR}/assets_empty.json")
gbb_add_expect_exit_test(libbet_admission_missing_record 1 "embedded-asset-missing"
  --manifest "${GBB_LIBBET_DIR}/assets_missing.json")
gbb_add_expect_exit_test(libbet_admission_unknown_licence 1 "embedded-asset-field-invalid"
  --manifest "${GBB_LIBBET_DIR}/licence_unknown.json")
gbb_add_expect_exit_test(libbet_admission_bad_digest 1 "rom-digest-mismatch"
  --manifest "${GBB_LIBBET_DIR}/bad_digest.json")
gbb_add_expect_exit_test(libbet_admission_bad_header 1 "rom-header-mismatch"
  --manifest "${GBB_LIBBET_DIR}/bad_header.json")
gbb_add_expect_exit_test(libbet_admission_self_test 0 "libbet admission self-test passed" --self-test)
gbb_add_expect_exit_test(libbet_notice 0 "libbet notices and attributes verified"
  --manifest "${GBB_LIBBET_MANIFEST}" --check-notices)

# Redistribution guard: the third-party ROM is a repository test fixture only. Install the build
# into a scratch prefix (distinct from GBB_TEST_INSTALL_PREFIX) and scan it by digest and name.
# The negative control hides the ROM under a neutral name, proving the digest scan itself.
set(GBB_LIBBET_INSTALL_CHECK "${PROJECT_BINARY_DIR}/libbet-install-check")
set(GBB_LIBBET_SCAN_SELFTEST "${PROJECT_BINARY_DIR}/libbet-scan-selftest")
file(MAKE_DIRECTORY "${GBB_LIBBET_SCAN_SELFTEST}/share")
file(COPY_FILE "${PROJECT_SOURCE_DIR}/fixtures/libbet/libbet.gb"
  "${GBB_LIBBET_SCAN_SELFTEST}/share/payload.bin")
add_test(NAME libbet_install_tree
  COMMAND ${CMAKE_COMMAND} --install ${PROJECT_BINARY_DIR} --prefix ${GBB_LIBBET_INSTALL_CHECK})
set_tests_properties(libbet_install_tree PROPERTIES FIXTURES_SETUP libbet_install TIMEOUT 120)
gbb_add_expect_exit_test(libbet_not_installed 0 "libbet absent from scanned tree files=[1-9]"
  --scan-dir "${GBB_LIBBET_INSTALL_CHECK}")
set_tests_properties(libbet_not_installed PROPERTIES FIXTURES_REQUIRED libbet_install)
gbb_add_expect_exit_test(libbet_not_installed_selftest 1 "libbet-installed: share/payload.bin"
  --scan-dir "${GBB_LIBBET_SCAN_SELFTEST}")

# Sibling Mooneye MBC ROM redistribution guard (D-31, D-32). The 15 derivatives, including the
# 4 MiB and 8 MiB ROMs, are repository fixtures only. cmake/ScanForbiddenFixtures.cmake scans the
# same install tree by name and digest and asserts the exact installed fixture directories. The
# four self-tests prove the scan can fail: a renamed ROM, a ROM behind an innocuously named
# symbolic link (a copy where the platform cannot create one), an empty tree and an extra directory.
set(GBB_MBC_SCAN_SCRIPT "${PROJECT_SOURCE_DIR}/cmake/ScanForbiddenFixtures.cmake")
set(GBB_MBC_SCAN_MANIFEST "${PROJECT_SOURCE_DIR}/fixtures/mooneye-mbc/manifest.json")
set(GBB_MBC_SCAN_DIRS "tracer|visible-demo|mbc1-continuation")
set(GBB_MBC_SCAN_SELFTEST "${PROJECT_BINARY_DIR}/mooneye-mbc-scan-selftest")
set(GBB_MBC_SCAN_EMPTY "${PROJECT_BINARY_DIR}/mooneye-mbc-scan-empty")
set(GBB_MBC_DIRS_SELFTEST "${PROJECT_BINARY_DIR}/mooneye-mbc-dirs-selftest")
set(GBB_MBC_SCAN_LINK "${PROJECT_BINARY_DIR}/mooneye-mbc-scan-link")
file(MAKE_DIRECTORY "${GBB_MBC_SCAN_SELFTEST}/share" "${GBB_MBC_SCAN_EMPTY}")
file(COPY_FILE "${PROJECT_SOURCE_DIR}/fixtures/mooneye-mbc/mbc5_rom_512kb.gb"
  "${GBB_MBC_SCAN_SELFTEST}/share/payload.bin")
file(MAKE_DIRECTORY "${GBB_MBC_SCAN_LINK}/share")
file(REMOVE "${GBB_MBC_SCAN_LINK}/share/innocuous.bin")
# Native separators: a Windows symbolic link whose target uses '/' does not resolve.
file(TO_NATIVE_PATH "${PROJECT_SOURCE_DIR}/fixtures/mooneye-mbc/mbc2_rom_512kb.gb" GBB_MBC_LINK_TARGET)
file(CREATE_LINK "${GBB_MBC_LINK_TARGET}" "${GBB_MBC_SCAN_LINK}/share/innocuous.bin" SYMBOLIC COPY_ON_ERROR)
foreach(dir IN ITEMS tracer visible-demo mbc1-continuation extra)
  file(WRITE "${GBB_MBC_DIRS_SELFTEST}/share/gabbaboy/fixtures/${dir}/marker.txt" "marker\n")
endforeach()
function(gbb_add_mbc_scan_test name code regex scan_dir)
  set(command "${CMAKE_COMMAND}" "-DGBB_SCAN_DIR=${scan_dir}"
    "-DGBB_FORBIDDEN_MANIFEST=${GBB_MBC_SCAN_MANIFEST}" ${ARGN} -P "${GBB_MBC_SCAN_SCRIPT}")
  list(JOIN command "$<SEMICOLON>" joined)
  add_test(NAME ${name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${joined}"
      -DGBB_EXPECT_CODE=${code}
      "-DGBB_EXPECT_REGEX=${regex}"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set_tests_properties(${name} PROPERTIES TIMEOUT 60)
endfunction()
gbb_add_mbc_scan_test(mooneye_mbc_not_installed 0 "mooneye-mbc absent from scanned tree files=[1-9]"
  "${GBB_LIBBET_INSTALL_CHECK}" "-DGBB_EXPECT_FIXTURE_DIRS=${GBB_MBC_SCAN_DIRS}")
set_tests_properties(mooneye_mbc_not_installed PROPERTIES FIXTURES_REQUIRED libbet_install)
gbb_add_mbc_scan_test(mooneye_mbc_not_installed_selftest 1 "mooneye-installed: share/payload.bin"
  "${GBB_MBC_SCAN_SELFTEST}")
gbb_add_mbc_scan_test(mooneye_mbc_not_installed_link_selftest 1 "mooneye-installed: share/innocuous.bin"
  "${GBB_MBC_SCAN_LINK}")
gbb_add_mbc_scan_test(mooneye_mbc_not_installed_empty 1 "scan-dir-empty"
  "${GBB_MBC_SCAN_EMPTY}")
gbb_add_mbc_scan_test(mooneye_mbc_fixture_dirs_selftest 1 "fixture-dirs-mismatch"
  "${GBB_MBC_DIRS_SELFTEST}" "-DGBB_EXPECT_FIXTURE_DIRS=${GBB_MBC_SCAN_DIRS}")

# Mooneye CGB ROM redistribution guard (D-26, T-10-22). The nine third-party CGB derivatives are
# repository fixtures only; the same scan runs over the install tree with the CGB manifest's size and
# digest list. The self-test plants one CGB ROM under an innocuous name, so a pass cannot come
# from a scan that never matches by bytes.
set(GBB_CGB_MOONEYE_SCAN_SELFTEST "${PROJECT_BINARY_DIR}/mooneye-cgb-scan-selftest")
file(MAKE_DIRECTORY "${GBB_CGB_MOONEYE_SCAN_SELFTEST}/share")
file(COPY_FILE "${PROJECT_SOURCE_DIR}/fixtures/mooneye-cgb/boot_regs-cgb.gb"
  "${GBB_CGB_MOONEYE_SCAN_SELFTEST}/share/payload.bin")
function(gbb_add_cgb_mooneye_scan_test name code regex scan_dir)
  set(command "${CMAKE_COMMAND}" "-DGBB_SCAN_DIR=${scan_dir}"
    "-DGBB_FORBIDDEN_MANIFEST=${PROJECT_SOURCE_DIR}/fixtures/mooneye-cgb/manifest.json"
    -P "${PROJECT_SOURCE_DIR}/cmake/ScanForbiddenFixtures.cmake")
  list(JOIN command "$<SEMICOLON>" joined)
  add_test(NAME ${name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${joined}"
      -DGBB_EXPECT_CODE=${code}
      "-DGBB_EXPECT_REGEX=${regex}"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set_tests_properties(${name} PROPERTIES TIMEOUT 60)
endfunction()
gbb_add_cgb_mooneye_scan_test(cgb_mooneye_not_installed 0 "mooneye-mbc absent from scanned tree files=[1-9]"
  "${GBB_LIBBET_INSTALL_CHECK}")
set_tests_properties(cgb_mooneye_not_installed PROPERTIES FIXTURES_REQUIRED libbet_install)
gbb_add_cgb_mooneye_scan_test(cgb_mooneye_not_installed_selftest 1 "mooneye-installed: share/payload.bin"
  "${GBB_CGB_MOONEYE_SCAN_SELFTEST}")

# MagenTests redistribution guard (D-06): same scan, label magentests, digest list from its manifest.
# The renamed-copy self-test proves the scan matches by size and digest, not by file name.
set(GBB_MAGENTESTS_SCAN_SELFTEST "${PROJECT_BINARY_DIR}/magentests-scan-selftest")
file(MAKE_DIRECTORY "${GBB_MAGENTESTS_SCAN_SELFTEST}/share")
file(COPY_FILE "${PROJECT_SOURCE_DIR}/fixtures/magentests/mbc_oob_sram_mbc3.gbc"
  "${GBB_MAGENTESTS_SCAN_SELFTEST}/share/payload.bin")
set(GBB_MAGENTESTS_SCAN_ARGS "-DGBB_FORBIDDEN_MANIFEST=${GBB_MAGENTESTS_DIR}/manifest.json"
  -DGBB_FORBIDDEN_LABEL=magentests)
function(gbb_add_magentests_scan_test name code regex scan_dir)
  set(command "${CMAKE_COMMAND}" "-DGBB_SCAN_DIR=${scan_dir}" ${GBB_MAGENTESTS_SCAN_ARGS}
    -P "${GBB_MBC_SCAN_SCRIPT}")
  list(JOIN command "$<SEMICOLON>" joined)
  add_test(NAME ${name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${joined}"
      -DGBB_EXPECT_CODE=${code}
      "-DGBB_EXPECT_REGEX=${regex}"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set_tests_properties(${name} PROPERTIES TIMEOUT 60)
endfunction()
gbb_add_magentests_scan_test(magentests_not_installed 0 "magentests absent from scanned tree files=[1-9]"
  "${GBB_LIBBET_INSTALL_CHECK}")
set_tests_properties(magentests_not_installed PROPERTIES FIXTURES_REQUIRED libbet_install)
gbb_add_magentests_scan_test(magentests_not_installed_selftest 1 "magentests-installed: share/payload.bin"
  "${GBB_MAGENTESTS_SCAN_SELFTEST}")

# CGB DMA package boundary: keep the author-test ROMs and MagenTests differential guest
# repository-only, including renamed copies. The two self-tests use the opposite single
# manifest as the baseline so they fail until the scanner consumes the complete digest set.
set(GBB_CGB_HDMA_SCAN_MANIFESTS
  "${PROJECT_SOURCE_DIR}/fixtures/samesuite/manifest.json|${GBB_MAGENTESTS_DIR}/manifest.json")
set(GBB_CGB_HDMA_SCAN_PATH_LABELS "samesuite|magentests|mealybug")
set(GBB_CGB_HDMA_SCAN_SELFTEST_SAMESUITE "${PROJECT_BINARY_DIR}/cgb-hdma-scan-samesuite-selftest")
set(GBB_CGB_HDMA_SCAN_SELFTEST_MAGEN "${PROJECT_BINARY_DIR}/cgb-hdma-scan-magentests-selftest")
set(GBB_CGB_HDMA_SCAN_SELFTEST_DIRECTORY "${PROJECT_BINARY_DIR}/cgb-hdma-scan-directory-selftest")
file(MAKE_DIRECTORY "${GBB_CGB_HDMA_SCAN_SELFTEST_SAMESUITE}/share"
  "${GBB_CGB_HDMA_SCAN_SELFTEST_MAGEN}/share"
  "${GBB_CGB_HDMA_SCAN_SELFTEST_DIRECTORY}/share/SameSuite")
file(COPY_FILE "${PROJECT_SOURCE_DIR}/fixtures/samesuite/gbc_dma_cont.gb"
  "${GBB_CGB_HDMA_SCAN_SELFTEST_SAMESUITE}/share/renamed-payload.bin")
file(COPY_FILE "${GBB_MAGENTESTS_DIR}/hblank_vram_dma.gbc"
  "${GBB_CGB_HDMA_SCAN_SELFTEST_MAGEN}/share/renamed-payload.bin")
file(WRITE "${GBB_CGB_HDMA_SCAN_SELFTEST_DIRECTORY}/share/SameSuite/marker.txt" "marker\n")
function(gbb_add_cgb_hdma_scan_test name code regex scan_dir baseline_manifest)
  set(command "${CMAKE_COMMAND}" "-DGBB_SCAN_DIR=${scan_dir}"
    "-DGBB_FORBIDDEN_MANIFEST=${baseline_manifest}"
    "-DGBB_FORBIDDEN_MANIFESTS=${GBB_CGB_HDMA_SCAN_MANIFESTS}"
    "-DGBB_FORBIDDEN_PATH_LABELS=${GBB_CGB_HDMA_SCAN_PATH_LABELS}"
    -DGBB_FORBIDDEN_LABEL=cgb-hdma
    -P "${GBB_MBC_SCAN_SCRIPT}")
  list(JOIN command "$<SEMICOLON>" joined)
  add_test(NAME ${name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${joined}"
      -DGBB_EXPECT_CODE=${code}
      "-DGBB_EXPECT_REGEX=${regex}"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set_tests_properties(${name} PROPERTIES TIMEOUT 60)
endfunction()
gbb_add_cgb_hdma_scan_test(cgb_hdma_not_installed 0
  "cgb-hdma absent from scanned tree files=[1-9]" "${GBB_LIBBET_INSTALL_CHECK}"
  "${PROJECT_SOURCE_DIR}/fixtures/samesuite/manifest.json")
set_tests_properties(cgb_hdma_not_installed PROPERTIES FIXTURES_REQUIRED libbet_install)
gbb_add_cgb_hdma_scan_test(cgb_hdma_not_installed_selftest 1
  "cgb-hdma-installed: share/renamed-payload.bin" "${GBB_CGB_HDMA_SCAN_SELFTEST_MAGEN}"
  "${PROJECT_SOURCE_DIR}/fixtures/samesuite/manifest.json")
gbb_add_cgb_hdma_scan_test(cgb_hdma_not_installed_samesuite_selftest 1
  "cgb-hdma-installed: share/renamed-payload.bin" "${GBB_CGB_HDMA_SCAN_SELFTEST_SAMESUITE}"
  "${GBB_MAGENTESTS_DIR}/manifest.json")
gbb_add_cgb_hdma_scan_test(cgb_hdma_not_installed_directory_selftest 1
  "cgb-hdma-installed: share/SameSuite/marker.txt" "${GBB_CGB_HDMA_SCAN_SELFTEST_DIRECTORY}"
  "${PROJECT_SOURCE_DIR}/fixtures/samesuite/manifest.json")

# The selected corpus remains repository-only. Compare installed bytes against all four
# admitted manifests, including the six AGE reference PNGs, and keep the existing exact
# installed fixture-child contract. Separate renamed ROM and PNG twins prove hash scanning.
set(GBB_CGB_CORPUS_SCAN_MANIFESTS
  "${PROJECT_SOURCE_DIR}/fixtures/age/manifest.json|${PROJECT_SOURCE_DIR}/fixtures/samesuite/manifest.json|${PROJECT_SOURCE_DIR}/fixtures/mooneye-cgb/manifest.json|${PROJECT_SOURCE_DIR}/fixtures/magentests/manifest.json")
set(GBB_CGB_CORPUS_SCAN_PATH_LABELS "age|samesuite|mooneye-cgb|magentests|mealybug")
set(GBB_CGB_CORPUS_SCAN_ROM_CONTROL "${PROJECT_BINARY_DIR}/cgb-corpus-scan-rom-control")
set(GBB_CGB_CORPUS_SCAN_PNG_CONTROL "${PROJECT_BINARY_DIR}/cgb-corpus-scan-png-control")
file(MAKE_DIRECTORY "${GBB_CGB_CORPUS_SCAN_ROM_CONTROL}/share"
  "${GBB_CGB_CORPUS_SCAN_PNG_CONTROL}/share")
file(COPY_FILE "${PROJECT_SOURCE_DIR}/fixtures/mooneye-cgb/boot_regs-cgb.gb"
  "${GBB_CGB_CORPUS_SCAN_ROM_CONTROL}/share/payload.bin")
file(COPY_FILE "${PROJECT_SOURCE_DIR}/fixtures/age/references/m3-bg-lcdc-cgbBCE.png"
  "${GBB_CGB_CORPUS_SCAN_PNG_CONTROL}/share/payload.bin")
add_test(NAME cgb_corpus_not_installed
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_SCAN_DIR=${GBB_LIBBET_INSTALL_CHECK}"
    "-DGBB_FORBIDDEN_MANIFESTS=${GBB_CGB_CORPUS_SCAN_MANIFESTS}"
    "-DGBB_FORBIDDEN_PATH_LABELS=${GBB_CGB_CORPUS_SCAN_PATH_LABELS}"
    -DGBB_FORBIDDEN_LABEL=cgb-corpus
    -DGBB_EXPECT_FIXTURE_DIRS=tracer|visible-demo|mbc1-continuation
    -P "${GBB_MBC_SCAN_SCRIPT}")
set_tests_properties(cgb_corpus_not_installed PROPERTIES TIMEOUT 60
  FIXTURES_REQUIRED libbet_install
  PASS_REGULAR_EXPRESSION "cgb-corpus absent from scanned tree files=[1-9]")
add_test(NAME cgb_corpus_not_installed_controls
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_SCAN_SCRIPT=${GBB_MBC_SCAN_SCRIPT}"
    "-DGBB_SOURCE_DIR=${PROJECT_SOURCE_DIR}"
    "-DGBB_BUILD_DIR=${PROJECT_BINARY_DIR}"
    "-DGBB_MANIFESTS=${GBB_CGB_CORPUS_SCAN_MANIFESTS}"
    "-DGBB_PATH_LABELS=${GBB_CGB_CORPUS_SCAN_PATH_LABELS}"
    -P "${PROJECT_SOURCE_DIR}/tests/CheckCgbCorpusPackageControls.cmake")
set_tests_properties(cgb_corpus_not_installed_controls PROPERTIES TIMEOUT 30
  PASS_REGULAR_EXPRESSION "cgb-corpus package controls pass renamed-rom=1 renamed-png=1")

# EVID-02 baseline comparator self-tests (D-30, D-31, D-34). Each test runs cmake/VerifyDmgBaseline.cmake
# on committed synthetic fixtures (or a generated variant of them) and asserts the exact exit code
# and failure token through expect_exit.cmake; nothing here touches the real ledger.
set(GBB_BASELINE_SCRIPT "${PROJECT_SOURCE_DIR}/cmake/VerifyDmgBaseline.cmake")
set(GBB_BASELINE_SELFTEST "${PROJECT_SOURCE_DIR}/tests/baseline/selftest")
set(GBB_BASELINE_DIR "${PROJECT_BINARY_DIR}/baseline-selftest")
file(MAKE_DIRECTORY "${GBB_BASELINE_DIR}")

function(gbb_add_baseline_test name code regex)
  set(command "${CMAKE_COMMAND}" "-DGBB_SOURCE_DIR=${PROJECT_SOURCE_DIR}" ${ARGN} -P "${GBB_BASELINE_SCRIPT}")
  list(JOIN command "$<SEMICOLON>" joined)
  add_test(NAME ${name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${joined}"
      -DGBB_EXPECT_CODE=${code}
      "-DGBB_EXPECT_REGEX=${regex}"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set_tests_properties(${name} PROPERTIES TIMEOUT 30)
endfunction()

file(READ "${GBB_BASELINE_SELFTEST}/observed.txt" GBB_BASELINE_OBSERVED)
file(READ "${GBB_BASELINE_SELFTEST}/ledger.txt" GBB_BASELINE_LEDGER)
file(READ "${GBB_BASELINE_SELFTEST}/CHANGES.md" GBB_BASELINE_CHANGES_ROW)
# The committed CHANGES fixture carries one row for the recorded-change variant; every other test
# compares against the same table with that row removed.
string(ASCII 10 GBB_NL)
string(REGEX REPLACE "${GBB_NL}[|] acceptance[^${GBB_NL}]*${GBB_NL}?" "${GBB_NL}"
  GBB_BASELINE_CHANGES_EMPTY "${GBB_BASELINE_CHANGES_ROW}")
file(WRITE "${GBB_BASELINE_DIR}/changes_empty.md" "${GBB_BASELINE_CHANGES_EMPTY}")

gbb_add_baseline_test(dmg_baseline_selftest_pass 0 "baseline status=pass"
  -DGBB_MODE=check
  "-DGBB_OBSERVED=${GBB_BASELINE_SELFTEST}/observed.txt"
  "-DGBB_LEDGER=${GBB_BASELINE_SELFTEST}/ledger.txt"
  "-DGBB_CHANGES=${GBB_BASELINE_DIR}/changes_empty.md")

# One generated variant per failure category. Each differs from the committed synthetic fixtures by
# exactly one fact, so the category it names is the only thing that can make the comparator fail.
string(ASCII 9 GBB_TAB)
set(GBB_PCM_OLD "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")
set(GBB_PCM_NEW "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb")
set(GBB_PCM_OTHER "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc")
set(GBB_BASELINE_ROW_TAIL "| synthetic reason | regression fixture (self-test only) | self-test |\n")

function(gbb_baseline_variant name ledger observed changes)
  file(WRITE "${GBB_BASELINE_DIR}/${name}.ledger.txt" "${ledger}")
  file(WRITE "${GBB_BASELINE_DIR}/${name}.observed.txt" "${observed}")
  file(WRITE "${GBB_BASELINE_DIR}/${name}.changes.md" "${changes}")
endfunction()

function(gbb_add_baseline_variant_test name code regex)
  gbb_add_baseline_test(dmg_baseline_${name} ${code} "${regex}"
    -DGBB_MODE=check
    "-DGBB_OBSERVED=${GBB_BASELINE_DIR}/${name}.observed.txt"
    "-DGBB_LEDGER=${GBB_BASELINE_DIR}/${name}.ledger.txt"
    "-DGBB_CHANGES=${GBB_BASELINE_DIR}/${name}.changes.md")
endfunction()

set(GBB_OBS "${GBB_BASELINE_OBSERVED}")
set(GBB_LED "${GBB_BASELINE_LEDGER}")
set(GBB_CHG "${GBB_BASELINE_CHANGES_EMPTY}")
string(REPLACE "${GBB_PCM_OLD}" "${GBB_PCM_NEW}" GBB_OBS_CHANGED "${GBB_OBS}")
string(REPLACE "${GBB_PCM_OLD}" "${GBB_PCM_NEW}" GBB_LED_CHANGED "${GBB_LED}")

# Observation drift: a digest changed, a ledger key vanished, an unknown key appeared, an inventory name left.
gbb_baseline_variant(modified "${GBB_LED}" "${GBB_OBS_CHANGED}" "${GBB_CHG}")
string(REPLACE "mooneye.daa.frame_generation${GBB_TAB}12\n" "" GBB_OBS_MISSING "${GBB_OBS}")
gbb_baseline_variant(missing "${GBB_LED}" "${GBB_OBS_MISSING}" "${GBB_CHG}")
gbb_baseline_variant(extra "${GBB_LED}" "${GBB_OBS}acceptance.libbet.unexpected${GBB_TAB}1\n" "${GBB_CHG}")
string(REPLACE "inventory.core.beta_test${GBB_TAB}frozen\n" "" GBB_OBS_REMOVED "${GBB_OBS}")
gbb_baseline_variant(inventory_removed "${GBB_LED}" "${GBB_OBS_REMOVED}" "${GBB_CHG}")

# Approved-change protocol: the same ledger edit fails without a CHANGES row and passes with it.
gbb_baseline_variant(changes_unrecorded "${GBB_LED_CHANGED}" "${GBB_OBS_CHANGED}" "${GBB_CHG}")
gbb_baseline_variant(changes_recorded "${GBB_LED_CHANGED}" "${GBB_OBS_CHANGED}" "${GBB_BASELINE_CHANGES_ROW}")
gbb_baseline_variant(changes_noop "${GBB_LED}" "${GBB_OBS}"
  "${GBB_CHG}| acceptance.libbet.pcm_sha256 | ${GBB_PCM_OLD} | ${GBB_PCM_OLD} ${GBB_BASELINE_ROW_TAIL}")
gbb_baseline_variant(changes_inconsistent "${GBB_LED}" "${GBB_OBS}"
  "${GBB_CHG}| acceptance.libbet.pcm_sha256 | ${GBB_PCM_OTHER} | ${GBB_PCM_NEW} ${GBB_BASELINE_ROW_TAIL}")

# Ledger shape: ordering, duplicate key, empty ledger, empty section, empty observations, bad line, bad header.
string(REPLACE
  "inventory.core.alpha_test${GBB_TAB}frozen\ninventory.core.beta_test${GBB_TAB}frozen\n"
  "inventory.core.beta_test${GBB_TAB}frozen\ninventory.core.alpha_test${GBB_TAB}frozen\n"
  GBB_LED_UNSORTED "${GBB_LED}")
gbb_baseline_variant(unsorted "${GBB_LED_UNSORTED}" "${GBB_OBS}" "${GBB_CHG}")
string(REPLACE "bench.tracer.workload${GBB_TAB}original-wram-tracer-1m-half-dots-v1\n"
  "bench.tracer.workload${GBB_TAB}original-wram-tracer-1m-half-dots-v1\nbench.tracer.workload${GBB_TAB}original-wram-tracer-1m-half-dots-v1\n"
  GBB_LED_DUPLICATE "${GBB_LED}")
gbb_baseline_variant(duplicate_key "${GBB_LED_DUPLICATE}" "${GBB_OBS}" "${GBB_CHG}")
gbb_baseline_variant(empty "" "${GBB_OBS}" "${GBB_CHG}")
string(REGEX REPLACE "mooneye[.][^${GBB_NL}]*${GBB_NL}" "" GBB_LED_NO_MOONEYE "${GBB_LED}")
gbb_baseline_variant(empty_section "${GBB_LED_NO_MOONEYE}" "${GBB_OBS}" "${GBB_CHG}")
gbb_baseline_variant(empty_observations "${GBB_LED}" "" "${GBB_CHG}")
string(REPLACE "bench.tracer.workload${GBB_TAB}" "bench.tracer${GBB_TAB}workload${GBB_TAB}" GBB_LED_MALFORMED "${GBB_LED}")
gbb_baseline_variant(malformed_line "${GBB_LED_MALFORMED}" "${GBB_OBS}" "${GBB_CHG}")
string(REPLACE "0123456789abcdef0123456789abcdef01234567" "0123456789abcdef0123456789abcdef0123456"
  GBB_LED_HEADER "${GBB_LED}")
gbb_baseline_variant(header_invalid "${GBB_LED_HEADER}" "${GBB_OBS}" "${GBB_CHG}")

gbb_add_baseline_variant_test(changes_recorded 0 "baseline status=pass")
gbb_add_baseline_variant_test(modified 1 "acceptance=fail.*modified")
gbb_add_baseline_variant_test(missing 1 "mooneye=fail.*missing")
gbb_add_baseline_variant_test(extra 1 "acceptance=fail.*extra")
gbb_add_baseline_variant_test(inventory_removed 1 "inventory=fail.*removed")
gbb_add_baseline_variant_test(changes_unrecorded 1 "unrecorded-change")
gbb_add_baseline_variant_test(unsorted 1 "unsorted-ledger")
gbb_add_baseline_variant_test(duplicate_key 1 "duplicate-key")
gbb_add_baseline_variant_test(empty 1 "empty-ledger")
gbb_add_baseline_variant_test(changes_noop 1 "changes-noop")
gbb_add_baseline_variant_test(changes_inconsistent 1 "changes-inconsistent")
gbb_add_baseline_variant_test(empty_section 1 "empty-section")
gbb_add_baseline_variant_test(empty_observations 1 "empty-observations")
gbb_add_baseline_variant_test(malformed_line 1 "malformed-line")
gbb_add_baseline_variant_test(header_invalid 1 "header-invalid")

# JUnit inventory checks run on a synthetic report: every frozen core name must appear as a testcase
# with no skipped, failure or error child. Plan 07-15 applies the same mode to the real CI reports.
file(READ "${GBB_BASELINE_SELFTEST}/junit.xml" GBB_JUNIT)
set(GBB_BETA_CASE "<testcase name=\"beta_test\" classname=\"beta_test\" time=\"0.01\" status=\"run\"/>")
string(REPLACE "  ${GBB_BETA_CASE}\n" "" GBB_JUNIT_MISSING "${GBB_JUNIT}")
string(REPLACE "${GBB_BETA_CASE}"
  "<testcase name=\"beta_test\" classname=\"beta_test\" time=\"0.01\" status=\"notrun\"><skipped/></testcase>"
  GBB_JUNIT_SKIPPED "${GBB_JUNIT}")
string(REPLACE "${GBB_BETA_CASE}"
  "<testcase name=\"beta_test\" classname=\"beta_test\" time=\"0.01\" status=\"fail\"><failure message=\"x\"/></testcase>"
  GBB_JUNIT_FAILED "${GBB_JUNIT}")
file(WRITE "${GBB_BASELINE_DIR}/junit_missing.xml" "${GBB_JUNIT_MISSING}")
file(WRITE "${GBB_BASELINE_DIR}/junit_skipped.xml" "${GBB_JUNIT_SKIPPED}")
file(WRITE "${GBB_BASELINE_DIR}/junit_failed.xml" "${GBB_JUNIT_FAILED}")

function(gbb_add_baseline_junit_test name code regex report)
  gbb_add_baseline_test(dmg_baseline_${name} ${code} "${regex}"
    -DGBB_MODE=junit -DGBB_INVENTORY=core
    "-DGBB_LEDGER=${GBB_BASELINE_SELFTEST}/ledger.txt"
    "-DGBB_JUNIT=${report}")
endfunction()
gbb_add_baseline_junit_test(junit_pass 0 "baseline junit=ok" "${GBB_BASELINE_SELFTEST}/junit.xml")
gbb_add_baseline_junit_test(junit_missing 1 "junit-missing" "${GBB_BASELINE_DIR}/junit_missing.xml")
gbb_add_baseline_junit_test(junit_skipped 1 "junit-skipped" "${GBB_BASELINE_DIR}/junit_skipped.xml")
gbb_add_baseline_junit_test(junit_failed 1 "junit-failed" "${GBB_BASELINE_DIR}/junit_failed.xml")

# Names-mode pre-gate controls (CIQ-02): the json-v1 listing is compared as a subset of the frozen
# ledger, so extras are informational and a missing derived name or an empty listing is refused. The
# synthetic ledger derives alpha_test and beta_test for the core inventory; gamma_test is player.
function(gbb_baseline_names_json name)
  set(entries "")
  foreach(test_name IN LISTS ARGN)
    if(entries STREQUAL "")
      set(entries "{\"name\":\"${test_name}\"}")
    else()
      string(APPEND entries ",{\"name\":\"${test_name}\"}")
    endif()
  endforeach()
  file(WRITE "${GBB_BASELINE_DIR}/${name}.json" "{\"tests\":[${entries}]}\n")
endfunction()

function(gbb_add_baseline_names_test name code regex platform)
  gbb_add_baseline_test(dmg_baseline_names_${name} ${code} "${regex}"
    -DGBB_MODE=names
    "-DGBB_CTEST_JSON=${GBB_BASELINE_DIR}/${name}.json"
    "-DGBB_LEDGER=${GBB_BASELINE_SELFTEST}/ledger.txt"
    "-DGBB_PLATFORM=${platform}")
endfunction()

gbb_baseline_names_json(pass alpha_test beta_test)
gbb_baseline_names_json(extra alpha_test beta_test posix_only_test)
gbb_baseline_names_json(missing alpha_test)
gbb_baseline_names_json(empty)
gbb_baseline_names_json(windows_extras alpha_test beta_test installed_host_smoke)
gbb_add_baseline_names_test(pass 0 "baseline status=pass" posix)
gbb_add_baseline_names_test(extra 0 "names-extra: 1" posix)
gbb_add_baseline_names_test(missing 1 "names-missing:" posix)
gbb_add_baseline_names_test(empty 1 "names-empty:" posix)
gbb_add_baseline_names_test(windows_extras 0 "names-extra: 1" windows)

# The live EVID-02 check (D-31, D-33): recomputes every observation from this build and compares it
# with the frozen tests/baseline/dmg-cpu-b-v1.txt. One ledger serves every OS, so the same test and
# the same expected line run on Linux, macOS and Windows.
add_test(NAME dmg_baseline
  COMMAND ${CMAKE_COMMAND}
    -DGBB_MODE=check
    -DGBB_SOURCE_DIR=${PROJECT_SOURCE_DIR}
    -DGBB_RUNNER=$<TARGET_FILE:gabbaboy-runner>
    -DGBB_MEASURE=$<TARGET_FILE:measure_core>
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyDmgBaseline.cmake)
set_tests_properties(dmg_baseline PROPERTIES TIMEOUT 300
  PASS_REGULAR_EXPRESSION "baseline status=pass")

# include(), not add_subdirectory(): ExpectedTests.cmake reads this directory's TESTS property only.
include(${CMAKE_CURRENT_LIST_DIR}/acceptance/CMakeLists.txt)

# No host clock in the portable core (D-13). The RTC advances only from emulated time, so the
# source layer rejects host time headers and calls in src/core and the public header, and the
# object layer rejects linked clock, sleep and environment symbols in the compiled core library.
# Two negative controls prove the checks can fail: a scratch source with the forbidden header and
# call, and an injected symbol list. Both exit through expect_exit.cmake with the exact code 1.
set(GBB_NO_HOST_CLOCK_SCRIPT "${PROJECT_SOURCE_DIR}/cmake/CheckCoreNoHostClock.cmake")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${GBB_NO_HOST_CLOCK_SCRIPT})
add_test(NAME no_host_clock
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_SOURCE_DIRS=${PROJECT_SOURCE_DIR}/src/core$<SEMICOLON>${PROJECT_SOURCE_DIR}/include/gabbaboy"
    "-DGBB_CORE_LIBRARY=$<TARGET_FILE:gabbaboy_core>"
    "-DGBB_NM=${CMAKE_NM}"
    "-DGBB_LINKER=${CMAKE_LINKER}"
    "-DGBB_C_COMPILER=${CMAKE_C_COMPILER}"
    -P ${GBB_NO_HOST_CLOCK_SCRIPT})

file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/no-host-clock-selftest")
file(WRITE "${PROJECT_BINARY_DIR}/no-host-clock-selftest/bad.c"
  "#include <time.h>\nint host_seconds(void) { return (int)time(NULL); }\n")
add_test(NAME no_host_clock_selftest
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_SOURCE_DIRS=${PROJECT_BINARY_DIR}/no-host-clock-selftest;-DGBB_SYMBOLS_FILE=;-P;${GBB_NO_HOST_CLOCK_SCRIPT}"
    -DGBB_EXPECT_CODE=1
    -DGBB_EXPECT_REGEX=no-host-clock-include
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)

file(WRITE "${PROJECT_BINARY_DIR}/no-host-clock-selftest/symbols.txt" "_time\n_malloc\n")
add_test(NAME no_host_clock_symbol_selftest
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_SYMBOLS_FILE=${PROJECT_BINARY_DIR}/no-host-clock-selftest/symbols.txt;-P;${GBB_NO_HOST_CLOCK_SCRIPT}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=no-host-clock-symbol: time"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)

# A "/*" inside a // comment must not hide the code after it from the source layer.
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/no-host-clock-comment-selftest")
file(WRITE "${PROJECT_BINARY_DIR}/no-host-clock-comment-selftest/bad.c"
  "// a line comment that mentions /* must not open a block comment\n"
  "long host_ticks(void) { return (long)clock(); }\n"
  "/* a later block comment */\n")
add_test(NAME no_host_clock_comment_selftest
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_SOURCE_DIRS=${PROJECT_BINARY_DIR}/no-host-clock-comment-selftest;-DGBB_SYMBOLS_FILE=;-P;${GBB_NO_HOST_CLOCK_SCRIPT}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=no-host-clock-call: [^\n]*bad[.]c [(]clock[)]"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)

# The Phase 9 evidence ledger cites registered test names in its claim tables (T-09-34). A rename
# or removal must fail here rather than leave the ledger claiming evidence that no longer runs.
set(GBB_EVIDENCE_LEDGER_SCRIPT "${PROJECT_SOURCE_DIR}/cmake/VerifyEvidenceLedger.cmake")
set(GBB_EVIDENCE_INVENTORIES
  "${PROJECT_SOURCE_DIR}/tests/expected-tests.txt$<SEMICOLON>${PROJECT_SOURCE_DIR}/tests/player/expected-tests.txt")
add_test(NAME mbc3_rtc_evidence_ledger_names
  COMMAND ${CMAKE_COMMAND}
    -DGBB_LEDGER=${PROJECT_SOURCE_DIR}/docs/mbc3-rtc-evidence.md
    "-DGBB_INVENTORIES=${GBB_EVIDENCE_INVENTORIES}"
    -P ${GBB_EVIDENCE_LEDGER_SCRIPT})
set_tests_properties(mbc3_rtc_evidence_ledger_names PROPERTIES
  PASS_REGULAR_EXPRESSION "evidence-ledger pass names=[1-9]")

file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/evidence-ledger-selftest")
file(WRITE "${PROJECT_BINARY_DIR}/evidence-ledger-selftest/ledger.md"
  "## Claim table\n\n| Claim | Tests |\n|---|---|\n| renamed test | `rtc_latch_edges`, `rtc_no_such_test` |\n")
add_test(NAME mbc3_rtc_evidence_ledger_selftest
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_LEDGER=${PROJECT_BINARY_DIR}/evidence-ledger-selftest/ledger.md;-DGBB_INVENTORIES=${PROJECT_SOURCE_DIR}/tests/expected-tests.txt;-P;${GBB_EVIDENCE_LEDGER_SCRIPT}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=evidence-ledger-unregistered: rtc_no_such_test"
    "-DGBB_FORBID_REGEX=unregistered: rtc_latch_edges"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)

# The host guide must name only declared symbols and example variables and keep every RTC behavior the header promises
# (catch-up rules, error codes, battery image layout), so its adequacy is a CI result.
set(GBB_DOC_CONTRACT_SCRIPT "${PROJECT_SOURCE_DIR}/cmake/VerifyDocContract.cmake")
set(GBB_NATIVE_GUIDE_RTC_PHRASES
  "`gbb_rtc_catch_up` applies host wall-clock time"
  "(`$0F`, `$10`)"
  "non-negative whole-second elapsed value"
  "once per open"
  "two calls add twice"
  "as an input event"
  "A negative value returns `GBB_INVALID_ARGUMENT` and changes nothing"
  "returns `GBB_NO_RTC`"
  "never advances it"
  "`GBB_RTC_BLOCK_SIZE`-byte clock block"
  "(the block alone for `$0F`)"
  "never reads the host clock")
add_test(NAME native_guide_rtc_contract
  COMMAND ${CMAKE_COMMAND}
    -DGBB_DOC=${PROJECT_SOURCE_DIR}/docs/native-integration.md
    "-DGBB_DECLARATIONS=${PROJECT_SOURCE_DIR}/include/gabbaboy/gabbaboy.h;${PROJECT_SOURCE_DIR}/examples/relocated-c/CMakeLists.txt"
    "-DGBB_REQUIRED=${GBB_NATIVE_GUIDE_RTC_PHRASES}"
    "-DGBB_SCOPE_START=`gbb_rtc_catch_up` applies host wall-clock time"
    -P ${GBB_DOC_CONTRACT_SCRIPT})
set_tests_properties(native_guide_rtc_contract PROPERTIES
  PASS_REGULAR_EXPRESSION "doc-contract pass identifiers=[1-9][0-9]* phrases=12[^0-9]")

file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/doc-contract-selftest")
file(WRITE "${PROJECT_BINARY_DIR}/doc-contract-selftest/guide.md"
  "Call `gbb_rtc_catch_up`, then\n  `gbb_no_such_call` once per\n  open.\n")
add_test(NAME doc_contract_undeclared_selftest
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_DOC=${PROJECT_BINARY_DIR}/doc-contract-selftest/guide.md;-DGBB_DECLARATIONS=${PROJECT_SOURCE_DIR}/include/gabbaboy/gabbaboy.h;-DGBB_REQUIRED=once per open;-P;${GBB_DOC_CONTRACT_SCRIPT}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=doc-contract-undeclared: gbb_no_such_call"
    "-DGBB_FORBID_REGEX=undeclared: gbb_rtc_catch_up|doc-contract-missing"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
add_test(NAME doc_contract_missing_selftest
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_DOC=${PROJECT_BINARY_DIR}/doc-contract-selftest/guide.md;-DGBB_DECLARATIONS=${PROJECT_SOURCE_DIR}/include/gabbaboy/gabbaboy.h;-DGBB_REQUIRED=two calls add twice;-P;${GBB_DOC_CONTRACT_SCRIPT}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=doc-contract-missing: two calls add twice"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)

# Each rule that could pass vacuously has its own failing control.
set(GBB_DOC_SELFTEST "${PROJECT_BINARY_DIR}/doc-contract-selftest")
file(WRITE "${GBB_DOC_SELFTEST}/ghost.h" "/* gbb_ghost_call was renamed */\n// gbb_line_ghost /* still a comment\nint gbb_real_call(void);\n")
file(WRITE "${GBB_DOC_SELFTEST}/comment.md" "Call `gbb_real_call`, not `gbb_line_ghost`.\n")
add_test(NAME doc_contract_comment_only_selftest
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_DOC=${GBB_DOC_SELFTEST}/comment.md;-DGBB_DECLARATIONS=${GBB_DOC_SELFTEST}/ghost.h;-DGBB_REQUIRED=Call;-P;${GBB_DOC_CONTRACT_SCRIPT}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=doc-contract-undeclared: gbb_line_ghost"
    "-DGBB_FORBID_REGEX=undeclared: gbb_real_call"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
file(WRITE "${GBB_DOC_SELFTEST}/prefix.md" "Call `gbb_rtc` and `libgbb_ghost_tail`.\n")
add_test(NAME doc_contract_word_boundary_selftest
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_DOC=${GBB_DOC_SELFTEST}/prefix.md;-DGBB_DECLARATIONS=${PROJECT_SOURCE_DIR}/include/gabbaboy/gabbaboy.h;-DGBB_REQUIRED=Call;-P;${GBB_DOC_CONTRACT_SCRIPT}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=doc-contract-undeclared: gbb_rtc[^_]"
    "-DGBB_FORBID_REGEX=gbb_ghost_tail"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
add_test(NAME doc_contract_empty_phrase_selftest
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_DOC=${GBB_DOC_SELFTEST}/guide.md;-DGBB_DECLARATIONS=${PROJECT_SOURCE_DIR}/include/gabbaboy/gabbaboy.h;-DGBB_REQUIRED=  ;-P;${GBB_DOC_CONTRACT_SCRIPT}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=doc-contract-empty-phrase"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
file(WRITE "${GBB_DOC_SELFTEST}/scope.md" "Call it once per open.\n\nThe `gbb_rtc_catch_up` rule:\n<!-- once per open -->\nsee above.\n")
add_test(NAME doc_contract_scope_selftest
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_DOC=${GBB_DOC_SELFTEST}/scope.md;-DGBB_DECLARATIONS=${PROJECT_SOURCE_DIR}/include/gabbaboy/gabbaboy.h;-DGBB_REQUIRED=once per open;-DGBB_SCOPE_START=The `gbb_rtc_catch_up` rule;-P;${GBB_DOC_CONTRACT_SCRIPT}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=doc-contract-missing: once per open"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)

# Hosted ASan runs the whole suite in linux-asan-ubsan-tests; serially it used about 20 minutes and timed out on
# a slow runner (LESSONS GB-CI-004, GB-CI-010). The contract keeps the ASan ctest step parallel. The workflow declares its own identifiers, so only the scoped phrase is checked.
set(GBB_CI_WORKFLOW "${PROJECT_SOURCE_DIR}/.github/workflows/ci.yml")
set(GBB_CI_ASAN_PHRASE "ctest --preset phase1-asan --parallel 4")
add_test(NAME ci_asan_parallel_contract
  COMMAND ${CMAKE_COMMAND}
    -DGBB_DOC=${GBB_CI_WORKFLOW}
    -DGBB_DECLARATIONS=${GBB_CI_WORKFLOW}
    "-DGBB_REQUIRED=${GBB_CI_ASAN_PHRASE}"
    "-DGBB_SCOPE_START=name: linux-asan-ubsan-tests"
    -P ${GBB_DOC_CONTRACT_SCRIPT})
set_tests_properties(ci_asan_parallel_contract PROPERTIES
  PASS_REGULAR_EXPRESSION "doc-contract pass identifiers=[0-9]+ phrases=1[^0-9]")
file(READ "${GBB_CI_WORKFLOW}" GBB_CI_WORKFLOW_TEXT)
string(REPLACE "phase1-asan --parallel 4" "phase1-asan" GBB_CI_WORKFLOW_SERIAL "${GBB_CI_WORKFLOW_TEXT}")
file(WRITE "${GBB_DOC_SELFTEST}/ci-serial.yml" "${GBB_CI_WORKFLOW_SERIAL}")
add_test(NAME ci_asan_parallel_serial_selftest
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_DOC=${GBB_DOC_SELFTEST}/ci-serial.yml;-DGBB_DECLARATIONS=${GBB_DOC_SELFTEST}/ci-serial.yml;-DGBB_REQUIRED=${GBB_CI_ASAN_PHRASE};-DGBB_SCOPE_START=name: linux-asan-ubsan-tests;-P;${GBB_DOC_CONTRACT_SCRIPT}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=doc-contract-missing: ctest --preset phase1-asan --parallel 4"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${GBB_CI_WORKFLOW}")
# The CMake 3.25.3 floor job runs the whole suite twice (built and relocated) under a 40-minute timeout; serially it
# took 20-40 minutes and timed out on slow runners (LESSONS GB-CI-010). The job environment keeps every ctest call
# parallel; the serial selftest proves the contract can fail.
set(GBB_CI_FLOOR_PHRASE "CTEST_PARALLEL_LEVEL: 4")
add_test(NAME ci_floor_parallel_contract
  COMMAND ${CMAKE_COMMAND}
    -DGBB_DOC=${GBB_CI_WORKFLOW}
    -DGBB_DECLARATIONS=${GBB_CI_WORKFLOW}
    "-DGBB_REQUIRED=${GBB_CI_FLOOR_PHRASE}"
    "-DGBB_SCOPE_START=name: cmake-floor-3.25.3"
    -P ${GBB_DOC_CONTRACT_SCRIPT})
set_tests_properties(ci_floor_parallel_contract PROPERTIES
  PASS_REGULAR_EXPRESSION "doc-contract pass identifiers=[0-9]+ phrases=1[^0-9]")
string(REPLACE "CTEST_PARALLEL_LEVEL: 4" "CTEST_PARALLEL_LEVEL: 1" GBB_CI_FLOOR_SERIAL "${GBB_CI_WORKFLOW_TEXT}")
file(WRITE "${GBB_DOC_SELFTEST}/ci-floor-serial.yml" "${GBB_CI_FLOOR_SERIAL}")
add_test(NAME ci_floor_parallel_serial_selftest
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_DOC=${GBB_DOC_SELFTEST}/ci-floor-serial.yml;-DGBB_DECLARATIONS=${GBB_DOC_SELFTEST}/ci-floor-serial.yml;-DGBB_REQUIRED=${GBB_CI_FLOOR_PHRASE};-DGBB_SCOPE_START=name: cmake-floor-3.25.3;-P;${GBB_DOC_CONTRACT_SCRIPT}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=doc-contract-missing: CTEST_PARALLEL_LEVEL: 4"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
add_test(NAME ci_floor_relocated_suite_contract
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cmake-floor-policy.py" --self-test)
set_tests_properties(ci_floor_relocated_suite_contract PROPERTIES
  TIMEOUT 10
  PASS_REGULAR_EXPRESSION "cmake-floor policy pass full-suite=relocated installed-inventory=ok controls=[0-9]+"
  LABELS "planning")

# Each native job runs the full suite, which serially took about 20 minutes of the CI critical path. The job
# environment keeps its ctest calls parallel, like the floor job; each serial selftest blanks that one job's
# setting and proves its contract can fail.
foreach(gbb_native_job IN ITEMS native-linux-x64 native-macos-arm64 native-windows-x64)
  string(REPLACE "-" "_" gbb_native_id "${gbb_native_job}")
  add_test(NAME ci_${gbb_native_id}_parallel_contract
    COMMAND ${CMAKE_COMMAND}
      -DGBB_DOC=${GBB_CI_WORKFLOW}
      -DGBB_DECLARATIONS=${GBB_CI_WORKFLOW}
      "-DGBB_REQUIRED=${GBB_CI_FLOOR_PHRASE}"
      "-DGBB_SCOPE_START=name: ${gbb_native_job}\n"
      -P ${GBB_DOC_CONTRACT_SCRIPT})
  set_tests_properties(ci_${gbb_native_id}_parallel_contract PROPERTIES
    PASS_REGULAR_EXPRESSION "doc-contract pass identifiers=[0-9]+ phrases=1[^0-9]")
  string(FIND "${GBB_CI_WORKFLOW_TEXT}" "name: ${gbb_native_job}\n" gbb_native_at)
  if(gbb_native_at EQUAL -1)
    message(FATAL_ERROR "ci.yml has no job named ${gbb_native_job}")
  endif()
  string(SUBSTRING "${GBB_CI_WORKFLOW_TEXT}" 0 ${gbb_native_at} gbb_native_before)
  string(SUBSTRING "${GBB_CI_WORKFLOW_TEXT}" ${gbb_native_at} -1 gbb_native_after)
  string(FIND "${gbb_native_after}" "CTEST_PARALLEL_LEVEL: 4" gbb_native_level_at)
  string(SUBSTRING "${gbb_native_after}" 0 ${gbb_native_level_at} gbb_native_head)
  math(EXPR gbb_native_tail_at "${gbb_native_level_at} + 23")
  string(SUBSTRING "${gbb_native_after}" ${gbb_native_tail_at} -1 gbb_native_tail)
  file(WRITE "${GBB_DOC_SELFTEST}/ci-${gbb_native_job}-serial.yml"
    "${gbb_native_before}${gbb_native_head}CTEST_PARALLEL_LEVEL: 1${gbb_native_tail}")
  add_test(NAME ci_${gbb_native_id}_parallel_serial_selftest
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_DOC=${GBB_DOC_SELFTEST}/ci-${gbb_native_job}-serial.yml;-DGBB_DECLARATIONS=${GBB_DOC_SELFTEST}/ci-${gbb_native_job}-serial.yml;-DGBB_REQUIRED=${GBB_CI_FLOOR_PHRASE};-DGBB_SCOPE_START=name: ${gbb_native_job}\n;-P;${GBB_DOC_CONTRACT_SCRIPT}"
      -DGBB_EXPECT_CODE=1
      "-DGBB_EXPECT_REGEX=doc-contract-missing: CTEST_PARALLEL_LEVEL: 4"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
endforeach()

# CGB host-guide contract (D-28): the CGB section of the integration guide names only declared symbols
# and keeps each promise the header makes about the info API, PGB rejection, frame copy, banking and
# deferred registers. The missing-phrase selftest proves the check can fail.
set(GBB_NATIVE_GUIDE_CGB_PHRASES
  "sets it to 28"
  "outputs unchanged on error"
  "returns `GBB_UNSUPPORTED_EXECUTION_MODE`"
  "returns `GBB_UNSUPPORTED_PROFILE` on the CGB profile"
  "follows the selected WRAM bank"
  "returns a documented value instead of"
  "bit 15 is rejected, not masked"
  "a set never recolours a completed frame"
  "minimum pitch is 320 bytes"
  "master half-dots at both speeds")
list(LENGTH GBB_NATIVE_GUIDE_CGB_PHRASES GBB_NATIVE_GUIDE_CGB_PHRASE_COUNT)
set(GBB_NATIVE_GUIDE_CGB_SCOPE "The CGB-CPU-E profile is selected with")
set(GBB_NATIVE_GUIDE_CGB_DECLS
  "${PROJECT_SOURCE_DIR}/include/gabbaboy/gabbaboy.h;${PROJECT_SOURCE_DIR}/examples/relocated-c/CMakeLists.txt")
add_test(NAME cgb_native_guide_contract
  COMMAND ${CMAKE_COMMAND}
    -DGBB_DOC=${PROJECT_SOURCE_DIR}/docs/native-integration.md
    "-DGBB_DECLARATIONS=${GBB_NATIVE_GUIDE_CGB_DECLS}"
    "-DGBB_REQUIRED=${GBB_NATIVE_GUIDE_CGB_PHRASES}"
    "-DGBB_SCOPE_START=${GBB_NATIVE_GUIDE_CGB_SCOPE}"
    -P ${GBB_DOC_CONTRACT_SCRIPT})
set_tests_properties(cgb_native_guide_contract PROPERTIES
  PASS_REGULAR_EXPRESSION "doc-contract pass identifiers=[1-9][0-9]* phrases=${GBB_NATIVE_GUIDE_CGB_PHRASE_COUNT}[^0-9]")
file(READ "${PROJECT_SOURCE_DIR}/docs/native-integration.md" gbb_cgb_guide_text)
set(gbb_cgb_guide_anchor "outputs unchanged on error")
string(FIND "${gbb_cgb_guide_text}" "${gbb_cgb_guide_anchor}" gbb_cgb_first)
string(FIND "${gbb_cgb_guide_text}" "${gbb_cgb_guide_anchor}" gbb_cgb_last REVERSE)
if(gbb_cgb_first EQUAL -1 OR NOT gbb_cgb_first EQUAL gbb_cgb_last)
  message(FATAL_ERROR "CGB guide selftest anchor '${gbb_cgb_guide_anchor}' must occur exactly once")
endif()
string(REPLACE "${gbb_cgb_guide_anchor}" "outputs kept" gbb_cgb_guide_missing_text "${gbb_cgb_guide_text}")
file(WRITE "${PROJECT_BINARY_DIR}/cgb-guide-selftest/missing.md" "${gbb_cgb_guide_missing_text}")
add_test(NAME cgb_native_guide_contract_missing_selftest
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_DOC=${PROJECT_BINARY_DIR}/cgb-guide-selftest/missing.md;-DGBB_DECLARATIONS=${GBB_NATIVE_GUIDE_CGB_DECLS};-DGBB_REQUIRED=outputs unchanged on error;-DGBB_SCOPE_START=${GBB_NATIVE_GUIDE_CGB_SCOPE};-P;${GBB_DOC_CONTRACT_SCRIPT}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=doc-contract-missing: outputs unchanged on error"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)

# Half-dot timeline ADR (D-070, D-20, D-21): the doc section may name only macros declared in the core,
# and must keep each rule the ADR states. The static asserts in src/core/gabbaboy.c make the numbers
# compile-time facts; a mutant TU (below) proves they can fail.
set(GBB_ADR_DOC "${PROJECT_SOURCE_DIR}/docs/cgb-profile.md")
set(GBB_ADR_SCOPE_START "The `uint64_t` half-dot master timeline")
set(GBB_ADR_HALF_DOT_PHRASES
  "single clock for normal and double speed"
  "`GBB_MASTER_HALF_DOTS_PER_SECOND` is 2^23"
  "`GBB_HALF_DOTS_PER_T_NORMAL` (2)"
  "`GBB_HALF_DOTS_PER_T_DOUBLE` (1)"
  "`GBB_T_PER_M` (4)"
  "`GBB_HALF_DOTS_PER_DOT` (2)"
  "140448 half-dots"
  "never reads `double_speed`")
list(LENGTH GBB_ADR_HALF_DOT_PHRASES GBB_ADR_HALF_DOT_PHRASE_COUNT)
add_test(NAME cgb_adr_half_dot_contract
  COMMAND ${CMAKE_COMMAND}
    -DGBB_DOC=${GBB_ADR_DOC}
    "-DGBB_DECLARATIONS=${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c;${PROJECT_SOURCE_DIR}/include/gabbaboy/gabbaboy.h"
    "-DGBB_REQUIRED=${GBB_ADR_HALF_DOT_PHRASES}"
    "-DGBB_SCOPE_START=${GBB_ADR_SCOPE_START}"
    -P ${GBB_DOC_CONTRACT_SCRIPT})
set_tests_properties(cgb_adr_half_dot_contract PROPERTIES
  PASS_REGULAR_EXPRESSION "doc-contract pass identifiers=[1-9][0-9]* phrases=${GBB_ADR_HALF_DOT_PHRASE_COUNT}[^0-9]")

# Negative controls for the ADR contract: each doc copy breaks exactly one rule, so a pass cannot come
# from a check that never fails.
file(READ "${GBB_ADR_DOC}" gbb_adr_doc_text)
set(GBB_ADR_SELFTEST_DIR "${PROJECT_BINARY_DIR}/cgb-adr-selftest")
foreach(anchor IN ITEMS "`GBB_T_PER_M` (4)" "single clock for normal and double speed")
  string(FIND "${gbb_adr_doc_text}" "${anchor}" gbb_adr_first)
  string(FIND "${gbb_adr_doc_text}" "${anchor}" gbb_adr_last REVERSE)
  if(gbb_adr_first EQUAL -1 OR NOT gbb_adr_first EQUAL gbb_adr_last)
    message(FATAL_ERROR "ADR selftest anchor '${anchor}' must occur exactly once in ${GBB_ADR_DOC}")
  endif()
endforeach()
string(REPLACE "`GBB_T_PER_M` (4)" "`GBB_NO_SUCH_TIMELINE_MACRO` (4)" gbb_adr_undeclared_text "${gbb_adr_doc_text}")
string(REPLACE "single clock for normal and double speed" "clock" gbb_adr_missing_text "${gbb_adr_doc_text}")
file(WRITE "${GBB_ADR_SELFTEST_DIR}/undeclared.md" "${gbb_adr_undeclared_text}")
file(WRITE "${GBB_ADR_SELFTEST_DIR}/missing.md" "${gbb_adr_missing_text}")
foreach(kind IN ITEMS undeclared missing)
  if(kind STREQUAL "undeclared")
    set(gbb_adr_regex "doc-contract-undeclared: GBB_NO_SUCH_TIMELINE_MACRO")
  else()
    set(gbb_adr_regex "doc-contract-missing: single clock for normal and double speed")
  endif()
  add_test(NAME cgb_adr_half_dot_contract_${kind}_selftest
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_DOC=${GBB_ADR_SELFTEST_DIR}/${kind}.md;-DGBB_DECLARATIONS=${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c;-DGBB_REQUIRED=single clock for normal and double speed;-DGBB_SCOPE_START=${GBB_ADR_SCOPE_START};-P;${GBB_DOC_CONTRACT_SCRIPT}"
      -DGBB_EXPECT_CODE=1
      "-DGBB_EXPECT_REGEX=${gbb_adr_regex}"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
endforeach()

# Static-assert mutant: the core with the double-speed T-cycle changed from 1 to 2 half-dots must fail to
# compile on a "half-dot timeline:" assert. The library is EXCLUDE_FROM_ALL and never installed.
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c)
file(READ ${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c gbb_adr_core_text)
set(gbb_adr_anchor "#define GBB_HALF_DOTS_PER_T_DOUBLE 1u")
string(FIND "${gbb_adr_core_text}" "${gbb_adr_anchor}" gbb_adr_first)
string(FIND "${gbb_adr_core_text}" "${gbb_adr_anchor}" gbb_adr_last REVERSE)
if(gbb_adr_first EQUAL -1 OR NOT gbb_adr_first EQUAL gbb_adr_last)
  message(FATAL_ERROR "ADR mutant anchor '${gbb_adr_anchor}' must occur exactly once in src/core/gabbaboy.c")
endif()
string(REPLACE "${gbb_adr_anchor}" "#define GBB_HALF_DOTS_PER_T_DOUBLE 2u" gbb_adr_mutant_text "${gbb_adr_core_text}")
file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_adr_mutant.c "${gbb_adr_mutant_text}")
add_library(gabbaboy_core_adr_mutant STATIC EXCLUDE_FROM_ALL ${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_adr_mutant.c)
target_include_directories(gabbaboy_core_adr_mutant PUBLIC ${PROJECT_SOURCE_DIR}/include)
target_compile_features(gabbaboy_core_adr_mutant PUBLIC c_std_17)
set_target_properties(gabbaboy_core_adr_mutant PROPERTIES C_EXTENSIONS OFF)
target_compile_definitions(gabbaboy_core_adr_mutant PRIVATE GBB_BUILD_REVISION="adr-mutant" GBB_BUILD_QUALIFIED=0)
add_test(NAME cgb_adr_half_dot_static_assert_mutant
  COMMAND ${CMAKE_COMMAND} --build ${PROJECT_BINARY_DIR} --target gabbaboy_core_adr_mutant)
set_tests_properties(cgb_adr_half_dot_static_assert_mutant PROPERTIES
  PASS_REGULAR_EXPRESSION "half-dot timeline:" TIMEOUT 180)

# Model-gate scanner (CGB-02, decision D-08). Stdlib-only Python run with -I; every negative
# control goes through expect_exit.cmake so it must fail with exactly the expected reason.
set(GBB_MODEL_GATE_SCANNER "${PROJECT_SOURCE_DIR}/tests/scripts/verify-model-gates.py")
set(GBB_MODEL_GATE_DIR "${PROJECT_BINARY_DIR}/model-gates")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${GBB_MODEL_GATE_SCANNER}")

function(gbb_add_model_gate_test name code regex)
  set(command "${Python3_EXECUTABLE}" -I "${GBB_MODEL_GATE_SCANNER}" ${ARGN})
  list(JOIN command "$<SEMICOLON>" joined)
  add_test(NAME ${name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${joined}"
      -DGBB_EXPECT_CODE=${code}
      "-DGBB_EXPECT_REGEX=${regex}"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set_tests_properties(${name} PROPERTIES TIMEOUT 60)
endfunction()

function(gbb_add_model_gate_count_test name regex)
  set(command "${Python3_EXECUTABLE}" -I "${GBB_MODEL_GATE_SCANNER}" ${ARGN})
  list(JOIN command "$<SEMICOLON>" joined)
  add_test(NAME ${name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${joined}"
      -DGBB_EXPECT_CODE=0
      "-DGBB_EXPECT_REGEX=${regex}"
      -DGBB_EXPECT_MIN_KEY=functions
      -DGBB_EXPECT_MIN_VALUE=126
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set_tests_properties(${name} PROPERTIES TIMEOUT 60)
endfunction()

# Tracer corpus: two tagged functions, a matching doc, and a copy whose GATE-01 class is wrong.
file(MAKE_DIRECTORY "${GBB_MODEL_GATE_DIR}")
set(GBB_MODEL_GATE_TRACER_SOURCE [=[
/* MODEL: BOTH GATE-00 basis="model-neutral function" */
static int neutral(int x) { return x + 1; }

/* MODEL: DMG_ONLY GATE-01 GUARD=model_is_dmg */
static int dmg_only(int model) {
    if (model_is_dmg(model)) return 1;
    return 0;
}
]=])
set(GBB_MODEL_GATE_TRACER_DOC [=[
# Tracer corpus
<!-- model-gates-begin -->
| Gate | Class | Guard | Resolution | Site | Note |
| --- | --- | --- | --- | --- | --- |
| GATE-00 | BOTH | - | basis="model-neutral function" | any | shared |
| GATE-01 | DMG_ONLY | model_is_dmg | - | dmg_only | tracer |
<!-- model-gates-end -->
]=])
string(REPLACE "| GATE-01 | DMG_ONLY |" "| GATE-01 | BOTH |"
  GBB_MODEL_GATE_TRACER_DOC_BAD "${GBB_MODEL_GATE_TRACER_DOC}")
file(WRITE "${GBB_MODEL_GATE_DIR}/tracer.c" "${GBB_MODEL_GATE_TRACER_SOURCE}")
file(WRITE "${GBB_MODEL_GATE_DIR}/tracer.md" "${GBB_MODEL_GATE_TRACER_DOC}")
file(WRITE "${GBB_MODEL_GATE_DIR}/tracer-bad.md" "${GBB_MODEL_GATE_TRACER_DOC_BAD}")

gbb_add_model_gate_test(model_gates_tracer_pass 0 "model-gates pass functions=2"
  --source "${GBB_MODEL_GATE_DIR}/tracer.c" --doc "${GBB_MODEL_GATE_DIR}/tracer.md")
gbb_add_model_gate_test(model_gates_tracer_doc_mismatch 1 "gate-doc-mismatch"
  --source "${GBB_MODEL_GATE_DIR}/tracer.c" --doc "${GBB_MODEL_GATE_DIR}/tracer-bad.md")
# The real core and the real gate table (Plan 10-02): every function and model-differing branch is tagged.
gbb_add_model_gate_count_test(model_gates "model-gates pass functions=[0-9]+ gates=")
gbb_add_model_gate_count_test(model_gates_selftest
  "model-gates self-test pass mutants=[1-9][0-9]* functions=[0-9]+" --self-test)

# Real-file negative controls (Plan 10-02). Each mutant is a configure-time copy of the real source or
# doc under build/model-gates/real, with its anchor asserted to occur exactly once (forward and
# REVERSE) so a drifted anchor fails the configure instead of building an unmutated "mutant".
set(GBB_MODEL_GATE_REAL_DIR "${GBB_MODEL_GATE_DIR}/real")
set(GBB_MODEL_GATE_REAL_SOURCE "${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c")
set(GBB_MODEL_GATE_REAL_DOC "${PROJECT_SOURCE_DIR}/docs/model-gates.md")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
  "${GBB_MODEL_GATE_REAL_SOURCE}" "${GBB_MODEL_GATE_REAL_DOC}")
file(MAKE_DIRECTORY "${GBB_MODEL_GATE_REAL_DIR}")
file(READ "${GBB_MODEL_GATE_REAL_SOURCE}" gbb_mg_source)
file(READ "${GBB_MODEL_GATE_REAL_DOC}" gbb_mg_doc)

# (a) The STOP gate tag deleted. The gate number is not part of the anchor so later plans may renumber.
set(GBB_MG_STOP_TAG_REGEX
  "[ ]*/\\* MODEL: UNKNOWN GATE-62 research:14 -- STOP on the DMG, compat and unarmed paths \\*/\n")
string(REGEX MATCHALL "${GBB_MG_STOP_TAG_REGEX}" gbb_mg_stop_matches "${gbb_mg_source}")
list(LENGTH gbb_mg_stop_matches gbb_mg_stop_count)
if(NOT gbb_mg_stop_count EQUAL 1)
  message(FATAL_ERROR "model-gate mutant: the STOP gate tag must occur exactly once in "
    "${GBB_MODEL_GATE_REAL_SOURCE} (found ${gbb_mg_stop_count})")
endif()
string(REGEX REPLACE "${GBB_MG_STOP_TAG_REGEX}" "" gbb_mg_deleted "${gbb_mg_source}")
file(WRITE "${GBB_MODEL_GATE_REAL_DIR}/deleted-tag.c" "${gbb_mg_deleted}")

# (b) One untagged definition appended to the real source.
file(WRITE "${GBB_MODEL_GATE_REAL_DIR}/untagged-function.c"
  "${gbb_mg_source}\nstatic int gbb_model_gate_probe(void) { return 0; }\n")

# (c) The read8 bus-conflict row claims research:14 instead of the declared expected failure.
set(GBB_MG_ROW_ANCHOR "expected-failure:cgb-dma-e0-source-cells | read8 |")
string(FIND "${gbb_mg_doc}" "${GBB_MG_ROW_ANCHOR}" gbb_mg_row_first)
string(FIND "${gbb_mg_doc}" "${GBB_MG_ROW_ANCHOR}" gbb_mg_row_last REVERSE)
if(gbb_mg_row_first EQUAL -1 OR NOT gbb_mg_row_first EQUAL gbb_mg_row_last)
  message(FATAL_ERROR "model-gate mutant: '${GBB_MG_ROW_ANCHOR}' must occur exactly once in "
    "${GBB_MODEL_GATE_REAL_DOC} (first=${gbb_mg_row_first} last=${gbb_mg_row_last})")
endif()
string(REPLACE "${GBB_MG_ROW_ANCHOR}" "research:14 | read8 |" gbb_mg_doc_bad "${gbb_mg_doc}")
file(WRITE "${GBB_MODEL_GATE_REAL_DIR}/doc-mismatch.md" "${gbb_mg_doc_bad}")

# A deleted branch tag leaves its doc row without a code tag, so R2 (gate-doc-mismatch) fires first.
gbb_add_model_gate_test(model_gates_real_deleted_tag 1 "gate-doc-mismatch: doc GATE-[0-9][0-9] has no code tag"
  --source "${GBB_MODEL_GATE_REAL_DIR}/deleted-tag.c" --doc "${GBB_MODEL_GATE_REAL_DOC}")
gbb_add_model_gate_test(model_gates_real_untagged_function 1 "gate-untagged-function: gbb_model_gate_probe"
  --source "${GBB_MODEL_GATE_REAL_DIR}/untagged-function.c" --doc "${GBB_MODEL_GATE_REAL_DOC}")
gbb_add_model_gate_test(model_gates_real_doc_mismatch 1 "gate-doc-mismatch"
  --source "${GBB_MODEL_GATE_REAL_SOURCE}" --doc "${GBB_MODEL_GATE_REAL_DIR}/doc-mismatch.md")
# Release mode records that research: items stay open until Phase 14; it becomes a pass gate in Phase 15.
gbb_add_model_gate_test(model_gates_release_blocked 1 "gate-unresolved-unknown"
  --release --source "${GBB_MODEL_GATE_REAL_SOURCE}" --doc "${GBB_MODEL_GATE_REAL_DOC}")

# Plan SUMMARY coverage blocks (DECISIONS D-069, LESSONS GB-GSD-015): every entry from Phase 9 on must be in
# the GSD classifier's block schema and auto-passable, so /gsd-verify-work never hands an automated
# deliverable to the owner. The live summaries are checked strictly (--since 9) and must pass. The rejection
# control is the immutable, deliberately malformed tests/data/invalid-summary-coverage.md, not a live
# summary, so correcting a live summary can never invalidate the negative control.
set(GBB_SUMMARY_COVERAGE_CHECKER "${PROJECT_SOURCE_DIR}/tests/scripts/verify-summary-coverage.py")
# phases_dir has no default (D-07): every sweep names the directory it reads. A sweep of a completed
# milestone also carries --min-files and a parsed files= minimum, so an emptied or misrouted directory
# fails instead of passing vacuously (D-08).
function(gbb_add_summary_coverage_test name code regex)
  set(command "${Python3_EXECUTABLE}" -I ${ARGN})
  list(JOIN command "$<SEMICOLON>" joined)
  add_test(NAME ${name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${joined}"
      -DGBB_EXPECT_CODE=${code}
      "-DGBB_EXPECT_REGEX=${regex}"
      ${GBB_SUMMARY_EXTRA_ARGS}
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set_tests_properties(${name} PROPERTIES TIMEOUT 60 LABELS "planning")
endfunction()
gbb_add_summary_coverage_test(summary_coverage_selftest 0 "summary-coverage self-test pass mutants=1[2-9]"
  "${GBB_PUBLISHED_PLANNING_CHECKER}" --rev "${GBB_PUBLISHED_PLANNING_REV}" summary-controls)
# 143 SUMMARY files measured in the archive after the move (Phase 16 plan 01).
set(GBB_SUMMARY_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=files -DGBB_EXPECT_MIN_VALUE=143)
gbb_add_summary_coverage_test(summary_coverage 0 "summary-coverage pass files=[0-9]+"
  "${GBB_PUBLISHED_PLANNING_CHECKER}" --rev "${GBB_PUBLISHED_PLANNING_REV}" archived-summary)
set(GBB_SUMMARY_EXTRA_ARGS)
# Public CI checks the preserved phase records. The local planning gate checks the active milestone.
gbb_add_summary_coverage_test(summary_coverage_live 0 "summary-coverage pass files=[0-9]+"
  "${GBB_PUBLISHED_PLANNING_CHECKER}" --rev "${GBB_PUBLISHED_PLANNING_REV}" preserved-summary)
# Control: an empty sweep must be rejected by --min-files, not pass vacuously.
gbb_add_summary_coverage_test(summary_coverage_empty_dir_rejected 1 "below minimum"
  "${GBB_SUMMARY_COVERAGE_CHECKER}" --phases-dir "${PROJECT_SOURCE_DIR}/tests/data" --min-files 1)

# Phase-path lint (Phase 16 TUNE-01, D-06). The controls prove each forbidden spelling and each scope root is
# rejected and a stale or over-max allowlist row fails; the minimum keeps the control count from shrinking.
set(GBB_NO_PHASE_PATHS_CHECKER "${PROJECT_SOURCE_DIR}/tests/scripts/verify-no-phase-paths.py")
add_test(NAME no_phase_paths_controls
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${GBB_NO_PHASE_PATHS_CHECKER};--self-test"
    -DGBB_EXPECT_CODE=0
    "-DGBB_EXPECT_REGEX=no-phase-paths self-test pass controls=[0-9]+"
    -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=16
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(no_phase_paths_controls PROPERTIES TIMEOUT 60 LABELS "planning")
# The tree check: every tracked text file outside the planning tree, with a floor on the files scanned.
add_test(NAME no_phase_paths
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${GBB_NO_PHASE_PATHS_CHECKER};--check"
    -DGBB_EXPECT_CODE=0
    "-DGBB_EXPECT_REGEX=no-phase-paths pass files=[0-9]+ allowlisted=[0-9]+"
    -DGBB_EXPECT_MIN_KEY=files -DGBB_EXPECT_MIN_VALUE=380
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(no_phase_paths PROPERTIES TIMEOUT 60 LABELS "planning")

# Per-test TIMEOUT ratchet (Phase 16 TUNE-04, D-18). The controls prove each budget, ceiling, staleness, expiry,
# base-ratchet and base-commit ref rule; the tree check reads the real json-v1 inventory with a floor on its size.
set(GBB_TEST_BUDGET_CHECKER "${PROJECT_SOURCE_DIR}/tests/scripts/verify-test-budget.py")
add_test(NAME test_budget_controls
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${GBB_TEST_BUDGET_CHECKER};--self-test"
    -DGBB_EXPECT_CODE=0
    "-DGBB_EXPECT_REGEX=test-budget self-test pass controls=[0-9]+"
    -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=50
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(test_budget_controls PROPERTIES TIMEOUT 60 LABELS "planning")
# Many allowlisted tests register only under if(NOT WIN32) and are declared in tests/posix-only-tests.txt, so a
# Windows inventory is partial by design. This build is also partial whenever the libretro-lane tests are not
# registered (GABBABOY_BUILD_LIBRETRO_TEST off), because their allowlist rows name tests this inventory omits.
# The native-linux lane step runs the checker against build-libretro-test, which registers every test and is the
# authoritative full inventory.
set(GBB_TEST_BUDGET_PARTIAL "")
if(WIN32 OR NOT GABBABOY_BUILD_LIBRETRO_TEST)
  set(GBB_TEST_BUDGET_PARTIAL ";--partial-inventory")
endif()
add_test(NAME test_budget
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${GBB_TEST_BUDGET_CHECKER};--build-dir;.;--ctest;${CMAKE_CTEST_COMMAND}${GBB_TEST_BUDGET_PARTIAL}"
    -DGBB_EXPECT_CODE=0
    "-DGBB_EXPECT_REGEX=test-budget pass tests=[0-9]+ allowlisted=[0-9]+"
    -DGBB_EXPECT_MIN_KEY=tests -DGBB_EXPECT_MIN_VALUE=1000
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
# The checker reads only the configured build tree's CTest listing (never a built artifact), so it runs from the
# build directory as its working directory and the planning lane can run it on an unbuilt tree (D-22).
set_tests_properties(test_budget PROPERTIES TIMEOUT 60 LABELS "planning" WORKING_DIRECTORY "${PROJECT_BINARY_DIR}")

# UAT closure gate (DECISIONS D-069, review WR-05): the checker enforces its contract with ClosureError, never
# assert, and refuses python -O. The controls run on a tracked closed phase; the second test proves through the
# real CLI that an optimized interpreter is refused instead of silently passing.
function(gbb_add_uat_closure_test name code regex)
  set(command "${Python3_EXECUTABLE}" -I ${ARGN})
  list(JOIN command "$<SEMICOLON>" joined)
  add_test(NAME ${name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${joined}"
      -DGBB_EXPECT_CODE=${code}
      "-DGBB_EXPECT_REGEX=${regex}"
      ${GBB_UAT_EXTRA_ARGS}
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set_tests_properties(${name} PROPERTIES TIMEOUT 120 LABELS "planning")
endfunction()
# GR-IN-04: the control count is a parsed minimum (20 at 74d0fb0; 21 once the quoted-id control was added), so
# adding controls is allowed and dropping one is rejected; expect_exit_min_count_* prove the minimum check itself
# rejects a lower count.
set(GBB_UAT_EXTRA_ARGS -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=21)
gbb_add_uat_closure_test(uat_closure_controls 0 "uat-closure self-test pass automated=[0-9]+ controls=[0-9]+"
  "${GBB_PUBLISHED_PLANNING_CHECKER}" --rev "${GBB_PUBLISHED_PLANNING_REV}" uat-controls)
set(GBB_UAT_EXTRA_ARGS)
add_test(NAME expect_exit_min_count_rejects_lower
  COMMAND ${CMAKE_COMMAND} -DGBB_CMD=${CMAKE_COMMAND}$<SEMICOLON>-E$<SEMICOLON>echo$<SEMICOLON>controls=19
    -DGBB_EXPECT_CODE=0 -DGBB_EXPECT_REGEX=controls
    -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=20
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(expect_exit_min_count_rejects_lower PROPERTIES
  PASS_REGULAR_EXPRESSION "controls=19 is below the minimum 20" TIMEOUT 60)
add_test(NAME expect_exit_min_count_accepts_equal
  COMMAND ${CMAKE_COMMAND} -DGBB_CMD=${CMAKE_COMMAND}$<SEMICOLON>-E$<SEMICOLON>echo$<SEMICOLON>controls=20
    -DGBB_EXPECT_CODE=0 -DGBB_EXPECT_REGEX=controls
    -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=20
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(expect_exit_min_count_accepts_equal PROPERTIES TIMEOUT 60)
gbb_add_uat_closure_test(uat_closure_optimize_refused 1 "must not run with python -O"
  "${GBB_PUBLISHED_PLANNING_CHECKER}" --rev "${GBB_PUBLISHED_PLANNING_REV}" uat-optimize)

set(GBB_INVALID_SUMMARY_FIXTURE "${PROJECT_SOURCE_DIR}/tests/data/invalid-summary-coverage.md")
set(GBB_INVALID_SUMMARY_FIXTURE_SHA256 "1c8e301b33cd1a2312564f95416d860eb9c1fd30c2d75ec103287db9a2317d31")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${GBB_INVALID_SUMMARY_FIXTURE}")
file(SHA256 "${GBB_INVALID_SUMMARY_FIXTURE}" gbb_invalid_summary_sha256)
if(NOT gbb_invalid_summary_sha256 STREQUAL GBB_INVALID_SUMMARY_FIXTURE_SHA256)
  message(FATAL_ERROR "tests/data/invalid-summary-coverage.md is immutable test data: its SHA-256 is "
    "${gbb_invalid_summary_sha256}, expected ${GBB_INVALID_SUMMARY_FIXTURE_SHA256}. Do not repair the fixture; "
    "fix the checker or add a second fixture.")
endif()
add_test(NAME summary_coverage_invalid_fixture_rejected
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${GBB_SUMMARY_COVERAGE_CHECKER};--file;${GBB_INVALID_SUMMARY_FIXTURE}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=summary-coverage-invalid: invalid-summary-coverage[.]md: flow-style-not-supported.*summary-coverage FAIL files=1 problems=1"
    "-DGBB_FORBID_REGEX=summary-coverage pass"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
# The same fixture with only the malformed verification item rewritten in block style must pass, so the
# rejection above is caused by that item and not by anything else in the file or by a checker that rejects all.
file(READ "${GBB_INVALID_SUMMARY_FIXTURE}" gbb_invalid_summary_text)
set(gbb_invalid_summary_item "      - {kind: ctest, ref: \"ctest -R '^fixture$'\", status: pass}")
string(FIND "${gbb_invalid_summary_text}" "${gbb_invalid_summary_item}" gbb_invalid_summary_first)
string(FIND "${gbb_invalid_summary_text}" "${gbb_invalid_summary_item}" gbb_invalid_summary_last REVERSE)
if(gbb_invalid_summary_first EQUAL -1 OR NOT gbb_invalid_summary_first EQUAL gbb_invalid_summary_last)
  message(FATAL_ERROR "invalid summary fixture: the flow-style item must occur exactly once")
endif()
string(REPLACE "${gbb_invalid_summary_item}"
  "      - kind: integration\n        ref: \"ctest -R '^fixture$'\"\n        status: pass"
  gbb_invalid_summary_repaired "${gbb_invalid_summary_text}")
# The repaired copy is committed (not generated into the build tree) so the test needs no build artifact and runs in
# the unbuilt planning lane (D-22); configuration fails if it ever drifts from the derivation above.
set(GBB_REPAIRED_SUMMARY_FIXTURE "${PROJECT_SOURCE_DIR}/tests/data/repaired-summary-coverage.md")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${GBB_REPAIRED_SUMMARY_FIXTURE}")
file(READ "${GBB_REPAIRED_SUMMARY_FIXTURE}" gbb_repaired_summary_committed)
if(NOT gbb_repaired_summary_committed STREQUAL gbb_invalid_summary_repaired)
  message(FATAL_ERROR "tests/data/repaired-summary-coverage.md must equal the invalid fixture with only the flow-style item rewritten in block style.")
endif()
add_test(NAME summary_coverage_invalid_fixture_repaired_passes
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${GBB_SUMMARY_COVERAGE_CHECKER};--file;${GBB_REPAIRED_SUMMARY_FIXTURE}"
    -DGBB_EXPECT_CODE=0
    "-DGBB_EXPECT_REGEX=summary-coverage pass files=1 entries=1"
    "-DGBB_FORBID_REGEX=summary-coverage-invalid"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(summary_coverage_invalid_fixture_rejected summary_coverage_invalid_fixture_repaired_passes
  PROPERTIES TIMEOUT 60 LABELS "planning")

# verify-closeout-scan.py reads its Phase 14 review seed from a byte copy of the archived record (Phase 16 D-08),
# so the scan never reaches into a phase directory. Pin the copy the same way as the malformed summary fixture.
set(GBB_CLOSEOUT_SCAN_SEED "${PROJECT_SOURCE_DIR}/tests/data/closeout-scan-14-uat-review.md")
set(GBB_CLOSEOUT_SCAN_SEED_SHA256 "b4d88a9421f13ecd1d56750dc65e821606590640d74eca53837368f11c30d897")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${GBB_CLOSEOUT_SCAN_SEED}")
file(SHA256 "${GBB_CLOSEOUT_SCAN_SEED}" gbb_closeout_scan_seed_sha256)
if(NOT gbb_closeout_scan_seed_sha256 STREQUAL GBB_CLOSEOUT_SCAN_SEED_SHA256)
  message(FATAL_ERROR "tests/data/closeout-scan-14-uat-review.md is immutable test data: its SHA-256 is "
    "${gbb_closeout_scan_seed_sha256}, expected ${GBB_CLOSEOUT_SCAN_SEED_SHA256}. It is a byte copy of the archived "
    "Phase 14 review; do not repair it, add a second fixture instead.")
endif()

# Post-boot table mirror (D-06): docs/cgb-profile.md must equal post_boot[] and obey the provenance
# rules. White-box like test_mbc5_internal, so it includes the core and must not link it.
add_executable(test_cgb_tables test_cgb_tables.c)
target_include_directories(test_cgb_tables PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_cgb_tables PRIVATE c_std_17)
set_target_properties(test_cgb_tables PROPERTIES C_EXTENSIONS OFF)
set(GBB_CGB_PROFILE_DOC "${PROJECT_SOURCE_DIR}/docs/cgb-profile.md")
add_test(NAME cgb_tables_postboot COMMAND test_cgb_tables postboot "${GBB_CGB_PROFILE_DOC}")
set_tests_properties(cgb_tables_postboot PROPERTIES
  PASS_REGULAR_EXPRESSION "cgb-tables postboot pass rows=[1-9]")
add_test(NAME cgb_tables_postboot_selftest COMMAND test_cgb_tables postboot_selftest "${GBB_CGB_PROFILE_DOC}")
set_tests_properties(cgb_tables_postboot_selftest PROPERTIES
  PASS_REGULAR_EXPRESSION "cgb-tables self-test pass mutants=14")

# Negative control: the real doc with the compat A value changed from $11 to $12 must be rejected.
file(READ "${GBB_CGB_PROFILE_DOC}" gbb_cgb_doc)
set(GBB_CGB_ROW_ANCHOR "| a | COMPAT | $11 |")
string(FIND "${gbb_cgb_doc}" "${GBB_CGB_ROW_ANCHOR}" gbb_cgb_anchor_at)
string(FIND "${gbb_cgb_doc}" "${GBB_CGB_ROW_ANCHOR}" gbb_cgb_anchor_last REVERSE)
if(gbb_cgb_anchor_at EQUAL -1 OR NOT gbb_cgb_anchor_at EQUAL gbb_cgb_anchor_last)
  message(FATAL_ERROR "cgb-tables mutation anchor '${GBB_CGB_ROW_ANCHOR}' must occur exactly once in docs/cgb-profile.md")
endif()
string(REPLACE "${GBB_CGB_ROW_ANCHOR}" "| a | COMPAT | $12 |" gbb_cgb_doc_bad "${gbb_cgb_doc}")
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/cgb-tables")
file(WRITE "${PROJECT_BINARY_DIR}/cgb-tables/mutated-postboot.md" "${gbb_cgb_doc_bad}")
add_test(NAME cgb_tables_postboot_mutated_doc
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_tables>;postboot;${PROJECT_BINARY_DIR}/cgb-tables/mutated-postboot.md"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=cgb-tables mismatch"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)

# Register visibility mirror (Plan 10-10, D-06): io_visibility[] against the cgb-io-visibility block.
add_test(NAME cgb_tables_io COMMAND test_cgb_tables io "${GBB_CGB_PROFILE_DOC}")
set_tests_properties(cgb_tables_io PROPERTIES
  PASS_REGULAR_EXPRESSION "cgb-tables io pass rows=[1-9]"
  FAIL_REGULAR_EXPRESSION "cgb-tables mismatch")

# Negative control: the compat FF4F read value changed to $FF in the doc must be rejected.
set(GBB_CGB_IO_ANCHOR "| $FF4F | COMPAT | $FE or bank |")
string(FIND "${gbb_cgb_doc}" "${GBB_CGB_IO_ANCHOR}" gbb_cgb_io_at)
string(FIND "${gbb_cgb_doc}" "${GBB_CGB_IO_ANCHOR}" gbb_cgb_io_last REVERSE)
if(gbb_cgb_io_at EQUAL -1 OR NOT gbb_cgb_io_at EQUAL gbb_cgb_io_last)
  message(FATAL_ERROR "cgb-tables io mutation anchor '${GBB_CGB_IO_ANCHOR}' must occur exactly once in docs/cgb-profile.md")
endif()
string(REPLACE "${GBB_CGB_IO_ANCHOR}" "| $FF4F | COMPAT | $FF |" gbb_cgb_io_doc_bad "${gbb_cgb_doc}")
file(WRITE "${PROJECT_BINARY_DIR}/cgb-tables/mutated-io.md" "${gbb_cgb_io_doc_bad}")
add_test(NAME cgb_tables_io_mutated_doc
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_tables>;io;${PROJECT_BINARY_DIR}/cgb-tables/mutated-io.md"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=cgb-tables mismatch"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)

# D-22 advisory A/B benchmark harness (Plan 10-17). Only the digest check and the receipt shape are
# asserted; timing is never a CTest result. bash-only, so absent on Windows.
if(NOT WIN32)
  find_program(GBB_BASH bash REQUIRED)
  set(GBB_AB_SCRIPT "${PROJECT_SOURCE_DIR}/tests/scripts/measure-release-baseline.sh")
  set(GBB_AB_DIR "${PROJECT_BINARY_DIR}/bench-ab")
  file(MAKE_DIRECTORY "${GBB_AB_DIR}")
  add_test(NAME cgb_bench_ab_selftest
    COMMAND "${GBB_BASH}" "${GBB_AB_SCRIPT}" --ab $<TARGET_FILE:measure_core> $<TARGET_FILE:measure_core>
    WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}")
  set_tests_properties(cgb_bench_ab_selftest PROPERTIES TIMEOUT 120
    ENVIRONMENT "GBB_RELEASE_MEASURE_SAMPLES=3;GBB_RELEASE_MEASURE_WARMUPS=1;GBB_AB_RECEIPT=${GBB_AB_DIR}/selftest-receipt.json"
    PASS_REGULAR_EXPRESSION "ab pass samples=3")

  # Negative controls: a wrong expected digest and a receipt missing one field must each fail
  # with exactly exit code 1 and their named reason.
  function(gbb_add_bench_ab_control name drop_field digest regex)
    add_test(NAME ${name}
      COMMAND ${CMAKE_COMMAND}
        "-DGBB_CMD=${GBB_BASH}$<SEMICOLON>${GBB_AB_SCRIPT}$<SEMICOLON>--ab$<SEMICOLON>$<TARGET_FILE:measure_core>$<SEMICOLON>$<TARGET_FILE:measure_core>"
        -DGBB_EXPECT_CODE=1
        "-DGBB_EXPECT_REGEX=${regex}"
        "-DGBB_WORKDIR=${PROJECT_SOURCE_DIR}"
        -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
    set_tests_properties(${name} PROPERTIES TIMEOUT 120
      ENVIRONMENT "GBB_RELEASE_MEASURE_SAMPLES=3;GBB_RELEASE_MEASURE_WARMUPS=1;GBB_AB_TEST_HOOKS=1;GBB_AB_RECEIPT=${GBB_AB_DIR}/${name}.json;GBB_AB_DROP_FIELD=${drop_field};GBB_AB_EXPECT_DIGEST=${digest}")
  endfunction()
  gbb_add_bench_ab_control(cgb_bench_ab_wrong_digest "" 0000000000000000 "ab-digest-mismatch")
  gbb_add_bench_ab_control(cgb_bench_ab_missing_field uncertainty 4c7a57ff3d50d228
    "ab-receipt-missing: uncertainty")
  # IN-03: a measure binary whose mode= line has no elapsed_ns is a named error, not a KeyError traceback.
  add_test(NAME cgb_bench_ab_missing_elapsed
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${GBB_BASH}$<SEMICOLON>${GBB_AB_SCRIPT}$<SEMICOLON>--ab$<SEMICOLON>${PROJECT_SOURCE_DIR}/tests/scripts/ab-stub-no-elapsed.sh$<SEMICOLON>${PROJECT_SOURCE_DIR}/tests/scripts/ab-stub-no-elapsed.sh"
      -DGBB_EXPECT_CODE=1
      "-DGBB_EXPECT_REGEX=ab-field-missing: base elapsed_ns=absent"
      "-DGBB_FORBID_REGEX=Traceback|KeyError"
      "-DGBB_WORKDIR=${PROJECT_SOURCE_DIR}"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set_tests_properties(cgb_bench_ab_missing_elapsed PROPERTIES TIMEOUT 120
    ENVIRONMENT "GBB_RELEASE_MEASURE_SAMPLES=3;GBB_RELEASE_MEASURE_WARMUPS=1;GBB_AB_RECEIPT=${GBB_AB_DIR}/missing-elapsed.json")
endif()

# --- Phase 11 plan 11-01 begin ---
# Colour tests (D-25, D-35 stage 1). The white-box driver includes the core (or, in a mutant, a
# build-tree copy named by GBB_COLOUR_CORE_SOURCE) and must not link GabbaBoy::core.
add_executable(test_cgb_colour_internal test_cgb_colour_internal.c)
target_include_directories(test_cgb_colour_internal PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_cgb_colour_internal PRIVATE c_std_17)
set_target_properties(test_cgb_colour_internal PROPERTIES C_EXTENSIONS OFF)
add_test(NAME cgb_dmg_identity_shade_pin
  COMMAND test_cgb_colour_internal cgb_dmg_identity_shade_pin ${PROJECT_SOURCE_DIR}/fixtures)
set_tests_properties(cgb_dmg_identity_shade_pin PROPERTIES
  PASS_REGULAR_EXPRESSION "cgb-colour-internal cgb_dmg_identity_shade_pin pass")

add_executable(test_cgb_colour test_cgb_colour.c)
target_link_libraries(test_cgb_colour PRIVATE gabbaboy_accept)
target_compile_features(test_cgb_colour PRIVATE c_std_17)
set_target_properties(test_cgb_colour PROPERTIES C_EXTENSIONS OFF)
add_test(NAME cgb_colour_copy_frame_unsupported COMMAND test_cgb_colour cgb_colour_copy_frame_unsupported)

# Phase 28 D-05/D-06: immutable CGB shared-boundary observer. The checker owns
# baseline capture; this executable exposes only bounded observation/controls.
add_executable(test_cgb_ppu_boundary test_cgb_ppu_boundary.c)
target_include_directories(test_cgb_ppu_boundary PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_cgb_ppu_boundary PRIVATE c_std_17)
target_compile_definitions(test_cgb_ppu_boundary PRIVATE
  "GBB_CORE_SOURCE_PATH=\"${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c\""
  GBB_BUILD_REVISION="${GABBABOY_BUILD_REVISION}"
  GBB_BUILD_QUALIFIED=${GABBABOY_BUILD_QUALIFIED})
set_target_properties(test_cgb_ppu_boundary PROPERTIES C_EXTENSIONS OFF)
add_test(NAME cgb_ppu_boundary
  COMMAND "${Python3_EXECUTABLE}" -I
    "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-ppu-boundary.py"
    --check-current --test-exe "$<TARGET_FILE:test_cgb_ppu_boundary>"
    --output "${PROJECT_BINARY_DIR}/cgb-ppu-current.json")
add_test(NAME cgb_ppu_boundary_controls
  COMMAND "${Python3_EXECUTABLE}" -I
    "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-ppu-boundary.py" --self-test)
set_tests_properties(cgb_ppu_boundary cgb_ppu_boundary_controls PROPERTIES TIMEOUT 60)

# Phase 40: bounded CRAM raster timing diagnostic. This is a measurement tool, not a gate. It is
# deliberately NOT registered with add_test, so a pre-fix run can record a divergence without a
# red commit. It includes the core source directly (the boundary-test idiom) and links no core
# library, so it reads the internal dot timeline exactly.
add_executable(trace_cram_raster trace_cram_raster.c)
target_include_directories(trace_cram_raster PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(trace_cram_raster PRIVATE c_std_17)
target_compile_definitions(trace_cram_raster PRIVATE
  "GBB_CORE_SOURCE_PATH=\"${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c\""
  GBB_BUILD_REVISION="${GABBABOY_BUILD_REVISION}"
  GBB_BUILD_QUALIFIED=${GABBABOY_BUILD_QUALIFIED})
set_target_properties(trace_cram_raster PROPERTIES C_EXTENSIONS OFF)

# Phase 40 plan 40-03: registered double-speed CRAM raster test. Like test_cgb_colour_internal it
# includes the core source directly (through GBB_COLOUR_CORE_SOURCE when the mutant harness
# supplies a build-tree copy) and must not link GabbaBoy::core.
add_executable(test_cgb_cram_raster test_cgb_cram_raster.c)
target_include_directories(test_cgb_cram_raster PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_cgb_cram_raster PRIVATE c_std_17)
set_target_properties(test_cgb_cram_raster PROPERTIES C_EXTENSIONS OFF)
foreach(gbb_cram_raster_case
    cgb_cram_ds_digest cgb_cram_ds_count cgb_cram_raster_frozen_control
    cgb_cram_raster_line_association cgb_cram_index_port_mode3 cgb_mode3_length_contract
    cgb_cram_raster_controls)
  add_test(NAME ${gbb_cram_raster_case} COMMAND test_cgb_cram_raster ${gbb_cram_raster_case})
  set_tests_properties(${gbb_cram_raster_case} PROPERTIES
    PASS_REGULAR_EXPRESSION "cgb-cram-raster ${gbb_cram_raster_case} pass"
    TIMEOUT 60)
endforeach()

# Generalised colour mutant harness. Like gbb_banking_mutant, but it reads the core text itself and
# supports a white-box test source (compiled with the mutated copy as the included core through
# GBB_COLOUR_CORE_SOURCE) or a public test source (linked to a STATIC mutant library). The anchor
# must occur exactly once, checked forward and in reverse, so a drifted core stops configure.
# failing_case and control_case are the full argument lists for the test executable.
set(GBB_COLOUR_CORE_SOURCE_PATH ${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS ${GBB_COLOUR_CORE_SOURCE_PATH})
file(READ ${GBB_COLOUR_CORE_SOURCE_PATH} gbb_colour_core_text)
function(gbb_colour_mutant name test_source fail_test control_test anchor replacement failing_case failing_regex control_case)
  string(FIND "${gbb_colour_core_text}" "${anchor}" first)
  string(FIND "${gbb_colour_core_text}" "${anchor}" final REVERSE)
  if(first EQUAL -1 OR NOT first EQUAL final)
    message(FATAL_ERROR "colour mutant ${name}: anchor '${anchor}' must occur exactly once in "
      "${GBB_COLOUR_CORE_SOURCE_PATH} (first=${first} last=${final})")
  endif()
  string(REPLACE "${anchor}" "${replacement}" text "${gbb_colour_core_text}")
  set(source ${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_colour_mutant_${name}.c)
  file(WRITE ${source} "${text}")
  set(target test_cgb_colour_mutant_${name})
  if("${test_source}" MATCHES "^test_cgb_(colour_internal|cram_raster)\\.c$")
    add_executable(${target} ${test_source})
    target_include_directories(${target} PRIVATE ${PROJECT_SOURCE_DIR}/include)
    target_compile_definitions(${target} PRIVATE
      "GBB_COLOUR_CORE_SOURCE=\"${source}\""
      GBB_BUILD_REVISION="colour-mutant-${name}" GBB_BUILD_QUALIFIED=0)
  else()
    set(library gabbaboy_core_colour_mutant_${name})
    add_library(${library} STATIC ${source})
    target_include_directories(${library} PUBLIC ${PROJECT_SOURCE_DIR}/include)
    target_compile_features(${library} PUBLIC c_std_17)
    set_target_properties(${library} PROPERTIES C_EXTENSIONS OFF)
    target_compile_definitions(${library} PRIVATE
      GBB_BUILD_REVISION="colour-mutant-${name}" GBB_BUILD_QUALIFIED=0)
    add_executable(${target} ${test_source})
    # The core-free acceptance helpers come first and the mutant last, so the mutant is the only core on the
    # link line and every core symbol resolves to the mutated copy (no inherited normal core).
    target_link_libraries(${target} PRIVATE gabbaboy_accept_bare ${library})
  endif()
  target_compile_features(${target} PRIVATE c_std_17)
  set_target_properties(${target} PROPERTIES C_EXTENSIONS OFF)
  add_test(NAME ${fail_test}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=$<TARGET_FILE:${target}>;${failing_case}"
      -DGBB_EXPECT_CODE=1
      "-DGBB_EXPECT_REGEX=${failing_regex}"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  add_test(NAME ${control_test}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=$<TARGET_FILE:${target}>;${control_case}"
      -DGBB_EXPECT_CODE=0
      "-DGBB_EXPECT_REGEX=.*"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  # The mutant is meant to trip a REQUIRE, and REQUIRE returns early without destroying the
  # instance. Under phase1-asan, LeakSanitizer would then replace the expected exit 1 with its own
  # code, so leak detection is off for this deliberately failing run only. Controls and every other
  # test keep leak checking.
  set_tests_properties(${fail_test} PROPERTIES ENVIRONMENT "ASAN_OPTIONS=detect_leaks=0")
endfunction()

# Harness proof: flipping the low bit of the DMG BG shade must trip the shade-identity pin.
gbb_colour_mutant(shade_flip test_cgb_colour_internal.c
  cgb_dmg_identity_mutant_shade_flip cgb_dmg_identity_mutant_shade_flip_control
  "return ppu_palette_shade(m->bgp, background);"
  "return (uint8_t)(ppu_palette_shade(m->bgp, background) ^ 1u);"
  "cgb_dmg_identity_shade_pin;${PROJECT_SOURCE_DIR}/fixtures" "observed"
  cgb_colour_internal_harness_alive)
# Priority truth table (D-22, GB-CPU-002): an independent stdlib oracle written from Pan Docs.
set(GBB_PRIORITY_TRUTH_GEN "${PROJECT_SOURCE_DIR}/tests/scripts/gen-cgb-priority-truth.py")
set(GBB_PRIORITY_TRUTH_INC "${PROJECT_SOURCE_DIR}/tests/data/cgb-priority-truth.inc")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
  "${GBB_PRIORITY_TRUTH_GEN}" "${GBB_PRIORITY_TRUTH_INC}")
target_sources(test_cgb_colour_internal PRIVATE "${GBB_PRIORITY_TRUTH_INC}")
set_source_files_properties("${GBB_PRIORITY_TRUTH_INC}" PROPERTIES HEADER_FILE_ONLY TRUE)
add_test(NAME cgb_priority_truth_regen
  COMMAND ${Python3_EXECUTABLE} -I ${GBB_PRIORITY_TRUTH_GEN} --check ${GBB_PRIORITY_TRUTH_INC})
set_tests_properties(cgb_priority_truth_regen PROPERTIES
  PASS_REGULAR_EXPRESSION "check pass rows=6144")
add_test(NAME cgb_priority_truth_selftest
  COMMAND ${Python3_EXECUTABLE} -I ${GBB_PRIORITY_TRUTH_GEN} --self-test)
set_tests_properties(cgb_priority_truth_selftest PROPERTIES
  PASS_REGULAR_EXPRESSION "self-test pass inputs=9")
# A configure-time copy with the first row's expect_layer altered must fail the regenerate check.
file(READ "${GBB_PRIORITY_TRUTH_INC}" gbb_priority_truth_text)
set(gbb_priority_first_row "{0,0,0,0,0,0,0,0,0,0,0},")
string(REPLACE "${gbb_priority_first_row}" "{0,0,0,0,0,0,0,0,0,1,0}," gbb_priority_mutated
  "${gbb_priority_truth_text}")
if(gbb_priority_mutated STREQUAL gbb_priority_truth_text)
  message(FATAL_ERROR "priority truth mutant: first row '${gbb_priority_first_row}' not found in "
    "${GBB_PRIORITY_TRUTH_INC}")
endif()
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/cgb-priority-truth-mutated.inc" "${gbb_priority_mutated}")
add_test(NAME cgb_priority_truth_regen_mutated
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE}$<SEMICOLON>-I$<SEMICOLON>${GBB_PRIORITY_TRUTH_GEN}$<SEMICOLON>--check$<SEMICOLON>${CMAKE_CURRENT_BINARY_DIR}/cgb-priority-truth-mutated.inc"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=cgb-priority-truth mismatch"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
add_test(NAME cgb_priority_table_shape COMMAND test_cgb_colour_internal cgb_priority_table_shape)
set_tests_properties(cgb_priority_table_shape PROPERTIES
  PASS_REGULAR_EXPRESSION "cgb_priority_table_shape pass")
# --- Phase 11 plan 11-01 end ---

# --- Phase 11 plan 11-02 begin ---
# Palette RAM and OPRI ports (D-08, D-10 to D-14). White-box cases drive read8/write8 directly.
foreach(gbb_palette_case
    palette_cram_bg_autoinc palette_cram_bg_readback palette_cram_bg_blocked_write
    palette_cram_bg_blocked_read palette_cram_lockout_lcd_off palette_cram_obj_autoinc
    palette_cram_compat_ports palette_opri_cgb palette_opri_compat cgb_postboot_cram_white
    cgb_postboot_vram1_zero)
  add_test(NAME ${gbb_palette_case} COMMAND test_cgb_colour_internal ${gbb_palette_case})
  set_tests_properties(${gbb_palette_case} PROPERTIES
    PASS_REGULAR_EXPRESSION "cgb-colour-internal ${gbb_palette_case} pass")
endforeach()
# Negative controls for the palette ports (D-11, D-12). Each mutant rewrites one statement of the
# core in a build-tree copy; the named case must exit 1 on the REQUIRE that guards that rule, and
# a case the mutant does not touch must still exit 0.
gbb_colour_mutant(palette_blocked_no_increment test_cgb_colour_internal.c
  palette_mutant_blocked_no_increment palette_mutant_blocked_no_increment_control
  "if ((*index_reg & 0x80u) != 0u) *index_reg ="
  "if (allowed && (*index_reg & 0x80u) != 0u) *index_reg ="
  "palette_cram_bg_blocked_write" "0xC6u"
  palette_cram_bg_autoinc)
gbb_colour_mutant(palette_read_increments test_cgb_colour_internal.c
  palette_mutant_read_increments palette_mutant_read_increments_control
  "case IO_BCPD: return cram_data_read(m->bcps, m->bg_cram, cpu_cram_access_allowed(m));"
  "case IO_BCPD: { const uint8_t mutant_byte = cram_data_read(m->bcps, m->bg_cram, cpu_cram_access_allowed(m)); if ((m->bcps & 0x80u) != 0u) ((gbb_instance *)m)->bcps = (uint8_t)(0x80u | ((m->bcps + 1u) & 0x3Fu)); return mutant_byte; }"
  "palette_cram_bg_readback" "read8.m, BCPD. == 0x6Bu"
  palette_cram_obj_autoinc)
gbb_colour_mutant(palette_lock_always_allowed test_cgb_colour_internal.c
  palette_mutant_lock_always_allowed palette_mutant_lock_always_allowed_control
  "edge offsets unresearched (D-12) */"
  "edge offsets unresearched (D-12) */ return 1;"
  "palette_cram_bg_blocked_write" "bg_cram.5. == 0x34u"
  palette_cram_bg_autoinc)
gbb_colour_mutant(palette_lock_ignores_lcd_off test_cgb_colour_internal.c
  palette_mutant_lock_ignores_lcd_off palette_mutant_lock_ignores_lcd_off_control
  "edge offsets unresearched (D-12) */"
  "edge offsets unresearched (D-12) */ return m->ppu_mode != 3u;"
  "palette_cram_lockout_lcd_off" "bg_cram.0. == 0x12u"
  palette_cram_bg_autoinc)
# --- Phase 11 plan 11-02 end ---

# --- Phase 40 plan 40-03 begin ---
# Negative controls for the double-speed CRAM raster test. Each rewrites one statement of the core
# in a build-tree copy; the named case must exit 1 on its REQUIRE and a case the mutant does not
# touch must still exit 0.
# Required control: reverting the exact 40-02 LY=153 reset must turn the per-line digest red while
# the index-port case (which never reads LY on line 153) stays green.
gbb_colour_mutant(cram_ds_fix_revert test_cgb_cram_raster.c
  cram_ds_fix_revert cram_ds_fix_revert_control
  "if (m->double_speed && m->ly == 153u && m->ppu_dot >= 4u) return 0u;"
  "/* pre-fix: no LY=153 reset */"
  "cgb_cram_ds_digest" "observed cgb_cram_ds_digest"
  cgb_cram_index_port_mode3)
# A blocked write that does not advance the index breaks the line-association drop check.
gbb_colour_mutant(cram_raster_autoinc_blocked_skip test_cgb_cram_raster.c
  cram_raster_autoinc_blocked_skip cram_raster_autoinc_blocked_skip_control
  "if ((*index_reg & 0x80u) != 0u) *index_reg ="
  "if (allowed && (*index_reg & 0x80u) != 0u) *index_reg ="
  "cgb_cram_raster_line_association" "bcps_after"
  cgb_cram_ds_digest)
# A renderer that ignores the resolved palette changes the per-line digest.
gbb_colour_mutant(cram_raster_renderer_stale test_cgb_cram_raster.c
  cram_raster_renderer_stale cram_raster_renderer_stale_control
  "return cram_colour(m->bg_cram, bg_attr & 7u, bg_index);"
  "return cram_colour(m->bg_cram, 0u, 0u);"
  "cgb_cram_ds_digest" "observed cgb_cram_ds_digest"
  cgb_cram_index_port_mode3)
# Removing the CRAM lock lets the mode-3 line-association write apply.
gbb_colour_mutant(cram_raster_lock_removed test_cgb_cram_raster.c
  cram_raster_lock_removed cram_raster_lock_removed_control
  "/* MODEL: UNKNOWN GATE-76 research:14 -- CRAM CPU lock is a plain mode-3 predicate; edge offsets unresearched (D-12) */\n    return (m->lcdc & 0x80u) == 0 || m->ppu_mode != 3u;"
  "/* MODEL: UNKNOWN GATE-76 research:14 -- CRAM CPU lock is a plain mode-3 predicate; edge offsets unresearched (D-12) */\n    return 1;"
  "cgb_cram_raster_line_association" "line_pixels_equal"
  cgb_cram_ds_digest)
# --- Phase 40 plan 40-03 end ---

# --- Phase 11 plan 11-03 begin ---
# CGB-mode rendering (D-01 to D-09): white-box cases set VRAM, OAM and CRAM, run frames and read rgb_completed.
foreach(gbb_rgb_case
    cgb_rgb_store_bg_palette cgb_rgb_store_shade_untouched cgb_rgb_store_lcd_off
    cgb_rgb_store_reset cgb_rgb_store_bit15_masked
    cgb_attr_palette cgb_attr_bank cgb_attr_xflip cgb_attr_yflip cgb_attr_bit4_ignored
    cgb_attr_bg_priority cgb_attr_lcdc0_bg_drawn cgb_attr_window_same_fetch
    cgb_attr_window_lcdc0_clear cgb_attr_obj_bank_palette cgb_attr_obj_oam_order
    cgb_attr_vbk_not_read)
  add_test(NAME ${gbb_rgb_case} COMMAND test_cgb_colour_internal ${gbb_rgb_case})
  set_tests_properties(${gbb_rgb_case} PROPERTIES
    PASS_REGULAR_EXPRESSION "cgb-colour-internal ${gbb_rgb_case} pass")
endforeach()
add_test(NAME cgb_rgb_store_dmg_untouched
  COMMAND test_cgb_colour_internal cgb_rgb_store_dmg_untouched ${PROJECT_SOURCE_DIR}/fixtures)
set_tests_properties(cgb_rgb_store_dmg_untouched PROPERTIES
  PASS_REGULAR_EXPRESSION "cgb-colour-internal cgb_rgb_store_dmg_untouched pass")
# A colour path that also writes the shade store must be caught (D-25).
gbb_colour_mutant(colour_writes_shade test_cgb_colour_internal.c
  cgb_dmg_identity_mutant_colour_writes_shade cgb_dmg_identity_mutant_colour_writes_shade_control
  "m->rgb_working[pixel_at] = ppu_pixel_cgb(m, fetched_slot);"
  "m->rgb_working[pixel_at] = ppu_pixel_cgb(m, fetched_slot); m->frame_working[pixel_at] = 1u;"
  "cgb_rgb_store_shade_untouched" "frame_working"
  cgb_rgb_store_bg_palette)
# --- Phase 11 plan 11-03 end ---

# --- Phase 11 plan 11-04 begin ---
# Compat rendering (D-17, D-18, D-39): DMG software on the CGB profile through the instance compat palette.
foreach(gbb_compat_case
    cgb_compat_internal_default cgb_compat_internal_bg cgb_compat_internal_obj_sets
    cgb_compat_internal_attr_ignored cgb_compat_internal_lcdc0 cgb_compat_internal_x_order
    cgb_compat_internal_live_config)
  add_test(NAME ${gbb_compat_case} COMMAND test_cgb_colour_internal ${gbb_compat_case})
  set_tests_properties(${gbb_compat_case} PROPERTIES
    PASS_REGULAR_EXPRESSION "cgb-colour-internal ${gbb_compat_case} pass")
endforeach()
# --- Phase 11 plan 11-04 end ---

# --- Phase 11 plan 11-05 begin ---
# Priority truth table and attribute mutants (D-22, D-06 to D-08, D-39). Tests only: no core edit.
add_test(NAME cgb_priority_truth_table COMMAND test_cgb_colour_internal cgb_priority_truth_table)
set_tests_properties(cgb_priority_truth_table PROPERTIES
  PASS_REGULAR_EXPRESSION "cgb-colour-internal cgb_priority_truth_table pass rows=6144")
add_test(NAME cgb_priority_truth_frames COMMAND test_cgb_colour_internal cgb_priority_truth_frames)
set_tests_properties(cgb_priority_truth_frames PROPERTIES
  PASS_REGULAR_EXPRESSION "cgb-colour-internal cgb_priority_truth_frames pass sampled=")
add_test(NAME cgb_priority_opri_no_effect COMMAND test_cgb_colour_internal cgb_priority_opri_no_effect)
set_tests_properties(cgb_priority_opri_no_effect PROPERTIES
  PASS_REGULAR_EXPRESSION "cgb-colour-internal cgb_priority_opri_no_effect pass rows=6144")
gbb_colour_mutant(priority_ignore_bg_attr7 test_cgb_colour_internal.c
  cgb_priority_mutant_ignore_bg_attr7 cgb_priority_mutant_ignore_bg_attr7_control
  "((obj_attr | bg_attr) & 0x80u)"
  "((obj_attr) & 0x80u)"
  "cgb_priority_truth_table" "truth mismatch row="
  cgb_colour_internal_harness_alive)
gbb_colour_mutant(priority_ignore_obj_attr7 test_cgb_colour_internal.c
  cgb_priority_mutant_ignore_obj_attr7 cgb_priority_mutant_ignore_obj_attr7_control
  "((obj_attr | bg_attr) & 0x80u)"
  "((bg_attr) & 0x80u)"
  "cgb_priority_truth_table" "truth mismatch row="
  cgb_colour_internal_harness_alive)
gbb_colour_mutant(priority_lcdc0_inverted test_cgb_colour_internal.c
  cgb_priority_mutant_lcdc0_inverted cgb_priority_mutant_lcdc0_inverted_control
  "if ((lcdc & 0x01u) == 0) return CGB_LAYER_OBJ;"
  "if ((lcdc & 0x01u) != 0) return CGB_LAYER_OBJ;"
  "cgb_priority_truth_table" "truth mismatch row="
  cgb_colour_internal_harness_alive)
gbb_colour_mutant(priority_no_index0_rule test_cgb_colour_internal.c
  cgb_priority_mutant_no_index0_rule cgb_priority_mutant_no_index0_rule_control
  "    if (bg_index == 0u) return CGB_LAYER_OBJ;\n"
  ""
  "cgb_priority_truth_table" "truth mismatch row="
  cgb_colour_internal_harness_alive)
gbb_colour_mutant(priority_cgb_x_order test_cgb_colour_internal.c
  cgb_priority_mutant_cgb_x_order cgb_priority_mutant_cgb_x_order_control
  "int opaque = ppu_cgb_object(m, x, &object, &object_attr);"
  "int opaque = ppu_object_color(m, x, &object, &object_attr);"
  "cgb_priority_truth_table" "truth mismatch row="
  cgb_colour_internal_harness_alive)
gbb_colour_mutant(priority_compat_lcdc0_ignored test_cgb_colour_internal.c
  cgb_priority_mutant_compat_lcdc0_ignored cgb_priority_mutant_compat_lcdc0_ignored_control
  "static uint16_t ppu_pixel_compat(gbb_instance *m, unsigned x) {\n    uint8_t background = (m->lcdc & 0x01u) != 0 ?"
  "static uint16_t ppu_pixel_compat(gbb_instance *m, unsigned x) {\n    uint8_t background = 1 ?"
  "cgb_priority_truth_table" "truth mismatch row="
  cgb_colour_internal_harness_alive)
gbb_colour_mutant(priority_compat_bg_set_for_objects test_cgb_colour_internal.c
  cgb_priority_mutant_compat_bg_set_for_objects cgb_priority_mutant_compat_bg_set_for_objects_control
  "return ppu_compat_resolve(m, 1u + ((attributes >> 4) & 1u), ppu_palette_shade(palette, object));"
  "return ppu_compat_resolve(m, 0u, ppu_palette_shade(palette, object));"
  "cgb_priority_truth_table" "truth mismatch row="
  cgb_colour_internal_harness_alive)
gbb_colour_mutant(priority_opri_live test_cgb_colour_internal.c
  cgb_priority_mutant_opri_live cgb_priority_mutant_opri_live_control
  "int opaque = ppu_cgb_object(m, x, &object, &object_attr);"
  "int opaque = (m->opri & 1u) ? ppu_object_color(m, x, &object, &object_attr) : ppu_cgb_object(m, x, &object, &object_attr);"
  "cgb_priority_opri_no_effect" "truth mismatch row="
  cgb_colour_internal_harness_alive)
gbb_colour_mutant(attr_ignore_bank test_cgb_colour_internal.c
  cgb_attr_mutant_ignore_bank cgb_attr_mutant_ignore_bank_control
  "return ppu_cgb_tile_color(m, tile, (attributes >> 3) & 1u, row, column, 0);"
  "return ppu_cgb_tile_color(m, tile, 0u, row, column, 0);"
  "cgb_attr_bank" "px[(]m, 0, 0[)] == bgcol[(]0, 3[)]"
  cgb_colour_internal_harness_alive)
gbb_colour_mutant(attr_swap_flips test_cgb_colour_internal.c
  cgb_attr_mutant_swap_flips cgb_attr_mutant_swap_flips_control
  "if ((attributes & 0x40u) != 0) row = 7u - row;\n    if ((attributes & 0x20u) != 0) column = 7u - column;"
  "if ((attributes & 0x20u) != 0) row = 7u - row;\n    if ((attributes & 0x40u) != 0) column = 7u - column;"
  "cgb_attr_xflip" "px[(]m, 8, 3[)] == bgcol[(]0, 0[)]"
  cgb_colour_internal_harness_alive)
gbb_colour_mutant(attr_reads_vbk test_cgb_colour_internal.c
  cgb_attr_mutant_reads_vbk cgb_attr_mutant_reads_vbk_control
  "return ppu_cgb_tile_color(m, tile, (attributes >> 3) & 1u, row, column, 0);"
  "return ppu_cgb_tile_color(m, tile, m->vram_bank & 1u, row, column, 0);"
  "cgb_attr_vbk_not_read" "memcmp"
  cgb_colour_internal_harness_alive)
gbb_colour_mutant(attr_obj_bank_ignored test_cgb_colour_internal.c
  cgb_attr_mutant_obj_bank_ignored cgb_attr_mutant_obj_bank_ignored_control
  "ppu_cgb_tile_color(m, (uint8_t)tile, (attrs >> 3) & 1u,"
  "ppu_cgb_tile_color(m, (uint8_t)tile, 0u,"
  "cgb_attr_obj_bank_palette" "seen[[]0[]] == objcol[(]3, 3[)]"
  cgb_colour_internal_harness_alive)
# --- Phase 11 plan 11-05 end ---

# --- Phase 11 plan 11-06 begin ---
# Public colour ABI (D-15, D-17a, D-42): gbb_copy_frame_rgb555 and the compat palette.
foreach(gbb_rgb555_case cgb_rgb555_args cgb_rgb555_dmg_profile cgb_rgb555_not_ready
    cgb_rgb555_both_modes cgb_rgb555_lcd_off)
  add_test(NAME ${gbb_rgb555_case} COMMAND test_cgb_colour ${gbb_rgb555_case})
  set_tests_properties(${gbb_rgb555_case} PROPERTIES PASS_REGULAR_EXPRESSION "ok 1 - ${gbb_rgb555_case}")
endforeach()
# Skewed validator: the profile test moved ahead of the argument checks must fail the argument matrix.
gbb_colour_mutant(rgb555_skewed_validator test_cgb_colour.c
  cgb_rgb555_mutant_skewed_validator cgb_rgb555_mutant_skewed_validator_control
  "    const size_t row_bytes = (size_t)GBB_FRAME_WIDTH * 2u;\n"
  "    const size_t row_bytes = (size_t)GBB_FRAME_WIDTH * 2u;\n    if (instance != NULL && !model_is_cgb(instance)) return GBB_UNSUPPORTED_PROFILE;\n"
  "cgb_rgb555_args" "not ok"
  cgb_rgb555_both_modes)
foreach(gbb_palette_api_case palette_compat_api_default palette_compat_api_roundtrip
    palette_compat_api_reject palette_compat_api_get_reject palette_compat_api_larger
    palette_compat_api_survives palette_compat_effect_next_frame)
  add_test(NAME ${gbb_palette_api_case} COMMAND test_cgb_colour ${gbb_palette_api_case})
  set_tests_properties(${gbb_palette_api_case} PROPERTIES PASS_REGULAR_EXPRESSION "ok 1 - ${gbb_palette_api_case}")
endforeach()
# Masking bit 15 instead of rejecting it must fail the rejection case.
gbb_colour_mutant(palette_mask_bit15 test_cgb_colour.c
  palette_compat_mutant_mask_bit15 palette_compat_mutant_mask_bit15_control
  "if (((palette->bg[i] | palette->obj0[i] | palette->obj1[i]) & 0x8000u) != 0u)\n            return GBB_INVALID_ARGUMENT;"
  "(void)i;"
  "palette_compat_api_reject" "not ok"
  palette_compat_api_default)
# The default palette block in the doc must equal the code table and the rule.
add_test(NAME cgb_tables_compat_palette COMMAND test_cgb_tables compat_palette "${GBB_CGB_PROFILE_DOC}")
set_tests_properties(cgb_tables_compat_palette PROPERTIES
  PASS_REGULAR_EXPRESSION "cgb-tables compat_palette pass rows=3")
set(GBB_COMPAT_PALETTE_ANCHOR "| OBJ1 | $639F |")
string(FIND "${gbb_cgb_doc}" "${GBB_COMPAT_PALETTE_ANCHOR}" gbb_cp_at)
string(FIND "${gbb_cgb_doc}" "${GBB_COMPAT_PALETTE_ANCHOR}" gbb_cp_last REVERSE)
if(gbb_cp_at EQUAL -1 OR NOT gbb_cp_at EQUAL gbb_cp_last)
  message(FATAL_ERROR "compat palette mutation anchor '${GBB_COMPAT_PALETTE_ANCHOR}' must occur exactly once in docs/cgb-profile.md")
endif()
string(REPLACE "${GBB_COMPAT_PALETTE_ANCHOR}" "| OBJ1 | $639E |" gbb_cp_doc_bad "${gbb_cgb_doc}")
file(WRITE "${PROJECT_BINARY_DIR}/cgb-tables/mutated-compat-palette.md" "${gbb_cp_doc_bad}")
add_test(NAME cgb_tables_compat_palette_mutated_doc
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_tables>;compat_palette;${PROJECT_BINARY_DIR}/cgb-tables/mutated-compat-palette.md"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=cgb-tables mismatch"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
# Every Phase 11 public symbol is called by both installed consumers (D-42).
set(GBB_PHASE11_CONSUMER_SYMBOLS
  "gbb_copy_frame_rgb555,gbb_set_compat_palette,gbb_get_compat_palette,GBB_COMPAT_PALETTE_SIZE_V1")
add_test(NAME cgb_consumer_symbol_coverage
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CONSUMER_SOURCES=${PROJECT_SOURCE_DIR}/tests/consumers/c/main.c,${PROJECT_SOURCE_DIR}/tests/consumers/cpp/main.cpp"
    "-DGBB_SYMBOLS=${GBB_PHASE11_CONSUMER_SYMBOLS}"
    -P ${PROJECT_SOURCE_DIR}/tests/cgb_consumer_symbol_coverage.cmake)
set_tests_properties(cgb_consumer_symbol_coverage PROPERTIES
  PASS_REGULAR_EXPRESSION "consumer-symbol-coverage pass")
file(READ "${PROJECT_SOURCE_DIR}/tests/consumers/c/main.c" gbb_consumer_c_text)
string(REPLACE "gbb_get_compat_palette" "gbb_removed_symbol" gbb_consumer_c_missing "${gbb_consumer_c_text}")
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/consumer-symbol-selftest")
file(WRITE "${PROJECT_BINARY_DIR}/consumer-symbol-selftest/main.c" "${gbb_consumer_c_missing}")
add_test(NAME cgb_consumer_symbol_coverage_selftest
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_CONSUMER_SOURCES=${PROJECT_BINARY_DIR}/consumer-symbol-selftest/main.c;-DGBB_SYMBOLS=${GBB_PHASE11_CONSUMER_SYMBOLS};-P;${PROJECT_SOURCE_DIR}/tests/cgb_consumer_symbol_coverage.cmake"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=consumer-symbol-missing gbb_get_compat_palette"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
# --- Phase 11 plan 11-06 end ---

# --- Phase 11 plan 11-07 begin ---
# Original per-line colour fixture (D-23 item 4): a guest rewrites BG colour 0 in each HBlank, so
# every row of the public RGB555 frame must carry its own colour. The pinned rebuild is
# tests/scripts/reproduce-cgb-colour.sh, run by the fixture-repro workflow.
set(GBB_CGB_COLOUR_DIR "${PROJECT_SOURCE_DIR}/fixtures/cgb-colour")
add_test(NAME cgb_colour_fixture_digest
  COMMAND ${CMAKE_COMMAND}
    -DMANIFEST=${GBB_CGB_COLOUR_DIR}/manifest.json
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyFixtureManifest.cmake)
add_test(NAME cgb_colour_hblank_rows COMMAND test_cgb_colour cgb_colour_hblank_rows ${GBB_CGB_COLOUR_DIR})
set_tests_properties(cgb_colour_hblank_rows PROPERTIES PASS_REGULAR_EXPRESSION "ok 1 - cgb_colour_hblank_rows")
# Resolve-time control: serving the whole frame from one CRAM snapshot (taken at the first pixel of
# line 0, as a copy-time resolve would) must fail the per-row predicate.
gbb_colour_mutant(frame_resolve test_cgb_colour.c
  cgb_colour_mutant_frame_resolve cgb_colour_mutant_frame_resolve_control
  "    return cram_colour(m->bg_cram, bg_attr & 7u, bg_index);\n"
  "    static uint8_t gbb_frame_cram_snapshot[64];\n    if (m->ly == 0 && x == 0u) memcpy(gbb_frame_cram_snapshot, m->bg_cram, sizeof(gbb_frame_cram_snapshot));\n    return cram_colour(gbb_frame_cram_snapshot, bg_attr & 7u, bg_index);\n"
  "cgb_colour_hblank_rows;${GBB_CGB_COLOUR_DIR}" "row [0-9]+ is not uniform"
  cgb_rgb555_both_modes)
# --- Phase 11 plan 11-07 end ---

# --- Phase 11 plan 11-08 begin ---
# Remaining original colour fixtures (D-23): attribute bits and LCDC.0 priority first; each case
# checks its literal structural predicate before the frame digest is compared.
foreach(gbb_colour_fixture_case cgb_colour_attr cgb_colour_lcdc0 cgb_colour_guest_cram
    palette_compat_mapping cgb_colour_lcd_off)
  add_test(NAME ${gbb_colour_fixture_case} COMMAND test_cgb_colour ${gbb_colour_fixture_case} ${GBB_CGB_COLOUR_DIR})
  set_tests_properties(${gbb_colour_fixture_case} PROPERTIES
    PASS_REGULAR_EXPRESSION "ok 1 - ${gbb_colour_fixture_case}")
endforeach()
add_test(NAME cgb_rgb_store_lcdoff_fixture
  COMMAND test_cgb_colour_internal cgb_rgb_store_lcdoff_fixture ${PROJECT_SOURCE_DIR}/fixtures)
set_tests_properties(cgb_rgb_store_lcdoff_fixture PROPERTIES
  PASS_REGULAR_EXPRESSION "cgb-colour-internal cgb_rgb_store_lcdoff_fixture pass")
# Port-semantics control (D-11): a blocked palette write that stops advancing the index must make
# the CRAM guest report a failed cell. The control runs a fixture that only writes with the LCD off.
gbb_colour_mutant(guest_cram_blocked_no_increment test_cgb_colour.c
  cgb_colour_guest_cram_mutant_blocked_no_increment cgb_colour_guest_cram_mutant_blocked_no_increment_control
  "if ((*index_reg & 0x80u) != 0u) *index_reg ="
  "if (allowed && (*index_reg & 0x80u) != 0u) *index_reg ="
  "cgb_colour_guest_cram;${GBB_CGB_COLOUR_DIR}" "C00"
  "cgb_colour_attr;${GBB_CGB_COLOUR_DIR}")
# --- Phase 11 plan 11-08 end ---

# --- Phase 11 plan 11-10 begin ---
# MagenTests CGB PPU ROMs (D-21): colour mutants of the public test_magentests.c driver. The
# failing run is a REQUIRE-style early return, handled by gbb_colour_mutant (leak detection off).
# ppu_disabled_state needs STAT mode 0 with the LCD off; skipping the mode-0 transition leaves the
# guest in mode 1 and it paints the failure red.
gbb_colour_mutant(magentests_lcd_off_no_mode0 test_magentests.c
  magentests_cgb_mutant_lcd_off_no_mode0 magentests_cgb_mutant_lcd_off_no_mode0_control
  "            ppu_set_mode(m, 0);\n            m->ppu_selected_object_count = 0;"
  "            m->ppu_selected_object_count = 0;"
  "magentests_cgb_ppu_disabled_state;${GBB_MAGENTESTS_DIR}/ppu_disabled_state.gbc" "magentests_cgb_ppu_disabled_state: pixel 0,0 expected 0x03E0 got 0x001F"
  "magentests_oob_sram_mbc1;${GBB_MAGENTESTS_DIR}/mbc_oob_sram_mbc1.gbc")
# WR-01: the compat variant must also see the guest's STAT verdict (BGP 0x00 pass vs 0x0C fail maps
# colour index 1 to shade 0 vs shade 3). Same mutant, compat case.
gbb_colour_mutant(magentests_lcd_off_no_mode0_compat test_magentests.c
  magentests_cgb_mutant_lcd_off_no_mode0_compat magentests_cgb_mutant_lcd_off_no_mode0_compat_control
  "            ppu_set_mode(m, 0);\n            m->ppu_selected_object_count = 0;"
  "            m->ppu_selected_object_count = 0;"
  "magentests_cgb_ppu_disabled_state_compat;${GBB_MAGENTESTS_DIR}/ppu_disabled_state.gbc" "magentests_cgb_ppu_disabled_state_compat: pixel 0,0 expected"
  "magentests_oob_sram_mbc1;${GBB_MAGENTESTS_DIR}/mbc_oob_sram_mbc1.gbc")
# Object colours resolved from BG CRAM instead of object CRAM must turn the green and red
# triangles of oam_internal_priority into the BG white (RESEARCH Correction 4: this ROM's objects
# never share an opaque pixel, so X ordering is not its control; ordering stays in the truth table).
gbb_colour_mutant(magentests_obj_from_bg_cram test_magentests.c
  magentests_cgb_mutant_obj_from_bg_cram magentests_cgb_mutant_obj_from_bg_cram_control
  "return cram_colour(m->obj_cram, object_attr & 7u, object);"
  "return cram_colour(m->bg_cram, object_attr & 7u, object);"
  "magentests_cgb_oam_internal_priority;${GBB_MAGENTESTS_DIR}/oam_internal_priority.gbc" "magentests_cgb_oam_internal_priority: pixel [0-9]+,[0-9]+ expected 0x"
  "magentests_oob_sram_mbc1;${GBB_MAGENTESTS_DIR}/mbc_oob_sram_mbc1.gbc")
# An inverted LCDC.0 test in the composer must break the per-band priority layout of bg_oam_priority.
gbb_colour_mutant(magentests_lcdc0_inverted test_magentests.c
  magentests_cgb_mutant_lcdc0_inverted magentests_cgb_mutant_lcdc0_inverted_control
  "if ((lcdc & 0x01u) == 0) return CGB_LAYER_OBJ;"
  "if ((lcdc & 0x01u) != 0) return CGB_LAYER_OBJ;"
  "magentests_cgb_bg_oam_priority;${GBB_MAGENTESTS_DIR}/bg_oam_priority.gbc" "magentests_cgb_bg_oam_priority: pixel [0-9]+,[0-9]+ expected 0x"
  "magentests_oob_sram_mbc1;${GBB_MAGENTESTS_DIR}/mbc_oob_sram_mbc1.gbc")
# --- Phase 11 plan 11-10 end ---

# --- Phase 11 plan 11-11 begin ---
# External CGB PPU suites recorded but not run (D-09, D-20): an offline verifier of the disposition
# record, its docs mirror and the tracked file list. No ROM bytes, no network.
set(GBB_EXT_DISPOSITIONS_RECORD "${PROJECT_SOURCE_DIR}/tests/external/cgb-ppu-dispositions.json")
set(GBB_EXT_DISPOSITIONS_VERIFIER "${PROJECT_SOURCE_DIR}/tests/scripts/verify-external-dispositions.py")
add_test(NAME cgb_external_dispositions
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_EXT_DISPOSITIONS_VERIFIER}"
    --record "${GBB_EXT_DISPOSITIONS_RECORD}" --doc "${GBB_CGB_PROFILE_DOC}" --repo-root "${PROJECT_SOURCE_DIR}")
set_tests_properties(cgb_external_dispositions PROPERTIES
  PASS_REGULAR_EXPRESSION "external-dispositions pass age=6" TIMEOUT 30)
# Negative control: one AGE reason changed in a configure-time copy must be rejected.
file(READ "${GBB_EXT_DISPOSITIONS_RECORD}" gbb_ext_record)
set(GBB_EXT_REASON_ANCHOR "\"src/m3-bg-lcdc/m3-bg-lcdc-cgbBCE.png\",\n          \"disposition\": \"expected-failure\",\n          \"reason\": \"expected-failure:cgb-e-mode3-reference-mismatch\"")
string(FIND "${gbb_ext_record}" "${GBB_EXT_REASON_ANCHOR}" gbb_ext_at)
string(FIND "${gbb_ext_record}" "${GBB_EXT_REASON_ANCHOR}" gbb_ext_last REVERSE)
if(gbb_ext_at EQUAL -1 OR NOT gbb_ext_at EQUAL gbb_ext_last)
  message(FATAL_ERROR "external disposition mutation anchor must occur exactly once in cgb-ppu-dispositions.json")
endif()
string(REPLACE "${GBB_EXT_REASON_ANCHOR}"
  "\"src/m3-bg-lcdc/m3-bg-lcdc-cgbBCE.png\",\n          \"disposition\": \"expected-failure\",\n          \"reason\": \"expected-failure:timing-not-needed\""
  gbb_ext_record_bad "${gbb_ext_record}")
file(WRITE "${PROJECT_BINARY_DIR}/external-dispositions/mutated.json" "${gbb_ext_record_bad}")
add_test(NAME cgb_external_dispositions_mutated
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${GBB_EXT_DISPOSITIONS_VERIFIER};--record;${PROJECT_BINARY_DIR}/external-dispositions/mutated.json;--doc;${GBB_CGB_PROFILE_DOC};--repo-root;${PROJECT_SOURCE_DIR}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=disposition-mismatch"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
# Negative control: an executed image must retain its exact source/ROM/mode/reference identity.
file(READ "${PROJECT_SOURCE_DIR}/fixtures/age/manifest.json" gbb_ext_age_manifest)
string(JSON gbb_ext_age_fixture_count LENGTH "${gbb_ext_age_manifest}" fixtures)
math(EXPR gbb_ext_age_fixture_last "${gbb_ext_age_fixture_count} - 1")
set(gbb_ext_image_contract_found OFF)
foreach(gbb_ext_age_index RANGE 0 ${gbb_ext_age_fixture_last})
  string(JSON gbb_ext_age_file GET "${gbb_ext_age_manifest}" fixtures ${gbb_ext_age_index} file)
  if(gbb_ext_age_file STREQUAL "m3-bg-lcdc-cgbBCE.gb")
    set(gbb_ext_image_contract_found ON)
    string(JSON gbb_ext_age_manifest_contract_bad SET "${gbb_ext_age_manifest}"
      fixtures ${gbb_ext_age_index} case_id "\"wrong-case-identity\"")
  endif()
endforeach()
if(NOT gbb_ext_image_contract_found)
  message(FATAL_ERROR "external disposition image-contract control could not find its AGE manifest entry")
endif()
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/external-dispositions")
file(WRITE "${PROJECT_BINARY_DIR}/external-dispositions/image-contract-mutated.json"
  "${gbb_ext_age_manifest_contract_bad}")
add_test(NAME cgb_external_dispositions_image_contract
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${GBB_EXT_DISPOSITIONS_VERIFIER};--record;${GBB_EXT_DISPOSITIONS_RECORD};--doc;${GBB_CGB_PROFILE_DOC};--repo-root;${PROJECT_SOURCE_DIR};--age-manifest;${PROJECT_BINARY_DIR}/external-dispositions/image-contract-mutated.json"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=disposition-mismatch age-image-case-identity-mismatch"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
# Optional acid2 local runner (D-24): required CI runs synthetic self-tests only, never an acid2 file.
set(GBB_ACID2_LOCAL "${PROJECT_SOURCE_DIR}/tests/scripts/run-acid2-local.py")
add_test(NAME cgb_acid2_local_selftest COMMAND "${Python3_EXECUTABLE}" -I "${GBB_ACID2_LOCAL}" --self-test)
set_tests_properties(cgb_acid2_local_selftest PROPERTIES
  PASS_REGULAR_EXPRESSION "self-test pass checks=6" TIMEOUT 30)
# Phase 22 proves one original synthetic path through admission, the compiled runner,
# independent masked comparison, receipt binding and the real product byte scanner.
add_test(NAME phase22_acid2_tracer
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/run-acid2-local.py"
    --self-test-tracer --runner "$<TARGET_FILE:gabbaboy-runner>")
set_tests_properties(phase22_acid2_tracer PROPERTIES
  PASS_REGULAR_EXPRESSION "acid2 tracer pass origin=synthetic-only profile=dmg-cpu-b rom_sha256=[0-9a-f]+ mask_sha256=[0-9a-f]+"
  TIMEOUT 60)
set(GBB_PHASE22_ACID2_MASKS "${PROJECT_SOURCE_DIR}/tests/scripts/verify-acid2-masks.py")
set(GBB_PHASE22_DIAGNOSTIC_ADMISSION "${PROJECT_SOURCE_DIR}/tests/scripts/verify-diagnostic-admission.py")
# Source archives have no Git metadata: keep configure/build usable and fail these source-bound
# tests closed at execution unless the caller supplied an immutable revision explicitly.
set(GBB_PHASE22_EVIDENCE_SOURCE_REV "" CACHE STRING
  "Immutable Git commit for Phase 22 evidence tests (empty uses published evidence)")
if(GBB_PHASE22_EVIDENCE_SOURCE_REV STREQUAL "")
  set(GBB_PHASE22_EVIDENCE_SOURCE_REV "${GBB_PUBLISHED_PLANNING_REV}")
else()
  string(LENGTH "${GBB_PHASE22_EVIDENCE_SOURCE_REV}" GBB_PHASE22_EVIDENCE_REV_LENGTH)
  if(NOT GBB_PHASE22_EVIDENCE_REV_LENGTH EQUAL 40 OR
     NOT GBB_PHASE22_EVIDENCE_SOURCE_REV MATCHES "^[0-9a-f]+$")
    message(FATAL_ERROR "GBB_PHASE22_EVIDENCE_SOURCE_REV must be a full immutable Git commit")
  endif()
endif()
add_test(NAME phase22_acid2_contract
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_PHASE22_ACID2_MASKS}" --self-test)
add_test(NAME phase22_acid2_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_PHASE22_ACID2_MASKS}" --self-test-controls)
add_test(NAME phase22_fixture_admission_contract
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_PHASE22_DIAGNOSTIC_ADMISSION}" --self-test)
add_test(NAME phase22_fixture_admission_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_PHASE22_DIAGNOSTIC_ADMISSION}" --self-test-controls
    --runner "$<TARGET_FILE:gabbaboy-runner>")
add_test(NAME phase22_admission_assessment
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_PUBLISHED_PLANNING_CHECKER}"
    --rev "${GBB_PHASE22_EVIDENCE_SOURCE_REV}" diagnostic-admission-assessment)
set_tests_properties(phase22_acid2_contract phase22_acid2_controls
  phase22_fixture_admission_contract phase22_fixture_admission_controls PROPERTIES TIMEOUT 30)
set_tests_properties(phase22_admission_assessment PROPERTIES TIMEOUT 30
  LABELS "integration;planning"
  PASS_REGULAR_EXPRESSION "diagnostic closeout acid2 recorded status=runtime-failed source=fe725bfe996a2fff2c57a0e2164a3243ca6d8cb8 comparisons=3 dmg=pass/0 dmg-on-cgb=mismatch/19840 cgb=pass/0")
add_test(NAME phase22_evidence_contract
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_PUBLISHED_PLANNING_CHECKER}"
    --rev "${GBB_PHASE22_EVIDENCE_SOURCE_REV}" diagnostic-contract)
add_test(NAME phase22_evidence_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_PUBLISHED_PLANNING_CHECKER}"
    --rev "${GBB_PHASE22_EVIDENCE_SOURCE_REV}" diagnostic-controls)
# Configure the archived inventory without competing test processes. This check reads CTest's
# JSON inventory and never executes built artifacts.
set_tests_properties(phase22_evidence_contract PROPERTIES TIMEOUT 60 COST 60 RUN_SERIAL TRUE
  LABELS "planning;ctest-inventory-only"
  PASS_REGULAR_EXPRESSION "diagnostic evidence pass source=[0-9a-f]+ assessment=blocked cases=513 unresolved_gates=7 admitted=0 executed=0 assessment_checker_sha256=[0-9a-f]+")
# This self-test creates isolated Git histories and nested CMake builds; keep it out of
# parallel Windows CTest load while preserving the existing 60-second bound.
set_tests_properties(phase22_evidence_controls PROPERTIES TIMEOUT 60 COST 60 RUN_SERIAL TRUE LABELS planning
  PASS_REGULAR_EXPRESSION "diagnostic evidence controls pass positives=1 rejected_controls=passed boundary=immutable")
# The repository LICENSE is not a pinned ROM, so the runner must refuse it before running anything.
add_test(NAME cgb_acid2_local_refuses_unpinned
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${GBB_ACID2_LOCAL};--rom;${PROJECT_SOURCE_DIR}/LICENSE;--reference;${PROJECT_SOURCE_DIR}/LICENSE;--runner;$<TARGET_FILE:gabbaboy-runner>;--rom-kind;cgb-acid2"
    -DGBB_EXPECT_CODE=2
    "-DGBB_EXPECT_REGEX=acid2 refused"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
# Phase 22 binds the manifest to an immutable source before parsing it; this untracked build
# artifact must be refused at the earlier source-scope gate. The self-test separately covers
# malformed-manifest exit 3 with synthetic bytes.
file(WRITE "${PROJECT_BINARY_DIR}/acid2-bad-manifest.json" "{\"kinds\": {}}")
add_test(NAME cgb_acid2_local_manifest_scope_refusal
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${GBB_ACID2_LOCAL};--rom;${PROJECT_SOURCE_DIR}/LICENSE;--reference;${PROJECT_SOURCE_DIR}/LICENSE;--runner;$<TARGET_FILE:gabbaboy-runner>;--rom-kind;cgb-acid2;--manifest;${PROJECT_BINARY_DIR}/acid2-bad-manifest.json"
    -DGBB_EXPECT_CODE=2
    "-DGBB_EXPECT_REGEX=acid2 refused: scope-resolution-required"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
# WR-03: the colour fixture reproduction script must report harness failures as result=error.
if(NOT WIN32)
  find_program(GBB_BASH_CGB_REPRO bash REQUIRED)
  foreach(gbb_repro_case tool_failure missing_pin)
    string(REPLACE "_" "-" gbb_repro_arg "${gbb_repro_case}")
    add_test(NAME cgb_colour_repro_${gbb_repro_case}
      COMMAND ${GBB_BASH_CGB_REPRO} ${PROJECT_SOURCE_DIR}/tests/scripts/test-reproduce-cgb-colour.sh ${gbb_repro_arg})
    set_tests_properties(cgb_colour_repro_${gbb_repro_case} PROPERTIES TIMEOUT 60)
  endforeach()
endif()
# --- Phase 11 plan 11-11 end ---

# --- Phase 11 plan 11-14 begin ---
# D-34: the bit-15 invariant must be able to fail. The mutant core drops the 0x7FFF resolve mask in
# cram_colour, so a guest CRAM word of $FFFF reaches the frame with bit 15 set. The same executable
# stays quiet on seeds that never write such a word, so the failure belongs to the removed mask.
set(GBB_FUZZ_MASK_ANCHOR "return (uint16_t)((cram[at] | (cram[at + 1u] << 8)) & 0x7FFFu);")
string(FIND "${gbb_colour_core_text}" "${GBB_FUZZ_MASK_ANCHOR}" gbb_fuzz_mask_first)
string(FIND "${gbb_colour_core_text}" "${GBB_FUZZ_MASK_ANCHOR}" gbb_fuzz_mask_last REVERSE)
if(gbb_fuzz_mask_first EQUAL -1 OR NOT gbb_fuzz_mask_first EQUAL gbb_fuzz_mask_last)
  message(FATAL_ERROR "fuzz mask mutant: anchor must occur exactly once in src/core/gabbaboy.c")
endif()
string(REPLACE "${GBB_FUZZ_MASK_ANCHOR}" "return (uint16_t)(cram[at] | (cram[at + 1u] << 8));"
  gbb_fuzz_mask_text "${gbb_colour_core_text}")
file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_fuzz_mutant_no_mask.c "${gbb_fuzz_mask_text}")
add_library(gabbaboy_core_fuzz_mutant_no_mask STATIC
  ${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_fuzz_mutant_no_mask.c)
target_include_directories(gabbaboy_core_fuzz_mutant_no_mask PUBLIC ${PROJECT_SOURCE_DIR}/include)
target_compile_features(gabbaboy_core_fuzz_mutant_no_mask PUBLIC c_std_17)
set_target_properties(gabbaboy_core_fuzz_mutant_no_mask PROPERTIES C_EXTENSIONS OFF)
target_compile_definitions(gabbaboy_core_fuzz_mutant_no_mask PRIVATE
  GBB_BUILD_REVISION="fuzz-mutant-no-mask" GBB_BUILD_QUALIFIED=0)
add_executable(test_fuzz_core_mutant_no_mask test_fuzz_core.c fuzz_core.c)
target_link_libraries(test_fuzz_core_mutant_no_mask PRIVATE gabbaboy_core_fuzz_mutant_no_mask)
target_compile_features(test_fuzz_core_mutant_no_mask PRIVATE c_std_17)
target_compile_definitions(test_fuzz_core_mutant_no_mask PRIVATE GBB_FUZZ_STANDALONE_TEST=1)
set_target_properties(test_fuzz_core_mutant_no_mask PROPERTIES C_EXTENSIONS OFF)
add_test(NAME cgb_fuzz_palette_mutant_no_mask
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_fuzz_core_mutant_no_mask>;cgb_palette"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=pixel above 0x7FFF"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
add_test(NAME cgb_fuzz_palette_mutant_no_mask_control
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_fuzz_core_mutant_no_mask>;cgb_palette_plain"
    -DGBB_EXPECT_CODE=0
    "-DGBB_EXPECT_REGEX=.*"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
# The mutant is meant to trip an invariant and may leave the instance undestroyed on the failing
# path; leak detection is off for this deliberately failing run only (precedent: commit 361256d).
set_tests_properties(cgb_fuzz_palette_mutant_no_mask PROPERTIES ENVIRONMENT "ASAN_OPTIONS=detect_leaks=0")
# D-32: no Phase 11 owner tag may remain in the gate table or the core. The control reverts one row.
add_test(NAME model_gates_no_phase11_rows
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_FILES=${PROJECT_SOURCE_DIR}/docs/model-gates.md;${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c"
    -P ${PROJECT_SOURCE_DIR}/tests/check_no_phase11_rows.cmake)
set_tests_properties(model_gates_no_phase11_rows PROPERTIES
  PASS_REGULAR_EXPRESSION "no-phase11-rows pass" TIMEOUT 30)
file(READ "${PROJECT_SOURCE_DIR}/docs/model-gates.md" gbb_p11_doc)
set(GBB_P11_ROW_ANCHOR "| GATE-50 | UNKNOWN | - | research:14 |")
string(FIND "${gbb_p11_doc}" "${GBB_P11_ROW_ANCHOR}" gbb_p11_first)
string(FIND "${gbb_p11_doc}" "${GBB_P11_ROW_ANCHOR}" gbb_p11_last REVERSE)
if(gbb_p11_first EQUAL -1 OR NOT gbb_p11_first EQUAL gbb_p11_last)
  message(FATAL_ERROR "phase-11 row mutant: '${GBB_P11_ROW_ANCHOR}' must occur exactly once in docs/model-gates.md")
endif()
string(REPLACE "${GBB_P11_ROW_ANCHOR}" "| GATE-50 | UNKNOWN | - | research:11 |" gbb_p11_doc_bad "${gbb_p11_doc}")
file(WRITE "${GBB_MODEL_GATE_DIR}/phase11-row-mutated.md" "${gbb_p11_doc_bad}")
add_test(NAME model_gates_no_phase11_rows_mutated_doc
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_FILES=${GBB_MODEL_GATE_DIR}/phase11-row-mutated.md;-P;${PROJECT_SOURCE_DIR}/tests/check_no_phase11_rows.cmake"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=phase-11-row-open"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
# The CGB colour workload form of measure_core (D-33): it must create the CGB profile and report it.
add_test(NAME cgb_measure_core_cgb_profile
  COMMAND measure_core --no-trace --profile cgb ${PROJECT_SOURCE_DIR}/fixtures/cgb-colour/colour-attr.gb)
set_tests_properties(cgb_measure_core_cgb_profile PROPERTIES
  PASS_REGULAR_EXPRESSION "correctness_digest_fnv1a64=[0-9a-f]+ profile=cgb-cpu-e")
# Negative control: a genuinely unknown profile name is a usage error (exit 2), not a silent DMG run.
# (dmg is a plausible valid name that measure_core merely does not accept; it is not the unknown case.)
add_test(NAME cgb_measure_core_unknown_profile
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:measure_core>;--no-trace;--profile;bogus;${PROJECT_SOURCE_DIR}/fixtures/cgb-colour/colour-attr.gb"
    -DGBB_EXPECT_CODE=2
    "-DGBB_EXPECT_REGEX=usage: measure_core"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
# --- Phase 11 plan 11-14 end ---

# --- Phase 12 plan 12-08 begin ---
# No current double-speed gate may remain owned by research:12.
add_test(NAME model_gates_no_phase12_rows
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_FILES=${PROJECT_SOURCE_DIR}/docs/model-gates.md;${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c"
    -P ${PROJECT_SOURCE_DIR}/tests/check_no_phase12_rows.cmake)
set_tests_properties(model_gates_no_phase12_rows PROPERTIES
  PASS_REGULAR_EXPRESSION "no-phase12-rows pass" TIMEOUT 30)
file(READ "${PROJECT_SOURCE_DIR}/docs/model-gates.md" gbb_p12_doc)
set(GBB_P12_ROW_ANCHOR "| GATE-54 | UNKNOWN | - | research:14 |")
string(FIND "${gbb_p12_doc}" "${GBB_P12_ROW_ANCHOR}" gbb_p12_first)
string(FIND "${gbb_p12_doc}" "${GBB_P12_ROW_ANCHOR}" gbb_p12_last REVERSE)
if(gbb_p12_first EQUAL -1 OR NOT gbb_p12_first EQUAL gbb_p12_last)
  message(FATAL_ERROR "phase-12 row mutant: '${GBB_P12_ROW_ANCHOR}' must occur exactly once in docs/model-gates.md")
endif()
string(REPLACE "${GBB_P12_ROW_ANCHOR}" "| GATE-54 | UNKNOWN | - | research:12 |" gbb_p12_doc_bad "${gbb_p12_doc}")
file(WRITE "${GBB_MODEL_GATE_DIR}/phase12-row-mutated.md" "${gbb_p12_doc_bad}")
add_test(NAME model_gates_no_phase12_rows_mutated_doc
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_FILES=${GBB_MODEL_GATE_DIR}/phase12-row-mutated.md;-P;${PROJECT_SOURCE_DIR}/tests/check_no_phase12_rows.cmake"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=phase-12-row-open"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)

# Plan 12-08 recorded the derivation before the first AGE run; plan 12-09 now pins its committed-core window.
file(STRINGS "${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c" GBB_P12_STALL_DEFINE
  REGEX "^#define GBB_SPEED_SWITCH_STALL_T 0x[0-9A-Fa-f]+u$")
list(LENGTH GBB_P12_STALL_DEFINE GBB_P12_STALL_DEFINE_COUNT)
if(NOT GBB_P12_STALL_DEFINE_COUNT EQUAL 1)
  message(FATAL_ERROR "GBB_SPEED_SWITCH_STALL_T must have exactly one hexadecimal definition")
endif()
list(GET GBB_P12_STALL_DEFINE 0 GBB_P12_STALL_DEFINE_LINE)
string(REGEX MATCH "0x[0-9A-Fa-f]+" GBB_P12_STALL_T_HEX "${GBB_P12_STALL_DEFINE_LINE}")
if(NOT GBB_P12_STALL_T_HEX)
  message(FATAL_ERROR "GBB_SPEED_SWITCH_STALL_T could not be parsed from its source definition")
endif()
math(EXPR GBB_P12_STALL_T_VALUE "${GBB_P12_STALL_T_HEX}")
math(EXPR GBB_P12_STALL_HALF_DOTS_DOUBLE "${GBB_P12_STALL_T_VALUE} * 1")
math(EXPR GBB_P12_STALL_HALF_DOTS_NORMAL "${GBB_P12_STALL_T_VALUE} * 2")

set(GBB_SPEED_PROFILE_DOC "${PROJECT_SOURCE_DIR}/docs/cgb-profile.md")
set(GBB_SPEED_PROFILE_SCOPE_START
  "Measured window. On committed core revision")
set(GBB_SPEED_PROFILE_DECLARATIONS
  "${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c;${PROJECT_SOURCE_DIR}/include/gabbaboy/gabbaboy.h")
set(GBB_SPEED_PROFILE_REQUIRED
  "GBB_SPEED_SWITCH_STALL_T"
  "destination speed"
  "minus the 4 T"
  "2050"
  "spsw-div"
  "${GBB_P12_STALL_T_HEX}"
  "${GBB_P12_STALL_HALF_DOTS_DOUBLE}"
  "${GBB_P12_STALL_HALF_DOTS_NORMAL}"
  "age_stall_window")
list(LENGTH GBB_SPEED_PROFILE_REQUIRED GBB_SPEED_PROFILE_PHRASE_COUNT)
add_test(NAME cgb_speed_profile_contract
  COMMAND ${CMAKE_COMMAND}
    -DGBB_DOC=${GBB_SPEED_PROFILE_DOC}
    "-DGBB_DECLARATIONS=${GBB_SPEED_PROFILE_DECLARATIONS}"
    "-DGBB_REQUIRED=${GBB_SPEED_PROFILE_REQUIRED}"
    "-DGBB_SCOPE_START=${GBB_SPEED_PROFILE_SCOPE_START}"
    -P ${GBB_DOC_CONTRACT_SCRIPT})
set_tests_properties(cgb_speed_profile_contract PROPERTIES
  PASS_REGULAR_EXPRESSION "doc-contract pass identifiers=[1-9][0-9]* phrases=${GBB_SPEED_PROFILE_PHRASE_COUNT}[^0-9]")

# Negative control: the same guide and declarations reject an extra absent phrase.
set(GBB_SPEED_PROFILE_MISSING_PHRASE "committed-core AGE window recorded")
string(REPLACE ";" "\\;" GBB_SPEED_PROFILE_DECLARATIONS_ESCAPED "${GBB_SPEED_PROFILE_DECLARATIONS}")
add_test(NAME cgb_speed_profile_contract_missing_selftest
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_DOC=${GBB_SPEED_PROFILE_DOC};-DGBB_DECLARATIONS=${GBB_SPEED_PROFILE_DECLARATIONS_ESCAPED};-DGBB_REQUIRED=${GBB_SPEED_PROFILE_MISSING_PHRASE};-DGBB_SCOPE_START=${GBB_SPEED_PROFILE_SCOPE_START};-P;${GBB_DOC_CONTRACT_SCRIPT}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=doc-contract-missing: ${GBB_SPEED_PROFILE_MISSING_PHRASE}"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
# --- Phase 12 plan 12-08 end ---

# --- Phase 12 plan 12-01 begin ---
# Pre-change CGB speed identities; this source includes the core and must not link it.
add_executable(test_cgb_speed_internal test_cgb_speed_internal.c)
target_include_directories(test_cgb_speed_internal PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_cgb_speed_internal PRIVATE c_std_17)
set_target_properties(test_cgb_speed_internal PROPERTIES C_EXTENSIONS OFF)
add_test(NAME cgb_speed_identity_pin
  COMMAND test_cgb_speed_internal cgb_speed_identity_pin ${PROJECT_SOURCE_DIR}/fixtures)
set_tests_properties(cgb_speed_identity_pin PROPERTIES TIMEOUT 60)
add_test(NAME cgb_speed_identity_pin_flipped
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_speed_internal>;cgb_speed_identity_pin;${PROJECT_SOURCE_DIR}/fixtures;--flip"
    -DGBB_EXPECT_CODE=1
    -DGBB_EXPECT_REGEX=observed
    -DGBB_WORKDIR=${PROJECT_SOURCE_DIR}
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(cgb_speed_identity_pin_flipped PROPERTIES
  ENVIRONMENT "ASAN_OPTIONS=detect_leaks=0" TIMEOUT 60)
add_test(NAME cgb_speed_internal_harness_alive
  COMMAND test_cgb_speed_internal cgb_speed_internal_harness_alive)
add_test(NAME cgb_speed_tracer_switch
  COMMAND test_cgb_speed_internal cgb_speed_tracer_switch)
set_tests_properties(cgb_speed_tracer_switch PROPERTIES TIMEOUT 60)
# --- Phase 12 plan 12-01 end ---

# --- Phase 12 plan 12-03 begin ---
include(${PROJECT_SOURCE_DIR}/cmake/P12Mutants.cmake)
set(GBB_P12_MUTANT_CORE ${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_p12_mutants.c)
gbb_p12_make_mutant_core(${GBB_P12_MUTANT_CORE} 0)
add_executable(test_cgb_speed_internal_p12 test_cgb_speed_internal.c)
target_include_directories(test_cgb_speed_internal_p12 PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_cgb_speed_internal_p12 PRIVATE c_std_17)
target_compile_definitions(test_cgb_speed_internal_p12 PRIVATE
  "GBB_P12_CORE_SOURCE=\"${GBB_P12_MUTANT_CORE}\""
  GBB_P12_MUTANT_BUILD=1 GBB_BUILD_REVISION="p12-mutant" GBB_BUILD_QUALIFIED=0)
set_target_properties(test_cgb_speed_internal_p12 PROPERTIES C_EXTENSIONS OFF)
# --- Phase 12 plan 12-17 begin ---
add_test(NAME cgb_speed_xfail_pause_ppu_output
  COMMAND test_cgb_speed_internal_p12 cgb_speed_xfail_pause_ppu_output)
set_tests_properties(cgb_speed_xfail_pause_ppu_output PROPERTIES TIMEOUT 60)
gbb_p12_mutant_test(test_cgb_speed_internal_p12 7 xfail_ppu
  cgb_speed_xfail_pause_ppu_output "frame differs")
add_test(NAME cgb_speed_xfail_dma_restart
  COMMAND test_cgb_speed_internal_p12 cgb_speed_xfail_dma_restart)
set_tests_properties(cgb_speed_xfail_dma_restart PROPERTIES TIMEOUT 60)
gbb_p12_mutant_test(test_cgb_speed_internal_p12 14 xfail_dma_restart
  cgb_speed_xfail_dma_restart "observed dma")
add_test(NAME cgb_speed_xfail_hdma_fails_closed
  COMMAND test_cgb_speed_internal_p12 cgb_speed_xfail_hdma_fails_closed)
set_tests_properties(cgb_speed_xfail_hdma_fails_closed PROPERTIES TIMEOUT 60)
add_test(NAME cgb_speed_xfail_hdma_fails_closed_negative
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_speed_internal_p12>;cgb_speed_xfail_hdma_fails_closed;--write-ff54"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=hdma-ff54-targeted-negative"
    -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
set_tests_properties(cgb_speed_xfail_hdma_fails_closed_negative PROPERTIES TIMEOUT 60)
add_test(NAME cgb_speed_xfail_stop_oam_unchanged
  COMMAND test_cgb_speed_internal_p12 cgb_speed_xfail_stop_oam_unchanged)
set_tests_properties(cgb_speed_xfail_stop_oam_unchanged PROPERTIES TIMEOUT 60)
add_test(NAME cgb_speed_xfail_stop_oam_unchanged_negative
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_speed_internal_p12>;cgb_speed_xfail_stop_oam_unchanged;--poke-oam"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=OAM changed"
    -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
set_tests_properties(cgb_speed_xfail_stop_oam_unchanged_negative PROPERTIES TIMEOUT 60)
set(GBB_SPEED_DISPOSITIONS_RECORD
  "${PROJECT_SOURCE_DIR}/tests/external/cgb-speed-dispositions.json")
set(GBB_SPEED_DISPOSITIONS_VERIFIER
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-cgb-speed-dispositions.py")
add_test(NAME cgb_speed_dispositions
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_SPEED_DISPOSITIONS_VERIFIER}")
set_tests_properties(cgb_speed_dispositions PROPERTIES
  PASS_REGULAR_EXPRESSION "cgb-speed-dispositions pass rows=" TIMEOUT 30)
file(READ "${GBB_SPEED_DISPOSITIONS_RECORD}" gbb_speed_dispositions_record)
set(gbb_speed_pinned_anchor "\"pinned_by\": \"cgb_speed_xfail_pause_ppu_output\"")
string(FIND "${gbb_speed_dispositions_record}" "${gbb_speed_pinned_anchor}" gbb_speed_pin_at)
string(FIND "${gbb_speed_dispositions_record}" "${gbb_speed_pinned_anchor}" gbb_speed_pin_last REVERSE)
if(gbb_speed_pin_at EQUAL -1 OR NOT gbb_speed_pin_at EQUAL gbb_speed_pin_last)
  message(FATAL_ERROR "speed disposition pinned_by mutation anchor must occur exactly once")
endif()
string(REPLACE "${gbb_speed_pinned_anchor}"
  "\"pinned_by\": \"cgb_speed_no_such_test\""
  gbb_speed_dispositions_missing_pin "${gbb_speed_dispositions_record}")
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/cgb-speed-dispositions")
file(WRITE "${PROJECT_BINARY_DIR}/cgb-speed-dispositions/pinned-by-missing.json"
  "${gbb_speed_dispositions_missing_pin}")
add_test(NAME cgb_speed_dispositions_pinned_by_missing
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${GBB_SPEED_DISPOSITIONS_VERIFIER};--record;${PROJECT_BINARY_DIR}/cgb-speed-dispositions/pinned-by-missing.json"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=disposition-mismatch pinned_by"
    -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
set_tests_properties(cgb_speed_dispositions_pinned_by_missing PROPERTIES TIMEOUT 30)
# Negative control: changing one documented reason in a configure-time copy must be rejected.
set(gbb_speed_reason_anchor "\"reason\": \"expected-failure:speed-switch-pause-ppu-output\"")
string(FIND "${gbb_speed_dispositions_record}" "${gbb_speed_reason_anchor}" gbb_speed_reason_at)
string(FIND "${gbb_speed_dispositions_record}" "${gbb_speed_reason_anchor}" gbb_speed_reason_last REVERSE)
if(gbb_speed_reason_at EQUAL -1 OR NOT gbb_speed_reason_at EQUAL gbb_speed_reason_last)
  message(FATAL_ERROR "speed disposition reason mutation anchor must occur exactly once")
endif()
string(REPLACE "${gbb_speed_reason_anchor}"
  "\"reason\": \"expected-failure:wrong-speed-switch-pause-reason\""
  gbb_speed_dispositions_mutated "${gbb_speed_dispositions_record}")
file(WRITE "${PROJECT_BINARY_DIR}/cgb-speed-dispositions/reason-mutated.json"
  "${gbb_speed_dispositions_mutated}")
add_test(NAME cgb_speed_dispositions_mutated
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${GBB_SPEED_DISPOSITIONS_VERIFIER};--record;${PROJECT_BINARY_DIR}/cgb-speed-dispositions/reason-mutated.json"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=disposition-mismatch"
    -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
set_tests_properties(cgb_speed_dispositions_mutated PROPERTIES TIMEOUT 30)
# Negative control: keep the precise independent thirteen-case row set closed to extras.
set(gbb_speed_case_anchor "\"case\": \"spsw-div-cgbBCE\"")
string(FIND "${gbb_speed_dispositions_record}" "${gbb_speed_case_anchor}" gbb_speed_case_at)
string(FIND "${gbb_speed_dispositions_record}" "${gbb_speed_case_anchor}" gbb_speed_case_last REVERSE)
if(gbb_speed_case_at EQUAL -1 OR NOT gbb_speed_case_at EQUAL gbb_speed_case_last)
  message(FATAL_ERROR "speed disposition AGE case mutation anchor must occur exactly once")
endif()
string(REPLACE "${gbb_speed_case_anchor}"
  "\"case\": \"spsw-div-cgbBCE-extra\""
  gbb_speed_dispositions_extra_age_case "${gbb_speed_dispositions_record}")
file(WRITE "${PROJECT_BINARY_DIR}/cgb-speed-dispositions/age-case-set-mutated.json"
  "${gbb_speed_dispositions_extra_age_case}")
add_test(NAME cgb_speed_dispositions_age_case_set_mutated
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${GBB_SPEED_DISPOSITIONS_VERIFIER};--record;${PROJECT_BINARY_DIR}/cgb-speed-dispositions/age-case-set-mutated.json"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=disposition-mismatch age-case-set"
    -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
set_tests_properties(cgb_speed_dispositions_age_case_set_mutated PROPERTIES TIMEOUT 30)
# --- Phase 12 plan 12-17 end ---
gbb_p12_mutant_test(test_cgb_speed_internal_p12 5 stall_sets_stopped
  cgb_speed_tracer_switch "stopped|GBB_STOP_STOPPED")
add_test(NAME cgb_speed_stop_cases COMMAND test_cgb_speed_internal_p12 cgb_speed_stop_cases)
set_tests_properties(cgb_speed_stop_cases PROPERTIES TIMEOUT 60)
gbb_p12_mutant_test(test_cgb_speed_internal_p12 34 stop_falls_into_rlca
  cgb_speed_stop_cases "machine->pc == 0x101u")
add_test(NAME cgb_speed_stop_guest_timer_irq COMMAND test_cgb_speed_internal_p12 cgb_speed_stop_guest_timer_irq)
set_tests_properties(cgb_speed_stop_guest_timer_irq PROPERTIES TIMEOUT 60)
gbb_p12_mutant_test(test_cgb_speed_internal_p12 20 guest_timer_pending_ignored
  cgb_speed_stop_guest_timer_irq "cpu_stall_kind|m->wram")
foreach(stop_case IN ITEMS cgb_speed_stop_operand cgb_speed_stop_prefetch_ff04
    cgb_speed_stop_cost cgb_speed_dmg_unarmed_unchanged cgb_speed_key1_readback
    cgb_speed_key0_no_switch)
  add_test(NAME ${stop_case} COMMAND test_cgb_speed_internal_p12 ${stop_case})
  set_tests_properties(${stop_case} PROPERTIES TIMEOUT 60)
endforeach()
add_test(NAME cgb_speed_stop_prefetch_ff04_negative
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_speed_internal_p12>;cgb_speed_stop_prefetch_ff04;--ff04-wrong-byte"
    -DGBB_EXPECT_CODE=1 -DGBB_EXPECT_REGEX=double_speed
    -DGBB_WORKDIR=${PROJECT_SOURCE_DIR}
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(cgb_speed_stop_prefetch_ff04_negative PROPERTIES TIMEOUT 60)
gbb_p12_mutant_test(test_cgb_speed_internal_p12 20 pending_ignored
  cgb_speed_stop_cases "stop_case")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 27 divider_reset_omitted
  cgb_speed_stop_cases "divider_counter")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 8 speed_gate_removed
  cgb_speed_dmg_unarmed_unchanged "run.reason == GBB_STOP_STOPPED")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 10 key1_arm_not_cleared
  cgb_speed_key1_readback "0xFF4Du")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 19 held_predicate_ignored
  cgb_speed_stop_cases "stop_case")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 29 switch_cost_one_m
  cgb_speed_stop_cost "GBB_STOP_SWITCH_COST_HALF_DOTS")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 30 dmg_stop_apu_edge
  cgb_speed_dmg_unarmed_unchanged "apu_sequencer_step == 3u")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 32 key0_toggles_speed
  cgb_speed_key0_no_switch "m->double_speed == 0u")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 33 operand_changes_switch
  cgb_speed_stop_operand "a->time_half_dots == b->time_half_dots")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 7 devices_frozen
  cgb_speed_tracer_switch "divider_counter != 0u")
add_test(NAME cgb_speed_cpu_ticks COMMAND test_cgb_speed_internal_p12 cgb_speed_cpu_ticks)
set_tests_properties(cgb_speed_cpu_ticks PROPERTIES TIMEOUT 60)
add_test(NAME cgb_speed_timer_scaling COMMAND test_cgb_speed_internal_p12 cgb_speed_timer_scaling)
set_tests_properties(cgb_speed_timer_scaling PROPERTIES TIMEOUT 60)
add_test(NAME cgb_speed_serial_scaling COMMAND test_cgb_speed_internal_p12 cgb_speed_serial_scaling)
add_test(NAME cgb_speed_dma_scaling COMMAND test_cgb_speed_internal_p12 cgb_speed_dma_scaling)
add_test(NAME cgb_speed_apu_tap COMMAND test_cgb_speed_internal_p12 cgb_speed_apu_tap)
add_test(NAME cgb_speed_remainder_across_switch COMMAND test_cgb_speed_internal_p12 cgb_speed_remainder_across_switch)
add_test(NAME cgb_speed_ppu_apu_rtc_unscaled
  COMMAND test_cgb_speed_internal_p12 cgb_speed_ppu_apu_rtc_unscaled)
set_tests_properties(cgb_speed_serial_scaling cgb_speed_dma_scaling cgb_speed_apu_tap
  cgb_speed_remainder_across_switch cgb_speed_ppu_apu_rtc_unscaled PROPERTIES TIMEOUT 60)
gbb_p12_mutant_test(test_cgb_speed_internal_p12 2 serial_unscaled
  cgb_speed_serial_scaling "machine->serial_active")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 4 apu_tap_unscaled
  cgb_speed_apu_tap "volume == 9u|apu_sequencer_step == 4u")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 11 remainder_dropped_at_switch
  cgb_speed_remainder_across_switch "serial_edge_remaining >|dma_phase >|timer_reload_remaining ==")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 14 dma_unscaled
  cgb_speed_dma_scaling "!machine->dma_active")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 15 timer_reload_half_dot_units_switch
  cgb_speed_remainder_across_switch "timer_reload_remaining == 4u")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 1 ppu_scaled
  cgb_speed_ppu_apu_rtc_unscaled "machine->ly == 1u|frame_generation ==")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 12 rtc_scaled
  cgb_speed_ppu_apu_rtc_unscaled "rtc_l")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 17 apu_channels_scaled
  cgb_speed_ppu_apu_rtc_unscaled "timer == 90u")

add_test(NAME cgb_speed_domains_scan
  COMMAND ${Python3_EXECUTABLE} -I
    ${PROJECT_SOURCE_DIR}/tests/scripts/verify-speed-domains.py
    ${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c)
set_tests_properties(cgb_speed_domains_scan PROPERTIES
  PASS_REGULAR_EXPRESSION "speed-domains pass functions=[1-9]" TIMEOUT 30)
set(GBB_P12_SPEED_DOMAIN_MUTANT_CORE "${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_p12_speed_domain_mutant.c")
file(READ "${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c" gbb_p12_speed_domain_text)
set(gbb_p12_speed_domain_anchor "static void ppu_advance_dot(gbb_instance *m) {")
string(FIND "${gbb_p12_speed_domain_text}" "${gbb_p12_speed_domain_anchor}" gbb_p12_speed_domain_first)
string(FIND "${gbb_p12_speed_domain_text}" "${gbb_p12_speed_domain_anchor}" gbb_p12_speed_domain_last REVERSE)
if(gbb_p12_speed_domain_first EQUAL -1 OR NOT gbb_p12_speed_domain_first EQUAL gbb_p12_speed_domain_last)
  message(FATAL_ERROR "speed-domain negative control needs one ppu_ function anchor")
endif()
string(REPLACE "${gbb_p12_speed_domain_anchor}"
  "${gbb_p12_speed_domain_anchor}\n    (void)m->double_speed;"
  gbb_p12_speed_domain_text "${gbb_p12_speed_domain_text}")
file(WRITE "${GBB_P12_SPEED_DOMAIN_MUTANT_CORE}" "${gbb_p12_speed_domain_text}")
add_test(NAME cgb_speed_domains_scan_mutated
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${PROJECT_SOURCE_DIR}/tests/scripts/verify-speed-domains.py;${GBB_P12_SPEED_DOMAIN_MUTANT_CORE}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=speed-domain-violation ppu_advance_dot"
    -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
set_tests_properties(cgb_speed_domains_scan_mutated PROPERTIES TIMEOUT 30)
gbb_p12_mutant_test(test_cgb_speed_internal_p12 3 timer_unscaled
  cgb_speed_timer_scaling "tima_delta|div_delta")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 15 timer_reload_half_dot_units
  cgb_speed_timer_scaling "timer_reload_remaining == 4u")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 18 cost_unscaled
  cgb_speed_cpu_ticks "d.ticks / 2u")
add_test(NAME cgb_speed_reset_double_speed COMMAND test_cgb_speed_internal_p12 cgb_speed_reset_double_speed)
add_test(NAME cgb_speed_reset_stall COMMAND test_cgb_speed_internal_p12 cgb_speed_reset_stall)
add_test(NAME cgb_speed_reset_key1 COMMAND test_cgb_speed_internal_p12 cgb_speed_reset_key1)
set_tests_properties(cgb_speed_reset_double_speed cgb_speed_reset_stall cgb_speed_reset_key1 PROPERTIES TIMEOUT 60)
gbb_p12_mutant_test(test_cgb_speed_internal_p12 24 reset_retains_double_speed
  cgb_speed_reset_double_speed "double_speed == 0u")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 25 reset_retains_stall
  cgb_speed_reset_stall "cpu_stall_kind == GBB_STALL_NONE")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 26 reset_retains_key1_arm
  cgb_speed_reset_key1 "key1_armed == 0u")

# Mutant core build 1 of the D-25 ceiling of 6. Duplicate one anchor in a build-tree copy;
# script-mode generation must reject it rather than silently producing a partial mutant.
set(GBB_P12_ANCHOR_GUARD_CORE "${CMAKE_CURRENT_BINARY_DIR}/p12-anchor-guard-core.c")
file(READ "${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c" gbb_p12_anchor_guard_text)
set(gbb_p12_anchor_guard_line "instance->cpu_stall_kind = GBB_STALL_SPEED_SWITCH; /* P12-M5 */")
string(FIND "${gbb_p12_anchor_guard_text}" "${gbb_p12_anchor_guard_line}" gbb_p12_anchor_guard_pos)
if(gbb_p12_anchor_guard_pos EQUAL -1)
  message(FATAL_ERROR "missing P12-M5 anchor for negative control")
endif()
string(REPLACE "${gbb_p12_anchor_guard_line}"
  "${gbb_p12_anchor_guard_line}\n            ${gbb_p12_anchor_guard_line}"
  gbb_p12_anchor_guard_text "${gbb_p12_anchor_guard_text}")
file(WRITE "${GBB_P12_ANCHOR_GUARD_CORE}" "${gbb_p12_anchor_guard_text}")
add_test(NAME cgb_speed_mutant_anchor_guard
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_P12_SCRIPT_CORE=${GBB_P12_ANCHOR_GUARD_CORE};-DGBB_P12_SCRIPT_OUT=${CMAKE_CURRENT_BINARY_DIR}/anchor-guard.c;-P;${PROJECT_SOURCE_DIR}/cmake/P12Mutants.cmake"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=must occur exactly once"
    -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
set_tests_properties(cgb_speed_mutant_anchor_guard PROPERTIES TIMEOUT 30)

# Static assert mutant is mutant core build 2 of at most 6. The offset is additive so it
# remains invalid when the M-aligned plan 12-09 stall constant is re-pinned.
set(GBB_P12_STALL_ASSERT_SOURCE "${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_p12_stall_assert.c")
file(READ "${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c" gbb_p12_stall_assert_text)
set(gbb_p12_stall_assert_anchor "#define GBB_SPEED_SWITCH_STALL_T ")
string(FIND "${gbb_p12_stall_assert_text}" "${gbb_p12_stall_assert_anchor}" gbb_p12_stall_assert_first)
string(FIND "${gbb_p12_stall_assert_text}" "${gbb_p12_stall_assert_anchor}" gbb_p12_stall_assert_last REVERSE)
if(gbb_p12_stall_assert_first EQUAL -1 OR NOT gbb_p12_stall_assert_first EQUAL gbb_p12_stall_assert_last)
  message(FATAL_ERROR "P12 stall static assert anchor must occur exactly once")
endif()
string(REPLACE "${gbb_p12_stall_assert_anchor}" "#define GBB_SPEED_SWITCH_STALL_T 2u + "
  gbb_p12_stall_assert_text "${gbb_p12_stall_assert_text}")
file(WRITE "${GBB_P12_STALL_ASSERT_SOURCE}" "${gbb_p12_stall_assert_text}")
add_library(gabbaboy_core_p12_stall_assert_mutant STATIC EXCLUDE_FROM_ALL
  "${GBB_P12_STALL_ASSERT_SOURCE}")
target_include_directories(gabbaboy_core_p12_stall_assert_mutant PUBLIC "${PROJECT_SOURCE_DIR}/include")
target_compile_features(gabbaboy_core_p12_stall_assert_mutant PUBLIC c_std_17)
set_target_properties(gabbaboy_core_p12_stall_assert_mutant PROPERTIES C_EXTENSIONS OFF)
target_compile_definitions(gabbaboy_core_p12_stall_assert_mutant PRIVATE
  GBB_BUILD_REVISION="p12-stall-assert-mutant" GBB_BUILD_QUALIFIED=0)
add_test(NAME cgb_speed_stall_static_assert_mutant
  COMMAND ${CMAKE_COMMAND} --build ${PROJECT_BINARY_DIR} --target gabbaboy_core_p12_stall_assert_mutant)
set_tests_properties(cgb_speed_stall_static_assert_mutant PROPERTIES
  PASS_REGULAR_EXPRESSION "half-dot timeline:" TIMEOUT 180)
# --- Phase 12 plan 12-03 end ---

# --- Phase 12 plan 12-07 begin ---
add_test(NAME cgb_speed_wake_ime_on
  COMMAND test_cgb_speed_internal_p12 cgb_speed_wake_ime_on)
set_tests_properties(cgb_speed_wake_ime_on PROPERTIES TIMEOUT 60)
foreach(wake_case IN ITEMS cgb_speed_wake_ime_off cgb_speed_ei_stop
    cgb_speed_wake_m_boundary cgb_speed_realign)
  add_test(NAME ${wake_case} COMMAND test_cgb_speed_internal_p12 ${wake_case})
  set_tests_properties(${wake_case} PROPERTIES TIMEOUT 60)
endforeach()
foreach(stall_case IN ITEMS cgb_speed_stall_length cgb_speed_budget_semantics
    cgb_speed_never_stopped cgb_speed_stall_devices_advance cgb_speed_headroom)
  add_test(NAME ${stall_case} COMMAND test_cgb_speed_internal_p12 ${stall_case})
  set_tests_properties(${stall_case} PROPERTIES TIMEOUT 60)
endforeach()
gbb_p12_mutant_test(test_cgb_speed_internal_p12 13 wake_ime_on_ignored
  cgb_speed_wake_ime_on "run.reason == GBB_STOP_TRACE_FULL|run.trace_count == 1u|stall_end >= machine->timer_reloaded_at")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 16 wake_ime_on_per_call
  cgb_speed_wake_ime_on "run.reason == GBB_STOP_TRACE_FULL|run.trace_count == 1u|stall_end >= machine->timer_reloaded_at")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 13 wake_ime_off_ignored
  cgb_speed_wake_ime_off "timer_reloaded_at > stall_start|machine->b == 1u")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 16 wake_sampled_per_call
  cgb_speed_wake_m_boundary "machine->b == 1u|machine->cpu_stall_kind")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 23 realignment_omitted
  cgb_speed_realign "GBB_STALL_SWITCH_REALIGN|cpu_stall_half_dots == 4u")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 34 ei_delay_not_retired
  cgb_speed_ei_stop "machine->ime == 1")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 6 stall_one_m_long
  cgb_speed_stall_length "expected_stall|trace\[0\]\.time_half_dots|cpu_stall_kind")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 21 stall_one_m_short
  cgb_speed_stall_length "expected_stall|trace\[0\]\.time_half_dots|cpu_stall_kind")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 28 stall_one_half_dot_long
  cgb_speed_stall_length "expected_stall|trace\[0\]\.time_half_dots|cpu_stall_kind")
add_test(NAME cgb_speed_m28_normal_unchanged
  COMMAND test_cgb_speed_internal_p12 cgb_speed_m28_normal_unchanged --mutants 0x10000000)
set_tests_properties(cgb_speed_m28_normal_unchanged PROPERTIES TIMEOUT 60)
add_test(NAME cgb_speed_m28_normal_unchanged_control
  COMMAND test_cgb_speed_internal_p12 cgb_speed_m28_normal_unchanged --mutants 0)
set_tests_properties(cgb_speed_m28_normal_unchanged_control PROPERTIES TIMEOUT 60)
gbb_p12_mutant_test(test_cgb_speed_internal_p12 9 stall_budget_unbounded
  cgb_speed_budget_semantics "run\.consumed_half_dots == expected_consumed|run\.consumed_half_dots <= budget")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 22 switch_headroom_omitted
  cgb_speed_headroom "GBB_STOP_NO_PROGRESS|memcmp")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 5 stall_sets_stopped_never
  cgb_speed_never_stopped "GBB_STOP_STOPPED|machine->stopped")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 7 devices_frozen_never
  cgb_speed_never_stopped "divider_counter != divider_before")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 5 stall_sets_stopped_devices
  cgb_speed_stall_devices_advance "GBB_STOP_BUDGET")
gbb_p12_mutant_test(test_cgb_speed_internal_p12 7 devices_frozen_devices
  cgb_speed_stall_devices_advance "machine->ly >= 143u|machine->tima != initial_tima")
add_test(NAME cgb_speed_mutant_m31_stall_offset_noop
  COMMAND test_cgb_speed_internal_p12 cgb_speed_stall_length --mutants 0x80000000)
set_tests_properties(cgb_speed_mutant_m31_stall_offset_noop PROPERTIES TIMEOUT 60)
# --- Phase 12 plan 12-07 end ---

# --- Phase 12 plan 12-09 begin ---
add_executable(test_age test_age.c)
target_include_directories(test_age PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_link_libraries(test_age PRIVATE gabbaboy_accept)
target_compile_features(test_age PRIVATE c_std_17)
set_target_properties(test_age PROPERTIES C_EXTENSIONS OFF)

# Phase 14 Plan 09: bounded public-API AGE frame capture plus a standard-library PNG oracle.
add_executable(test_age_m3 test_age_m3.c)
target_include_directories(test_age_m3 PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_link_libraries(test_age_m3 PRIVATE gabbaboy_accept)
target_compile_features(test_age_m3 PRIVATE c_std_17)
set_target_properties(test_age_m3 PROPERTIES C_EXTENSIONS OFF)
set(GBB_AGE_M3_PIXEL_ORACLE "${PROJECT_SOURCE_DIR}/tests/scripts/verify-age-m3-pixels.py")
add_test(NAME cgb_age_m3_tracer
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_AGE_M3_PIXEL_ORACLE}"
    --case m3-bg-lcdc-cgbBCE --harness $<TARGET_FILE:test_age_m3>
    --frame "${PROJECT_BINARY_DIR}/age-m3/tracer.rgb555"
    --reference "${PROJECT_SOURCE_DIR}/fixtures/age/references/m3-bg-lcdc-cgbBCE.png")
set_tests_properties(cgb_age_m3_tracer PROPERTIES TIMEOUT 60)
set(GBB_AGE_M3_CASES
  m3-bg-lcdc-cgbBCE
  m3-bg-lcdc-nocgb-ncmBCE
  m3-bg-lcdc-ds-cgbBCE
  m3-bg-scx-cgbBCE
  m3-bg-scx-nocgb-ncmBCE
  m3-bg-scx-ds-cgbBCE)
foreach(GBB_AGE_M3_CASE IN LISTS GBB_AGE_M3_CASES)
  string(REPLACE "-" "_" GBB_AGE_M3_ALIAS "${GBB_AGE_M3_CASE}")
  add_test(NAME "cgb_age_m3_${GBB_AGE_M3_ALIAS}"
    COMMAND "${Python3_EXECUTABLE}" -I "${GBB_AGE_M3_PIXEL_ORACLE}"
      --case "${GBB_AGE_M3_CASE}" --harness $<TARGET_FILE:test_age_m3>
      --frame "${PROJECT_BINARY_DIR}/age-m3/${GBB_AGE_M3_CASE}.rgb555"
      --reference "${PROJECT_SOURCE_DIR}/fixtures/age/references/${GBB_AGE_M3_CASE}.png")
  set_tests_properties("cgb_age_m3_${GBB_AGE_M3_ALIAS}" PROPERTIES TIMEOUT 60)
endforeach()
add_test(NAME cgb_age_m3_membership
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_AGE_M3_PIXEL_ORACLE}" --membership)
set_tests_properties(cgb_age_m3_membership PROPERTIES
  PASS_REGULAR_EXPRESSION "age-m3-membership pass cases=6 executed=6" TIMEOUT 30)
add_test(NAME cgb_age_m3_pixel_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_AGE_M3_PIXEL_ORACLE}" --self-test)
set_tests_properties(cgb_age_m3_pixel_controls PROPERTIES
  PASS_REGULAR_EXPRESSION "Ran [0-9]+ tests" TIMEOUT 30)
add_test(NAME cgb_age_m3_early_frame_control
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_age_m3>;--case;m3-bg-lcdc-cgbBCE;--rom;${PROJECT_SOURCE_DIR}/fixtures/age/m3-bg-lcdc-cgbBCE.gb;--frame;${PROJECT_BINARY_DIR}/age-m3/early.rgb555;--max-half-dots;140448"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=age-m3 source-frame-not-complete"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(cgb_age_m3_early_frame_control PROPERTIES TIMEOUT 30)

set(GBB_AGE_MANIFEST "${PROJECT_SOURCE_DIR}/fixtures/age/manifest.json")
file(READ "${GBB_AGE_MANIFEST}" GBB_AGE_MANIFEST_JSON)
set(GBB_AGE_DISPOSITIONS_FILE "${PROJECT_SOURCE_DIR}/tests/external/cgb-speed-dispositions.json")
file(READ "${GBB_AGE_DISPOSITIONS_FILE}" GBB_AGE_DISPOSITIONS_JSON)
include("${PROJECT_SOURCE_DIR}/cmake/AgeFixtureProtocol.cmake")
gbb_validate_age_fixture_protocol("${GBB_AGE_MANIFEST_JSON}"
  GBB_AGE_ROW_FIXTURE_INDICES GBB_AGE_IMAGE_FIXTURE_INDICES)
string(JSON GBB_AGE_FIXTURE_COUNT LENGTH "${GBB_AGE_MANIFEST_JSON}" fixtures)
math(EXPR GBB_AGE_FIXTURE_LAST "${GBB_AGE_FIXTURE_COUNT} - 1")
message(STATUS "AGE fixture protocol pass row-oracle=13 image-executed=6")
set(GBB_AGE_SPSW_FOUND OFF)
foreach(GBB_AGE_FIXTURE_INDEX IN LISTS GBB_AGE_ROW_FIXTURE_INDICES)
  string(JSON GBB_AGE_FIXTURE_FILE GET "${GBB_AGE_MANIFEST_JSON}" fixtures ${GBB_AGE_FIXTURE_INDEX} file)
  if("${GBB_AGE_FIXTURE_FILE}" STREQUAL "spsw-div-cgbBCE.gb")
    set(GBB_AGE_SPSW_FOUND ON)
    string(JSON GBB_AGE_SPSW_RESULTS GET "${GBB_AGE_MANIFEST_JSON}" fixtures ${GBB_AGE_FIXTURE_INDEX} test_results_address)
    string(JSON GBB_AGE_SPSW_EXPECTED GET "${GBB_AGE_MANIFEST_JSON}" fixtures ${GBB_AGE_FIXTURE_INDEX} expected_address)
    string(JSON GBB_AGE_SPSW_ROWS GET "${GBB_AGE_MANIFEST_JSON}" fixtures ${GBB_AGE_FIXTURE_INDEX} rows)
    string(JSON GBB_AGE_SPSW_BUDGET GET "${GBB_AGE_MANIFEST_JSON}" fixtures ${GBB_AGE_FIXTURE_INDEX} budget_half_dots)
  endif()
endforeach()
if(NOT GBB_AGE_SPSW_FOUND OR NOT DEFINED GBB_AGE_SPSW_BUDGET)
  message(FATAL_ERROR "AGE manifest must define spsw-div-cgbBCE and its measured budget")
endif()
string(REPLACE "$" "0x" GBB_AGE_SPSW_RESULTS_HEX "${GBB_AGE_SPSW_RESULTS}")
string(REPLACE "$" "0x" GBB_AGE_SPSW_EXPECTED_HEX "${GBB_AGE_SPSW_EXPECTED}")
set(GBB_AGE_SPSW_ROM "${PROJECT_SOURCE_DIR}/fixtures/age/spsw-div-cgbBCE.gb")
set(GBB_AGE_TIMEOUT_CONTROL_TIMEOUT 30)
set(GBB_AGE_STALL_WINDOW_TIMEOUT 240)
# Negative control: one half-dot cannot reach an executed verdict and must report timeout distinctly.
add_test(NAME age_spsw_div_cgbBCE_timeout
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_age>;${GBB_AGE_SPSW_ROM};${GBB_AGE_SPSW_RESULTS_HEX};${GBB_AGE_SPSW_EXPECTED_HEX};${GBB_AGE_SPSW_ROWS};1;--verdict"
    -DGBB_EXPECT_CODE=3
    "-DGBB_EXPECT_REGEX=age-timeout half_dots="
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(age_spsw_div_cgbBCE_timeout PROPERTIES TIMEOUT ${GBB_AGE_TIMEOUT_CONTROL_TIMEOUT})

# Mutant core build 3 of at most 6; the later AGE disposition and sensitivity plans reuse this library.
set(GBB_P12_PUBLIC_MUTANT_CORE "${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_p12_public_mutants.c")
gbb_p12_make_mutant_core("${GBB_P12_PUBLIC_MUTANT_CORE}" 0)
add_library(gabbaboy_core_p12_mutants STATIC "${GBB_P12_PUBLIC_MUTANT_CORE}")
target_include_directories(gabbaboy_core_p12_mutants
  PUBLIC "${PROJECT_SOURCE_DIR}/include"
  PRIVATE "${PROJECT_SOURCE_DIR}/src/core")
target_compile_features(gabbaboy_core_p12_mutants PUBLIC c_std_17)
set_target_properties(gabbaboy_core_p12_mutants PROPERTIES C_EXTENSIONS OFF)
target_compile_definitions(gabbaboy_core_p12_mutants PRIVATE
  GBB_BUILD_REVISION="p12-public-mutant-3" GBB_BUILD_QUALIFIED=0)

add_executable(test_age_p12 test_age.c)
target_include_directories(test_age_p12 PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_age_p12 PRIVATE c_std_17)
target_compile_definitions(test_age_p12 PRIVATE GBB_AGE_P12=1)
target_link_libraries(test_age_p12 PRIVATE gabbaboy_accept_bare gabbaboy_core_p12_mutants)
set_target_properties(test_age_p12 PROPERTIES C_EXTENSIONS OFF)

# The Phase 14 timing control uses a private one-dot mode-3 startup mutant. The
# clean model and its defect twin share the same guest and expected ROM bytes;
# only the test-built core receives the mutation.
set(GBB_AGE_P14_CORE "${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_age_p14_mutant.c")
file(READ "${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c" GBB_AGE_P14_CORE_TEXT)
set(GBB_AGE_P14_ANCHOR "if (m->ppu_transfer_age < 12u) {\n        ++m->ppu_transfer_age;\n        if (m->ppu_transfer_age < 12u) return;\n    }")
set(GBB_AGE_P14_REPLACEMENT
  "if (m->ppu_transfer_age < (GBB_P14_MUT(0) ? 13u : 12u)) {\n        ++m->ppu_transfer_age;\n        if (m->ppu_transfer_age < (GBB_P14_MUT(0) ? 13u : 12u)) return;\n    }")
string(FIND "${GBB_AGE_P14_CORE_TEXT}" "${GBB_AGE_P14_ANCHOR}" GBB_AGE_P14_ANCHOR_FIRST)
string(FIND "${GBB_AGE_P14_CORE_TEXT}" "${GBB_AGE_P14_ANCHOR}" GBB_AGE_P14_ANCHOR_LAST REVERSE)
if(GBB_AGE_P14_ANCHOR_FIRST EQUAL -1 OR NOT GBB_AGE_P14_ANCHOR_FIRST EQUAL GBB_AGE_P14_ANCHOR_LAST)
  message(FATAL_ERROR "Phase 14 AGE mutant anchor must occur exactly once")
endif()
string(REPLACE "${GBB_AGE_P14_ANCHOR}" "${GBB_AGE_P14_REPLACEMENT}"
  GBB_AGE_P14_CORE_TEXT "${GBB_AGE_P14_CORE_TEXT}")
file(WRITE "${GBB_AGE_P14_CORE}"
  "#include <stdint.h>\nuint64_t gbb_p14_mutants = 0u;\n"
  "#define GBB_P14_MUT(n) ((unsigned)((gbb_p14_mutants >> (n)) & 1u))\n"
  "${GBB_AGE_P14_CORE_TEXT}\n"
  "void gbb_p14_set_mutants(uint64_t mask) { gbb_p14_mutants = mask; }\n")
add_executable(test_age_p14 test_age.c "${GBB_AGE_P14_CORE}")
target_include_directories(test_age_p14 PRIVATE
  "${PROJECT_SOURCE_DIR}/include" "${PROJECT_SOURCE_DIR}/src/core")
target_compile_features(test_age_p14 PRIVATE c_std_17)
target_compile_definitions(test_age_p14 PRIVATE
  GBB_AGE_P14=1 GBB_BUILD_REVISION="p14-age-mutant-control" GBB_BUILD_QUALIFIED=0)
target_link_libraries(test_age_p14 PRIVATE gabbaboy_accept_bare)
set_target_properties(test_age_p14 PROPERTIES C_EXTENSIONS OFF)

set(GBB_AGE_STAT_CGBE_FOUND OFF)
foreach(GBB_AGE_FIXTURE_INDEX IN LISTS GBB_AGE_ROW_FIXTURE_INDICES)
  string(JSON GBB_AGE_STAT_FILE GET "${GBB_AGE_MANIFEST_JSON}" fixtures ${GBB_AGE_FIXTURE_INDEX} file)
  if(GBB_AGE_STAT_FILE STREQUAL "stat-mode-cgbE.gb")
    set(GBB_AGE_STAT_CGBE_FOUND ON)
    string(JSON GBB_AGE_STAT_RESULTS GET "${GBB_AGE_MANIFEST_JSON}" fixtures ${GBB_AGE_FIXTURE_INDEX} test_results_address)
    string(JSON GBB_AGE_STAT_EXPECTED GET "${GBB_AGE_MANIFEST_JSON}" fixtures ${GBB_AGE_FIXTURE_INDEX} expected_address)
    string(JSON GBB_AGE_STAT_ROWS GET "${GBB_AGE_MANIFEST_JSON}" fixtures ${GBB_AGE_FIXTURE_INDEX} rows)
    string(JSON GBB_AGE_STAT_BUDGET GET "${GBB_AGE_MANIFEST_JSON}" fixtures ${GBB_AGE_FIXTURE_INDEX} budget_half_dots)
  endif()
endforeach()
if(NOT GBB_AGE_STAT_CGBE_FOUND)
  message(FATAL_ERROR "AGE manifest must define stat-mode-cgbE for the Phase 14 tracer")
endif()
string(REPLACE "$" "0x" GBB_AGE_STAT_RESULTS "${GBB_AGE_STAT_RESULTS}")
string(REPLACE "$" "0x" GBB_AGE_STAT_EXPECTED "${GBB_AGE_STAT_EXPECTED}")
set(GBB_AGE_STAT_CGBE_SIGNATURE "")
set(GBB_AGE_STAT_CGBE_MASK "")
string(JSON GBB_AGE_P14_DISPOSITION_SUITE_COUNT LENGTH "${GBB_AGE_DISPOSITIONS_JSON}" suites)
math(EXPR GBB_AGE_P14_DISPOSITION_SUITE_LAST "${GBB_AGE_P14_DISPOSITION_SUITE_COUNT} - 1")
foreach(GBB_AGE_P14_DISPOSITION_SUITE_INDEX RANGE 0 ${GBB_AGE_P14_DISPOSITION_SUITE_LAST})
    string(JSON GBB_AGE_P14_DISPOSITION_SUITE_NAME GET "${GBB_AGE_DISPOSITIONS_JSON}"
      suites ${GBB_AGE_P14_DISPOSITION_SUITE_INDEX} suite)
    if(GBB_AGE_P14_DISPOSITION_SUITE_NAME STREQUAL "age-test-roms")
      string(JSON GBB_AGE_P14_DISPOSITION_ROW_COUNT LENGTH "${GBB_AGE_DISPOSITIONS_JSON}"
        suites ${GBB_AGE_P14_DISPOSITION_SUITE_INDEX} rows)
      math(EXPR GBB_AGE_P14_DISPOSITION_ROW_LAST "${GBB_AGE_P14_DISPOSITION_ROW_COUNT} - 1")
      foreach(GBB_AGE_P14_DISPOSITION_ROW_INDEX RANGE 0 ${GBB_AGE_P14_DISPOSITION_ROW_LAST})
        string(JSON GBB_AGE_DISPOSITION_CASE GET "${GBB_AGE_DISPOSITIONS_JSON}"
          suites ${GBB_AGE_P14_DISPOSITION_SUITE_INDEX} rows ${GBB_AGE_P14_DISPOSITION_ROW_INDEX} case)
        if(GBB_AGE_DISPOSITION_CASE STREQUAL "stat-mode-cgbE")
          string(JSON GBB_AGE_STAT_CGBE_SIGNATURE GET "${GBB_AGE_DISPOSITIONS_JSON}"
            suites ${GBB_AGE_P14_DISPOSITION_SUITE_INDEX} rows ${GBB_AGE_P14_DISPOSITION_ROW_INDEX} signature_sha256)
          string(JSON GBB_AGE_STAT_CGBE_MASK GET "${GBB_AGE_DISPOSITIONS_JSON}"
            suites ${GBB_AGE_P14_DISPOSITION_SUITE_INDEX} rows ${GBB_AGE_P14_DISPOSITION_ROW_INDEX} row_mask)
        endif()
      endforeach()
    endif()
endforeach()
if(GBB_AGE_STAT_CGBE_SIGNATURE STREQUAL "" OR GBB_AGE_STAT_CGBE_MASK STREQUAL "")
  message(FATAL_ERROR "AGE dispositions must pin stat-mode-cgbE signature and row mask")
endif()
add_test(NAME age_stat_mode_cgbE_phase14_controls
  COMMAND test_age_p14 "${PROJECT_SOURCE_DIR}/fixtures/age/stat-mode-cgbE.gb"
    "${GBB_AGE_STAT_RESULTS}" "${GBB_AGE_STAT_EXPECTED}" "${GBB_AGE_STAT_ROWS}"
    "${GBB_AGE_STAT_BUDGET}" --phase14-controls
    "${GBB_AGE_STAT_CGBE_SIGNATURE}" "${GBB_AGE_STAT_CGBE_MASK}")
set_tests_properties(age_stat_mode_cgbE_phase14_controls PROPERTIES
  PASS_REGULAR_EXPRESSION "age-phase14-control intended-mismatch assertion=stat-mode-cgbE/"
  TIMEOUT 60)

# The measured committed-core bounds drive the four-point boundary assertion below.
set(GBB_P12_AGE_STALL_WINDOW "0x20004;0x20007")
list(GET GBB_P12_AGE_STALL_WINDOW 0 GBB_P12_AGE_STALL_WINDOW_LO)
list(GET GBB_P12_AGE_STALL_WINDOW 1 GBB_P12_AGE_STALL_WINDOW_HI)
add_test(NAME age_stall_window
  COMMAND test_age_p12 "${GBB_AGE_SPSW_ROM}" "${GBB_AGE_SPSW_RESULTS_HEX}"
    "${GBB_AGE_SPSW_EXPECTED_HEX}" "${GBB_AGE_SPSW_ROWS}"
    "${GBB_AGE_SPSW_BUDGET}" --stall-window "${GBB_P12_STALL_T_HEX}"
    "${GBB_P12_AGE_STALL_WINDOW_LO}" "${GBB_P12_AGE_STALL_WINDOW_HI}")
set_tests_properties(age_stall_window PROPERTIES
  PASS_REGULAR_EXPRESSION "age-stall-window pass window=\\[${GBB_P12_AGE_STALL_WINDOW_LO},${GBB_P12_AGE_STALL_WINDOW_HI}\\] constant=${GBB_P12_STALL_T_HEX}"
  TIMEOUT ${GBB_AGE_STALL_WINDOW_TIMEOUT})
# --- Phase 12 plan 12-09 end ---

# --- Phase 12 plan 12-16 begin ---
# The disposition rows pin committed-core results; the manifest supplies bounded run layouts.
set(GBB_AGE_DISPOSITIONS_FILE "${PROJECT_SOURCE_DIR}/tests/external/cgb-speed-dispositions.json")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
  "${GBB_AGE_MANIFEST}" "${GBB_AGE_DISPOSITIONS_FILE}")
file(READ "${GBB_AGE_DISPOSITIONS_FILE}" GBB_AGE_DISPOSITIONS_JSON)
string(JSON GBB_AGE_DISPOSITIONS_SCHEMA GET "${GBB_AGE_DISPOSITIONS_JSON}" schema)
if(NOT GBB_AGE_DISPOSITIONS_SCHEMA STREQUAL "gabbaboy-external-dispositions-v1")
  message(FATAL_ERROR "AGE dispositions have an unsupported schema")
endif()
string(JSON GBB_AGE_DISPOSITION_SUITE_COUNT LENGTH "${GBB_AGE_DISPOSITIONS_JSON}" suites)
set(GBB_AGE_DISPOSITION_SUITE_FOUND OFF)
foreach(GBB_AGE_DISPOSITION_SUITE_INDEX RANGE 0 ${GBB_AGE_DISPOSITION_SUITE_COUNT})
  if(GBB_AGE_DISPOSITION_SUITE_INDEX LESS GBB_AGE_DISPOSITION_SUITE_COUNT)
    string(JSON GBB_AGE_DISPOSITION_SUITE_NAME GET "${GBB_AGE_DISPOSITIONS_JSON}"
      suites ${GBB_AGE_DISPOSITION_SUITE_INDEX} suite)
    if(GBB_AGE_DISPOSITION_SUITE_NAME STREQUAL "age-test-roms")
      set(GBB_AGE_DISPOSITION_SUITE_FOUND ON)
      string(JSON GBB_AGE_DISPOSITION_ROW_COUNT LENGTH "${GBB_AGE_DISPOSITIONS_JSON}"
        suites ${GBB_AGE_DISPOSITION_SUITE_INDEX} rows)
      math(EXPR GBB_AGE_DISPOSITION_ROW_LAST "${GBB_AGE_DISPOSITION_ROW_COUNT} - 1")
      foreach(GBB_AGE_DISPOSITION_ROW_INDEX RANGE 0 ${GBB_AGE_DISPOSITION_ROW_LAST})
        string(JSON GBB_AGE_CASE GET "${GBB_AGE_DISPOSITIONS_JSON}"
          suites ${GBB_AGE_DISPOSITION_SUITE_INDEX} rows ${GBB_AGE_DISPOSITION_ROW_INDEX} case)
        string(JSON GBB_AGE_DISPOSITION GET "${GBB_AGE_DISPOSITIONS_JSON}"
          suites ${GBB_AGE_DISPOSITION_SUITE_INDEX} rows ${GBB_AGE_DISPOSITION_ROW_INDEX} disposition)
        if(GBB_AGE_DISPOSITION STREQUAL "digest-only")
          continue()
        endif()
        string(JSON GBB_AGE_SIGNATURE GET "${GBB_AGE_DISPOSITIONS_JSON}"
          suites ${GBB_AGE_DISPOSITION_SUITE_INDEX} rows ${GBB_AGE_DISPOSITION_ROW_INDEX} signature_sha256)
        string(JSON GBB_AGE_ROW_MASK GET "${GBB_AGE_DISPOSITIONS_JSON}"
          suites ${GBB_AGE_DISPOSITION_SUITE_INDEX} rows ${GBB_AGE_DISPOSITION_ROW_INDEX} row_mask)

        set(GBB_AGE_CASE_FILE "${GBB_AGE_CASE}.gb")
        set(GBB_AGE_CASE_FOUND OFF)
        foreach(GBB_AGE_CASE_FIXTURE_INDEX IN LISTS GBB_AGE_ROW_FIXTURE_INDICES)
          string(JSON GBB_AGE_FIXTURE_FILE GET "${GBB_AGE_MANIFEST_JSON}"
            fixtures ${GBB_AGE_CASE_FIXTURE_INDEX} file)
          if(GBB_AGE_FIXTURE_FILE STREQUAL GBB_AGE_CASE_FILE)
            set(GBB_AGE_CASE_FOUND ON)
            string(JSON GBB_AGE_CASE_RESULTS GET "${GBB_AGE_MANIFEST_JSON}"
              fixtures ${GBB_AGE_CASE_FIXTURE_INDEX} test_results_address)
            string(JSON GBB_AGE_CASE_EXPECTED GET "${GBB_AGE_MANIFEST_JSON}"
              fixtures ${GBB_AGE_CASE_FIXTURE_INDEX} expected_address)
            string(JSON GBB_AGE_CASE_ROWS GET "${GBB_AGE_MANIFEST_JSON}"
              fixtures ${GBB_AGE_CASE_FIXTURE_INDEX} rows)
            string(JSON GBB_AGE_CASE_BUDGET GET "${GBB_AGE_MANIFEST_JSON}"
              fixtures ${GBB_AGE_CASE_FIXTURE_INDEX} budget_half_dots)
          endif()
        endforeach()
        if(NOT GBB_AGE_CASE_FOUND OR GBB_AGE_CASE_BUDGET LESS 1)
          message(FATAL_ERROR "AGE disposition ${GBB_AGE_CASE} lacks a manifest fixture or budget")
        endif()
        if(NOT GBB_AGE_DISPOSITION STREQUAL "pass" AND
           NOT GBB_AGE_DISPOSITION STREQUAL "expected-failure")
          message(FATAL_ERROR "AGE disposition ${GBB_AGE_CASE} is not runnable: ${GBB_AGE_DISPOSITION}")
        endif()

        string(REPLACE "$" "0x" GBB_AGE_CASE_RESULTS_HEX "${GBB_AGE_CASE_RESULTS}")
        string(REPLACE "$" "0x" GBB_AGE_CASE_EXPECTED_HEX "${GBB_AGE_CASE_EXPECTED}")
        string(REPLACE "-" "_" GBB_AGE_CASE_CTEST "${GBB_AGE_CASE}")
        set(GBB_AGE_CASE_TEST "age_${GBB_AGE_CASE_CTEST}")
        set(GBB_AGE_CASE_TIMEOUT 120)
        set(GBB_AGE_DISPOSITION_ARGS "${GBB_AGE_DISPOSITION}")
        set(GBB_AGE_EXPECTED_VERDICT "pass")
        if(GBB_AGE_DISPOSITION STREQUAL "expected-failure")
          list(APPEND GBB_AGE_DISPOSITION_ARGS "${GBB_AGE_SIGNATURE}" "${GBB_AGE_ROW_MASK}")
          set(GBB_AGE_EXPECTED_VERDICT "fail")
        endif()
        add_test(NAME ${GBB_AGE_CASE_TEST}
          COMMAND test_age "${PROJECT_SOURCE_DIR}/fixtures/age/${GBB_AGE_CASE_FILE}"
            "${GBB_AGE_CASE_RESULTS_HEX}" "${GBB_AGE_CASE_EXPECTED_HEX}"
            "${GBB_AGE_CASE_ROWS}" "${GBB_AGE_CASE_BUDGET}"
            --check-disposition ${GBB_AGE_DISPOSITION_ARGS} --phase14-observations)
        set_tests_properties(${GBB_AGE_CASE_TEST} PROPERTIES TIMEOUT ${GBB_AGE_CASE_TIMEOUT}
          PASS_REGULAR_EXPRESSION "age verdict=${GBB_AGE_EXPECTED_VERDICT}")
      endforeach()
    endif()
  endif()
endforeach()
if(NOT GBB_AGE_DISPOSITION_SUITE_FOUND OR GBB_AGE_DISPOSITION_ROW_COUNT LESS 1)
  message(FATAL_ERROR "AGE dispositions must contain non-empty age-test-roms rows")
endif()

# D-21 sensitivity tests run every admitted AGE fixture and compare its clean and mutant results.
set(GBB_AGE_SENSITIVITY_ENTRIES)
foreach(GBB_AGE_SENSITIVITY_INDEX IN LISTS GBB_AGE_ROW_FIXTURE_INDICES)
  string(JSON GBB_AGE_SENSITIVITY_FILE GET "${GBB_AGE_MANIFEST_JSON}"
    fixtures ${GBB_AGE_SENSITIVITY_INDEX} file)
  string(JSON GBB_AGE_SENSITIVITY_RESULTS GET "${GBB_AGE_MANIFEST_JSON}"
    fixtures ${GBB_AGE_SENSITIVITY_INDEX} test_results_address)
  string(JSON GBB_AGE_SENSITIVITY_EXPECTED GET "${GBB_AGE_MANIFEST_JSON}"
    fixtures ${GBB_AGE_SENSITIVITY_INDEX} expected_address)
  string(JSON GBB_AGE_SENSITIVITY_ROWS GET "${GBB_AGE_MANIFEST_JSON}"
    fixtures ${GBB_AGE_SENSITIVITY_INDEX} rows)
  string(JSON GBB_AGE_SENSITIVITY_BUDGET GET "${GBB_AGE_MANIFEST_JSON}"
    fixtures ${GBB_AGE_SENSITIVITY_INDEX} budget_half_dots)
  string(REGEX REPLACE "[.]gb$" "" GBB_AGE_SENSITIVITY_CASE "${GBB_AGE_SENSITIVITY_FILE}")
  string(REPLACE "$" "0x" GBB_AGE_SENSITIVITY_RESULTS "${GBB_AGE_SENSITIVITY_RESULTS}")
  string(REPLACE "$" "0x" GBB_AGE_SENSITIVITY_EXPECTED "${GBB_AGE_SENSITIVITY_EXPECTED}")
  list(APPEND GBB_AGE_SENSITIVITY_ENTRIES
    "${GBB_AGE_SENSITIVITY_CASE}|${GBB_AGE_SENSITIVITY_RESULTS}|${GBB_AGE_SENSITIVITY_EXPECTED}|${GBB_AGE_SENSITIVITY_ROWS}|${GBB_AGE_SENSITIVITY_BUDGET}")
endforeach()
list(JOIN GBB_AGE_SENSITIVITY_ENTRIES ";" GBB_AGE_SENSITIVITY_ENTRIES_TEXT)
set(GBB_AGE_SENSITIVITY_SCRIPT_DIR "${PROJECT_BINARY_DIR}/age-sensitivity")
file(MAKE_DIRECTORY "${GBB_AGE_SENSITIVITY_SCRIPT_DIR}")
set(GBB_AGE_SENSITIVITY_SCRIPT "${GBB_AGE_SENSITIVITY_SCRIPT_DIR}/run.cmake")
file(WRITE "${GBB_AGE_SENSITIVITY_SCRIPT}"
  "set(GBB_AGE_SENSITIVITY_ENTRIES [==[${GBB_AGE_SENSITIVITY_ENTRIES_TEXT}]==])\n")
file(APPEND "${GBB_AGE_SENSITIVITY_SCRIPT}" [=[
foreach(GBB_ENTRY IN LISTS GBB_AGE_SENSITIVITY_ENTRIES)
  string(REPLACE "|" ";" GBB_FIELDS "${GBB_ENTRY}")
  list(GET GBB_FIELDS 0 GBB_CASE)
  list(GET GBB_FIELDS 1 GBB_RESULTS)
  list(GET GBB_FIELDS 2 GBB_EXPECTED)
  list(GET GBB_FIELDS 3 GBB_ROWS)
  list(GET GBB_FIELDS 4 GBB_BUDGET)
  execute_process(
    COMMAND "${GBB_AGE_SENSITIVITY_EXECUTABLE}"
      "${GBB_AGE_SENSITIVITY_ROOT}/${GBB_CASE}.gb"
      "${GBB_RESULTS}" "${GBB_EXPECTED}" "${GBB_ROWS}" "${GBB_BUDGET}"
      --sensitivity "${GBB_AGE_SENSITIVITY_MASK}" "${GBB_AGE_SENSITIVITY_JSON}"
    RESULT_VARIABLE GBB_RESULT OUTPUT_VARIABLE GBB_OUTPUT ERROR_VARIABLE GBB_ERROR)
  if(NOT GBB_RESULT EQUAL 0)
    message(FATAL_ERROR "age-sensitivity mismatch mutant=${GBB_AGE_SENSITIVITY_MUTANT} case=${GBB_CASE}\n${GBB_OUTPUT}${GBB_ERROR}")
  endif()
endforeach()
message(STATUS "age-sensitivity-sweep pass mutant=${GBB_AGE_SENSITIVITY_MUTANT} fixtures=13")
]=])
foreach(GBB_AGE_SENSITIVITY_MUTANT IN ITEMS M6 M21 M28 M27)
  if(GBB_AGE_SENSITIVITY_MUTANT STREQUAL "M6")
    set(GBB_AGE_SENSITIVITY_MASK "0x40")
  elseif(GBB_AGE_SENSITIVITY_MUTANT STREQUAL "M21")
    set(GBB_AGE_SENSITIVITY_MASK "0x200000")
  elseif(GBB_AGE_SENSITIVITY_MUTANT STREQUAL "M28")
    set(GBB_AGE_SENSITIVITY_MASK "0x10000000")
  else()
    set(GBB_AGE_SENSITIVITY_MASK "0x8000000")
  endif()
  string(TOLOWER "${GBB_AGE_SENSITIVITY_MUTANT}" GBB_AGE_SENSITIVITY_TEST_SUFFIX)
  add_test(NAME age_sensitivity_${GBB_AGE_SENSITIVITY_TEST_SUFFIX}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_AGE_SENSITIVITY_EXECUTABLE=$<TARGET_FILE:test_age_p12>"
      "-DGBB_AGE_SENSITIVITY_ROOT=${PROJECT_SOURCE_DIR}/fixtures/age"
      "-DGBB_AGE_SENSITIVITY_JSON=${GBB_AGE_DISPOSITIONS_FILE}"
      "-DGBB_AGE_SENSITIVITY_MASK=${GBB_AGE_SENSITIVITY_MASK}"
      "-DGBB_AGE_SENSITIVITY_MUTANT=${GBB_AGE_SENSITIVITY_MUTANT}"
      -P "${GBB_AGE_SENSITIVITY_SCRIPT}")
  set_tests_properties(age_sensitivity_${GBB_AGE_SENSITIVITY_TEST_SUFFIX} PROPERTIES
    PASS_REGULAR_EXPRESSION "age-sensitivity-sweep pass mutant=${GBB_AGE_SENSITIVITY_MUTANT} fixtures=13"
    TIMEOUT 240)
endforeach()

# A deliberately wrong M28 reference proves the new mode rejects altered coverage.
set(gbb_age_m28_reference_anchor "\"mutant\": \"M28\",\n            \"description\": \"add one half-dot to the stall when switching to double speed\",\n            \"discriminating_cases\": [\n              \"spsw-mode0-cgbBCE\"")
string(FIND "${GBB_AGE_DISPOSITIONS_JSON}" "${gbb_age_m28_reference_anchor}" gbb_age_m28_anchor_at)
string(FIND "${GBB_AGE_DISPOSITIONS_JSON}" "${gbb_age_m28_reference_anchor}" gbb_age_m28_anchor_last REVERSE)
if(gbb_age_m28_anchor_at EQUAL -1 OR NOT gbb_age_m28_anchor_at EQUAL gbb_age_m28_anchor_last)
  message(FATAL_ERROR "AGE M28 sensitivity negative-control anchor must occur exactly once")
endif()
string(REPLACE "${gbb_age_m28_reference_anchor}"
  "\"mutant\": \"M28\",\n            \"description\": \"add one half-dot to the stall when switching to double speed\",\n            \"discriminating_cases\": []"
  gbb_age_m28_reference_mutated "${GBB_AGE_DISPOSITIONS_JSON}")
set(GBB_AGE_M28_MUTATED_JSON "${GBB_AGE_SENSITIVITY_SCRIPT_DIR}/m28-mutated.json")
file(WRITE "${GBB_AGE_M28_MUTATED_JSON}" "${gbb_age_m28_reference_mutated}")
add_test(NAME age_sensitivity_m28_reference_mutated
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_age_p12>;${PROJECT_SOURCE_DIR}/fixtures/age/spsw-mode0-cgbBCE.gb;0xC000;0x144A;15;4000000;--sensitivity;0x10000000;${GBB_AGE_M28_MUTATED_JSON}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=age-sensitivity mismatch"
    -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
set_tests_properties(age_sensitivity_m28_reference_mutated PROPERTIES TIMEOUT 60)

# AGE fixture integrity and redistribution guards (D-19, T-12-20). The digest
# mutation proves the manifest verifier rejects a changed pin; the install scan
# and renamed-copy control prevent repository-only ROMs from entering packages.
add_test(NAME age_fixture_digest
  COMMAND ${CMAKE_COMMAND} -DMANIFEST=${GBB_AGE_MANIFEST}
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyFixtureManifest.cmake)

string(JSON GBB_AGE_TAMPERED_DIGEST GET "${GBB_AGE_MANIFEST_JSON}" fixtures 0 sha256)
string(SUBSTRING "${GBB_AGE_TAMPERED_DIGEST}" 0 1 GBB_AGE_TAMPERED_FIRST)
string(SUBSTRING "${GBB_AGE_TAMPERED_DIGEST}" 1 63 GBB_AGE_TAMPERED_REST)
if(GBB_AGE_TAMPERED_FIRST STREQUAL "0")
  set(GBB_AGE_TAMPERED_FIRST "1")
else()
  set(GBB_AGE_TAMPERED_FIRST "0")
endif()
set(GBB_AGE_TAMPERED_DIGEST "${GBB_AGE_TAMPERED_FIRST}${GBB_AGE_TAMPERED_REST}")
string(JSON GBB_AGE_TAMPERED_MANIFEST SET "${GBB_AGE_MANIFEST_JSON}"
  fixtures 0 sha256 "\"${GBB_AGE_TAMPERED_DIGEST}\"")
set(GBB_AGE_TAMPERED_MANIFEST_FILE "${PROJECT_BINARY_DIR}/age-tampered/manifest.json")
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/age-tampered")
file(COPY_FILE "${PROJECT_SOURCE_DIR}/fixtures/age/spsw-div-cgbBCE.gb"
  "${PROJECT_BINARY_DIR}/age-tampered/spsw-div-cgbBCE.gb")
file(WRITE "${GBB_AGE_TAMPERED_MANIFEST_FILE}" "${GBB_AGE_TAMPERED_MANIFEST}")
add_test(NAME age_fixture_digest_tampered
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DMANIFEST=${GBB_AGE_TAMPERED_MANIFEST_FILE};-P;${PROJECT_SOURCE_DIR}/cmake/VerifyFixtureManifest.cmake"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=fixture-digest-mismatch: spsw-div-cgbBCE[.]gb"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)

set(GBB_AGE_SCAN_SELFTEST "${PROJECT_BINARY_DIR}/age-scan-selftest")
file(MAKE_DIRECTORY "${GBB_AGE_SCAN_SELFTEST}/share")
file(COPY_FILE "${PROJECT_SOURCE_DIR}/fixtures/age/spsw-div-cgbBCE.gb"
  "${GBB_AGE_SCAN_SELFTEST}/share/payload.bin")
set(GBB_AGE_SCAN_ARGS "-DGBB_FORBIDDEN_MANIFEST=${GBB_AGE_MANIFEST}"
  -DGBB_FORBIDDEN_LABEL=fixtures/age)
function(gbb_add_age_scan_test name code regex scan_dir)
  set(command "${CMAKE_COMMAND}" "-DGBB_SCAN_DIR=${scan_dir}" ${GBB_AGE_SCAN_ARGS}
    -P "${GBB_MBC_SCAN_SCRIPT}")
  list(JOIN command "$<SEMICOLON>" joined)
  add_test(NAME ${name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${joined}"
      -DGBB_EXPECT_CODE=${code}
      "-DGBB_EXPECT_REGEX=${regex}"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set_tests_properties(${name} PROPERTIES TIMEOUT 60)
endfunction()
gbb_add_age_scan_test(age_not_installed 0 "fixtures/age absent from scanned tree files=[1-9]"
  "${GBB_LIBBET_INSTALL_CHECK}")
set_tests_properties(age_not_installed PROPERTIES FIXTURES_REQUIRED libbet_install)
gbb_add_age_scan_test(age_not_installed_selftest 1 "fixtures/age-installed: share/payload[.]bin"
  "${GBB_AGE_SCAN_SELFTEST}")

if(NOT WIN32)
  find_program(GBB_BASH_AGE_REPRO bash REQUIRED)
  add_test(NAME age_repro_selfcheck
    COMMAND "${GBB_BASH_AGE_REPRO}" "${PROJECT_SOURCE_DIR}/tests/scripts/reproduce-age.sh" --self-check)
  set_tests_properties(age_repro_selfcheck PROPERTIES TIMEOUT 30
    PASS_REGULAR_EXPRESSION "self-check=pass")
  add_test(NAME age_repro_selfcheck_tampered
    COMMAND "${GBB_BASH_AGE_REPRO}" "${PROJECT_SOURCE_DIR}/tests/scripts/test-reproduce-age.sh" selfcheck-tampered)
  set_tests_properties(age_repro_selfcheck_tampered PROPERTIES TIMEOUT 60
    PASS_REGULAR_EXPRESSION "reproduce-age negative control selfcheck-tampered ok")
  add_test(NAME age_repro_compare_tampered
    COMMAND "${GBB_BASH_AGE_REPRO}" "${PROJECT_SOURCE_DIR}/tests/scripts/test-reproduce-age.sh" compare-tampered)
  set_tests_properties(age_repro_compare_tampered PROPERTIES TIMEOUT 60
    PASS_REGULAR_EXPRESSION "reproduce-age negative control compare-tampered ok")
endif()

# Unknown manifest protocols must fail closed before row metadata can be consumed.
string(JSON GBB_AGE_UNKNOWN_CLASS_MANIFEST SET "${GBB_AGE_MANIFEST_JSON}"
  fixtures 0 fixture_class "\"age-unknown-protocol\"")
set(GBB_AGE_UNKNOWN_CLASS_MANIFEST_FILE "${PROJECT_BINARY_DIR}/age-unknown-class/manifest.json")
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/age-unknown-class")
file(WRITE "${GBB_AGE_UNKNOWN_CLASS_MANIFEST_FILE}" "${GBB_AGE_UNKNOWN_CLASS_MANIFEST}")
add_test(NAME age_manifest_unknown_class
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DMANIFEST=${GBB_AGE_UNKNOWN_CLASS_MANIFEST_FILE};-P;${PROJECT_SOURCE_DIR}/tests/scripts/check-age-fixture-protocol.cmake"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=age-fixture-protocol: unsupported fixture_class age-unknown-protocol"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(age_manifest_unknown_class PROPERTIES TIMEOUT 30)
# --- Phase 12 plan 12-16 end ---

# --- Phase 12 plan 12-10 begin ---
# Original project-authored CGB speed probes (D-22); the expectations are generated only from
# documented clock units, and this driver observes the guest solely through the public API.
set(GBB_CGB_SPEED_DIR "${PROJECT_SOURCE_DIR}/fixtures/cgb-speed")
add_executable(test_cgb_speed_fixture test_cgb_speed_fixture.c)
target_include_directories(test_cgb_speed_fixture PRIVATE "${PROJECT_SOURCE_DIR}/src/accept")
target_link_libraries(test_cgb_speed_fixture PRIVATE gabbaboy_accept)
target_compile_features(test_cgb_speed_fixture PRIVATE c_std_17)
set_target_properties(test_cgb_speed_fixture PROPERTIES C_EXTENSIONS OFF)
add_test(NAME cgb_speed_fixture_digest
  COMMAND ${CMAKE_COMMAND} -DMANIFEST=${GBB_CGB_SPEED_DIR}/manifest.json
    -P ${PROJECT_SOURCE_DIR}/cmake/VerifyFixtureManifest.cmake)
add_test(NAME cgb_speed_expectations_derive
  COMMAND ${Python3_EXECUTABLE} -I ${PROJECT_SOURCE_DIR}/tests/scripts/derive-cgb-speed-expectations.py
    --check ${PROJECT_SOURCE_DIR}/tests/data/cgb-speed-expectations.txt)
set_tests_properties(cgb_speed_expectations_derive PROPERTIES
  PASS_REGULAR_EXPRESSION "cgb-speed-expectations check pass")
add_test(NAME cgb_speed_fixture_probes
  COMMAND test_cgb_speed_fixture probes ${GBB_CGB_SPEED_DIR}/speed.gb
    ${PROJECT_SOURCE_DIR}/tests/data/cgb-speed-expectations.txt)
set_tests_properties(cgb_speed_fixture_probes PROPERTIES
  PASS_REGULAR_EXPRESSION "cgb-speed-fixture probes pass checks=" TIMEOUT 60)

# A configure-time out-of-range edit must be caught by the independent host verdict.
set(GBB_CGB_SPEED_TAMPERED_TABLE "${PROJECT_BINARY_DIR}/cgb-speed/tampered-expectations.txt")
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/cgb-speed")
file(READ "${PROJECT_SOURCE_DIR}/tests/data/cgb-speed-expectations.txt" gbb_cgb_speed_expectations)
string(FIND "${gbb_cgb_speed_expectations}" "tima 0 26 31" gbb_cgb_speed_tima_anchor)
if(gbb_cgb_speed_tima_anchor EQUAL -1)
  message(FATAL_ERROR "cgb-speed expectation tamper anchor is missing")
endif()
string(REPLACE "tima 0 26 31" "tima 0 200 201" gbb_cgb_speed_expectations_bad
  "${gbb_cgb_speed_expectations}")
file(WRITE "${GBB_CGB_SPEED_TAMPERED_TABLE}" "${gbb_cgb_speed_expectations_bad}")
add_test(NAME cgb_speed_expectations_tampered
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_speed_fixture>;probes;${GBB_CGB_SPEED_DIR}/speed.gb;${GBB_CGB_SPEED_TAMPERED_TABLE}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=cgb-speed-fixture verdict-fail tima 0"
    -DGBB_WORKDIR=${PROJECT_SOURCE_DIR}
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(cgb_speed_expectations_tampered PROPERTIES TIMEOUT 60)

# The wrong speed ratio is derived afresh at test time, then must disagree with the clean ROM.
set(GBB_CGB_SPEED_FACTOR3_SCRIPT "${PROJECT_BINARY_DIR}/cgb-speed/factor3.cmake")
file(WRITE "${GBB_CGB_SPEED_FACTOR3_SCRIPT}" [=[
execute_process(COMMAND "${PYTHON}" -I "${DERIVER}" --write "${OUTPUT}" --speed-factor 3
  RESULT_VARIABLE derive_result OUTPUT_VARIABLE derive_out ERROR_VARIABLE derive_err)
if(NOT derive_result EQUAL 0)
  message(FATAL_ERROR "factor-3 derivation failed: ${derive_out}${derive_err}")
endif()
execute_process(COMMAND "${TEST_EXE}" probes "${ROM}" "${OUTPUT}"
  RESULT_VARIABLE test_result OUTPUT_VARIABLE test_out ERROR_VARIABLE test_err)
if(test_result EQUAL 0 OR NOT "${test_out}${test_err}" MATCHES "cgb-speed-fixture verdict-fail")
  message(FATAL_ERROR "factor-3 negative control did not reject the clean core: ${test_out}${test_err}")
endif()
message("cgb-speed-expectations factor3 reject pass")
]=])
add_test(NAME cgb_speed_expectations_factor3
  COMMAND ${CMAKE_COMMAND}
    "-DPYTHON=${Python3_EXECUTABLE}"
    "-DDERIVER=${PROJECT_SOURCE_DIR}/tests/scripts/derive-cgb-speed-expectations.py"
    "-DOUTPUT=${PROJECT_BINARY_DIR}/cgb-speed/factor3-expectations.txt"
    "-DTEST_EXE=$<TARGET_FILE:test_cgb_speed_fixture>"
    "-DROM=${GBB_CGB_SPEED_DIR}/speed.gb"
    -P "${GBB_CGB_SPEED_FACTOR3_SCRIPT}")
set_tests_properties(cgb_speed_expectations_factor3 PROPERTIES
  PASS_REGULAR_EXPRESSION "cgb-speed-expectations factor3 reject pass" TIMEOUT 60)

# Core-level fixture identities use only the public API; mutant code is generated in the build tree.
add_executable(test_cgb_speed_fixture_p12 test_cgb_speed_fixture.c)
target_include_directories(test_cgb_speed_fixture_p12 PRIVATE
  "${PROJECT_SOURCE_DIR}/include" "${PROJECT_SOURCE_DIR}/src/accept")
target_compile_features(test_cgb_speed_fixture_p12 PRIVATE c_std_17)
target_compile_definitions(test_cgb_speed_fixture_p12 PRIVATE GBB_P12_PUBLIC_MUTANT=1)
target_link_libraries(test_cgb_speed_fixture_p12 PRIVATE
  gabbaboy_accept_bare gabbaboy_core_p12_mutants)
set_target_properties(test_cgb_speed_fixture_p12 PROPERTIES C_EXTENSIONS OFF)

add_test(NAME cgb_speed_fixture_audio_digest
  COMMAND test_cgb_speed_fixture audio "${GBB_CGB_SPEED_DIR}/speed.gb")
add_test(NAME cgb_speed_fixture_frame_digest
  COMMAND test_cgb_speed_fixture frame "${GBB_CGB_SPEED_DIR}/speed.gb")
set_tests_properties(cgb_speed_fixture_audio_digest cgb_speed_fixture_frame_digest
  PROPERTIES TIMEOUT 60)

add_test(NAME cgb_speed_fixture_audio_digest_mutant_m17
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_speed_fixture_p12>;audio;${GBB_CGB_SPEED_DIR}/speed.gb;--mutants;131072"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=cgb-speed-fixture audio-digest mismatch observed audio"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
add_test(NAME cgb_speed_fixture_audio_digest_mutant_m17_control
  COMMAND test_cgb_speed_fixture_p12 audio "${GBB_CGB_SPEED_DIR}/speed.gb" --mutants 0)
add_test(NAME cgb_speed_fixture_frame_digest_mutant_m1
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_speed_fixture_p12>;frame;${GBB_CGB_SPEED_DIR}/speed.gb;--mutants;2"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=cgb-speed-fixture frame-digest mismatch observed frame"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
add_test(NAME cgb_speed_fixture_frame_digest_mutant_m1_control
  COMMAND test_cgb_speed_fixture_p12 frame "${GBB_CGB_SPEED_DIR}/speed.gb" --mutants 0)
set_tests_properties(
  cgb_speed_fixture_audio_digest_mutant_m17
  cgb_speed_fixture_audio_digest_mutant_m17_control
  cgb_speed_fixture_frame_digest_mutant_m1
  cgb_speed_fixture_frame_digest_mutant_m1_control
  PROPERTIES TIMEOUT 60)
# --- Phase 12 plan 12-10 end ---

# --- Phase 12 plan 12-11 begin ---
# Hostile STOP decision-table cases run from a separate original ROM. The selector is patched
# only in a private in-memory copy by the public-API test driver.
add_test(NAME cgb_speed_fixture_hostile
  COMMAND test_cgb_speed_fixture hostile ${GBB_CGB_SPEED_DIR}/speed-hostile.gb
    ${PROJECT_SOURCE_DIR}/tests/data/cgb-speed-expectations.txt)
set_tests_properties(cgb_speed_fixture_hostile PROPERTIES
  PASS_REGULAR_EXPRESSION "cgb-speed-fixture hostile pass entries=10" TIMEOUT 60)

# A hostile outcome is independently checked by the public-API selector driver.
set(GBB_CGB_SPEED_HOSTILE_TAMPERED_TABLE
  "${PROJECT_BINARY_DIR}/cgb-speed/hostile-tampered-expectations.txt")
file(READ "${PROJECT_SOURCE_DIR}/tests/data/cgb-speed-expectations.txt"
  gbb_cgb_speed_hostile_expectations)
string(FIND "${gbb_cgb_speed_hostile_expectations}" "hostile-key1-after 4 127 127"
  gbb_cgb_speed_hostile_anchor)
string(FIND "${gbb_cgb_speed_hostile_expectations}" "hostile-key1-after 4 127 127"
  gbb_cgb_speed_hostile_anchor_last REVERSE)
if(gbb_cgb_speed_hostile_anchor EQUAL -1 OR
   NOT gbb_cgb_speed_hostile_anchor EQUAL gbb_cgb_speed_hostile_anchor_last)
  message(FATAL_ERROR "hostile expectation tamper anchor must occur exactly once")
endif()
string(REPLACE "hostile-key1-after 4 127 127" "hostile-key1-after 4 254 254"
  gbb_cgb_speed_hostile_expectations_bad "${gbb_cgb_speed_hostile_expectations}")
file(WRITE "${GBB_CGB_SPEED_HOSTILE_TAMPERED_TABLE}"
  "${gbb_cgb_speed_hostile_expectations_bad}")
add_test(NAME cgb_speed_expectations_hostile_tampered
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_speed_fixture>;hostile;${GBB_CGB_SPEED_DIR}/speed-hostile.gb;${GBB_CGB_SPEED_HOSTILE_TAMPERED_TABLE}"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=cgb-speed-fixture verdict-fail hostile-4 hostile-key1-after"
    -DGBB_WORKDIR=${PROJECT_SOURCE_DIR}
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(cgb_speed_expectations_hostile_tampered PROPERTIES TIMEOUT 60)
# --- Phase 12 plan 12-11 end ---

# --- Phase 12 plan 12-13 begin ---
# Offline controls prove manifest-driven fixture rebuild errors stay distinct from byte differences.
if(NOT WIN32)
  find_program(GBB_BASH_CGB_REPRO bash REQUIRED)
  foreach(gbb_repro_case tool_failure missing_pin)
    string(REPLACE "_" "-" gbb_repro_arg "${gbb_repro_case}")
    add_test(NAME cgb_speed_repro_${gbb_repro_case}
      COMMAND ${GBB_BASH_CGB_REPRO} ${PROJECT_SOURCE_DIR}/tests/scripts/test-reproduce-cgb-speed.sh ${gbb_repro_arg})
    set_tests_properties(cgb_speed_repro_${gbb_repro_case} PROPERTIES TIMEOUT 60)
  endforeach()
endif()
# --- Phase 12 plan 12-13 end ---

# --- Phase 12 plan 12-14 begin ---
set(GBB_P12_PARTITION_MUTANT_CORE "${CMAKE_CURRENT_BINARY_DIR}/gabbaboy_p12_partition_mutants.c")
gbb_p12_make_mutant_core("${GBB_P12_PARTITION_MUTANT_CORE}" 0)
add_executable(test_cgb_partition test_cgb_partition.c)
target_include_directories(test_cgb_partition PRIVATE
  "${PROJECT_SOURCE_DIR}/include" "${PROJECT_SOURCE_DIR}/src/core")
target_compile_features(test_cgb_partition PRIVATE c_std_17)
target_compile_definitions(test_cgb_partition PRIVATE
  "GBB_PARTITION_CASE_HALF_DOT_CAP=6000000")
set_target_properties(test_cgb_partition PROPERTIES C_EXTENSIONS OFF)

add_executable(test_cgb_partition_p12 test_cgb_partition.c)
target_include_directories(test_cgb_partition_p12 PRIVATE
  "${PROJECT_SOURCE_DIR}/include" "${PROJECT_SOURCE_DIR}/src/core")
target_compile_features(test_cgb_partition_p12 PRIVATE c_std_17)
target_compile_definitions(test_cgb_partition_p12 PRIVATE
  "GBB_P12_CORE_SOURCE=\"${GBB_P12_PARTITION_MUTANT_CORE}\""
  GBB_P12_MUTANT_BUILD=1 GBB_BUILD_REVISION="p12-partition-mutant" GBB_BUILD_QUALIFIED=0
  "GBB_PARTITION_CASE_HALF_DOT_CAP=6000000")
set_target_properties(test_cgb_partition_p12 PROPERTIES C_EXTENSIONS OFF)

add_test(NAME cgb_partition_stall_start_window
  COMMAND test_cgb_partition cgb_partition_stall_start_window)
add_test(NAME cgb_partition_hostile_irq_in_stall
  COMMAND test_cgb_partition cgb_partition_hostile_irq_in_stall)
add_test(NAME cgb_partition_mutant_m16
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=$<TARGET_FILE:test_cgb_partition_p12>;cgb_partition_hostile_irq_in_stall;--mutants;65536"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=partition-mismatch scenario=cgb_partition_hostile_irq_in_stall"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
add_test(NAME cgb_partition_mutant_m16_control
  COMMAND test_cgb_partition_p12 cgb_partition_hostile_irq_in_stall --mutants 0)
# Fresh local Darwin arm64 Debug CTest -V -j1 wall seconds: start .11, hostile
# IRQ .11, mutant/control .09/.10, snapshot .01, real ends .11/.12, seeded end
# .10, interior .03, multicut .43, budget .01, pending .55, held .11, LCD-off
# .11, back-to-back .22, chained .52, joypad/digest sensitivities .02/.02.
# These are local CTest timings, not an ASan benchmark. The 6,000,000 half-dot
# cap uses 12-RESEARCH.md's prior ~92 ns/hd ad-hoc -O0 ASan measurement; it was
# not re-measured in this run. Largest observed case: multicut, 2,187,264 hd,
# 0.43 s local Debug; each CTest retains TIMEOUT 60 for sanitizer headroom.
foreach(gbb_partition_case IN ITEMS
    cgb_apu_lifecycle
    cgb_apu_lifecycle_controls
    cgb_apu_partition_fetch
    cgb_apu_partition_speed
    cgb_apu_partition_controls
    cgb_partition_snapshot_fidelity
    cgb_partition_stall_end_window_to_double
    cgb_partition_stall_end_window_to_normal
    cgb_partition_stall_end_window_seeded
    cgb_partition_interior_points
    cgb_partition_seeded_multicut
    cgb_partition_zero_and_subquantum
    cgb_partition_pending_at_stop
    cgb_partition_held_button
    cgb_partition_lcd_off
    cgb_partition_back_to_back
    cgb_partition_chained
    cgb_partition_sensitivity_joypad_shift
    cgb_partition_sensitivity_digest_input)
  add_test(NAME ${gbb_partition_case} COMMAND test_cgb_partition ${gbb_partition_case})
endforeach()
set_tests_properties(
  cgb_apu_partition_fetch
  cgb_apu_partition_speed
  cgb_apu_partition_controls
  cgb_partition_stall_start_window
  cgb_partition_hostile_irq_in_stall
  cgb_partition_mutant_m16
  cgb_partition_mutant_m16_control
  cgb_partition_snapshot_fidelity
  cgb_partition_stall_end_window_to_double
  cgb_partition_stall_end_window_to_normal
  cgb_partition_stall_end_window_seeded
  cgb_partition_interior_points
  cgb_partition_seeded_multicut
  cgb_partition_zero_and_subquantum
  cgb_partition_pending_at_stop
  cgb_partition_held_button
  cgb_partition_lcd_off
  cgb_partition_back_to_back
  cgb_partition_chained
  cgb_partition_sensitivity_joypad_shift
  cgb_partition_sensitivity_digest_input
  PROPERTIES TIMEOUT 60)
# --- Phase 12 plan 12-14 end ---

# --- Phase 12 plan 12-18 begin ---
set(GBB_SPEED_DOC_FILES
  "${PROJECT_SOURCE_DIR}/docs/native-integration.md"
  "${PROJECT_SOURCE_DIR}/docs/support/unreleased.md"
  "${PROJECT_SOURCE_DIR}/docs/preview.md"
  "${PROJECT_SOURCE_DIR}/docs/cartridge-and-saves.md"
  "${PROJECT_SOURCE_DIR}/docs/mbc3-rtc-evidence.md"
  "${PROJECT_SOURCE_DIR}/README.md"
  "${PROJECT_SOURCE_DIR}/src/player/limitations.h")
add_test(NAME cgb_speed_docs_no_stale_claims
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_FILES=${GBB_SPEED_DOC_FILES}"
    -P "${PROJECT_SOURCE_DIR}/tests/check_no_stale_speed_claims.cmake")
set_tests_properties(cgb_speed_docs_no_stale_claims PROPERTIES
  PASS_REGULAR_EXPRESSION "no-stale-speed-claims pass" TIMEOUT 30)

set(GBB_SPEED_DOC_SELFTEST_DIR "${PROJECT_BINARY_DIR}/cgb-speed-doc-selftest")
file(MAKE_DIRECTORY "${GBB_SPEED_DOC_SELFTEST_DIR}")
file(READ "${PROJECT_SOURCE_DIR}/docs/preview.md" gbb_speed_preview_text)
string(APPEND gbb_speed_preview_text "\nno double speed\n")
set(GBB_SPEED_DOC_MUTATED_PREVIEW "${GBB_SPEED_DOC_SELFTEST_DIR}/preview.md")
file(WRITE "${GBB_SPEED_DOC_MUTATED_PREVIEW}" "${gbb_speed_preview_text}")
add_test(NAME cgb_speed_docs_no_stale_claims_mutated
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_FILES=${GBB_SPEED_DOC_MUTATED_PREVIEW};-P;${PROJECT_SOURCE_DIR}/tests/check_no_stale_speed_claims.cmake"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=stale-speed-claim"
    -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
set_tests_properties(cgb_speed_docs_no_stale_claims_mutated PROPERTIES TIMEOUT 30)
# --- Phase 12 plan 12-18 end ---

# Configure-only regression for the shared sanitizer timeout policy. This is last so adding a
# test after the scaler cannot silently escape the policy pass.
# The exit code and the pass line are both required, and the pass line pins the probes to this build's generator
# (see the script: the Windows default generator made the five probe configures cost most of the budget). Generator
# names contain no regex metacharacters.
add_test(NAME sanitizer_timeout_policy_selftest
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_SOURCE_DIR=${PROJECT_SOURCE_DIR};-DGBB_BINARY_DIR=${PROJECT_BINARY_DIR};-DGBB_GENERATOR=${CMAKE_GENERATOR};-DGBB_MAKE_PROGRAM=${CMAKE_MAKE_PROGRAM};-P;${PROJECT_SOURCE_DIR}/tests/check_sanitizer_timeout_policy.cmake"
    -DGBB_EXPECT_CODE=0
    "-DGBB_EXPECT_REGEX=sanitizer timeout policy pass generator=${CMAKE_GENERATOR} "
    -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
set_tests_properties(sanitizer_timeout_policy_selftest PROPERTIES TIMEOUT 30)
# D-23: the same script in assert-clean mode proves the selftest above removed its probe directory.
add_test(NAME sanitizer_timeout_policy_temp_clean
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_SOURCE_DIR=${PROJECT_SOURCE_DIR}"
    "-DGBB_BINARY_DIR=${PROJECT_BINARY_DIR}"
    -DGBB_POLICY_MODE=assert-clean
    -P "${PROJECT_SOURCE_DIR}/tests/check_sanitizer_timeout_policy.cmake")
set_tests_properties(sanitizer_timeout_policy_temp_clean PROPERTIES
  TIMEOUT 30 DEPENDS sanitizer_timeout_policy_selftest
  PASS_REGULAR_EXPRESSION "sanitizer timeout policy temp clean pass")
# Negative control: a leftover probe directory in the inspected binary directory must fail the assertion.
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/temp-clean-control/sanitizer-timeout-policy-leftover")
add_test(NAME sanitizer_timeout_policy_temp_clean_control
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${CMAKE_COMMAND};-DGBB_SOURCE_DIR=${PROJECT_SOURCE_DIR};-DGBB_BINARY_DIR=${PROJECT_BINARY_DIR}/temp-clean-control;-DGBB_POLICY_MODE=assert-clean;-P;${PROJECT_SOURCE_DIR}/tests/check_sanitizer_timeout_policy.cmake"
    -DGBB_EXPECT_CODE=1
    "-DGBB_EXPECT_REGEX=left temporary directories behind"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(sanitizer_timeout_policy_temp_clean_control PROPERTIES TIMEOUT 30)

# Phase 14's report adapter consumes exactly the inventory-bound corpus CTests.
# Report/control tests stay unlabeled so --run cannot recursively schedule itself.
set(GBB_CGB_CORPUS_INVENTORY "${PROJECT_SOURCE_DIR}/tests/external/cgb-corpus-inventory.json")
file(READ "${GBB_CGB_CORPUS_INVENTORY}" GBB_CGB_CORPUS_INVENTORY_JSON)
string(JSON GBB_CGB_CORPUS_CASE_COUNT LENGTH "${GBB_CGB_CORPUS_INVENTORY_JSON}" cases)
if(NOT GBB_CGB_CORPUS_CASE_COUNT EQUAL 107)
  message(FATAL_ERROR "CGB corpus CTest label set must contain exactly 107 cases")
endif()
get_property(GBB_CGB_REGISTERED_TESTS DIRECTORY PROPERTY TESTS)
set(GBB_CGB_CORPUS_TEST_NAMES "")
math(EXPR GBB_CGB_CORPUS_CASE_LAST "${GBB_CGB_CORPUS_CASE_COUNT} - 1")
foreach(GBB_CGB_CORPUS_CASE_INDEX RANGE 0 ${GBB_CGB_CORPUS_CASE_LAST})
  string(JSON GBB_CGB_CORPUS_CTEST GET "${GBB_CGB_CORPUS_INVENTORY_JSON}"
    cases ${GBB_CGB_CORPUS_CASE_INDEX} test_binding ctest_name)
  if(NOT GBB_CGB_CORPUS_CTEST IN_LIST GBB_CGB_REGISTERED_TESTS)
    message(FATAL_ERROR "CGB corpus binding is not a registered CTest: ${GBB_CGB_CORPUS_CTEST}")
  endif()
  if(GBB_CGB_CORPUS_CTEST IN_LIST GBB_CGB_CORPUS_TEST_NAMES)
    message(FATAL_ERROR "CGB corpus CTest binding is duplicated: ${GBB_CGB_CORPUS_CTEST}")
  endif()
  list(APPEND GBB_CGB_CORPUS_TEST_NAMES "${GBB_CGB_CORPUS_CTEST}")
  set_tests_properties("${GBB_CGB_CORPUS_CTEST}" PROPERTIES LABELS "cgb-corpus")
endforeach()

# Per-area CTest fragments (Phase 16 D-02a). Fragments run in directory scope, so they must be included
# before the inventory check and before the sanitizer timeout scaling below.
include("${PROJECT_SOURCE_DIR}/tests/cmake/areas.cmake")

# Controlled loopback transport only; never downloads SDL or builds the player.
add_test(NAME player_sdl_download
  COMMAND "${Python3_EXECUTABLE}" -I
    "${PROJECT_SOURCE_DIR}/tests/scripts/test_player_sdl_download.py"
    --rev "${GBB_STATE_SOURCE_REV}")
set_tests_properties(player_sdl_download PROPERTIES TIMEOUT 60 LABELS "host")

# Phase 23 D-07/D-08: committed independent review reports bind the implementation source and
# the qualification comparison permits only the fixed report/evidence allowlist. Register after
# the configure-time immutable source revision is resolved above.
gbb_add_v02_contract(phase23_review_evidence_contract 60
  [=[review-evidence contract pass reports=3 findings=[0-9]+ implementation=[0-9a-f]+]=]
  verify-review-evidence.py --check --rev "${GBB_PUBLISHED_PLANNING_REV}" --repo "${PROJECT_SOURCE_DIR}")
gbb_add_v02_contract(phase23_review_evidence_controls 60
  [=[review-evidence controls pass positives=[1-9][0-9]* controls=[1-9][0-9]*]=]
  verify-review-evidence.py --self-test --rev "${GBB_PUBLISHED_PLANNING_REV}" --repo "${PROJECT_SOURCE_DIR}")
# Phase 23 D-01/D-02: keep the reviewed release path pinned to its exact version across all
# trusted version-window workflows (release.yml gates v0.4.0; the PR-window gates track 0.5.0),
# with mutation controls for missing/wrong pins and tag identity.
gbb_add_v02_contract(phase23_release_workflow_contract 30
  [=[release workflow pins pass]=]
  verify-v04-release-policy.py --check --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
gbb_add_v02_contract(phase23_release_workflow_controls 30
  [=[release workflow controls pass positives=[1-9][0-9]* controls=[1-9][0-9]*]=]
  verify-v04-release-policy.py --self-test --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
gbb_add_ledger_contract(support_claims
  [=[support-claims pass claims=9 non_claims=10 rev=[0-9a-f]+]=]
  --check-claims --claims-version 0.3.0 --rev "${GBB_STATE_SOURCE_REV}")
gbb_add_ledger_contract(support_claims_v04
  [=[support-claims-v04 pass candidates=2 harness=CGB-CPU-E mode=cgb-native diagnostics=513/7/0/0 inherited-claims=9 rev=[0-9a-f]+]=]
  --check-claims --claims-version 0.4.0 --rev "${GBB_STATE_SOURCE_REV}")
set(GBB_LEDGER_MIN -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=21)
gbb_add_ledger_contract(support_claims_v04_controls
  [=[support-claims-v04 controls pass positives=[1-9][0-9]* controls=[1-9][0-9]*]=]
  --self-test-claims --claims-version 0.4.0 --rev "${GBB_STATE_SOURCE_REV}")
unset(GBB_LEDGER_MIN)
gbb_add_ledger_contract(release_notes_v04
  [=[release-notes-preface pass version=0.4.0 candidates=2 diagnostics=513/7/0/0 ledger=docs/support/v0.4.0.md rev=[0-9a-f]+]=]
  --render-release-notes-preface --claims-version 0.4.0 --rev "${GBB_STATE_SOURCE_REV}"
  --repo "${PROJECT_SOURCE_DIR}" --output "${PROJECT_BINARY_DIR}/release-notes-v0.4.0-preface.md")
gbb_add_ledger_contract(support_ledger_v04_tracer
  [=[support-ledger-v04 tracer pass version=0\.4\.0 candidates=2 positives=[1-9][0-9]* controls=[1-9][0-9]* phase-links=4 default-versions=0\.3\.0,0\.4\.0 link-controls=4]=]
  --self-test-tracer --rev "${GBB_V04_RELEASE_TEST_REV}")
set(GBB_LEDGER_MIN -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=16)
gbb_add_ledger_contract(support_claims_controls
  [=[support-claims controls pass positives=[1-9][0-9]* controls=[1-9][0-9]*]=]
  --self-test-claims --claims-version 0.3.0 --rev "${GBB_STATE_SOURCE_REV}")
unset(GBB_LEDGER_MIN)
# These immutable ledger/review contracts read version-bound planning evidence. Preserve their v0.2
# grouping and include them in the unbuilt planning lane. The v0.4 note generator's only build-tree
# path is its exact output file, checked by verify-planning-labels.py.
set_tests_properties(
  ledger_freeze support_ledger_binding ledger_freeze_controls support_ledger_binding_controls
  release_disclosure_generator release_disclosure_controls
  phase23_review_evidence_contract phase23_review_evidence_controls
  support_claims support_claims_v04 support_claims_v04_controls release_notes_v04
  support_ledger_v04_tracer support_claims_controls
  PROPERTIES LABELS "v02;planning")
set_tests_properties(
  v02_support_ledger_controls release_disclosure_controls release_version_v04_controls support_claims_v04_controls
  phase23_review_evidence_controls
  PROPERTIES PROCESSORS 4)
add_test(NAME adoption_claim_boundaries_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-v02-adoption.py"
    --self-test-claim-boundaries --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
set_tests_properties(adoption_claim_boundaries_controls PROPERTIES TIMEOUT 60 LABELS v02
  PASS_REGULAR_EXPRESSION
    "adoption-claim-boundaries pass positives=[1-9][0-9]* controls=[1-9][0-9]* rev=[0-9a-f]+")
# Phase 28 D-10–D-14: keep historical corpus/support claims bound to immutable
# source, and keep contract-only validation distinct from final measured receipts.
gbb_add_v02_contract(ppu_qualification_contract 60
  [=[ppu-qualification contract-only pass historical=4/4-executed,0/4-passed source_paths=[1-9][0-9]* digest=[0-9a-f]+ final=not-qualified]=]
  check-published-planning.py --rev "${GBB_PUBLISHED_PLANNING_REV}" ppu-qualification-contract)
gbb_add_v02_contract(ppu_qualification_controls 60
  [=[ppu-qualification controls pass positives=[1-9][0-9]* controls=[1-9][0-9]* source_paths=[1-9][0-9]*]=]
  check-published-planning.py --rev "${GBB_PUBLISHED_PLANNING_REV}" ppu-qualification-controls)
add_test(NAME ppu_qualification_driver_controls
  COMMAND "${Python3_EXECUTABLE}" -I
    "${GBB_PUBLISHED_PLANNING_CHECKER}" --rev "${GBB_PUBLISHED_PLANNING_REV}" ppu-driver-controls)
set_tests_properties(ppu_qualification_driver_controls PROPERTIES TIMEOUT 60
  LABELS "ppu;qualification;controls"
  PASS_REGULAR_EXPRESSION "qualification controls pass positives=[1-9][0-9]* controls=[1-9][0-9]*")
set_property(TEST ppu_qualification_contract ppu_qualification_controls ppu_qualification_driver_controls
  APPEND PROPERTY LABELS planning)
set(GBB_STATE_CONTRACT_CHECKER "${PROJECT_SOURCE_DIR}/tests/scripts/verify-state-contract.py")
add_executable(test_state_api test_state_api.c)
target_include_directories(test_state_api PRIVATE
  "${PROJECT_SOURCE_DIR}/include"
  "${PROJECT_SOURCE_DIR}/src/accept")
target_compile_features(test_state_api PRIVATE c_std_17)
set_target_properties(test_state_api PROPERTIES C_EXTENSIONS OFF)
add_test(NAME state_size_bound COMMAND test_state_api size_bound)
add_test(NAME state_audio_bound COMMAND test_state_api audio_bound)
add_test(NAME state_format_contract
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_CONTRACT_CHECKER}"
    --format-contract --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}"
    --version-module "${PROJECT_SOURCE_DIR}/cmake/StateVersion.cmake"
    --api "$<TARGET_FILE:test_state_api>"
    --rom "${PROJECT_SOURCE_DIR}/fixtures/tracer/tracer.gb"
    --cmake "${CMAKE_COMMAND}")
add_test(NAME state_tracer
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_CONTRACT_CHECKER}"
    --tracer --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}"
    --build-dir "${PROJECT_BINARY_DIR}" --configuration "$<CONFIG>" --cmake "${CMAKE_COMMAND}"
    --cc "${CMAKE_C_COMPILER}" --generator "${CMAKE_GENERATOR}"
    --rom "${PROJECT_SOURCE_DIR}/fixtures/tracer/tracer.gb")
add_test(NAME state_inventory
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_CONTRACT_CHECKER}"
    --inventory --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
add_test(NAME state_inventory_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_CONTRACT_CHECKER}"
    --self-test --control inventory --objdump "${CMAKE_OBJDUMP}" --cc "${CMAKE_C_COMPILER}")
add_test(NAME state_globals
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_CONTRACT_CHECKER}"
    --globals --library "$<TARGET_FILE:gabbaboy_core>" --rev "${GBB_STATE_SOURCE_REV}"
    --repo "${PROJECT_SOURCE_DIR}" --objdump "${CMAKE_OBJDUMP}")
add_test(NAME state_globals_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_CONTRACT_CHECKER}"
    --self-test --control globals --objdump "${CMAKE_OBJDUMP}" --cc "${CMAKE_C_COMPILER}")
add_test(NAME state_revision_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_CONTRACT_CHECKER}"
    --self-test --control revision --repo "${PROJECT_SOURCE_DIR}")
add_test(NAME state_precodec_gate
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_CONTRACT_CHECKER}"
    --precodec --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}"
    --build-dir "${PROJECT_BINARY_DIR}" --configuration "$<CONFIG>"
    --output "${PROJECT_BINARY_DIR}/state-precodec-proof.json"
    --objdump "${CMAKE_OBJDUMP}" --cc "${CMAKE_C_COMPILER}")
set_tests_properties(state_size_bound state_audio_bound state_format_contract
  state_inventory state_inventory_controls state_globals state_globals_controls state_revision_controls
  state_precodec_gate PROPERTIES TIMEOUT 30)
set_tests_properties(state_tracer PROPERTIES TIMEOUT 60)
set_tests_properties(state_precodec_gate PROPERTIES FIXTURES_SETUP gbb_state_precodec_receipt)
# This proof compiles and inspects its own controls. Windows CI run 48864320309
# timed it out while it shared the runner with multiple long replay probes.
if(WIN32)
  set_tests_properties(state_precodec_gate PROPERTIES PROCESSORS 4)
endif()
set_tests_properties(state_tracer PROPERTIES FIXTURES_REQUIRED gbb_state_precodec_receipt)

add_executable(test_state_codec test_state_codec.c)
target_include_directories(test_state_codec PRIVATE
  "${PROJECT_SOURCE_DIR}/include"
  "${PROJECT_SOURCE_DIR}/src/core"
  "${PROJECT_SOURCE_DIR}/src/accept")
target_compile_features(test_state_codec PRIVATE c_std_17)
set_target_properties(test_state_codec PROPERTIES C_EXTENSIONS OFF)
add_executable(test_state_codec_override test_state_codec.c)
target_include_directories(test_state_codec_override PRIVATE
  "${PROJECT_SOURCE_DIR}/include"
  "${PROJECT_SOURCE_DIR}/src/core"
  "${PROJECT_SOURCE_DIR}/src/accept")
target_compile_features(test_state_codec_override PRIVATE c_std_17)
target_compile_definitions(test_state_codec_override PRIVATE GBB_TEST_CGB_PCM_WRITABLE=1)
set_target_properties(test_state_codec_override PROPERTIES C_EXTENSIONS OFF)
add_test(NAME state_identity COMMAND test_state_codec state_identity)
add_test(NAME state_fetch_tracer COMMAND test_state_codec state_fetch_tracer)
add_test(NAME state_object_tracer COMMAND test_state_codec state_object_tracer)
add_test(NAME state_object_bounds COMMAND test_state_codec state_object_bounds)
add_test(NAME state_codec_matrix COMMAND test_state_codec state_codec_matrix)
add_test(NAME state_canonical COMMAND test_state_codec state_canonical)
add_test(NAME state_semantic_bounds COMMAND test_state_codec state_semantic_bounds)
add_test(NAME state_override_isolation COMMAND test_state_codec_override state_override_isolation)
# Reachable-state saveability property (review WR-A04): synthetic sprite, palette and
# HDMA-cursor guests plus in-repository fixtures must be saveable at sampled instants and
# reload to identical resave bytes. One case per profile keeps each well under its budget.
add_test(NAME state_reachable_saveable_dmg
  COMMAND test_state_codec state_reachable_saveable dmg "${PROJECT_SOURCE_DIR}/fixtures")
add_test(NAME state_reachable_saveable_cgb
  COMMAND test_state_codec state_reachable_saveable cgb "${PROJECT_SOURCE_DIR}/fixtures")
add_test(NAME state_field_census
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_CONTRACT_CHECKER}"
    --field-census --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}"
    --census-exe "$<TARGET_FILE:test_state_codec>")
add_test(NAME state_field_census_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_CONTRACT_CHECKER}"
    --self-test --control field-census)
add_test(NAME state_codec_mutant_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-state-mutants.py"
    --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}" --cc "${CMAKE_C_COMPILER}")
set_tests_properties(state_identity state_codec_matrix state_canonical state_semantic_bounds
  state_override_isolation state_reachable_saveable_dmg state_reachable_saveable_cgb
  PROPERTIES TIMEOUT 60)
set_tests_properties(state_fetch_tracer state_object_tracer state_object_bounds
  PROPERTIES TIMEOUT 60)
set_tests_properties(state_field_census state_field_census_controls PROPERTIES TIMEOUT 30)
set_tests_properties(state_codec_mutant_controls PROPERTIES TIMEOUT 60)

set(GBB_STATE_PIN_BASE_REV "${GBB_STATE_SOURCE_REV}" CACHE STRING
  "Immutable state-pin compatibility baseline commit")
add_test(NAME state_portable_pins
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-state-pins.py"
    --rev "${GBB_STATE_SOURCE_REV}" --base "${GBB_STATE_PIN_BASE_REV}"
    --check "$<TARGET_FILE:test_state_codec>" --repo "${PROJECT_SOURCE_DIR}")
add_test(NAME state_pin_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-state-pins.py"
    --self-test)
add_test(NAME state_pin_planning
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-state-pins.py"
    --planning-check --rev "${GBB_STATE_SOURCE_REV}" --base "${GBB_STATE_PIN_BASE_REV}"
    --repo "${PROJECT_SOURCE_DIR}")
set_tests_properties(state_portable_pins state_pin_controls state_pin_planning PROPERTIES TIMEOUT 60)
set_tests_properties(state_pin_planning PROPERTIES LABELS "planning" FIXTURES_SETUP gbb_state_pin_evidence)
set_tests_properties(state_portable_pins PROPERTIES FIXTURES_REQUIRED gbb_state_pin_evidence)

# The state-fuzz refusal oracle must detect a mutation that changes only the excluded local battery
# observer. Build the mutant from the configured immutable source revision and retain an unrelated
# accepted-load control in the same mutant executable.
if(NOT GBB_STATE_SOURCE_REV STREQUAL "unknown")
  set(GBB_STATE_FUZZ_MUTANT_SOURCE "${PROJECT_BINARY_DIR}/state_fuzz_observer_mutant.c")
  execute_process(
    COMMAND git show "${GBB_STATE_SOURCE_REV}:src/core/gabbaboy.c"
    WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}"
    OUTPUT_FILE "${GBB_STATE_FUZZ_MUTANT_SOURCE}"
    RESULT_VARIABLE GBB_STATE_FUZZ_MUTANT_SOURCE_RESULT
    ERROR_VARIABLE GBB_STATE_FUZZ_MUTANT_SOURCE_ERROR)
  if(NOT GBB_STATE_FUZZ_MUTANT_SOURCE_RESULT EQUAL 0)
    message(FATAL_ERROR "Could not materialize immutable state-fuzz mutation source: ${GBB_STATE_FUZZ_MUTANT_SOURCE_ERROR}")
  endif()
  file(READ "${GBB_STATE_FUZZ_MUTANT_SOURCE}" gbb_state_fuzz_mutant_core_text)
  set(GBB_STATE_FUZZ_MUTANT_ANCHOR
    "if (!state_validate(instance, body, body_size)) return GBB_STATE_INVALID_CONTENT;")
  set(GBB_STATE_FUZZ_MUTANT_REPLACEMENT
    "if (!state_validate(instance, body, body_size)) {\n        ++instance->cart.rumble_changes;\n        return GBB_STATE_INVALID_CONTENT;\n    }")
  string(FIND "${gbb_state_fuzz_mutant_core_text}" "${GBB_STATE_FUZZ_MUTANT_ANCHOR}" first)
  string(FIND "${gbb_state_fuzz_mutant_core_text}" "${GBB_STATE_FUZZ_MUTANT_ANCHOR}" last REVERSE)
  if(first EQUAL -1 OR NOT first EQUAL last)
    message(FATAL_ERROR "State-fuzz observer mutant anchor must occur exactly once")
  endif()
  string(REPLACE "${GBB_STATE_FUZZ_MUTANT_ANCHOR}" "${GBB_STATE_FUZZ_MUTANT_REPLACEMENT}"
    gbb_state_fuzz_mutant_core_text "${gbb_state_fuzz_mutant_core_text}")
  file(WRITE "${GBB_STATE_FUZZ_MUTANT_SOURCE}" "${gbb_state_fuzz_mutant_core_text}")
  add_library(gabbaboy_state_fuzz_observer_mutant STATIC "${GBB_STATE_FUZZ_MUTANT_SOURCE}")
  target_include_directories(gabbaboy_state_fuzz_observer_mutant PUBLIC "${PROJECT_SOURCE_DIR}/include")
  target_compile_features(gabbaboy_state_fuzz_observer_mutant PUBLIC c_std_17)
  target_compile_definitions(gabbaboy_state_fuzz_observer_mutant PRIVATE
    GBB_BUILD_REVISION="${GABBABOY_BUILD_REVISION}"
    GBB_BUILD_QUALIFIED=${GABBABOY_BUILD_QUALIFIED})
  set_target_properties(gabbaboy_state_fuzz_observer_mutant PROPERTIES C_EXTENSIONS OFF)
  add_executable(test_state_fuzz_observer_mutant fuzz_core.c)
  target_link_libraries(test_state_fuzz_observer_mutant PRIVATE gabbaboy_state_fuzz_observer_mutant)
  target_compile_features(test_state_fuzz_observer_mutant PRIVATE c_std_17)
  target_compile_definitions(test_state_fuzz_observer_mutant PRIVATE
    GBB_FUZZ_STANDALONE_TEST=1 GBB_STATE_FUZZ_STANDALONE_MAIN=1)
  set_target_properties(test_state_fuzz_observer_mutant PROPERTIES C_EXTENSIONS OFF)
  add_test(NAME state_fuzz_controls
    COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-v02-fuzz.py"
      --state-self-test --rev "${GBB_STATE_SOURCE_REV}"
      --census-exe "$<TARGET_FILE:test_state_codec>"
      --probe "$<TARGET_FILE:test_state_fuzz>"
      --mutant-probe "$<TARGET_FILE:test_state_fuzz_observer_mutant>")
else()
  # Git-free source archives stay buildable, while any request for qualified fuzz evidence rejects unknown.
  add_test(NAME state_fuzz_controls
    COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-v02-fuzz.py"
      --state-self-test --rev "${GBB_STATE_SOURCE_REV}"
      --census-exe "${PROJECT_SOURCE_DIR}/tests/fuzz_core.c"
      --probe "${PROJECT_SOURCE_DIR}/tests/fuzz_core.c"
      --mutant-probe "${PROJECT_SOURCE_DIR}/tests/fuzz_core.c")
endif()
set_tests_properties(state_fuzz_controls PROPERTIES TIMEOUT 60)

# White-box state-load tests seed valid ownership with different receiving RTC,
# RAM, palette and observer histories. They compile the production core in one TU
# so the tests can prove exact lazy-RTC restoration without a private public API.
add_executable(test_state_internal test_state_internal.c)
target_include_directories(test_state_internal PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_state_internal PRIVATE c_std_17)
set_target_properties(test_state_internal PROPERTIES C_EXTENSIONS OFF)
add_test(NAME state_observers COMMAND test_state_internal state_observers)
add_test(NAME state_apu_pulse_timer COMMAND test_state_internal state_apu_pulse_timer)
add_test(NAME state_apu_noise_timer COMMAND test_state_internal state_apu_noise_timer)
add_test(NAME state_rtc_palette COMMAND test_state_internal state_rtc_palette)
add_test(NAME state_refusal COMMAND test_state_internal state_refusal)
add_test(NAME state_refusal_controls COMMAND test_state_internal state_refusal_controls)
set_tests_properties(state_observers state_apu_pulse_timer state_apu_noise_timer state_rtc_palette state_refusal state_refusal_controls
  PROPERTIES TIMEOUT 60)

# Public save/load continuation forks use a private descriptor visitor only to poison the
# receiving instance and emit save-boundary witnesses. All behavior under comparison goes
# through the public API; no core object is linked a second time.
add_executable(test_state_fork test_state_fork.c)
target_include_directories(test_state_fork PRIVATE
  "${PROJECT_SOURCE_DIR}/include"
  "${PROJECT_SOURCE_DIR}/src/core"
  "${PROJECT_SOURCE_DIR}/src/accept")
target_compile_features(test_state_fork PRIVATE c_std_17)
set_target_properties(test_state_fork PROPERTIES C_EXTENSIONS OFF)
add_test(NAME state_slice_invariance COMMAND test_state_fork state_slice_invariance)
set_tests_properties(state_slice_invariance PROPERTIES TIMEOUT 60)
add_test(NAME state_frame_complete_same_time
  COMMAND test_state_fork state_frame_complete_same_time)
set_tests_properties(state_frame_complete_same_time PROPERTIES TIMEOUT 60)
set(GBB_STATE_FORK_CHECKER "${PROJECT_SOURCE_DIR}/tests/scripts/verify-state-forks.py")
set(GBB_STATE_FORK_REPORT "${PROJECT_BINARY_DIR}/state-fork-matrix.json")
set(GBB_STATE_FORK_SHARDS 16)
math(EXPR GBB_STATE_FORK_SHARD_LAST "${GBB_STATE_FORK_SHARDS} - 1")
foreach(gbb_state_fork_shard RANGE 0 ${GBB_STATE_FORK_SHARD_LAST})
  add_test(NAME "state_fork_matrix_shard_${gbb_state_fork_shard}"
    COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_FORK_CHECKER}"
      --matrix-shard --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}"
      --test-exe "$<TARGET_FILE:test_state_fork>"
      --shard ${gbb_state_fork_shard} --shards ${GBB_STATE_FORK_SHARDS}
      --report "${PROJECT_BINARY_DIR}/state-fork-matrix-shard-${gbb_state_fork_shard}.json")
  set_tests_properties("state_fork_matrix_shard_${gbb_state_fork_shard}"
    PROPERTIES TIMEOUT 60 FIXTURES_SETUP gbb_state_fork_matrix_shards)
endforeach()
add_test(NAME state_fork_matrix
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_FORK_CHECKER}"
    --matrix-summary --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}"
    --shards ${GBB_STATE_FORK_SHARDS} --report-dir "${PROJECT_BINARY_DIR}"
    --report "${GBB_STATE_FORK_REPORT}")
set_tests_properties(state_fork_matrix PROPERTIES
  TIMEOUT 30 FIXTURES_REQUIRED gbb_state_fork_matrix_shards
  FIXTURES_SETUP gbb_state_fork_matrix_complete)
add_test(NAME state_fork_census
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_FORK_CHECKER}"
    --check "${GBB_STATE_FORK_REPORT}" --rev "${GBB_STATE_SOURCE_REV}"
    --repo "${PROJECT_SOURCE_DIR}")
add_test(NAME state_fork_census_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_FORK_CHECKER}"
    --check "${GBB_STATE_FORK_REPORT}" --rev "${GBB_STATE_SOURCE_REV}"
    --repo "${PROJECT_SOURCE_DIR}" --self-test)
set_tests_properties(state_fork_census state_fork_census_controls PROPERTIES
  TIMEOUT 30 FIXTURES_REQUIRED gbb_state_fork_matrix_complete)
add_test(NAME state_fork_inventory_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_FORK_CHECKER}"
    --self-test-inventory --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
set_tests_properties(state_fork_inventory_controls PROPERTIES
  TIMEOUT 30 LABELS "ppu;fixture-controls;planning")
add_test(NAME state_fetch_forks
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_FORK_CHECKER}"
    --fetch-forks --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}"
    --test-exe "$<TARGET_FILE:test_state_fork>"
    --report "${PROJECT_BINARY_DIR}/state-fetch-forks.json")
set_tests_properties(state_fetch_forks PROPERTIES
  TIMEOUT 60 LABELS "ppu;state-fork" FIXTURES_SETUP gbb_state_fetch_forks)
add_test(NAME state_fetch_omission_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_FORK_CHECKER}"
    --fetch-omission-controls --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}"
    --test-exe "$<TARGET_FILE:test_state_fork_mutant>"
    --check "${PROJECT_BINARY_DIR}/state-fetch-forks.json"
    --report "${PROJECT_BINARY_DIR}/state-fetch-omission-controls.json")
set_tests_properties(state_fetch_omission_controls PROPERTIES
  TIMEOUT 60 LABELS "ppu;state-fork;mutation" FIXTURES_REQUIRED gbb_state_fetch_forks)
add_test(NAME state_fork_mutant_controls
  COMMAND "${Python3_EXECUTABLE}" -I
    "${PROJECT_SOURCE_DIR}/tests/scripts/test-state-fork-mutant-controls.py"
    "${GBB_STATE_FORK_CHECKER}" "${PROJECT_SOURCE_DIR}" "${GBB_STATE_SOURCE_REV}"
    "${GBB_STATE_FORK_REPORT}")
set_tests_properties(state_fork_mutant_controls PROPERTIES
  TIMEOUT 30 FIXTURES_REQUIRED gbb_state_fork_matrix_complete)
set(GBB_STATE_FORK_MUTANT_CORE "${PROJECT_BINARY_DIR}/state-fork-mutant-core.c")
add_custom_command(OUTPUT "${GBB_STATE_FORK_MUTANT_CORE}"
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_FORK_CHECKER}"
    --materialize-mutant-core --rev "${GBB_STATE_SOURCE_REV}"
    --repo "${PROJECT_SOURCE_DIR}" --output "${GBB_STATE_FORK_MUTANT_CORE}"
  DEPENDS "${GBB_STATE_FORK_CHECKER}" "${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c"
  VERBATIM)
add_custom_target(state_fork_mutant_source DEPENDS "${GBB_STATE_FORK_MUTANT_CORE}")
add_executable(test_state_fork_mutant test_state_fork.c)
add_dependencies(test_state_fork_mutant state_fork_mutant_source)
target_include_directories(test_state_fork_mutant PRIVATE
  "${PROJECT_SOURCE_DIR}/include"
  "${PROJECT_SOURCE_DIR}/src/core"
  "${PROJECT_SOURCE_DIR}/src/accept")
target_compile_features(test_state_fork_mutant PRIVATE c_std_17)
target_compile_definitions(test_state_fork_mutant PRIVATE GBB_STATE_FORK_MUTANT=1
  "GBB_CORE_SOURCE_PATH=\"${GBB_STATE_FORK_MUTANT_CORE}\"")
set_target_properties(test_state_fork_mutant PROPERTIES C_EXTENSIONS OFF)
set(GBB_STATE_FORK_MUTANT_SHARDS 16)
math(EXPR GBB_STATE_FORK_MUTANT_SHARD_LAST "${GBB_STATE_FORK_MUTANT_SHARDS} - 1")
foreach(gbb_state_fork_mutant_shard RANGE 0 ${GBB_STATE_FORK_MUTANT_SHARD_LAST})
  add_test(NAME "state_fork_mutants_shard_${gbb_state_fork_mutant_shard}"
    COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_FORK_CHECKER}"
      --mutants --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}"
      --build-dir "${PROJECT_BINARY_DIR}"
      --test-exe "$<TARGET_FILE:test_state_fork_mutant>"
      --control-exe "$<TARGET_FILE:test_state_fork>"
      --mutant-core "${GBB_STATE_FORK_MUTANT_CORE}"
      --shard ${gbb_state_fork_mutant_shard} --shards ${GBB_STATE_FORK_MUTANT_SHARDS}
      --report "${PROJECT_BINARY_DIR}/state-fork-mutants-shard-${gbb_state_fork_mutant_shard}.json")
  set_tests_properties("state_fork_mutants_shard_${gbb_state_fork_mutant_shard}"
    PROPERTIES TIMEOUT 60 FIXTURES_REQUIRED gbb_state_fork_matrix_complete
    FIXTURES_SETUP gbb_state_fork_mutant_shards)
endforeach()
add_test(NAME state_fork_mutants
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_FORK_CHECKER}"
    --mutant-summary --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}"
    --shards ${GBB_STATE_FORK_MUTANT_SHARDS} --report-dir "${PROJECT_BINARY_DIR}"
    --report "${PROJECT_BINARY_DIR}/state-fork-mutants.json")
set_tests_properties(state_fork_mutants PROPERTIES TIMEOUT 30
  FIXTURES_REQUIRED gbb_state_fork_mutant_shards)
set_tests_properties(state_fork_mutant_controls PROPERTIES FIXTURES_REQUIRED
  "gbb_state_fork_matrix_complete;gbb_state_fork_mutant_shards")

# Every run mode shares the operational time-horizon scheduler. These white-box
# cases seed genuine codec-valid boundary states and exercise the independent
# STOP, stall, HDMA, IRQ, HALT, instruction and reservation paths.
add_executable(test_state_horizon test_state_horizon.c)
target_include_directories(test_state_horizon PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_state_horizon PRIVATE c_std_17)
set_target_properties(test_state_horizon PROPERTIES C_EXTENSIONS OFF)
# The closure matrix exhausts the audio ring's distinct persisted phase bounds;
# keep the same source and full case set, but optimize this state-validation
# translation unit in Debug builds so the normal 60-second budget covers it.
if(CMAKE_C_COMPILER_ID MATCHES "GNU|Clang|IntelLLVM")
  target_compile_options(test_state_horizon PRIVATE "$<$<CONFIG:Debug>:-O2>")
elseif(MSVC)
  target_compile_options(test_state_horizon PRIVATE "$<$<CONFIG:Debug>:/O2>")
endif()
add_test(NAME state_horizon COMMAND test_state_horizon horizon_matrix)
add_test(NAME state_horizon_wrappers COMMAND test_state_horizon horizon_wrappers)
add_test(NAME state_horizon_sentinels COMMAND test_state_horizon horizon_sentinels)
add_test(NAME state_horizon_events COMMAND test_state_horizon horizon_events)
# Native hosted runs exceeded the standard budgets with 16 shards. Each of
# these 128 balanced shards retains 44 or 45 of the same 5,644 cases and every
# production codec comparison; selecting the named gate requires all shards.
set(GBB_HORIZON_CLOSURE_SHARD_COUNT 128)
math(EXPR GBB_HORIZON_CLOSURE_SHARDS "${GBB_HORIZON_CLOSURE_SHARD_COUNT} - 1")
add_test(NAME state_horizon_closure
  COMMAND test_state_horizon horizon_closure 0 ${GBB_HORIZON_CLOSURE_SHARD_COUNT})
set(GBB_HORIZON_CLOSURE_REQUIRED_FIXTURES "")
foreach(shard RANGE 1 ${GBB_HORIZON_CLOSURE_SHARDS})
  add_test(NAME "state_horizon_closure_${shard}"
    COMMAND test_state_horizon horizon_closure ${shard} ${GBB_HORIZON_CLOSURE_SHARD_COUNT})
  set(fixture "gabbaboy_horizon_closure_${shard}")
  list(APPEND GBB_HORIZON_CLOSURE_REQUIRED_FIXTURES "${fixture}")
  set_tests_properties("state_horizon_closure_${shard}"
    PROPERTIES FIXTURES_SETUP "${fixture}" TIMEOUT 60)
endforeach()
set_tests_properties(state_horizon state_horizon_wrappers state_horizon_sentinels
  state_horizon_events
  PROPERTIES TIMEOUT 30)
set_tests_properties(state_horizon_closure PROPERTIES
  FIXTURES_SETUP gabbaboy_horizon_closure_0
  FIXTURES_REQUIRED "${GBB_HORIZON_CLOSURE_REQUIRED_FIXTURES}"
  TIMEOUT 60)
set(GBB_STATE_HORIZON_CHECKER
  "${PROJECT_SOURCE_DIR}/tests/scripts/verify-state-horizon.py")
add_test(NAME state_horizon_mutants
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_HORIZON_CHECKER}"
    --rev "${GABBABOY_BUILD_REVISION}" --build-dir "${PROJECT_BINARY_DIR}")
add_test(NAME state_horizon_mutant_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_HORIZON_CHECKER}"
    --rev "${GABBABOY_BUILD_REVISION}" --build-dir "${PROJECT_BINARY_DIR}" --self-test)
set_tests_properties(state_horizon_mutants state_horizon_mutant_controls
  PROPERTIES TIMEOUT 60)
# The full mutant run builds on a pool of MUTANT_WORKERS (verify-state-horizon.py); reserve that
# many slots so a parallel ctest does not oversubscribe the runner.
set_tests_properties(state_horizon_mutants PROPERTIES PROCESSORS 4)

# Each observer/RTC mutant is a disposable core-source copy. Its named contract
# test must fail on the intended assertion while the unrelated size/save control
# passes, so a broken mutant cannot masquerade as semantic evidence.
set(GBB_STATE_INTERNAL_CORE_SOURCE "${PROJECT_SOURCE_DIR}/src/core/gabbaboy.c")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${GBB_STATE_INTERNAL_CORE_SOURCE}")
file(READ "${GBB_STATE_INTERNAL_CORE_SOURCE}" gbb_state_internal_core_text)
function(gbb_state_internal_mutant name failing_case failing_regex control_case anchor replacement)
  set(text "${gbb_state_internal_core_text}")
  set(anchor_text "${anchor}")
  set(replacement_text "${replacement}")
  string(FIND "${text}" "${anchor_text}" first)
  string(FIND "${text}" "${anchor_text}" last REVERSE)
  if(first EQUAL -1 OR NOT first EQUAL last)
    message(FATAL_ERROR "State internal mutant ${name}: anchor must occur exactly once (first=${first}, last=${last})")
  endif()
  string(REPLACE "${anchor_text}" "${replacement_text}" text "${text}")
  set(source "${CMAKE_CURRENT_BINARY_DIR}/state_internal_mutant_${name}.c")
  file(WRITE "${source}" "${text}")
  set(target "test_state_internal_mutant_${name}")
  add_executable(${target} test_state_internal.c)
  target_include_directories(${target} PRIVATE "${PROJECT_SOURCE_DIR}/include")
  target_compile_features(${target} PRIVATE c_std_17)
  target_compile_definitions(${target} PRIVATE "GBB_CORE_SOURCE_PATH=\"${source}\"")
  set_target_properties(${target} PROPERTIES C_EXTENSIONS OFF)
  add_test(NAME state_observer_mutant_${name}
    COMMAND ${CMAKE_COMMAND} "-DGBB_CMD=$<TARGET_FILE:${target}>;${failing_case}"
      -DGBB_EXPECT_CODE=1 "-DGBB_EXPECT_REGEX=${failing_regex}"
      -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
  add_test(NAME state_observer_mutant_${name}_control
    COMMAND ${CMAKE_COMMAND} "-DGBB_CMD=$<TARGET_FILE:${target}>;${control_case}"
      -DGBB_EXPECT_CODE=0 -DGBB_EXPECT_REGEX=state_control
      -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
  set_tests_properties(state_observer_mutant_${name} state_observer_mutant_${name}_control
    PROPERTIES TIMEOUT 30)
endfunction()

gbb_state_internal_mutant(palette_omitted state_rtc_palette same_palette state_control
  [=[const uint64_t raw = state_get_u64(body + offset, field->wire_width);
            uint8_t *address = field->storage == STATE_STORAGE_CARTRIDGE_RAM
                ? &instance->cartridge_ram[i]
                : (uint8_t *)(void *)instance + field->offset + i * field->stride;
            state_raw_to_host(address, field, raw);]=]
  [=[const uint64_t raw = state_get_u64(body + offset, field->wire_width);
            if (strcmp(field->path, "compat_rgb555") == 0) {
                offset += field->wire_width;
                continue;
            }
            uint8_t *address = field->storage == STATE_STORAGE_CARTRIDGE_RAM
                ? &instance->cartridge_ram[i]
                : (uint8_t *)(void *)instance + field->offset + i * field->stride;
            state_raw_to_host(address, field, raw);]=])
gbb_state_internal_mutant(catch_up_on_load state_rtc_palette same_rtc state_control
  [=[static void state_apply_observers(gbb_instance *instance, uint8_t old_rumble,
                                  int battery_changed) {]=]
  [=[static void state_apply_observers(gbb_instance *instance, uint8_t old_rumble,
                                  int battery_changed) {
    (void)gbb_rtc_catch_up(instance, 1);]=])
gbb_state_internal_mutant(raw_rtc_equality state_observers "battery_generation == 7u" state_control
  [=[rtc_sync(&old_projected, instance->time_half_dots);
    rtc_sync(&saved_projected, saved_time);]=]
  [=[/* mutant: compare unprojected raw RTC representations */]=])
gbb_state_internal_mutant(battery_bump_duplicate state_observers "battery_generation == 8u" state_control
  [=[if (battery_changed && instance->cart.has_battery &&
        instance->battery_generation != UINT64_MAX)
        ++instance->battery_generation;]=]
  [=[if (battery_changed && instance->cart.has_battery &&
        instance->battery_generation != UINT64_MAX) {
        ++instance->battery_generation;
        ++instance->battery_generation;
    }]=])
gbb_state_internal_mutant(battery_bump_missing state_observers "battery_generation == 8u" state_control
  [=[if (battery_changed && instance->cart.has_battery &&
        instance->battery_generation != UINT64_MAX)
        ++instance->battery_generation;]=]
  [=[if (battery_changed && instance->cart.has_battery &&
        instance->battery_generation != UINT64_MAX) { /* mutant: omitted observer bump */ }]=])
gbb_state_internal_mutant(rumble_bump_duplicate state_observers "rumble_changes == 6u" state_control
  [=[if (old_rumble != instance->cart.rumble_on && instance->cart.rumble_changes != UINT64_MAX)
        ++instance->cart.rumble_changes;]=]
  [=[if (old_rumble != instance->cart.rumble_on && instance->cart.rumble_changes != UINT64_MAX) {
        ++instance->cart.rumble_changes;
        ++instance->cart.rumble_changes;
    }]=])
gbb_state_internal_mutant(rumble_bump_missing state_observers "rumble_changes == 6u" state_control
  [=[if (old_rumble != instance->cart.rumble_on && instance->cart.rumble_changes != UINT64_MAX)
        ++instance->cart.rumble_changes;]=]
  [=[if (old_rumble != instance->cart.rumble_on && instance->cart.rumble_changes != UINT64_MAX) { /* mutant: omitted observer bump */ }]=])
gbb_state_internal_mutant(battery_observer_serialized state_observers "memcmp\\(saved, counter_variant" state_control
  [=[if (instance == NULL || field == NULL || out_value == NULL ||
        index >= state_field_count_for_instance(instance, field)) return 0;]=]
  [=[if (instance == NULL || field == NULL || out_value == NULL ||
        index >= state_field_count_for_instance(instance, field)) return 0;
    if (strcmp(field->path, "frame_generation") == 0) {
        *out_value = instance->frame_generation + instance->battery_generation;
        return 1;
    }]=])
gbb_state_internal_mutant(rumble_observer_serialized state_observers "memcmp\\(saved, counter_variant" state_control
  [=[if (instance == NULL || field == NULL || out_value == NULL ||
        index >= state_field_count_for_instance(instance, field)) return 0;]=]
  [=[if (instance == NULL || field == NULL || out_value == NULL ||
        index >= state_field_count_for_instance(instance, field)) return 0;
    if (strcmp(field->path, "frame_generation") == 0) {
        *out_value = instance->frame_generation + instance->cart.rumble_changes;
        return 1;
    }]=])
gbb_state_internal_mutant(battery_bump_wrap state_observers "battery_generation == UINT64_MAX" state_control
  [=[if (battery_changed && instance->cart.has_battery &&
        instance->battery_generation != UINT64_MAX)]=]
  [=[if (battery_changed && instance->cart.has_battery)]=])
gbb_state_internal_mutant(rumble_bump_wrap state_observers "rumble_changes == UINT64_MAX" state_control
  [=[if (old_rumble != instance->cart.rumble_on && instance->cart.rumble_changes != UINT64_MAX)]=]
  [=[if (old_rumble != instance->cart.rumble_on)]=])

# Refusal mutants exercise the whole-instance/RAM oracle and exact output extent.
function(gbb_state_refusal_mutant name anchor replacement)
  set(text "${gbb_state_internal_core_text}")
  string(FIND "${text}" "${anchor}" first)
  string(FIND "${text}" "${anchor}" last REVERSE)
  if(first EQUAL -1 OR NOT first EQUAL last)
    message(FATAL_ERROR "State refusal mutant ${name}: anchor must occur exactly once (first=${first}, last=${last})")
  endif()
  string(REPLACE "${anchor}" "${replacement}" text "${text}")
  set(source "${CMAKE_CURRENT_BINARY_DIR}/state_refusal_mutant_${name}.c")
  file(WRITE "${source}" "${text}")
  set(target "test_state_refusal_mutant_${name}")
  add_executable(${target} test_state_internal.c)
  target_include_directories(${target} PRIVATE "${PROJECT_SOURCE_DIR}/include")
  target_compile_features(${target} PRIVATE c_std_17)
  target_compile_definitions(${target} PRIVATE "GBB_CORE_SOURCE_PATH=\"${source}\"")
  set_target_properties(${target} PROPERTIES C_EXTENSIONS OFF)
  add_test(NAME state_refusal_mutant_${name}
    COMMAND ${CMAKE_COMMAND} "-DGBB_CMD=$<TARGET_FILE:${target}>;state_refusal"
      -DGBB_EXPECT_CODE=1 "-DGBB_EXPECT_REGEX=FAIL state_refusal"
      -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
  add_test(NAME state_refusal_mutant_${name}_control
    COMMAND ${CMAKE_COMMAND} "-DGBB_CMD=$<TARGET_FILE:${target}>;state_control"
      -DGBB_EXPECT_CODE=0 -DGBB_EXPECT_REGEX=state_control
      -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
  set_tests_properties(state_refusal_mutant_${name} state_refusal_mutant_${name}_control
    PROPERTIES TIMEOUT 30)
endfunction()

gbb_state_refusal_mutant(apply_before_validation
  [=[if (!state_validate(instance, body, body_size)) return GBB_STATE_INVALID_CONTENT;]=]
  [=[state_apply(instance, body, body_size);
    if (!state_validate(instance, body, body_size)) return GBB_STATE_INVALID_CONTENT;]=])
gbb_state_refusal_mutant(counter_on_invalid_content
  [=[if (!state_validate(instance, body, body_size)) return GBB_STATE_INVALID_CONTENT;]=]
  [=[if (!state_validate(instance, body, body_size)) {
        ++instance->battery_generation;
        return GBB_STATE_INVALID_CONTENT;
    }]=])
gbb_state_refusal_mutant(short_save_prefix_write
  [=[if (capacity_bytes < total_size) return GBB_BUFFER_TOO_SMALL;]=]
  [=[if (capacity_bytes < total_size) { out_bytes[0] = 'G'; return GBB_BUFFER_TOO_SMALL; }]=])
gbb_state_refusal_mutant(save_tail_write
  [=[state_put_u32(header + 60u, crc);
    return GBB_OK;]=]
  [=[state_put_u32(header + 60u, crc);
    out_bytes[total_size] = 0u;
    return GBB_OK;]=])
gbb_state_refusal_mutant(dma_blocked_index_zero
  [=[if (dma_active != 0u && dma_cpu_blocked != 0u && dma_index == 0u) return 0;]=]
  [=[(void)dma_cpu_blocked; /* mutant: blocked transfer at index 0 accepted */]=])

# Allocation/hash instrumentation includes the production core with allocator
# wrappers and the private SHA call counter. The contract CTest validates every
# relevant source against its immutable revision before invoking the probe.
add_executable(test_state_alloc test_state_alloc.c)
target_include_directories(test_state_alloc PRIVATE "${PROJECT_SOURCE_DIR}/include")
target_compile_features(test_state_alloc PRIVATE c_std_17)
target_compile_definitions(test_state_alloc PRIVATE
  "GBB_STATE_SOURCE_REV=\"${GBB_STATE_SOURCE_REV}\"")
set_target_properties(test_state_alloc PROPERTIES C_EXTENSIONS OFF)
add_test(NAME state_purity
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_CONTRACT_CHECKER}"
    --purity --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}"
    --probe "$<TARGET_FILE:test_state_alloc>")
add_test(NAME state_purity_controls COMMAND test_state_alloc state_purity_controls)
set_tests_properties(state_purity state_purity_controls PROPERTIES TIMEOUT 30)

# Each mutant names the probe diagnostic that only its own defect produces, so a mutant that dies for an unrelated
# reason (a lost CRC write, a crash) cannot satisfy the control. The anchor and replacement contain `;`, so callers
# must quote them; an unquoted expansion splits into extra arguments and the ARGC check refuses it at configure time
# (17-REVIEW CR-B01: the split once made all three mutants the same CRC-omission edit).
function(gbb_state_alloc_mutant name anchor replacement failing_regex)
  if(NOT ARGC EQUAL 4)
    message(FATAL_ERROR "State allocation mutant ${name}: expected 4 arguments, got ${ARGC}; quote the anchor and replacement")
  endif()
  set(text "${gbb_state_internal_core_text}")
  string(FIND "${text}" "${anchor}" first)
  string(FIND "${text}" "${anchor}" last REVERSE)
  if(first EQUAL -1 OR NOT first EQUAL last)
    message(FATAL_ERROR "State allocation mutant ${name}: anchor must occur exactly once (first=${first}, last=${last})")
  endif()
  string(REPLACE "${anchor}" "${replacement}" text "${text}")
  set(source "${CMAKE_CURRENT_BINARY_DIR}/state_alloc_mutant_${name}.c")
  file(WRITE "${source}" "${text}")
  set(target "test_state_alloc_mutant_${name}")
  add_executable(${target} test_state_alloc.c)
  target_include_directories(${target} PRIVATE "${PROJECT_SOURCE_DIR}/include")
  target_compile_features(${target} PRIVATE c_std_17)
  target_compile_definitions(${target} PRIVATE
    "GBB_CORE_SOURCE_PATH=\"${source}\""
    "GBB_STATE_SOURCE_REV=\"${GBB_STATE_SOURCE_REV}\"")
  set_target_properties(${target} PROPERTIES C_EXTENSIONS OFF)
  add_test(NAME state_purity_mutant_${name}
    COMMAND ${CMAKE_COMMAND} "-DGBB_CMD=$<TARGET_FILE:${target}>;state_purity"
      -DGBB_EXPECT_CODE=1 "-DGBB_EXPECT_REGEX=${failing_regex}"
      -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
  add_test(NAME state_purity_mutant_${name}_control
    COMMAND ${CMAKE_COMMAND} "-DGBB_CMD=$<TARGET_FILE:${target}>;state_purity_controls"
      -DGBB_EXPECT_CODE=0 -DGBB_EXPECT_REGEX=state_purity_controls
      -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
  set_tests_properties(state_purity_mutant_${name} state_purity_mutant_${name}_control
    PROPERTIES TIMEOUT 30)
endfunction()

set(GBB_STATE_SAVE_SUCCESS_ANCHOR
  [=[state_put_u32(header + 60u, crc);
    return GBB_OK;]=])
gbb_state_alloc_mutant(allocation_in_save "${GBB_STATE_SAVE_SUCCESS_ANCHOR}"
  [=[void *state_probe_allocation = malloc(1u);
    free(state_probe_allocation);
    state_put_u32(header + 60u, crc);
    return GBB_OK;]=]
  "state_purity failure: operation=save_success heap_calls=[1-9][0-9]* request_bytes=[1-9]")
gbb_state_alloc_mutant(hash_in_save "${GBB_STATE_SAVE_SUCCESS_ANCHOR}"
  [=[uint8_t state_probe_hash[32];
    state_sha256(out_bytes, total_size, state_probe_hash);
    state_put_u32(header + 60u, crc);
    return GBB_OK;]=]
  "state_purity failure: operation=save_success heap_calls=0 request_bytes=0 largest=0 hashes=[1-9]")
gbb_state_alloc_mutant(save_overwrites_tail "${GBB_STATE_SAVE_SUCCESS_ANCHOR}"
  [=[state_put_u32(header + 60u, crc);
    out_bytes[total_size] = 0u;
    return GBB_OK;]=]
  "state_purity failure: save tail modified")

# Phase 17 RM-028 / D-20 (17-09): the release evidence lifecycle (attach, manifest, final gates, publish decision and
# retry) is rehearsed by running the production lifecycle script and gates against a bounded `gh` transport that serves
# captured response shapes and records the publish decision without publishing. The lifecycle runs on ubuntu-22.04 only
# (bash, jq and a POSIX `gh` shim), so the replay is POSIX-only like the other bash-bound checks. The revision is the
# configure-time HEAD, read with git show; nothing falls back to the live tree.
if(NOT WIN32)
  # Each case: name | checker mode | output regex | key whose value must reach a minimum | minimum.
  set(gbb_release_shell_tests)
  foreach(gbb_lifecycle_case IN ITEMS
      "release_lifecycle_replay|--replay|release-lifecycle replay pass modes=[1-9][0-9]* publish_decisions=2 live_mutations=0|uploads|7"
      "release_lifecycle_controls|--self-test|release-lifecycle controls pass positives=[1-9][0-9]* controls=[1-9][0-9]*|controls|95")
    string(REPLACE "|" ";" gbb_lifecycle_fields "${gbb_lifecycle_case}")
    list(GET gbb_lifecycle_fields 0 gbb_lifecycle_name)
    list(GET gbb_lifecycle_fields 1 gbb_lifecycle_mode)
    list(GET gbb_lifecycle_fields 2 gbb_lifecycle_regex)
    list(GET gbb_lifecycle_fields 3 gbb_lifecycle_key)
    list(GET gbb_lifecycle_fields 4 gbb_lifecycle_min)
    add_test(NAME ${gbb_lifecycle_name}
      COMMAND ${CMAKE_COMMAND}
        "-DGBB_CMD=${Python3_EXECUTABLE};-I;${PROJECT_SOURCE_DIR}/tests/scripts/verify-release-lifecycle.py;--rev;${GBB_STATE_SOURCE_REV};${gbb_lifecycle_mode}"
        -DGBB_EXPECT_CODE=0
        "-DGBB_EXPECT_REGEX=${gbb_lifecycle_regex}"
        -DGBB_EXPECT_MIN_KEY=${gbb_lifecycle_key} -DGBB_EXPECT_MIN_VALUE=${gbb_lifecycle_min}
        -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
    set_tests_properties(${gbb_lifecycle_name} PROPERTIES TIMEOUT 60 LABELS "v02")
    list(APPEND gbb_release_shell_tests "${gbb_lifecycle_name}")
  endforeach()
  set_tests_properties(release_lifecycle_replay PROPERTIES PROCESSORS 4)
  # Keep each post-tag semantic family independently runnable at the existing fixed budget.
  # The immutable manifest checker proves exact registration and execution across all six groups.
  set(gbb_post_tag_groups trust capture_source draft_assets recovery_sums consumer publication)
  foreach(gbb_post_tag_group IN LISTS gbb_post_tag_groups)
    set(gbb_post_tag_test "release_lifecycle_post_tag_${gbb_post_tag_group}_controls")
    if(gbb_post_tag_group STREQUAL "trust")
      set(gbb_post_tag_endpoint_inventory "pass")
    else()
      set(gbb_post_tag_endpoint_inventory "not-in-group")
    endif()
    add_test(NAME "${gbb_post_tag_test}"
      COMMAND ${CMAKE_COMMAND}
        "-DGBB_CMD=${Python3_EXECUTABLE};-I;${PROJECT_SOURCE_DIR}/tests/scripts/verify-release-lifecycle.py;--rev;${GBB_STATE_SOURCE_REV};--self-test-post-tag-group;${gbb_post_tag_group}"
        -DGBB_EXPECT_CODE=0
        "-DGBB_EXPECT_REGEX=release-lifecycle post-tag group=${gbb_post_tag_group} controls=[1-9][0-9]* positives=[0-9]+ endpoint_inventory=${gbb_post_tag_endpoint_inventory} ids_sha256=[0-9a-f]+"
        -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
    set_tests_properties("${gbb_post_tag_test}" PROPERTIES TIMEOUT 60 LABELS "v02" RUN_SERIAL TRUE)
    list(APPEND gbb_release_shell_tests "${gbb_post_tag_test}")
  endforeach()

  add_test(NAME release_lifecycle_post_tag_coverage_controls
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${Python3_EXECUTABLE};-I;${PROJECT_SOURCE_DIR}/tests/scripts/verify-release-lifecycle.py;--rev;${GBB_STATE_SOURCE_REV};--self-test-post-tag-coverage"
      -DGBB_EXPECT_CODE=0
      "-DGBB_EXPECT_REGEX=release-lifecycle post-tag coverage controls pass baseline_ids=[1-9][0-9]* registrations=[1-9][0-9]* schema_rejects=10 omitted=refused duplicate=refused wrong_group=refused expect_exit=pass"
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set_tests_properties(release_lifecycle_post_tag_coverage_controls
    PROPERTIES TIMEOUT 60 LABELS "v02" RUN_SERIAL TRUE)
  list(APPEND gbb_release_shell_tests release_lifecycle_post_tag_coverage_controls)

  # The shell gates call bare `python3`; make that resolve to the same interpreter CMake selected.
  # On hosts with an older system Python earlier on PATH, the nested gate can otherwise use an
  # incompatible stdlib even though the outer test was launched with Python3_EXECUTABLE.
  get_filename_component(gbb_cmake_python_bin "${Python3_EXECUTABLE}" DIRECTORY)
  set_tests_properties(${gbb_release_shell_tests} PROPERTIES
    ENVIRONMENT "PATH=${gbb_cmake_python_bin}:$ENV{PATH}")

  # Run this 95-control suite with the other long checks. It reached its unchanged 60-second cap
  # when CTest scheduled it after the full serial run; the COST hint front-loads it without
  # changing coverage, concurrency, or the timeout.
  set_tests_properties(release_lifecycle_controls PROPERTIES RUN_SERIAL TRUE COST 45)
endif()

# D-27 (19-08): the Python-stdlib recovery controls run on every host, after the immutable
# configure-time source revision above has been resolved.
add_test(NAME release_lifecycle_post_tag_recovery_controls
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${PROJECT_SOURCE_DIR}/tests/scripts/verify-release-lifecycle.py;--rev;${GBB_STATE_SOURCE_REV};--self-test-post-tag-recovery"
    -DGBB_EXPECT_CODE=0
    "-DGBB_EXPECT_REGEX=release-lifecycle post-tag recovery controls pass controls=[1-9][0-9]* positives=[0-9]+ original_section_sha256=[0-9a-f]+ repaired_body_sha256=[0-9a-f]+"
    -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=99
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(release_lifecycle_post_tag_recovery_controls PROPERTIES TIMEOUT 60 LABELS "v03;release")

# D-23 (19-07 Task 4): validate the actual published receipt from PR B's immutable source revision.
set(GBB_V03_READBACK_GIT_PATH "${GBB_V03_PHASES_DIR}/GB-19-qualified-v0-3-0-release/19-release-readback.json")
add_test(NAME v03_readback
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${PROJECT_SOURCE_DIR}/tests/scripts/verify-v03-dispositions.py;--check-readback;${GBB_V03_READBACK_GIT_PATH};--rev;${GBB_PUBLISHED_PLANNING_REV};--tag;v0.3.0"
    -DGBB_EXPECT_CODE=0
    "-DGBB_EXPECT_REGEX=v03-readback pass tag=v0.3.0 assets=[1-9][0-9]*"
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(v03_readback PROPERTIES TIMEOUT 60 LABELS planning)

# Phase 17 RM-030 / D-22 (17-11): release gates. The owner-approval gate (a deterministic Ir exception bound to the
# exact measurement digest, cause, band and approved limit) and the exact-head nightly gate run on captured GitHub
# API shapes and the canned perf-gate fixtures, so they need no network and run on every platform. The revision is
# the configure-time HEAD, read with git; nothing falls back to the live tree. Each case: name | suite | key whose value
# must reach a minimum | minimum. Controls are parsed minimums: adding one is allowed, dropping one is rejected.
foreach(gbb_gate_case IN ITEMS
    "release_review_approval|review-approval|controls|5"
    "release_review_controls|review-controls|controls|44"
    "release_nightly_gate|nightly-gate|positives|7"
    "release_nightly_controls|nightly-controls|controls|37")
  string(REPLACE "|" ";" gbb_gate_fields "${gbb_gate_case}")
  list(GET gbb_gate_fields 0 gbb_gate_name)
  list(GET gbb_gate_fields 1 gbb_gate_suite)
  list(GET gbb_gate_fields 2 gbb_gate_key)
  list(GET gbb_gate_fields 3 gbb_gate_min)
  add_test(NAME ${gbb_gate_name}
    COMMAND ${CMAKE_COMMAND}
      "-DGBB_CMD=${Python3_EXECUTABLE};-I;${PROJECT_SOURCE_DIR}/tests/scripts/verify-release-gates.py;--self-test;${gbb_gate_suite};--rev;${GBB_STATE_SOURCE_REV}"
      -DGBB_EXPECT_CODE=0
      "-DGBB_EXPECT_REGEX=release-gates self-test pass suite=${gbb_gate_suite} controls=[0-9]+ positives=[0-9]+"
      -DGBB_EXPECT_MIN_KEY=${gbb_gate_key} -DGBB_EXPECT_MIN_VALUE=${gbb_gate_min}
      -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
  set_tests_properties(${gbb_gate_name} PROPERTIES TIMEOUT 60 LABELS "v02")
endforeach()

# Phase 17 boundary (17-11): the planning, requirement, route, receipt-timestamp and RM-027 facts of Phase 17 are read
# with git from one literal commit, never from the working tree, the current HEAD or later ancestry. The commit is the
# Phase 17 boundary (the last commit of the first two 17-11 tasks' predecessor: every plan, the ten completed summaries,
# the Phase 16 receipts and the six RM-027 rows exist there). It is pinned here so a later phase cannot change it; the
# control mutants run in disposable repositories seeded from its files. The test reads planning facts, hence the label.
set(GBB_PHASE17_BOUNDARY_SHA "d53ec9c34e42094e6b468f5ca725afe28cb4e819")
add_test(NAME state_boundary_controls
  COMMAND ${CMAKE_COMMAND}
    "-DGBB_CMD=${Python3_EXECUTABLE};-I;${GBB_STATE_CONTRACT_CHECKER};--boundary;--self-test;--rev;${GBB_PHASE17_BOUNDARY_SHA};--repo;${PROJECT_SOURCE_DIR}"
    -DGBB_EXPECT_CODE=0
    "-DGBB_EXPECT_REGEX=state boundary controls pass rev=${GBB_PHASE17_BOUNDARY_SHA} controls=[0-9]+"
    -DGBB_EXPECT_MIN_KEY=controls -DGBB_EXPECT_MIN_VALUE=39
    -P ${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake)
set_tests_properties(state_boundary_controls PROPERTIES TIMEOUT 60 LABELS "planning")

include("${PROJECT_SOURCE_DIR}/tests/cmake/game-evidence.cmake")

# CIQ-05: label the declared Python-only tests so both ASan shard ctest lines can exclude them with
# `-LE python-only` without editing their -E/-R selectors. The label is additive: an existing label
# (for example `planning`) is preserved, and a declared name absent from this platform's inventory is
# skipped so the Windows ledger still configures.
file(STRINGS "${PROJECT_SOURCE_DIR}/tests/asan-python-only-tests.txt" gbb_asan_python_only_rows)
foreach(gbb_asan_python_only_row IN LISTS gbb_asan_python_only_rows)
  if(gbb_asan_python_only_row STREQUAL "" OR gbb_asan_python_only_row MATCHES "^#")
    continue()
  endif()
  string(REGEX REPLACE "\t.*$" "" gbb_asan_python_only_name "${gbb_asan_python_only_row}")
  if(TEST "${gbb_asan_python_only_name}")
    get_test_property("${gbb_asan_python_only_name}" LABELS gbb_asan_python_only_labels)
    if(NOT gbb_asan_python_only_labels OR gbb_asan_python_only_labels STREQUAL "NOTFOUND")
      set(gbb_asan_python_only_labels "")
    endif()
    list(APPEND gbb_asan_python_only_labels python-only)
    list(REMOVE_DUPLICATES gbb_asan_python_only_labels)
    set_tests_properties("${gbb_asan_python_only_name}" PROPERTIES LABELS "${gbb_asan_python_only_labels}")
  endif()
endforeach()

gabbaboy_verify_registered_tests()

# Per-test TIMEOUTs are normal-build limits. Debug ASan/UBSan runs the same work several times
# slower, and the whole-run acceptance and RTC cases reached their 300 s limits on a slow hosted
# runner (LESSONS GB-CI-004). Apply one shared multiplier after every test registration.
include("${PROJECT_SOURCE_DIR}/cmake/ScaleSanitizerTimeouts.cmake")

# Default budget (Phase 16 D-18). A test that sets no TIMEOUT keeps CTest's 1500 s default, and the
# scaler skips unset tests, so such a test would also stay at 1500 s under ASan. Give every unset test
# in this directory scope the explicit base budget so the scaler multiplies it and
# tests/scripts/verify-test-budget.py can rule out a test with no limit.
get_property(gbb_default_budget_tests DIRECTORY PROPERTY TESTS)
foreach(gbb_default_budget_test IN LISTS gbb_default_budget_tests)
  get_test_property(${gbb_default_budget_test} TIMEOUT gbb_default_budget_timeout)
  if(NOT gbb_default_budget_timeout)
    set_tests_properties(${gbb_default_budget_test}
      PROPERTIES TIMEOUT ${GBB_DEFAULT_TEST_TIMEOUT_SECONDS})
  endif()
endforeach()

gbb_scale_sanitizer_test_timeouts()

if(GABBABOY_ENABLE_SANITIZERS)
  foreach(gbb_timeout_case IN ITEMS
      "age_spsw_div_cgbBCE=360"
      "age_spsw_div_cgbBCE_timeout=90"
      "age_stall_window=720"
      "age_sensitivity_m6=720"
      "age_sensitivity_m28_reference_mutated=180"
      "cgb_partition_stall_start_window=180")
    string(REPLACE "=" ";" gbb_timeout_pair "${gbb_timeout_case}")
    list(GET gbb_timeout_pair 0 gbb_timeout_test)
    list(GET gbb_timeout_pair 1 gbb_timeout_expected)
    get_test_property(${gbb_timeout_test} TIMEOUT gbb_timeout_actual)
    if(NOT "${gbb_timeout_actual}" STREQUAL "${gbb_timeout_expected}")
      message(FATAL_ERROR
        "Sanitizer timeout policy: ${gbb_timeout_test} expected ${gbb_timeout_expected}, "
        "got ${gbb_timeout_actual}")
    endif()
  endforeach()
endif()

# The command-only stamp target runs on every build, so a new Git HEAD cannot
# leave an otherwise up-to-date build stamp tied to the previous revision.
# Capture target names only after all tests/executables have been registered.
set(GBB_CGB_BUILD_TARGETS
  gabbaboy-runner measure_core test_age test_age_m3 test_magentests
  test_magentests_hdma test_samesuite_apu test_samesuite_hdma)
add_dependencies(cgb_corpus_build_stamp ${GBB_CGB_BUILD_TARGETS})
