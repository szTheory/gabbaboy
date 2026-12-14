# GabbaBoy libretro preview for Linux x86-64

## Steam Deck setup

Install **RetroArch** from Discover if you do not have the Flathub build. In
Desktop Mode, extract the release archive and open Konsole in the extracted
folder. Verify the files and install the preview alongside your other cores.

```sh
sha256sum -c SHA256SUMS
ra="$HOME/.var/app/org.libretro.RetroArch/config/retroarch"
preview="$ra/gabbaboy-preview"
launcher="$HOME/.local/share/gabbaboy-preview"
mkdir -p "$ra/cores" "$preview/info" "$preview/saves" "$launcher"
install -m 644 gabbaboy_libretro.so "$ra/cores/"
install -m 644 gabbaboy_libretro.info "$preview/info/"
install -m 755 launch-retroarch.sh "$launcher/"
install -m 644 gabbaboy-demo.gb "$launcher/"
printf 'libretro_info_path = "%s"\nsavefile_directory = "%s"\n' \
  "$preview/info" "$preview/saves" > "$preview/retroarch.cfg"
"$launcher/launch-retroarch.sh" "$launcher/gabbaboy-demo.gb"
```

The demo starts with a checkerboard and a short stereo tone. Press or hold a
D-pad direction, A, B, Select, or Start to invert the pattern and play a tone.
Each press updates the demo's battery RAM. Quit RetroArch normally to write
the save. For a direct retail-game test, pass the full path to your own
uncompressed `.gb` or `.gbc` file to the same launcher.

### Launch from ES-DE

1. In your ES-DE ROM directory, create `gabbaboy-preview` and copy the demo
   there. Add copies or links for any games you choose to test.
2. If `~/ES-DE/custom_systems/es_systems.xml` is absent, create that directory
   and copy the packaged `es_systems.xml` into it. If the file already exists,
   add only the packaged `<system>…</system>` block inside its `<systemList>`.
   If you customized ES-DE's application data directory, use that directory's
   `custom_systems` folder.
3. Restart ES-DE and launch the demo under **GabbaBoy Preview**. This system
   invokes RetroArch Flatpak with the GabbaBoy core. Your existing GB and GBC
   system entries keep their current emulators.

If your ROM library is on removable storage and the Flatpak cannot read it,
first test the demo in your home directory. If required, grant RetroArch
read-only access to the specific library directory via Flatseal or a
`flatpak override --user --filesystem=/absolute/path/to/library:ro` override
for `org.libretro.RetroArch`. The launcher emits verbose logs. Lines starting
with `[GabbaBoy]` identify the profile, cartridge type, or failure.

## Support and limits

- Bootless DMG-CPU-B for ordinary GB ROMs and CGB-CPU-E for CGB-flagged
  cartridges, selected from the cartridge header. Color, sound and one
  RetroPad are supported through libretro. Compatibility depends on the game.
- The preview exposes battery RAM through RetroArch. With the bundled setup,
  its `.srm` files are kept under `gabbaboy-preview/saves`. Keep your existing
  saves backed up. MBC3 timer saves include GabbaBoy's own clock block;
  cross-core RTC import and clock catch-up while closed are unverified and
  unsupported in this preview.
- Save states, rewind, netplay, link cable, rumble, cheats and Super Game Boy
  features are outside this build. Some games may stop on partially modeled
  CPU or bus behavior. Steam Deck hardware, ES-DE launch, and Xbox controller
  behavior are awaiting owner testing.

## Source and verification

See `SOURCE-REVISION.txt` for the exact commit and build tools and
`VERIFICATION.txt` for the Linux frontend evidence. The owned demo is built
from `demo.asm` with RGBDS. A rebuild uses the repository's root CMake project.

```sh
cmake -S . -B build-libretro -DBUILD_TESTING=OFF \
  -DGABBABOY_BUILD_LIBRETRO=ON -DCMAKE_BUILD_TYPE=Release
cmake --build build-libretro --target gabbaboy_libretro
rgbasm -o demo.o src/libretro/demo.asm
rgblink -o gabbaboy-demo.gb demo.o
rgbfix -f hg -p 0 -m 3 -r 2 -t GABBABOY-DEMO gabbaboy-demo.gb
```

`libretro.h` is the MIT-licensed API header from RetroArch v1.21.0 commit
`baee906ef35b99283f9a1a060a2ce5ac86159b63`. Its license notice is bundled.

- [RetroArch Flatpak](https://github.com/flathub/org.libretro.RetroArch#usage)
- [ES-DE custom systems](https://docs.es-de.org/userguide/#game-system-customizations)
