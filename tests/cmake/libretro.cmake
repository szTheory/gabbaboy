# Libretro adapter, driven through its retro_* entry points by a fake frontend on every host.
#
# Every name registered here must also be listed in tests/expected-tests.txt. The adapter is compiled into
# the test executable; the loadable module is a separate, Linux-only packaging concern.

function(gbb_libretro_adapter_executable target adapter_source)
  add_executable(${target} "${PROJECT_SOURCE_DIR}/tests/test_libretro_adapter.c" "${adapter_source}"
    "${PROJECT_SOURCE_DIR}/src/player/catch_up_policy.c")
  target_include_directories(${target} PRIVATE "${PROJECT_SOURCE_DIR}/src/libretro"
    "${PROJECT_SOURCE_DIR}/src/player")
  target_link_libraries(${target} PRIVATE GabbaBoy::core)
  target_compile_features(${target} PRIVATE c_std_17)
  target_compile_definitions(${target} PRIVATE GABBABOY_LIBRETRO_VERSION="${PROJECT_VERSION}"
    GABBABOY_LIBRETRO_TEST=1)
  set_target_properties(${target} PROPERTIES C_EXTENSIONS OFF)
endfunction()

gbb_libretro_adapter_executable(test_libretro_adapter "${PROJECT_SOURCE_DIR}/src/libretro/adapter.c")

foreach(case unmapped_read halt_frames refused_import rtc_refused content_info load_refusal message_fallback lockup_continue stop_wake stop_wake_unselected stop_wake_at_frame_boundary battery_relaunch rtc_elapsed battery_reset battery_layout battery_copy_failure state_replay state_input state_stop_timing state_envelope state_live_refusal state_startup state_publish state_writeback state_writeback_lifecycle)
  add_test(NAME libretro_adapter_${case} COMMAND test_libretro_adapter ${case}
    "${GBB_LIBRETRO_INFO_PATH}")
  # These cases run whole frames of picture work. With stack-use-after-return detection (the default
  # of recent sanitizer runtimes) every call of the picture code allocates a fake stack, which makes
  # the sixty-frame cases take minutes; the rest of the address checks stay on.
  set_tests_properties(libretro_adapter_${case} PROPERTIES PASS_REGULAR_EXPRESSION "PASS ${case}"
    ENVIRONMENT "ASAN_OPTIONS=detect_stack_use_after_return=0")
endforeach()

# gbb_libretro_adapter_mutant(name anchor replacement case [control-suffix] [assertion-marker]): the adapter
# with one edit, built into its own copy of the harness. The anchor must occur exactly once. The mutant must
# exit 1 with "FAIL <case>" and, when supplied, the named assertion marker, so a crash or launch error never
# counts; the unedited adapter passing is libretro_adapter_<case>.
function(gbb_libretro_adapter_mutant name anchor replacement case)
  set(source "${PROJECT_SOURCE_DIR}/src/libretro/adapter.c")
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${source}")
  file(READ "${source}" text)
  string(FIND "${text}" "${anchor}" first)
  string(FIND "${text}" "${anchor}" last REVERSE)
  if(first EQUAL -1 OR NOT first EQUAL last)
    message(FATAL_ERROR
      "Libretro adapter mutant ${name}: anchor must occur exactly once (first=${first}, last=${last})")
  endif()
  string(REPLACE "${anchor}" "${replacement}" text "${text}")
  set(mutant "${PROJECT_BINARY_DIR}/libretro-mutants/${name}/adapter.c")
  file(WRITE "${mutant}" "${text}")
  gbb_libretro_adapter_executable(test_libretro_adapter_${name}_mutant "${mutant}")

  set(control libretro_adapter_${case}_control)
  if(ARGC GREATER 4 AND NOT "${ARGV4}" STREQUAL "")
    set(control libretro_adapter_${case}_${ARGV4}_control) # a second control on the same case
  endif()
  set(expect_regex "FAIL ${case}")
  if(ARGC GREATER 5 AND NOT "${ARGV5}" STREQUAL "")
    set(expect_regex "FAIL ${case}.*${ARGV5}")
  endif()
  add_test(NAME ${control}
    COMMAND ${CMAKE_COMMAND} "-DGBB_CMD=$<TARGET_FILE:test_libretro_adapter_${name}_mutant>;${case}"
      -DGBB_EXPECT_CODE=1 "-DGBB_EXPECT_REGEX=${expect_regex}"
      -P "${PROJECT_SOURCE_DIR}/tests/expect_exit.cmake")
  # A failing REQUIRE returns without unloading the game, which LeakSanitizer would report over the result.
  set_tests_properties(${control} PROPERTIES
    ENVIRONMENT "ASAN_OPTIONS=detect_leaks=0:detect_stack_use_after_return=0")
endfunction()

# The frame loop reduced to a single gbb_run_audio call per retro_run.
gbb_libretro_adapter_mutant(frame_loop
  [=[while (used < budget && idle_passes < 2u) {]=]
  [=[for (unsigned once = 0; once < 1u; ++once) {]=]
  halt_frames)

# The control skips the adapter's positive elapsed-time application; the guest must observe the wrong day.
gbb_libretro_adapter_mutant(skip_catch_up
  [=[const gbb_error result = gbb_rtc_catch_up(game.instance, rtc_elapsed);]=]
  [=[const gbb_error result = gbb_rtc_catch_up(game.instance, 0);]=]
  battery_relaunch)

# Re-stamping after host rollback replays elapsed time when the host clock recovers.
gbb_libretro_adapter_mutant(rollback_restamp
  [=[if (now_valid && (!saved_valid || now >= saved_at_unix_seconds))]=]
  [=[if (now_valid)]=]
  rtc_elapsed)

# Rearming deferred import on reset overwrites the live game's RAM and RTC.
gbb_libretro_adapter_mutant(reset_reimports
  [=[if (gbb_reset(game.instance) == GBB_OK) {]=]
  [=[if (gbb_reset(game.instance) == GBB_OK) { game.import_pending = true;]=]
  battery_reset)

# The control appends the core clock block to raw SAVE_RAM; the layout case must reject the length first.
gbb_libretro_adapter_mutant(append_clock
  [=[return game.save_ram_size;]=]
  [=[return game.save_ram_size + (game.save_ram_size != 0u && game.rtc_size != 0u ? GBB_RTC_BLOCK_SIZE : 0u);]=]
  battery_layout)

# Refused RAM must not be republished from the fresh guest instance over the frontend's saved bytes.
gbb_libretro_adapter_mutant(write_refused_ram
  [=[const bool publish_ram = game.save_ram_size != 0u && !game.ram_import_refused;]=]
  [=[const bool publish_ram = game.save_ram_size != 0u;]=]
  refused_import)

# Importing an unvalidated RTC before RAM loses otherwise valid guest progress.
gbb_libretro_adapter_mutant(clock_before_ram
  [=[        /* The untouched scratch suffix is the fresh core clock for the first RAM import. */
        memcpy(game.battery_snapshot, game.save_ram, game.save_ram_size);]=]
  [=[        /* The untouched scratch suffix is the fresh core clock for the first RAM import. */
        memcpy(game.battery_snapshot, game.save_ram, game.save_ram_size);
        memcpy(game.battery_snapshot + game.save_ram_size, game.rtc, GBB_RTC_BLOCK_SIZE);]=]
  rtc_refused)

# A refused RTC region remains frozen even while good RAM continues to publish.
gbb_libretro_adapter_mutant(write_refused_rtc
  [=[    if (!publish_rtc)
        return;]=]
  [=[    if (game.rtc_size == 0u)
        return;]=]
  rtc_refused write)

# Publishing poisoned private scratch after a failed snapshot must be detected by the byte-preservation case.
gbb_libretro_adapter_mutant(publish_failed_copy
  [=[    if (result != GBB_OK) {
        log_message(RETRO_LOG_ERROR, "Battery snapshot failed (code %d)", (int)result);
        return;
    }]=]
  [=[    if (result == GBB_BUFFER_TOO_SMALL) {
        log_message(RETRO_LOG_ERROR, "Battery snapshot failed (code %d)", (int)result);
        return;
    }]=]
  battery_copy_failure)

# A load refusal that keeps the formatted text but never shows it.
gbb_libretro_adapter_mutant(silent_refusal
  [=[        show_message(RETRO_LOG_ERROR, text);
        gbb_destroy(instance);]=]
  [=[        (void)text;
        gbb_destroy(instance);]=]
  load_refusal)

# STOP time delivered without its silence, a lockup treated as the end of the session, and a lockup
# message that repeats on every pass.
gbb_libretro_adapter_mutant(no_stop_silence
  [=[pad_silence(result.consumed_half_dots, count);]=]
  [=[(void)count;]=]
  stop_wake)
gbb_libretro_adapter_mutant(lockup_fatal
  [=[    case GBB_STOP_STOPPED:
    case GBB_STOP_LOCKUP:
        return false;]=]
  [=[    case GBB_STOP_STOPPED:
        return false;
    case GBB_STOP_LOCKUP:
        return true;]=]
  lockup_continue)
# The frame-complete boundary returns at most one LOCKUP per run, so the repeat defect now lives on
# the completed-frame pass that follows it: the notice must not be re-shown once already reported.
gbb_libretro_adapter_mutant(lockup_repeats
  [=[        /* A completed frame ends the video frame; it is never a fatal condition. */
        if (result.reason == GBB_STOP_FRAME_COMPLETE)
            break;
        if (result.reason == GBB_STOP_LOCKUP && !game.lockup_reported) {
            char text[MESSAGE_CAPACITY];
            game.lockup_reported = true;
            snprintf(text, sizeof(text), "The game's processor locked up [illegal opcode $%02X at PC $%04X]",
                     (unsigned)result.lockup_opcode, (unsigned)result.lockup_pc);
            show_message(RETRO_LOG_ERROR, text);
        }]=]
  [=[        /* A completed frame ends the video frame; it is never a fatal condition. */
        if ((result.reason == GBB_STOP_LOCKUP && !game.lockup_reported) ||
            (result.reason == GBB_STOP_FRAME_COMPLETE && game.lockup_reported)) {
            char text[MESSAGE_CAPACITY];
            game.lockup_reported = true;
            snprintf(text, sizeof(text), "The game's processor locked up [illegal opcode $%02X at PC $%04X]",
                     (unsigned)result.lockup_opcode, (unsigned)result.lockup_pc);
            show_message(RETRO_LOG_ERROR, text);
        }
        if (result.reason == GBB_STOP_FRAME_COMPLETE)
            break;]=]
  lockup_continue repeats)

# The adapter's own STOP wake event removed: a game waiting with no joypad line selected never wakes.
gbb_libretro_adapter_mutant(no_stop_wake_event
  [=[if (game.stopped && (pressed & ~game.buttons))]=]
  [=[if (0 && game.stopped && (pressed & ~game.buttons))]=]
  stop_wake_unselected)

# The replay case checks callback bytes so a successful-looking wrapper cannot hide a skipped native restore.
gbb_libretro_adapter_mutant(skip_native_restore
  [=[const gbb_error load_result =
        gbb_load_state(game.instance, bytes + STATE_ENVELOPE_SIZE, game.state_payload_size);]=]
  [=[const gbb_error load_result = GBB_OK;]=]
  state_replay "" state_replay_output_matches)

# The equal-mask restore still has to push all eight levels after loading the native queue.
gbb_libretro_adapter_mutant(drop_force_resend
  [=[if (force_resend || ((pressed ^ game.buttons) & mask))]=]
  [=[if (((pressed ^ game.buttons) & mask))]=]
  state_input "" state_input_equal_mask_all_levels)

# A full queue must leave the restore snapshot armed for the next physical poll.
gbb_libretro_adapter_mutant(drop_input_retry
  [=[    gbb_error result = gbb_queue_events(game.instance, events, count);]=]
  [=[    if (force_resend)
        game.force_input_resend = false;
    gbb_error result = gbb_queue_events(game.instance, events, count);]=]
  state_input retry state_input_full_queue_retried)

# Restored STOP scheduling is causal at the exact sample and held-edge assertions.
gbb_libretro_adapter_mutant(drop_state_carry
  [=[game.silence_carry = state_read_u32_le(bytes + 12u);]=]
  [=[game.silence_carry = 0;]=]
  state_stop_timing "" state_stop_timing_natural_stop_schedule_is_exact_silence)
gbb_libretro_adapter_mutant(drop_state_stop
  [=[game.stopped = (bytes[5] & 1u) != 0u;]=]
  [=[game.stopped = false;]=]
  state_stop_timing wake state_stop_timing_first_restored_edge_wakes)
gbb_libretro_adapter_mutant(drop_state_frame_debt
  [=[    game.frame_debt = bytes[4] == 1u
        ? (int64_t)state_read_u32_le(bytes + 8u)
        : (int64_t)state_read_i32_le(bytes + 8u);]=]
  [=[    game.frame_debt = 0;]=]
  state_stop_timing debt state_stop_timing_frame_debt_applied)
# A signed version-2 debt clamped at zero must lose the negative repayment on the next run.
gbb_libretro_adapter_mutant(debt_signed
  [=[    const uint64_t budget = (uint64_t)((int64_t)FRAME_TICKS + game.frame_debt + LONGEST_STEP_TICKS);]=]
  [=[    const uint64_t budget = (uint64_t)((int64_t)FRAME_TICKS + (game.frame_debt < 0 ? 0 : game.frame_debt) + LONGEST_STEP_TICKS);]=]
  state_stop_timing debt_signed state_stop_timing_frame_debt_applied)
gbb_libretro_adapter_mutant(keep_state_fatal
  [=[game.force_input_resend = true;
    game.fatal = false;]=]
  [=[game.force_input_resend = true;
    game.fatal = game.fatal;]=]
  state_stop_timing fatal state_stop_timing_valid_fatal_restore_resumes_output)
gbb_libretro_adapter_mutant(drop_lockup_history
  [=[game.lockup_reported = (bytes[5] & 2u) != 0u;]=]
  [=[game.lockup_reported = false;]=]
  state_stop_timing lockup state_stop_timing_lockup_history_survives_restore)

# The overlong caller owns a real allocation, while the adapter still passes its cached payload length to core.
gbb_libretro_adapter_mutant(allow_long_state
  [=[if (len != game.state_size) {]=]
  [=[if (len < game.state_size) {]=]
  state_envelope "" state_overlong_input_rejected)

# The CRC-valid debt boundary must be checked before native load or rendering.
gbb_libretro_adapter_mutant(allow_invalid_wrapper_debt
  [=[    } else if (state_read_i32_le(bytes + 8u) < -STATE_DEBT_LIMIT ||
               state_read_i32_le(bytes + 8u) > STATE_DEBT_LIMIT) {]=]
  [=[    } else if (false) {]=]
  state_live_refusal "" state_live_refusal_wrapper_debt_rejected)

# A refusal must leave the frontend's deferred .srm/.rtc import pending, while a success cancels it.
gbb_libretro_adapter_mutant(import_before_state_check
  [=[    const uint8_t *bytes = data;]=]
  [=[    if (game.import_pending)
        import_battery_regions();
    const uint8_t *bytes = data;]=]
  state_startup early state_startup_pending_import_untouched)
gbb_libretro_adapter_mutant(keep_startup_import
  [=[    game.import_pending = false;
    memset(game.pixels, 0, sizeof(game.pixels));]=]
  [=[    /* causal control: leave the normal startup import armed */
    memset(game.pixels, 0, sizeof(game.pixels));]=]
  state_startup late state_startup_state_ram_wins)

# A restore must anchor the frontend RTC stamp to this host sample, even if its old stamp is later.
gbb_libretro_adapter_mutant(keep_old_state_stamp
  [=[        if (now_valid)
            write_unix_time_le(game.rtc + GBB_RTC_BLOCK_SIZE, now);
        else
            memset(game.rtc + GBB_RTC_BLOCK_SIZE, 0, RTC_STAMP_SIZE);]=]
  [=[        if (now_valid && now >= read_i64_le(game.rtc + GBB_RTC_BLOCK_SIZE))
            write_unix_time_le(game.rtc + GBB_RTC_BLOCK_SIZE, now);
        else if (!now_valid)
            memset(game.rtc + GBB_RTC_BLOCK_SIZE, 0, RTC_STAMP_SIZE);]=]
  state_publish "" state_publish_stamp_replaced_after_clock_rollback)

# The one-shot window must reconcile before the guest advances; state publication itself remains active.
gbb_libretro_adapter_mutant(ignore_state_writeback
  [=[        reconcile_state_writeback();
        if (game.import_pending)]=]
  [=[        disarm_state_writeback();
        if (game.import_pending)]=]
  state_writeback "" state_writeback_both_buffers_guest_observed)

# A successful native restore with a failed publication copy must not arm stale exposed bytes.
gbb_libretro_adapter_mutant(rearm_failed_state_publish
  [=[    refresh_battery_regions(true);
    return true;]=]
  [=[    refresh_battery_regions(true);
    game.state_writeback_ram_pending = game.save_ram_size != 0u;
    game.state_writeback_rtc_pending = game.rtc_size != 0u;
    return true;]=]
  state_writeback_lifecycle "" state_writeback_lifecycle_failed_copy_disarms_window)

# Keep the player-facing save limits bound to this exact committed support ledger.
add_test(NAME libretro_save_notes
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-libretro-save-notes.py"
    --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
add_test(NAME libretro_save_notes_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${PROJECT_SOURCE_DIR}/tests/scripts/verify-libretro-save-notes.py"
    --self-test --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
set_tests_properties(libretro_save_notes libretro_save_notes_controls PROPERTIES TIMEOUT 15)

# Bind the advertised capability to the exact committed info file, including duplicate/missing-value controls.
set(GBB_STATE_NOTES_CHECKER "${PROJECT_SOURCE_DIR}/tests/scripts/verify-libretro-state-notes.py")
add_test(NAME libretro_state_metadata
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_NOTES_CHECKER}"
    --mode metadata --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
add_test(NAME libretro_state_metadata_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_NOTES_CHECKER}"
    --self-test --mode metadata --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
set_tests_properties(libretro_state_metadata libretro_state_metadata_controls PROPERTIES TIMEOUT 15)
add_test(NAME libretro_state_notes
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_NOTES_CHECKER}"
    --mode notes --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
add_test(NAME libretro_state_notes_controls
  COMMAND "${Python3_EXECUTABLE}" -I "${GBB_STATE_NOTES_CHECKER}"
    --self-test --mode notes --rev "${GBB_STATE_SOURCE_REV}" --repo "${PROJECT_SOURCE_DIR}")
set_tests_properties(libretro_state_notes libretro_state_notes_controls PROPERTIES TIMEOUT 15)
