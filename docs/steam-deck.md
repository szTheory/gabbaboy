# Steam Deck installation

This guide installs the released Linux x86-64 libretro core into the RetroArch Flatpak already used by ES-DE. It keeps RetroArch's settings and other core files intact. The optional save step is copy-only.

Use the v0.7.1 package. v0.6.2 is the earlier published release; v0.7.0, v0.6.1 and v0.6.0 were never published: save states from their drafts are refused, while battery saves carry over.

## Verify and unpack the release

Download `gabbaboy-libretro-linux-x64.tar.gz` and its matching `gabbaboy-libretro-linux-x64.tar.gz.sha256` from the same GitHub release. Keep both files together. From their download directory, verify the checksum:

```sh
set -eu
sha256sum gabbaboy-libretro-linux-x64.tar.gz | cmp - gabbaboy-libretro-linux-x64.tar.gz.sha256
```

Stop if the comparison fails. List the archive before extracting it:

```sh
tar -tzf gabbaboy-libretro-linux-x64.tar.gz
```

The archive must contain these files beneath `installed-prefix/`, with no other files:

```text
installed-prefix/LICENSE
installed-prefix/libretro.h.notice.md
installed-prefix/gabbaboy_libretro.so
installed-prefix/gabbaboy_libretro.info
```

Keep the archive and checksum file as the source for this installation. Extract into a temporary working directory; do not extract over RetroArch's directories:

```sh
set -eu
stage_dir="$(mktemp -d)"
trap 'rm -rf -- "$stage_dir"' EXIT
tar -xzf gabbaboy-libretro-linux-x64.tar.gz -C "$stage_dir"
prefix="$stage_dir/installed-prefix"
test -f "$prefix/gabbaboy_libretro.so"
test -f "$prefix/gabbaboy_libretro.info"
test -f "$prefix/LICENSE"
test -f "$prefix/libretro.h.notice.md"
```

Run the next shell commands in the same Bash session so the staged `prefix` remains available. The temporary extraction is removed when that shell exits; the downloaded archive and checksum are kept.

## Back up and install the core

In RetroArch, open **Settings → Directory** and note the configured **Cores** and **Core Info** directories. Use those absolute paths as `CORE_DIR` and `INFO_DIR` below. The standard RetroArch Flatpak core directory is also the one ES-DE's Linux RetroArch rules search by default. Close RetroArch and ES-DE before replacing files.

Back up any files that will be replaced and the existing ES-DE custom systems file to a private, durable directory outside the RetroArch directories. Do not use `/tmp` for the only copy of a backup. In a shell, enter the locations:

```sh
set -eu
read -r -p 'RetroArch Cores directory: ' CORE_DIR
read -r -p 'RetroArch Core Info directory: ' INFO_DIR
read -r -p 'ES-DE custom systems file: ' ES_SYSTEMS
read -r -p 'Private durable backup directory: ' BACKUP_DIR

test -d "$CORE_DIR"
test -w "$CORE_DIR"
test -d "$INFO_DIR"
test -w "$INFO_DIR"
test -f "$ES_SYSTEMS"
mkdir -m 700 -- "$BACKUP_DIR"
mkdir -m 700 -- "$BACKUP_DIR/core" "$BACKUP_DIR/info"
cp -p -- "$ES_SYSTEMS" "$BACKUP_DIR/es_systems.xml"

if test -e "$CORE_DIR/gabbaboy_libretro.so"; then
  cp -p -- "$CORE_DIR/gabbaboy_libretro.so" "$BACKUP_DIR/core/"
fi
if test -e "$INFO_DIR/gabbaboy_libretro.info"; then
  cp -p -- "$INFO_DIR/gabbaboy_libretro.info" "$BACKUP_DIR/info/"
fi

install -m 0644 -- "$prefix/gabbaboy_libretro.so" "$CORE_DIR/gabbaboy_libretro.so"
install -m 0644 -- "$prefix/gabbaboy_libretro.info" "$INFO_DIR/gabbaboy_libretro.info"
cmp -- "$prefix/gabbaboy_libretro.so" "$CORE_DIR/gabbaboy_libretro.so"
cmp -- "$prefix/gabbaboy_libretro.info" "$INFO_DIR/gabbaboy_libretro.info"
printf 'Backups saved under: %s\n' "$BACKUP_DIR"
```

The core and info file go in the directories RetroArch already uses. Do not edit `retroarch.cfg`, change the global save directory, or add an appended config. Keep the release archive, checksum, license, and header notice with the installation record.

## Point the existing GB and GBC entries at the release

Open ES-DE's custom systems file. On Linux the default is `~/ES-DE/custom_systems/es_systems.xml`; use the active ES-DE home if it was configured elsewhere. Edit only the existing `gb` and `gbc` system entries. Change the GabbaBoy command to:

```xml
<command label="GabbaBoy">%EMULATOR_RETROARCH% -L %CORE_RETROARCH%/gabbaboy_libretro.so %ROM%</command>
```

ES-DE resolves `%EMULATOR_RETROARCH%` to RetroArch and `%CORE_RETROARCH%` to its core directory; `%ROM%` supplies the selected game path. This uses the Flatpak RetroArch installation without an extra launcher or a global RetroArch setting change.

Keep the existing alternative commands and ROM paths. If the current GabbaBoy command has a label used by a system-wide or per-game emulator selection, either retain that label on the edited command or update each selection when renaming it. Keep the original XML backup; it retains the previous preview command for rollback. Do not add a separate GabbaBoy system or a `<loadExclusive/>` tag.

Restart ES-DE and confirm that each existing GB and GBC entry selects the GabbaBoy command. If the core does not appear or load, stop and restore the backed-up XML and files before investigating the ES-DE Flatpak find rules and RetroArch directory settings.

## Optional battery-save copy

Only do this when carrying progress from a previous GabbaBoy install. First make a separate durable backup of the original save files. The old preview root and the configured RetroArch save root are different locations; the root alone does not identify a game's save path.

Before copying, establish the exact `.srm` file used for that game and the release's destination from RetroArch's effective settings and save-path log. Check `savefiles_in_content_dir`, `sort_savefiles_by_content_enable`, and `sort_savefiles_enable`, including any active overrides. With `savefiles_in_content_dir` enabled, the save is next to the ROM. Otherwise, RetroArch uses its configured save directory and can add a content-directory subfolder and/or a folder named for the core's `library_name`. The ES-DE command label does not determine the save-folder name. Copy the confirmed file to the corresponding release location, leaving the source unchanged. If the destination already exists, compare both files and stop instead of replacing it.

```sh
set -eu
read -r -p 'Exact source .srm file: ' SAVE_SOURCE
read -r -p 'Exact release destination .srm file: ' SAVE_DEST
test -f "$SAVE_SOURCE"
if test -e "$SAVE_DEST" || test -L "$SAVE_DEST"; then
  echo 'Destination already exists; compare the files and do not overwrite it.'
else
  mkdir -p -- "$(dirname -- "$SAVE_DEST")"
  cp -pn -- "$SAVE_SOURCE" "$SAVE_DEST"
  test ! -L "$SAVE_DEST"
  cmp -- "$SAVE_SOURCE" "$SAVE_DEST"
fi
```

GabbaBoy `.srm` files contain raw cartridge RAM. The Phase 32 migration note applies to **Preview 1** timer saves specifically: that preview appended a 21-byte clock block to `.srm`; the current layout exposes the clock separately in `.rtc`. For a confirmed Preview 1 timer save, the RAM prefix can carry over, but its old clock tail is discarded when RetroArch loads and rewrites the shorter RAM region. The clock starts fresh. Keep the original files and any foreign `.rtc` as separate backups; do not convert or overwrite them. Do not copy save states between preview and release versions: a state belongs to its exact GabbaBoy release and game.

## Deck acceptance checklist

After installing the reviewed release package, use ES-DE in Gaming Mode and confirm:

1. A GB game launches through the existing library entry with GabbaBoy and responds to the Deck controls.
2. A GBC game launches through its existing library entry with GabbaBoy and responds to the Deck controls.
3. Play past the title screen in the game that previously stopped there.
4. Make an in-game save, exit to ES-DE normally, relaunch, and confirm that progress resumes.
5. Create a save state, load it in the same release and game, and confirm play continues.
6. The existing RetroArch global settings and unrelated ES-DE alternatives remain intact.
7. Music and sound effects sound right.

Keep game identities and save data out of public notes. If any check fails, record the failure without copying or deleting real saves.

## Rollback

Close the game and ES-DE. Use the backup directory printed during installation. If the custom systems file has no unrelated edits since the backup, restore it; otherwise manually restore only the `gb` and `gbc` command elements. Restore any same-named core and info files that were backed up. If no file existed before installation, move the installed GabbaBoy file into the backup directory instead of deleting it. Keep saves and their backups untouched during rollback. Do not uninstall RetroArch or alter its global configuration.

```sh
set -eu
read -r -p 'RetroArch Cores directory: ' CORE_DIR
read -r -p 'RetroArch Core Info directory: ' INFO_DIR
read -r -p 'Private backup directory: ' BACKUP_DIR

if test -f "$BACKUP_DIR/core/gabbaboy_libretro.so"; then
  cp -p -- "$BACKUP_DIR/core/gabbaboy_libretro.so" "$CORE_DIR/gabbaboy_libretro.so"
else
  rollback_core=$(mktemp -d "$BACKUP_DIR/core/rollback.XXXXXX")
  mv -- "$CORE_DIR/gabbaboy_libretro.so" "$rollback_core/"
fi
if test -f "$BACKUP_DIR/info/gabbaboy_libretro.info"; then
  cp -p -- "$BACKUP_DIR/info/gabbaboy_libretro.info" "$INFO_DIR/gabbaboy_libretro.info"
else
  rollback_info=$(mktemp -d "$BACKUP_DIR/info/rollback.XXXXXX")
  mv -- "$INFO_DIR/gabbaboy_libretro.info" "$rollback_info/"
fi
```

If the custom systems file has no unrelated edits since installation, restore its backup separately:

```sh
set -eu
read -r -p 'ES-DE custom systems file: ' ES_SYSTEMS
read -r -p 'Private backup directory: ' BACKUP_DIR
cp -p -- "$BACKUP_DIR/es_systems.xml" "$ES_SYSTEMS"
```

## Latency measurement

The Phase 37 responsiveness harness can run once on the Deck to measure frame pacing,
input-to-frame, input-to-audio and timer cadence against the installed core. Keep the five files
together under `tests/scripts/` (`compat_deck.py`, `compat_sweep.py`, `compat_ladder.py`,
`authored_carts.py`, `libretro-startup-lane.py`); the line-72 cart is generated in memory, so no
cart file is staged.

```sh
python3 -I tests/scripts/compat_deck.py \
  --core <path to the installed gabbaboy_libretro.so> \
  --frames 600 \
  --log deck-log.txt
```

The run is windowed, bounded to 600 frames, and uses a 120 s per-measurement timeout; it never
launches RetroArch or full-screen. Before sharing the log, confirm it contains no home-directory
path: `grep -nE '/home/|/Users/' deck-log.txt` must print nothing. The log records the core
basename and digest, the line-72 deferred and immediate counts, the four axis values, and the
decision under the recorded rule (`in-scope` iff deferred is 3 and every immediate is 1).

## References

- [ES-DE configuration and command variables](https://docs.es-de.org/install/)
- [GabbaBoy releases](https://github.com/szTheory/gabbaboy/releases)
- [Libretro manual core installation](https://docs.libretro.com/guides/download-cores/)
- [RetroArch command-line usage](https://docs.libretro.com/guides/cli-intro/)
- [RetroArch save-path behavior](https://github.com/libretro/RetroArch/blob/v1.22.2/runloop.c#L7541-L7720)
- [GabbaBoy battery-save migration limits](support/unreleased.md#libretro-battery-saves-and-cartridge-clock)
- [GabbaBoy save-state limits](support/unreleased.md#libretro-save-states)
