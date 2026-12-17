#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Exercise a verified build on a disposable Linux runner. It never touches real game data.
set -euo pipefail

if [[ $# != 1 ]]; then
  echo 'Usage: smoke-libretro-flatpak.sh VERIFIED_PACKAGE_DIRECTORY' >&2
  exit 2
fi
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
assets=$(cd -- "$1" && pwd)
archive_name=gabbaboy-libretro-linux-x64.tar.gz
app=org.libretro.RetroArch
work=$(mktemp -d "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/gabbaboy-flatpak.XXXXXX")
trap 'rm -rf -- "$work"' EXIT

unavailable() {
  printf 'libretro-flatpak unavailable: %s\n' "$1" >&2
  exit 1
}

digest=$(sha256sum "$assets/$archive_name")
digest=${digest%% *}
expected=$(<"$assets/$archive_name.sha256")
[[ "$expected" == "$digest  $archive_name" ]] || { echo 'The launch package checksum differs' >&2; exit 1; }

command -v flatpak >/dev/null || unavailable 'Flatpak is absent from the runner'
command -v xvfb-run >/dev/null || unavailable 'the runner has no virtual X display'
mkdir -p "$work/home" "$work/config" "$work/data" "$work/cache" "$work/state"
export HOME="$work/home" FLATPAK_USER_DIR="$work/flatpak"
export XDG_CONFIG_HOME="$work/config" XDG_DATA_HOME="$work/data"
export XDG_CACHE_HOME="$work/cache" XDG_STATE_HOME="$work/state"
flatpak --version
if ! flatpak info --user "$app" >/dev/null 2>&1; then
  [[ "${GITHUB_ACTIONS:-false}" == true ]] || unavailable 'the user-scoped Flatpak is not installed'
  if ! timeout --kill-after=5s 30s flatpak remote-add --user --if-not-exists flathub \
       https://dl.flathub.org/repo/flathub.flatpakrepo > "$work/remote.log" 2>&1; then
    unavailable 'the bounded Flathub remote setup failed'
  fi
  if ! timeout --kill-after=5s 240s flatpak install --user --noninteractive --assumeyes \
       flathub "$app" > "$work/install.log" 2>&1; then
    unavailable 'the Flatpak app or runtime could not be installed within the runner window'
  fi
fi

commit=$(flatpak info --user --show-commit "$app")
[[ "$commit" =~ ^[0-9a-f]{64}$ ]] || { echo 'Flatpak did not report an exact app commit' >&2; exit 1; }
if ! timeout --kill-after=5s 30s flatpak run --user --command=true "$app" > "$work/sandbox.log" 2>&1; then
  tail -n 8 "$work/sandbox.log" >&2
  unavailable "the runner could not start the Flatpak sandbox for $commit"
fi

python3 -I -B "$root/.github/scripts/safe_extract_package.py" "$assets/$archive_name" "$work/extracted"
prefix="$work/extracted/installed-prefix"
core="$prefix/gabbaboy_libretro.so"
info="$prefix/gabbaboy_libretro.info"
python3 -I -B "$root/tests/scripts/verify-libretro-module.py" "$core" "$info"
fixture="$work/continuation.gb"
cp "$root/fixtures/mbc1-continuation/continuation.gb" "$fixture"
mkdir -p "$work/saves" "$work/states" "$work/system"
cat > "$work/retroarch.cfg" <<EOF
config_save_on_exit = "false"
video_fullscreen = "false"
video_driver = "gl"
input_driver = "x"
audio_driver = "null"
savestate_auto_load = "false"
savestate_auto_save = "false"
savefile_directory = "$work/saves"
savestate_directory = "$work/states"
system_directory = "$work/system"
libretro_info_path = "$prefix"
EOF
if ! timeout --kill-after=5s 60s xvfb-run -a flatpak run --user \
     --unshare=network --filesystem="$work" --env=HOME="$HOME" --env=LIBGL_ALWAYS_SOFTWARE=1 "$app" \
     --config "$work/retroarch.cfg" --verbose --max-frames=60 -L "$core" "$fixture" > "$work/run.log" 2>&1; then
  tail -n 25 "$work/run.log" >&2
  echo 'RetroArch failed after its Flatpak sandbox launched' >&2
  exit 1
fi
if ! grep -Eq '\[GabbaBoy\] loaded .*mapper header \$' "$work/run.log"; then
  tail -n 25 "$work/run.log" >&2
  echo 'RetroArch did not report the GabbaBoy content load' >&2
  exit 1
fi
printf 'libretro-flatpak pass app=%s archive_sha256=%s requested_frames=60\n' "$commit" "$digest"
