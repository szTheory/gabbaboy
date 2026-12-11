#!/bin/sh
# SPDX-License-Identifier: MIT
set -eu

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s /path/to/game.gb\n' "$0" >&2
    exit 2
fi

retroarch_dir="$HOME/.var/app/org.libretro.RetroArch/config/retroarch"
preview_dir="$retroarch_dir/gabbaboy-preview"
core="$retroarch_dir/cores/gabbaboy_libretro.so"

if [ ! -r "$core" ] || [ ! -r "$preview_dir/retroarch.cfg" ]; then
    printf 'GabbaBoy core or preview config is missing. See README.md.\n' >&2
    exit 1
fi

exec flatpak run org.libretro.RetroArch --verbose --appendconfig "$preview_dir/retroarch.cfg" \
    -L "$core" "$1"
