#ifndef GABBABOY_GABBABOY_H
#define GABBABOY_GABBABOY_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct gbb_instance gbb_instance;

typedef enum {
    GBB_PROFILE_DMG_CPU_B = 1,
    GBB_PROFILE_CGB_CPU_E = 2  /* creatable and probeable; colour frames via gbb_copy_frame_rgb555 */
} gbb_profile;

typedef enum {
    GBB_OK = 0,
    GBB_INVALID_ARGUMENT,
    GBB_UNSUPPORTED_PROFILE,
    GBB_INVALID_ROM,          /* malformed header or header checksum */
    GBB_ROM_TRUNCATED,        /* image ends before header or declared ROM size */
    GBB_ROM_TOO_LARGE,        /* image exceeds the type-aware limit: 8 MiB for MBC5 types
                                 $19-$1E, 4 MiB for MBC3 types $0F-$13, 2 MiB for
                                 every other type */
    GBB_ROM_SIZE_MISMATCH,    /* actual image is longer than its declared ROM size */
    GBB_UNSUPPORTED_CARTRIDGE,/* cartridge type is outside the supported matrix */
    GBB_UNSUPPORTED_CARTRIDGE_VARIANT, /* recognized MBC1M or MBC30 wiring is unsupported */
    GBB_UNSUPPORTED_ROM_SIZE, /* header declares an unsupported ROM size code */
    GBB_UNSUPPORTED_RAM_SIZE, /* cartridge header declares external RAM */
    GBB_NO_BATTERY,           /* loaded cartridge has no battery-backed RAM */
    GBB_BUFFER_TOO_SMALL,     /* caller output buffer cannot hold all battery RAM */
    GBB_BATTERY_SIZE_MISMATCH,/* battery import is not the exact cartridge RAM size */
    GBB_OUT_OF_MEMORY,        /* allocation failed; live instance is unchanged */
    GBB_EVENT_QUEUE_FULL,
    GBB_INVALID_EVENT,
    GBB_FRAME_NOT_READY,
    GBB_NO_RUMBLE,            /* loaded cartridge has no rumble line (or no ROM) */
    GBB_NO_RTC,               /* loaded cartridge has no MBC3 timer (or no ROM) */
    GBB_UNSUPPORTED_EXECUTION_MODE, /* PGB-flagged $143 on the CGB profile (D-03) */
    GBB_STATE_NO_ROM = 21,
    GBB_STATE_BAD_FORMAT = 22,
    GBB_STATE_UNSUPPORTED_VERSION = 23,
    GBB_STATE_IDENTITY_MISMATCH = 24,
    GBB_STATE_SIZE_MISMATCH = 25,
    GBB_STATE_CORRUPT = 26,
    GBB_STATE_INVALID_CONTENT = 27
} gbb_error;

typedef enum {
    GBB_STOP_BUDGET = 0,
    GBB_STOP_UNSUPPORTED_OPCODE,
    GBB_STOP_TRACE_FULL,
    GBB_STOP_INVALID_STATE,
    GBB_STOP_UNSUPPORTED_BUS,
    GBB_STOP_LOCKUP,
    GBB_STOP_HALTED_IDLE,    /* eligible idle ticks advanced; machine remains halted */
    GBB_STOP_STOPPED,        /* STOP entered; oscillator remains paused until modeled wake */
    GBB_STOP_NO_PROGRESS,
    GBB_STOP_FRAME_COMPLETE = 9, /* a frame-bounded run stopped at a completed PPU frame */
    GBB_STOP_OUTPUT_FULL = GBB_STOP_TRACE_FULL
} gbb_stop_reason;

typedef enum {
    GBB_INPUT_STOP_WAKE = 1,
    GBB_INPUT_SERIAL_EDGE = 2,
    GBB_INPUT_BUTTON_PRESS = 3,
    GBB_INPUT_BUTTON_RELEASE = 4
} gbb_input_event_kind;

typedef enum {
    GBB_BUTTON_RIGHT = 0,
    GBB_BUTTON_LEFT = 1,
    GBB_BUTTON_UP = 2,
    GBB_BUTTON_DOWN = 3,
    GBB_BUTTON_A = 4,
    GBB_BUTTON_B = 5,
    GBB_BUTTON_SELECT = 6,
    GBB_BUTTON_START = 7
} gbb_button;

typedef struct {
    uint64_t at_half_dots;
    gbb_input_event_kind kind;
    uint8_t value;
} gbb_input_event;

typedef struct {
    uint64_t time_half_dots;
    uint16_t pc;
    uint8_t opcode[3];
    uint8_t opcode_size;
    uint8_t a, f, b, c, d, e, h, l;
    uint16_t sp;
} gbb_trace_record;

typedef enum {
    GBB_DIAGNOSTIC_INSTRUCTION = 1,
    GBB_DIAGNOSTIC_BUS_READ,
    GBB_DIAGNOSTIC_BUS_WRITE,
    GBB_DIAGNOSTIC_TIMER
} gbb_diagnostic_kind;

typedef struct {
    uint64_t time_half_dots;
    gbb_diagnostic_kind kind;
    uint16_t pc;
    uint8_t opcode;
    uint16_t address;
    uint8_t value;
    uint8_t timer_state;
} gbb_diagnostic_record;

typedef struct {
    uint64_t consumed_half_dots;
    gbb_stop_reason reason;
    size_t trace_count;
    size_t diagnostic_count;
    uint16_t lockup_pc;
    uint8_t lockup_opcode;
} gbb_run_result;

typedef struct {
    int16_t left;
    int16_t right;
} gbb_audio_frame;

typedef struct {
    uint32_t width;
    uint32_t height;
    uint64_t generation;
    uint64_t completion_half_dots;
} gbb_frame_info;

/* The opaque instance owns its mutable state and a private copy of a loaded ROM.
 * Create/load may allocate; run/reset/peek do not. Each instance may be called
 * by one thread at a time. Separate instances have no shared mutable state.
 * Two profiles are creatable. GBB_PROFILE_DMG_CPU_B starts in the bootless
 * DMG-CPU-B deterministic post-boot state. GBB_PROFILE_CGB_CPU_E starts in the
 * bootless CGB-CPU-E post-boot state, in CGB mode or DMG compatibility mode
 * according to the loaded ROM's $143 (with no ROM it is the compatibility
 * state); its colour frames are read with gbb_copy_frame_rgb555. These names
 * describe software-profile behavior, not game compatibility or physical
 * silicon equivalence; no stable ABI is promised. Any other profile value
 * returns GBB_UNSUPPORTED_PROFILE. */
gbb_error gbb_create(gbb_profile profile, gbb_instance **out_instance);
void gbb_destroy(gbb_instance *instance);
/* Reset restores the documented post-boot CPU/profile state, clears work RAM
 * and emulated time, and retains the loaded ROM and cartridge RAM. */
gbb_error gbb_reset(gbb_instance *instance);
/* ROM bytes are copied on success; caller storage may be released immediately.
 * A failed replacement leaves the current ROM and machine state unchanged.
 * Supports 32 KiB ROM-only images and standard MBC1 types $01-$03, ROM-size
 * codes $00-$06, and the documented no-RAM/8-KiB/32-KiB header matrix. 32-KiB
 * RAM is accepted only through 512 KiB ROM; larger MBC1 images may declare
 * only 8-KiB RAM. The conservative, recognized MBC1M logo/header candidate
 * returns GBB_UNSUPPORTED_CARTRIDGE_VARIANT; this does not identify every
 * special-wiring image. MBC2 types $05/$06 are also supported with ROM-size
 * codes $00-$03 (32-256 KiB); the header RAM code must be $00 because the
 * 512 four-bit cells are built into the mapper. MBC5 types $19-$1E are
 * supported with ROM-size codes $00-$08 (32 KiB-8 MiB) and RAM-size codes
 * $00 (types $19/$1C only), $02 (8 KiB), $03 (32 KiB), $05 (64 KiB) and $04
 * (128 KiB); the CGB flag at $143 is ignored on the DMG-CPU-B profile. On the
 * CGB-CPU-E profile $143 selects CGB or DMG-compatibility mode, and PGB values
 * (bit 7 set with bit 2 or bit 3 set) return GBB_UNSUPPORTED_EXECUTION_MODE. MBC3
 * types $0F-$13 are supported with ROM-size codes $00-$06 (32 KiB-2 MiB) and
 * RAM-size codes $02 (8 KiB) and $03 (32 KiB) on RAM types ($10/$12/$13); the
 * MBC30 markers (ROM-size code $07 or RAM-size code $05) return
 * GBB_UNSUPPORTED_CARTRIDGE_VARIANT after the length and checksum checks. The
 * image size ceiling is checked before any other header work: 8 MiB for MBC5
 * types, 4 MiB for MBC3 types and 2 MiB for every other type byte
 * (GBB_ROM_TOO_LARGE), so a validated load allocates at most 8 MiB of ROM plus
 * 128 KiB of cartridge RAM.
 * New cartridge RAM starts at $FF as deterministic software policy, not a
 * hardware power-on claim. */
gbb_error gbb_load_rom(gbb_instance *instance, const uint8_t *rom, size_t rom_size);
/* Native save-state interface. State buffers use the explicit GBBS versioned
 * format documented in docs/state-format.md. Size/save/load require a loaded
 * ROM. The size query and save operation leave outputs/buffers unchanged on
 * error; save writes exactly the queried size and preserves any trailing bytes.
 * Load checks profile, execution mode and complete ROM SHA-256 identity before
 * validating the exact byte count and CRC. It validates the whole body before
 * applying any field. Calls on one instance must be externally serialized;
 * separate instances and caller buffers are independent. Caller buffers must
 * be stable and must not overlap the instance. The codec allocates and hashes
 * nothing per call; ROM identity is hashed once after a successful ROM load. */
gbb_error gbb_state_size(const gbb_instance *instance, size_t *out_size);
gbb_error gbb_save_state(const gbb_instance *instance, uint8_t *out_bytes,
                         size_t capacity_bytes);
gbb_error gbb_load_state(gbb_instance *instance, const uint8_t *bytes,
                         size_t size_bytes);
/* Battery RAM is available only for supported battery-backed cartridges.
 * Query the exact size, then copy/import through caller-owned buffers. No core
 * filesystem access or mutable instance pointer is exposed. A successful
 * import validates its full exact size before changing live RAM; it advances
 * the generation once only when at least one byte changes. Changed guest
 * writes advance the generation once per changed byte; unchanged writes do
 * not. Reset preserves RAM and generation, while successful ROM replacement
 * starts a fresh $FF image with generation zero. On errors, output values and
 * live RAM remain unchanged. MBC2 type $06 battery images are exactly 512
 * bytes in the canonical 0xF0 | nibble form (the unwired upper nibble reads
 * as ones); exports are always canonical, imports are normalised to that form
 * before comparison, and packed 256-byte images are unsupported. MBC2 type $05
 * has working but volatile RAM and no battery. MBC3 types $10 and $13 carry
 * battery RAM (type $12 has volatile RAM only).
 * Timer cartridges ($0F, $10) export cartridge RAM followed by a
 * GBB_RTC_BLOCK_SIZE-byte clock block; $0F has no RAM, so its image is the
 * block alone. Every other battery type is exactly RAM-sized as before. The
 * block is little-endian: "GBRT", version 1, a 32-bit sub-second count below
 * 2^23, the live and latched S M H DL DH registers, the latch edge state (the
 * last byte written to the latch register, so any value is valid) and a zero
 * reserved byte. Export projects the clock to the current emulated time
 * without changing the instance, so two exports at the same time are
 * byte-identical. Import validates RAM and block together before changing
 * anything: a wrong total length returns GBB_BATTERY_SIZE_MISMATCH, and a bad
 * magic, unknown version, out-of-range field, masked bit or non-zero reserved
 * byte returns GBB_INVALID_ARGUMENT, in every case leaving RAM, clock and
 * generation unchanged. Import never advances the clock; wall-clock catch-up
 * happens only through gbb_rtc_catch_up. */
#define GBB_RTC_BLOCK_SIZE 21u
gbb_error gbb_battery_size(const gbb_instance *instance, size_t *out_size);
gbb_error gbb_copy_battery(const gbb_instance *instance, uint8_t *out_bytes,
                           size_t capacity_bytes);
gbb_error gbb_import_battery(gbb_instance *instance, const uint8_t *bytes,
                             size_t size_bytes);
gbb_error gbb_battery_generation(const gbb_instance *instance,
                                 uint64_t *out_generation);
/* Reports the rumble motor line of MBC5 rumble cartridges ($1C-$1E). A NULL
 * argument returns GBB_INVALID_ARGUMENT; no loaded ROM or a cartridge without a
 * rumble line returns GBB_NO_RUMBLE. Outputs are left unchanged on any error.
 * out_on is bit 3 of the last write to $4000-$5FFF, independent of whether
 * cartridge RAM is enabled (that bit never selects a RAM bank on these types).
 * out_changes counts line transitions and saturates at UINT64_MAX. gbb_reset
 * turns the line off and counts one change only if it was on; a successful
 * gbb_load_rom zeroes both, a failed one leaves them unchanged. Hosts sample
 * once per frame and may read the counter as duty cycle. The core drives no
 * haptics and this is not evidence of physical rumble-motor behaviour. */
gbb_error gbb_rumble_state(const gbb_instance *instance, uint8_t *out_on,
                           uint64_t *out_changes);
/* Adds elapsed_seconds of host wall-clock time to an MBC3 timer cartridge's
 * clock. A NULL instance returns GBB_INVALID_ARGUMENT; no ROM or no timer
 * returns GBB_NO_RTC; a negative value returns GBB_INVALID_ARGUMENT without
 * changing anything (the host decides what a clock rollback means). Zero is a
 * no-op. A halted clock ignores the delta and returns GBB_OK. Otherwise the
 * addition is exact and modular in O(1): the 9-bit day counter wraps at 512 and
 * sets the sticky carry, with no saturation. Latched registers, the sub-second
 * remainder and emulated time are unchanged; the battery generation advances
 * once when the live clock changed. Call it between gbb_run* calls on one
 * instance (the core takes no locks) and record it as an input event in replay
 * logs. Importing a battery image never calls it, so hosts apply it once per
 * open; two calls add twice. */
gbb_error gbb_rtc_catch_up(gbb_instance *instance, int64_t elapsed_seconds);
/* Copies events into a fixed 64-event per-instance queue. Timestamps are
 * absolute half-dot ticks and must be nondecreasing within the batch and no
 * earlier than the instance's current time. Equal timestamps keep caller
 * order. STOP_WAKE value 1 is a separate modeled STOP wake; SERIAL_EDGE value
 * is the input bit sampled by the disconnected serial endpoint;
 * BUTTON_PRESS/RELEASE value is a gbb_button identifier. Button events are
 * consumed by active-low FF00 row polling; JOYP IF generation is not modeled
 * while its DMG-CPU-B evidence gate remains open. STOP_WAKE does not imply a
 * JOYP interrupt, and this is not a host wall-clock input API. Admission is
 * atomic: an invalid top-level pointer returns GBB_INVALID_ARGUMENT; empty
 * batches, including NULL/0, succeed. For nonempty batches with valid pointers,
 * remaining capacity is checked before event contents, so an over-capacity
 * batch returns GBB_EVENT_QUEUE_FULL even if an entry is malformed. Otherwise,
 * malformed, past or unordered events return GBB_INVALID_EVENT. Rejected
 * batches append nothing. Consumed events free queue capacity. */
gbb_error gbb_queue_events(gbb_instance *instance, const gbb_input_event *events, size_t count);
/* Copies the latest completed 160x144 frame as one byte per pixel. Each byte
 * is a DMG shade index in [0,3]. Shades cannot express the BG/OBJ0/OBJ1
 * palette split of the CGB-CPU-E profile, so on it a call with valid arguments
 * returns GBB_UNSUPPORTED_PROFILE (use gbb_copy_frame_rgb555);
 * invalid arguments still return GBB_INVALID_ARGUMENT on both profiles.
 * pitch_bytes is the destination row stride;
 * capacity_bytes must cover (height-1)*pitch_bytes + width bytes. The entire
 * capacity_bytes range must not overlap out_info. Output remains caller-owned,
 * the core allocates nothing, and no pointer into instance storage is exposed.
 * Checked arithmetic, pointers, pitch, capacity, and overlap are validated
 * before either output is written. Invalid ranges return GBB_INVALID_ARGUMENT;
 * GBB_FRAME_NOT_READY is returned only after valid arguments are established.
 * Reset invalidates the completed frame. On every error, pixels and out_info
 * remain unchanged. */
gbb_error gbb_copy_frame(const gbb_instance *instance, uint8_t *pixels,
                         size_t capacity_bytes, size_t pitch_bytes,
                         gbb_frame_info *out_info);
/* Runs whole supported instructions. On the CGB profile, guest KEY1/STOP can
 * switch to double speed, visible to the guest through KEY1 bit 7; there is no
 * public speed getter. Budgets and consumed_half_dots use master half-dots at
 * both speeds, with 140448 half-dots per frame. A modeled speed-switch pause
 * consumes budget across calls and returns GBB_STOP_BUDGET with progress,
 * never GBB_STOP_STOPPED or GBB_STOP_HALTED_IDLE. A budget below one instruction
 * or one stall M-cycle returns GBB_STOP_BUDGET with consumed_half_dots zero.
 *
 * One call is not one frame. A call returns as soon as HALT retires, usually
 * with most of the budget unconsumed. A later call consumes idle ticks while
 * the CPU is halted and, after the wake, runs on until HALT retires again or
 * the budget ends. A host advances a frame by calling again until the frame
 * budget is consumed. A remainder too small for the next operation is never
 * consumed, so that loop must also end when calls consume nothing.
 * GBB_STOP_HALTED_IDLE therefore means only that the CPU is halted: HALT has
 * just retired, or the budget ran out while the CPU was idle. A call also
 * returns as soon as STOP retires; GBB_STOP_STOPPED means STOP is waiting for
 * a modeled wake event. A button press on a selected joypad line also wakes
 * it, and STOP executed while a selected button is held does not stop.
 * GBB_STOP_HALTED_IDLE, GBB_STOP_STOPPED and GBB_STOP_LOCKUP are states of a
 * running guest, not reasons to end a session.
 *
 * GBB_STOP_LOCKUP is persistent: after an
 * illegal opcode the CPU never resumes and no interrupt wakes it, but later
 * runs still advance time, picture, sound and timers and consume the budget
 * to within one machine cycle. A positive STOP wait can
 * consume master timeline ticks while CPU, divider, timer and internal serial
 * oscillator work remains frozen. An accepted wake is applied at its timestamp
 * before another CPU fetch. The caller's budget bounds all idle progression.
 * Every run and acceptance wrapper shares the save-state ordinary-time limit
 * of 2^62 half-dots. STOP may consume elapsed wait up to that limit; an atomic
 * instruction, interrupt entry, HALT tick, DMA tick or CPU-stall tick that
 * cannot fit returns GBB_STOP_NO_PROGRESS without starting that operation.
 * Input events at the current timestamp are delivered before the next CPU or
 * device operation, including at the limit. A live ordinary clock above the
 * limit is rejected as GBB_STOP_INVALID_STATE before mutation.
 * Budget/consumed values are uint64 half-dot ticks. An instruction is
 * preflighted and won't start unless its full cost fits. GBB_STOP_NO_PROGRESS
 * is distinct from STOPPED, HALTED_IDLE, LOCKUP, UNSUPPORTED_BUS,
 * INVALID_STATE, OUTPUT_FULL and normal GBB_STOP_BUDGET completion. Trace
 * records are optional caller-owned storage; the core
 * writes no more than capacity, allocates nothing, and never overwrites prior
 * records. trace=NULL is valid only with capacity=0. Trace bytes are snapshots
 * at instruction boundaries and remain owned by the caller. */
gbb_run_result gbb_run(gbb_instance *instance, uint64_t budget_half_dots,
                       gbb_trace_record *trace, size_t trace_capacity);
/* Extended run with optional caller-owned diagnostics. Both output buffers
 * remain owned by the caller. NULL is valid only with zero capacity; capacity
 * is measured in records, records are chronological, and actual written
 * counts are returned. The core allocates/formats nothing. Diagnostics reserve
 * a complete operation before it mutates state; an insufficient reserve stops
 * with GBB_STOP_OUTPUT_FULL and writes no record for that operation. Trace and
 * diagnostic counts report records written by this call. */
gbb_run_result gbb_run_ex(gbb_instance *instance, uint64_t budget_half_dots,
                          gbb_trace_record *trace, size_t trace_capacity,
                          gbb_diagnostic_record *diagnostics,
                          size_t diagnostic_capacity);
/* Audio-aware run. Emits 48 kHz signed 16-bit interleaved stereo frames
 * (left, right) into caller-owned storage; the core allocates nothing. Capacity
 * is measured in frames. A NULL frame buffer is valid only with zero capacity;
 * an overflowing extent or overlap with out_frame_count is invalid. The count
 * output is set to zero before validation and to the number of frames written
 * on return. If the next whole instruction could exceed capacity, it stops
 * before mutating guest state with GBB_STOP_OUTPUT_FULL. Frames remain owned by
 * the caller. Legacy gbb_run/gbb_run_ex advance the APU muted. */
gbb_run_result gbb_run_audio(gbb_instance *instance, uint64_t budget_half_dots,
                             gbb_audio_frame *frames, size_t frame_capacity,
                             size_t *out_frame_count);
/* Frame-bounded audio-aware run. Same caller-owned buffer, capacity and count
 * contract as gbb_run_audio, but returns GBB_STOP_FRAME_COMPLETE as soon as a
 * PPU frame completes, with consumed_half_dots covering the whole instructions
 * that reached the boundary. The completion is detected after every device
 * advance, including the HALT, STOP, lockup and CPU-stall branches, and the
 * overshoot past the exact PPU boundary is bounded by one instruction (48
 * half-dots). The ordinary reasons still win when the budget ends or the
 * machine halts, stops, locks up or cannot make progress first; a machine that
 * never completes a frame is bounded by the caller's budget, so the caller
 * must still supply a finite one. Legacy gbb_run, gbb_run_ex and gbb_run_audio
 * never return GBB_STOP_FRAME_COMPLETE. */
gbb_run_result gbb_run_audio_frame(gbb_instance *instance, uint64_t budget_half_dots,
                                   gbb_audio_frame *frames, size_t frame_capacity,
                                   size_t *out_frame_count);
/* Side-effect-free debug read of WRAM (C000-DFFF and its E000-FDFF echo) or
 * HRAM (FF80-FFFE). D000-DFFF (and its echo) follows the selected WRAM bank,
 * the same bank a guest access sees. Other addresses and a null instance
 * return 0xFF. No pointer into instance storage is exposed. */
uint8_t gbb_peek_ram(const gbb_instance *instance, uint16_t address);

/* Reports whether the machine is waiting in STOP for a modeled wake: 1 while
 * stopped, 0 otherwise. A NULL instance returns 0. This is the machine's own
 * state, not the last run's stop reason, so a host can tell that the next
 * input should be delivered as a STOP wake even when the run that entered STOP
 * also completed a PPU frame and returned GBB_STOP_FRAME_COMPLETE. It changes
 * only across a run or an accepted wake event; it reads no caller buffer and
 * mutates nothing. */
int gbb_is_stopped(const gbb_instance *instance);

/* Execution mode of a ROM on a profile: the profile plus $143, never a host toggle. */
typedef enum {
    GBB_MODE_NONE = 0,
    GBB_MODE_DMG = 1,
    GBB_MODE_CGB = 2,
    GBB_MODE_CGB_DMG_COMPAT = 3
} gbb_exec_mode;
/* Classification of the cartridge header byte $143. */
typedef enum {
    GBB_CGB_SUPPORT_NONE = 0,     /* bit 7 clear */
    GBB_CGB_SUPPORT_ENHANCED = 1, /* $80 */
    GBB_CGB_SUPPORT_ONLY = 2,     /* $C0 */
    GBB_CGB_SUPPORT_OTHER = 3,    /* bit 7 set, bits 2-3 clear, not $80/$C0 */
    GBB_CGB_SUPPORT_PGB = 4       /* bit 7 set and bit 2 or bit 3 set */
} gbb_cgb_support;
#define GBB_INFO_HAS_ROM          0x01u
#define GBB_INFO_CGB_ONLY_ON_DMG  0x02u /* $C0 ROM on the DMG profile: informational, the load succeeded */
#define GBB_INFO_HAS_BATTERY      0x04u
#define GBB_INFO_HAS_RTC          0x08u
#define GBB_INFO_HAS_RUMBLE       0x10u
typedef struct {
    uint32_t struct_size;    /* IN: the caller sets sizeof(gbb_info); OUT: the bytes written */
    uint32_t profile;        /* a gbb_profile value */
    uint32_t mode;           /* a gbb_exec_mode value */
    uint32_t flags;          /* GBB_INFO_* */
    uint8_t  cgb_flag;       /* raw $143 */
    uint8_t  cgb_support;    /* a gbb_cgb_support value */
    uint8_t  cartridge_type; /* raw $147 */
    uint8_t  reserved0;      /* always 0 */
    uint32_t rom_size_bytes;
    uint32_t ram_size_bytes; /* cartridge RAM only (MBC2 = 512); excludes the RTC block */
} gbb_info;
#define GBB_INFO_SIZE_V1 28u   /* the core static-asserts this equals sizeof(gbb_info) */
/* Classifies a ROM for a profile without an instance: it runs the same header
 * validation, in the same order, as gbb_load_rom on that profile, allocates
 * nothing and mutates nothing. An unknown profile returns
 * GBB_UNSUPPORTED_PROFILE (checked first); a NULL out_info, a NULL rom with a
 * non-zero size or out_info->struct_size < GBB_INFO_SIZE_V1 returns
 * GBB_INVALID_ARGUMENT; every ROM-level error equals the load error on the same
 * profile, including GBB_UNSUPPORTED_EXECUTION_MODE for a PGB-flagged $143 on
 * the CGB profile (the DMG profile reports cgb_support PGB with GBB_OK). The
 * core writes field by field only within the caller's struct_size and then sets
 * struct_size to the bytes written; a larger caller struct keeps its extra
 * bytes. Outputs are left unchanged on any error. */
gbb_error gbb_probe_rom(gbb_profile profile, const uint8_t *rom, size_t rom_size,
                        gbb_info *out_info);
/* Reports an instance's profile and the loaded ROM's mode and header facts with
 * the same struct_size handshake as gbb_probe_rom. With no ROM loaded the mode is
 * GBB_MODE_NONE, flags are 0 and every other field except profile is 0. The
 * mode is constant across gbb_reset and changes only when a load succeeds. A
 * NULL instance, NULL out_info or struct_size < GBB_INFO_SIZE_V1 returns
 * GBB_INVALID_ARGUMENT. Outputs are left unchanged on any error. */
gbb_error gbb_get_info(const gbb_instance *instance, gbb_info *out_info);

typedef struct {
    uint32_t struct_size;           /* IN: the caller sets sizeof(gbb_input_clock); OUT: the bytes written */
    uint32_t queued_count;          /* OUT: input events waiting in the queue */
    uint64_t now_half_dots;         /* OUT: the instance's emulated time */
    uint64_t last_queued_half_dots; /* OUT: time of the last queued event; now_half_dots when none is queued */
} gbb_input_clock;
#define GBB_INPUT_CLOCK_SIZE_V1 24u /* the core static-asserts this equals sizeof(gbb_input_clock) */
/* Reports the instance's input-admission clock without changing it, so a host
 * can queue events after gbb_load_state restored a different time and queue.
 * gbb_queue_events accepts an event only at or after both now_half_dots and
 * last_queued_half_dots; the latter equals now_half_dots when nothing is
 * queued. A NULL instance, NULL out or struct_size < GBB_INPUT_CLOCK_SIZE_V1
 * returns GBB_INVALID_ARGUMENT and leaves every output byte unchanged. The core
 * writes field by field and then sets struct_size to the bytes written; a
 * larger caller struct keeps its extra bytes. */
gbb_error gbb_get_input_clock(const gbb_instance *instance, gbb_input_clock *out);

/* Copies the latest completed 160x144 colour frame of the CGB-CPU-E profile, in
 * CGB mode and in DMG compatibility mode. pitch_bytes and capacity_bytes are
 * both in BYTES. Each pixel is a native-endian uint16_t R | G << 5 | B << 10
 * with bit 15 always 0 (R, G and B in [0,31]); a digest of a frame must
 * serialise each value as an explicit little-endian byte pair. The core applies
 * no colour correction: a host expands each channel with (c << 3) | (c >> 2).
 * Validation order, with nothing written on any error: GBB_INVALID_ARGUMENT for
 * a NULL instance, pixels or out_info, a pixels pointer that is not 2-byte
 * aligned, an odd pitch_bytes, a pitch_bytes below 320, a pitch whose
 * 143 * pitch_bytes + 320 would overflow, a capacity_bytes below
 * 143 * pitch_bytes + 320, or a capacity range overlapping out_info; then
 * GBB_UNSUPPORTED_PROFILE on the DMG-CPU-B profile (use gbb_copy_frame there);
 * then GBB_FRAME_NOT_READY when no frame has completed. Reset invalidates the
 * completed frame; while the LCD is off the last completed frame is kept and
 * the generation does not advance. gbb_frame_info is the same unchanged struct
 * gbb_copy_frame fills. The core allocates nothing. */
gbb_error gbb_copy_frame_rgb555(const gbb_instance *instance, uint16_t *pixels,
                                size_t capacity_bytes, size_t pitch_bytes,
                                gbb_frame_info *out_info);

/* Compatibility-mode palette: the RGB555 value of each DMG shade index 0-3 for
 * the background (bg), object palette 0 (obj0) and object palette 1 (obj1).
 * Values are R | G << 5 | B << 10 with bit 15 clear. The core ships a default
 * ramp (see docs/cgb-profile.md); this struct lets a host override it. */
typedef struct gbb_compat_palette {
    uint32_t struct_size;  /* IN: the caller sets GBB_COMPAT_PALETTE_SIZE_V1 or more; OUT of get: the bytes written */
    uint16_t bg[4];
    uint16_t obj0[4];
    uint16_t obj1[4];
} gbb_compat_palette;
#define GBB_COMPAT_PALETTE_SIZE_V1 28u  /* the core static-asserts this equals sizeof(gbb_compat_palette) */
/* Sets the compatibility palette of an instance. The whole struct is validated
 * before anything is stored: a NULL instance, a struct_size below
 * GBB_COMPAT_PALETTE_SIZE_V1 or any entry with bit 15 set returns
 * GBB_INVALID_ARGUMENT and changes nothing (bit 15 is rejected, never masked).
 * A larger struct_size is accepted and its extra bytes are ignored. A NULL
 * palette restores the default. Both profiles accept the call, but only
 * compatibility mode on the CGB-CPU-E profile shows an effect. The palette is
 * instance configuration, not emulation state: it survives gbb_reset and
 * gbb_load_rom. A set affects pixels resolved after the call and never
 * recolours an already completed frame; compatibility-mode CRAM is never
 * rewritten by the host. */
gbb_error gbb_set_compat_palette(gbb_instance *instance, const gbb_compat_palette *palette);
/* Reads the current compatibility palette. A NULL instance, a NULL out_palette
 * or out_palette->struct_size below GBB_COMPAT_PALETTE_SIZE_V1 returns
 * GBB_INVALID_ARGUMENT and writes nothing, struct_size included. On success the
 * core writes field by field within the caller's struct_size and then sets
 * struct_size to the 28 bytes written; a larger caller struct keeps its extra
 * bytes. Accepted on both profiles. */
gbb_error gbb_get_compat_palette(const gbb_instance *instance, gbb_compat_palette *out_palette);

#ifdef __cplusplus
}
#endif
#endif
