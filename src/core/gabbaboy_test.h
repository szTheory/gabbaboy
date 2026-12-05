#ifndef GBB_CORE_TEST_H
#define GBB_CORE_TEST_H

/* Private test seams of the core. Not public ABI and not installed: the in-tree runner and tests
 * include this header so a signature change fails to compile instead of mis-linking. */

#include "gabbaboy/gabbaboy.h"

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct gbb_test_bus_event {
    uint64_t time_half_dots;
    uint16_t address;
    uint8_t access;
    uint8_t value;
} gbb_test_bus_event;

enum {
    GBB_TEST_PPU_FETCH_MAP_ADDRESS = 10,
    GBB_TEST_PPU_FETCH_MAP_DATA = 11,
    GBB_TEST_PPU_FETCH_LOW_ADDRESS = 12,
    GBB_TEST_PPU_FETCH_LOW_DATA = 13,
    GBB_TEST_PPU_FETCH_HIGH_ADDRESS = 14,
    GBB_TEST_PPU_FETCH_HIGH_DATA = 15,
    GBB_TEST_PPU_FETCH_DRAIN = 16,
    GBB_TEST_PPU_FETCH_PUSH = 17,
    GBB_TEST_PPU_FETCH_OUTPUT = 18,
    GBB_TEST_PPU_OBJECT_WAIT = 20,
    GBB_TEST_PPU_OBJECT_LOW_ADDRESS = 21,
    GBB_TEST_PPU_OBJECT_LOW_DATA = 22,
    GBB_TEST_PPU_OBJECT_HIGH_ADDRESS = 23,
    GBB_TEST_PPU_OBJECT_HIGH_DATA = 24,
    GBB_TEST_PPU_OBJECT_MERGE = 25,
    GBB_TEST_PPU_WINDOW_RESTART = 26
};

void gbb_test_observer_set(gbb_instance *m, gbb_test_bus_event *events,
                           size_t capacity);
size_t gbb_test_observer_count(const gbb_instance *m);
void gbb_test_ppu_observer_set(gbb_instance *m, gbb_test_bus_event *events,
                               size_t capacity);
size_t gbb_test_ppu_observer_count(const gbb_instance *m);

/* One-shot backing-VRAM mutation after a matching private PPU read. This does
 * not advance time and does not alter guest CPU bus permissions. */
int gbb_test_ppu_inject_after_read(gbb_instance *m, uint8_t access,
                                   uint16_t address, uint8_t value);

/* Set SCX between device callbacks for a bounded startup-sampling control.
 * This is a private test mutation, not a guest bus write or public API. */
int gbb_test_set_scx(gbb_instance *m, uint8_t value);
int gbb_test_schedule_scx_write_after_transfer_age(gbb_instance *m,
                                                   uint8_t age, uint8_t value);
int gbb_test_scx_write_pending(const gbb_instance *m);

/* The address the core LAST refused (D-26 evidence). A failed read pre-flight records its address; every
 * deferred or serial write overwrites it. An instruction that issues two refused writes (PUSH or CALL
 * with SP just above FF77, or the interrupt-entry push) therefore reports the later one, which
 * cgb_visibility_deferred_latch_interrupt pins. A caller comparing against one declared address must
 * expect that. The value is cleared when the stop is reported. Read-only; runs no guest code. */
uint16_t gbb_test_last_unsupported_address(const gbb_instance *m);

/* Read the private CGB speed-switch state; any output pointer may be NULL. */
void gbb_test_speed_state(const gbb_instance *m, uint8_t *double_speed,
                          uint8_t *stall_kind, uint32_t *stall_half_dots,
                          uint8_t *key1_armed);

/* Read the monotonic emulated master clock for invariant tests; no guest work is performed. */
uint64_t gbb_test_master_time_half_dots(const gbb_instance *m);

#ifdef __cplusplus
}
#endif

#endif
