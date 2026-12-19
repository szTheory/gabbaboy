/* SPDX-License-Identifier: MIT */
/* Inert seams for the portable, test-only libretro module.
 *
 * The adapter compiles its fault-injection seams only under GABBABOY_LIBRETRO_TEST so the shipped
 * module keeps the core API direct. This file supplies the five symbols the adapter references:
 * host time, battery import/copy, state size and the run-result injection hook. Nothing here is
 * linked into a release artifact; the release module stays Linux-only.
 *
 * gbb_probe_rom is exported by the core source compiled into this module (default visibility), so
 * no second definition is added here: a duplicate would not link.
 */
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <time.h>

#include "gabbaboy/gabbaboy.h"

bool gbb_libretro_test_time(int64_t *value)
{
    if (value == NULL)
        return false;
    const time_t now = time(NULL);
    if (now == (time_t)-1)
        return false;
    *value = (int64_t)now;
    return true;
}

gbb_error gbb_libretro_test_import_battery(gbb_instance *instance, const uint8_t *data,
                                           size_t data_size)
{
    return gbb_import_battery(instance, data, data_size);
}

gbb_error gbb_libretro_test_copy_battery(const gbb_instance *instance, uint8_t *output,
                                         size_t output_capacity)
{
    return gbb_copy_battery(instance, output, output_capacity);
}

gbb_error gbb_libretro_test_state_size(const gbb_instance *instance, size_t *size)
{
    return gbb_state_size(instance, size);
}

bool gbb_libretro_test_run_result(gbb_run_result *out)
{
    (void)out;
    return false;
}
