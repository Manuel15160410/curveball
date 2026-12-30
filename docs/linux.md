# Linux and Steam Deck: plan and status

Written 2026-11-19 (upstream Fastball). The question was: what is the best way to bring this port to Linux and the Steam Deck? Curveball keeps the answer and its phases below.

## Short answer

Build a **native Linux `mlb`**, the way TotK Recomp (the project our runtime came from) already does, rather than
running the Windows build under Proton. Most of the work exists upstream at the very commit we forked from
(`ae30a61`): we left its Linux files out at the start, and the parts we wrote ourselves since then are small and
mostly sit behind interfaces that already have a Linux side.

## What the reference projects do

| Project | Linux | How |
|---|---|---|
| TotK Recomp `ae30a61` | Plays at 60 fps on RADV and NVIDIA; Steam Deck not verified at that commit | `platform/linux.c` behind the same `platform.h` as ours; window, input, menu and keyboard on SDL3 (`*_sdl.c` in place of `*_win.c`); `build_game.py` builds with the system clang/lld and links Vulkan and SDL3; Linux release (`make_release_linux.py`) bundles clang and lld so the player's PC builds the game code, as on Windows; a `DEVICE_PROFILE` with Steam Deck defaults |
| Super Odyssey Recomp | Experimental, plays on Steam Deck | AppImage; builds the game code on the player's PC (20 to 25 minutes on a Deck); "Add to Steam" button writes a non-Steam shortcut for Gaming Mode |
| Power Moon Recomp | Playable | AppImage built in Ubuntu 22.04 containers (glibc 2.35+) |
| Astral Chain Recomp | Same as TotK (same `linux.c`, `*_sdl.c`) | |

What they learned that applies to us (TotK `docs/building.md`, "Linux"):

- **Kernel 6.7 or later.** Windows tells us which pages of guest memory the CPU wrote (`GetWriteWatch`); Linux has no
  such call, and `linux.c` uses userfaultfd write protection with `PAGEMAP_SCAN` (new in 6.7). SteamOS 3.8 qualifies.
- **Shadow pool storage.** On Linux the GPU does not import guest memory directly: each CPU-visible pool gets a copy
  that is synced before each submit (about 0.2 ms a frame and about 1 GB more memory in TotK). Our `vk_memory.c`
  already has this path: it is what we use under RenderDoc.
- **The Deck's GPU has no ASTC**: textures go through the compute decoder (`vk_astc.c`), already there.
- **The shader translator** builds for `linux-x64` with the same .NET command (`build_xlate.py`).

## Why not Proton

Proton could run the Windows `mlb.exe` (Wine implements `GetWriteWatch`, fibers and Vulkan), and it is worth a try as
a stopgap. But the player still has to build `mlb.exe`, which means running clang and the setup under Wine, and every
frame pays Wine's write-watch emulation (a signal per first write to a page) on top of the translation layer. The
native build avoids both, and all the reference projects chose it.

## What had to change in the port (upstream Fastball's table)

Already portable (from TotK, unchanged or nearly): the CPU and kernel (`kernel.c` has both the Windows and the ELF
version of its assembly stub), memory, loader, IPC, the Vulkan back end, `hostfn.c`'s override tables, audio mixing.

| Windows-only piece | Linux replacement | Size |
|---|---|---|
| `platform/win32.c` | TotK's `platform/linux.c`, plus our four additions (`plat_fatal_notice`, `plat_console_attach`, `plat_message`, `plat_fs_lock`) | copy + ~60 lines |
| `platform/audio_win32.c` (WASAPI) | `platform/audio_sdl.c`: an SDL3 audio stream behind the same `audio_out.h` | ~150 lines |
| `platform/prof_win.c` (sampler) | none: `perf.c`'s weak versions (no sampler on Linux at first) | 0 |
| `gfx_window_win.c` | TotK's `gfx_window_sdl.c`, its keyboard and mouse hooks pointed at ours | copy + adapt |
| `ui/menu_win.cpp` | TotK's `ui/menu_sdl.cpp` | copy + adapt |
| `swkbd_win.c` | TotK's `swkbd_sdl.c` | copy |
| `hid.c`: keyboard by `GetAsyncKeyState`, SDL3.dll loaded by hand, XInput fallback | keyboard from the window system (`wsys_key_down`), `libSDL3.so.0` | small |
| F12 / F9 / F8 keys (`gfx_stubs.c`, `statedump.c`), `MessageBeep`, memory status | `wsys_key_down`, platform calls | small |
| `packages.c` (Winsock) | BSD sockets (the offline packages server; can stay off at first) | medium |
| `cfg.c` (`MoveFileExW`) | `plat_file_replace` | tiny |
| DLSS (`vk_dlaa.c`), FSR 3.1/4 (`vk_ffx.c`) | unavailable on Linux: the settings menu greys them out with the reason (the mechanism exists: `vk_dlaa_missing()`/`vk_ffx_missing()` feed `opt_unavailable`); FSR 1 and FXAA stay | 0 |
| `tools/build.py` (MSVC or llvm-mingw) | a Linux target: system clang + lld, `-lvulkan -lSDL3 -lm -lpthread -ldl`, `$ORIGIN` rpath, no `.rc` | medium |
| `tools/build_xlate.py` | `-r linux-x64` | tiny |
| Setup and launcher (`installer/`) | ported to Linux (see phase 4 below); the release is a zip that uses the *system's* clang/lld/ninja, not TotK's bundled toolchain | larger, last |

## Steam Deck specifics

- SteamOS 3.8 or later (kernel 6.7+). Desktop distributions: any with kernel 6.7+, glibc 2.35+ and a Vulkan 1.3 driver.
- Zen 2 has AVX2, so the `-march=x86-64-v3` build runs on it.
- Controls: Steam Input presents the Deck's controls as a gamepad that SDL3 reads; nothing Deck-specific in `hid.c`.
- Screen 1280x800 (16:10): a Deck profile like TotK's `DEVICE_PROFILE` (borderless, sensible resolution scale).
- Memory: 16 GB shared between CPU and GPU, minus the shadow pools' extra ~1 GB. To be measured.
- Speed: in a match our frame rate is held by the game's own CPU code (main thread and three job workers). The Deck's
  Zen 2 at 3.5 GHz is well behind a Ryzen 5 5600X there, so 60 fps in matches is not a given. To be measured; the
  Deck's frame limiter and a lower resolution scale are the levers.
- Gaming Mode: a non-Steam shortcut (Super Odyssey's "Add to Steam" is the model), launched under gamescope.
- Building the game code on the Deck takes a while (Super Odyssey: 20 to 25 minutes; our generated C is about 640 MB).

## Phases

1. **Runtime builds on Linux** (this branch, `linux`): the table above minus the setup, `tools/build.py --linux`.
   Checked by compiling in WSL (Ubuntu 26.04); WSL's kernel (6.6) is too old for the write watch, so real play needs a
   Linux PC or a Deck.
2. **First boot on real Linux**: the user (or a tester) runs it on a Linux PC or a Deck; fix what breaks.
3. **Deck profile and measurements**: defaults, frame rate, memory, battery.
4. **Release**: the setup on Linux, bundled toolchain, "Add to Steam", release notes.

## Building on Linux (phase 1)

Needs clang, lld, ninja, the SDL3 and Vulkan libraries (`libsdl3-dev`, `libvulkan-dev` on Debian and Ubuntu), Python 3,
and `work/deps` from `tools/fetch_deps.py` (its Vulkan, VMA and SDL3 headers are the same on every OS; the Windows
`.lib` and `.dll` there are not used). Then, from the repository root:

```
python3 -I tools/build.py --out work/build-linux        # work/build-linux/mlb
```

`tools/build.py` picks the files of the OS it runs on: `*_win.*`, `platform/win32.c` and `audio_win32.c` on Windows,
`*_sdl.*`, `platform/linux.c` and `audio_sdl.c` on Linux. The executable links `libvulkan.so.1` and `libSDL3.so.0` (one
beside `mlb` comes first: `$ORIGIN` rpath), with libstdc++ static.

The shader translator: `tools/build_xlate.py` publishes `linux-x64` when it runs on Linux (no vswhere; NativeAOT links
with the clang on PATH). That was held back while this table stood, because the translator's cache identity hashes
`build_xlate.py` itself: any edit makes every player's shader cache rebuild once. It shipped with the first Linux
release (phase 4 below records the rebuild), and CI now builds both targets in `xlate` and `xlate-linux`.

What changed in the runtime for Linux (this branch):

- `runtime/core/platform/linux.c`: TotK's, plus `plat_fs_lock` (an `flock`), `plat_fatal_notice` and `plat_message`
  (an SDL message box when there is no terminal), `plat_console_attach`, `plat_beep`, `plat_renderdoc_loaded`.
- `runtime/core/platform/audio_sdl.c`: the `audio_out.h` output on an SDL3 audio stream (PipeWire, PulseAudio, ALSA).
- `runtime/gfx/gfx_window_sdl.c`, `runtime/gfx/ui/menu_sdl.cpp`, `runtime/mlb/swkbd_sdl.c`: TotK's, with our menu keys
  (F1 only, F10) and without TotK's mouse camera. The text entry takes the game's starting text for now.
- `runtime/gfx/keys.h`: one way to poll the keyboard (hid.c's controls, F8, F9, F12) on both window systems, in place
  of `GetAsyncKeyState` in four files.
- `hid.c`: SDL3 linked on Linux, no XInput. `packages.c`: BSD sockets (Linux's socket option numbers, `MSG_NOSIGNAL`).
  `cfg.c`, `time.c`, `fs_host.c`, `vk_ffx.c`, `vk_device.c`, `statedump.c`, `rdoc.c`, `gfx_stubs.c`: the MSVC and
  Win32 calls behind `#ifdef _WIN32` or platform calls.

Not on Linux yet: RenderDoc's in-application API (`rdoc.c`: `librenderdoc.so`), the sampling profiler
(`prof_win.c`), FSR 3.1 / 4 (AMD's runtime is Windows only), DLSS (NGX on Linux needs `libnvidia-ngx-dlss.so`, not
looked at), the text entry window, the offline packages server's bundled Python.

## Status

Phase 1 is done (2026-11-19). The whole game (runtime plus generated code) builds and links for Linux, and the
Windows build (MSVC and llvm-mingw) is unchanged in behaviour: it boots, plays sound and reads the controller as before.

First boot, in WSL2 (Ubuntu 26.04, kernel 6.6) on Mesa's software Vulkan (lavapipe), since that PC has no Linux GPU:

- The SDL window opens (X11 through WSLg), Vulkan comes up, the shaders translate with the Linux translator, sound
  plays through SDL and PulseAudio, the controller layer starts, and the game runs its intro movies (frame 3600 in
  150 s). No crash.
- The intro movie and the studio logo show a green dotted overlay that the Windows build does not have, also with
  `TOTK_SHADOW=1` (the shadow pools Linux uses). Two things in that test differ from a real Linux PC: lavapipe, and
  WSL's 6.6 kernel, which has no write watch, so every pool is copied whole before each submit ("untracked"). It needs
  a real GPU and kernel 6.7+ to say whether it is ours. First thing to check in phase 2.
- `kernel: ... asynchronous preemption ... N failed` counts above zero on Linux (Windows: 0). Not harmful in the test;
  worth a look on real hardware.

How that test was run, for repeating it: without root, `apt-get download` and `dpkg -x` unpack clang, lld, ninja, SDL3
and Vulkan into a folder in the WSL home; `LD_LIBRARY_PATH` and `PATH` point there; `VK_ICD_FILENAMES` picks
`lvp_icd.json`; `MLB_PROFILE` points at a scratch folder so the dev saves are never touched. The .NET SDK goes into
`~/.dotnet` with Microsoft's `dotnet-install.sh`.

Next (phase 2): a run on a real Linux PC or a Steam Deck (SteamOS 3.8+), to check the overlay above, frame rate,
memory, and the controller under Steam Input.

> The community-facing text for this port is drafted in
> [docs/release-notes-linux-0.1.2-draft.md](release-notes-linux-0.1.2-draft.md) ("experimental", not published
> yet): it is the note the release will carry when phase 2 validates on real hardware.

## Curveball 0.1.2: phase 4 on the `linux` branch (2026-12-16)

The setup and the second download, on top of the runtime port (cherry-picked from upstream Fastball's
`linux` branch, rebased on 0.2.1+). Nothing here is published: 0.1.2 stays a pre-release.

New in this branch, beyond the runtime:

- `tools/swcrypto.py`: the AES primitive on OpenSSL's EVP (libcrypto through ctypes) instead of bcrypt.dll —
  the NSP extraction steps (nxextract, ncastorage) import it at startup, so without this the setup could not
  extract anything on Linux. The Windows path (CNG) is unchanged; both are checked against the FIPS vectors
  (the CI's ubuntu job runs the check).
- `tools/build.py`: `--make-runtime-lib` / `--runtime-lib` work on Linux (ar instead of llvm-ar.exe, no .rc
  resource; a prebuilt library links whole, like the mingw path). SDL3 links by explicit path when
  `--deps/lib/libSDL3.so.0` exists — the release bundles it (Ubuntu 24.04 and SteamOS have no SDL3 package),
  like SDL3.dll does on Windows; otherwise `-lSDL3` finds the system's.
- The installer (`installer/`) has its Linux side: XDG key/emulator folders, `/proc/cpuinfo` AVX2,
  `libvulkan.so.1`, kernel 6.7+ and glibc checks with install hints, `mlb` and the `Curveball` script in place
  of `mlb.exe`/`Curveball.exe`, no upscalers (DLSS/FSR are Windows-only), no packages step, no .desktop
  shortcuts yet, `xdg-open`, process-group kills, and an updater that takes only `Curveball-<version>-linux.zip`
  and chmod +x after unpacking (zipfile does not restore the executable bit).
- `installer/launcher/curveball`: the launcher script (the Curveball.exe twin; the setup's logic lives in
  installer/gui.py, reached through the same runpy trick).
- `tools/make_release_linux.py`: builds `work/release/Curveball-<version>-linux.zip` from a clean export of
  HEAD, like the Windows script minus what Windows needs (no python/, no llvm/ — the system's clang, lld, ninja
  and python3 are used). It needs, built beforehand: `work/deps` (fetch_deps.py, headers only) **plus
  `work/deps/lib/libSDL3.so.0`** (build SDL 3.4.18 from source; the release bundles it), `work/xlate`
  (build_xlate.py, now with a linux-x64 target) and `work/gen` (layout.h, for the runtime library).
- `tools/build_xlate.py` publishes `linux-x64` when run on Linux (no vswhere; NativeAOT links with the clang
  on PATH). Note: the shader cache identity hashes this script, so this change makes every player's shader
  cache rebuild once — held back until this release needed it (see "Building on Linux" above).
- CI (`.github/workflows/pr.yml`): a `checks-linux` job (ubuntu-latest) runs the content check, py_compile and
  the AES vectors, so the Linux side of the tools is checked on every PR.

clang-18 compatibility (Ubuntu 24.04's default; the dev machine has clang 23):

- `runtime/core/sha256.c`: SHA-NI detection through CPUID (leaf 7, EBX bit 29; `<intrin.h>` under the MSVC
  driver, `<cpuid.h>` elsewhere) instead of `__builtin_cpu_supports("sha")`, which only exists in newer clang.
- `runtime/gfx/ui/menu.cpp`: the Roboto font comes from a header tools/build.py generates (work/gen/
  roboto_ttf.h, like prompt_icons.h) instead of `#embed`, which needs clang 19+.
- PGO: `tools/data/runtime.profdata` was trained on the Windows build by a newer clang, and clang 18 stops on
  its format ("unsupported instrumentation profile format version"). Linux builds run `--pgo off` (the
  installer's Build step and make_release_linux.py pass it); retraining the profile on Linux (tools/pgo.py) is
  a later optimization, once phase 2 can measure on real hardware.

Verified on WSL2 Ubuntu 24.04 (kernel 6.18, clang 18, SDL3 3.4.18 built from source, Mesa/lavapipe):

- the whole game (runtime + the 1.0.20 generated code) builds and links: `work/build-linux/mlb`, an ELF x86-64
  PIE, `--help` runs and lists every setting;
- `libmlbrt.a` builds with `--make-runtime-lib --pgo off`;
- the installer's CLI runs (dev layout): `--help`, and a run without game files stops at the missing files;
- the Windows build (MSVC) is unchanged: it compiles, links and `--help` prints as before.

Not verified here: a real boot (this machine has no RomFS or keys; phase 2 on a Linux PC or a Deck is the
first real run), the GUI window (no display in the test; `xvfb-run` covers it in the release smoke), and the
release zip end to end (make_release_linux.py's own checks cover it once work/xlate is built).

## Requirements, troubleshooting and what is verified (0.1.2, `audit-linux`)

What the setup itself checks before touching the game files (installer/steps.py, Check step), in the order it
runs, and what to do when it refuses:

| Check | Needs | When it fails |
|---|---|---|
| Kernel | Linux 6.7 or later (the write watch: userfaultfd + PAGEMAP_SCAN; SteamOS 3.8+) | Update the kernel or the distribution; WSL2's kernel is fine, a real GPU needs phase 2 |
| Build tools | clang, lld, ninja, python3 on PATH | apt/dnf/pacman line in the message |
| clang | 18 or later, as `clang` or `clang-<n>` (Ubuntu 22.04 and Debian 12 come with 14) | https://apt.llvm.org |
| Window | tkinter (python3-tk on Debian/Ubuntu, python3-tkinter on Fedora) | the message says it; the command line works without it |
| Python | 3.9 or later (dev tree and CI: 3.12, Ubuntu 22.04: 3.10) | update Python |
| Tools' libraries | numpy and lz4 | pip install numpy lz4, or python3-numpy / python3-lz4 |
| C library | glibc 2.35 or later (warns below it: the prebuilt runtime library may not load) | update the distribution |
| CPU | x86-64-v3: AVX, AVX2, BMI1, BMI2, F16C, FMA, MOVBE, LZCNT, SSE4.2, POPCNT, XSAVE | the message names the missing flags; AVX2 alone is not enough (low-power Silvermont/Gracemont parts) |
| Vulkan | the loader, an instance that starts, a physical device and Vulkan 1.3 on it | the message says what is missing, with the install line for AMD/Intel/NVIDIA per distribution |
| Graphics | a real GPU (a software device, llvmpipe, warns: the game runs, far below 60 fps) | install the driver, or continue without a GPU |

Two checks are deliberately deeper than "the file exists":

- **CPU.** The game is compiled with `-march=x86-64-v3`, so a CPU that has AVX2 but lacks BMI1/BMI2/FMA/
  F16C/MOVBE/LZCNT would build fine and die on an illegal instruction mid-match. The setup reads
  /proc/cpuinfo and names every missing flag. Windows has no portable CPUID from Python and keeps its
  AVX2 check: same build level, same trap there, a later change.
- **Vulkan.** libvulkan.so.1's presence is not a driver: the setup creates an instance, enumerates the
  physical devices and reads each one's name, vendor and API version. A device below Vulkan 1.3 is
  refused; llvmpipe alone only warns. The walk runs in its own process (installer/_vulkan_probe.py)
  because the loader's ctypes walk corrupts a driver's state on some systems (an NVIDIA driver on
  Windows killed the process in the garbage collector at exit).

Verified with real hardware here: an Intel UHD 620 and an NVIDIA RTX 4060 Laptop (Vulkan 1.3 each), and
llvmpipe under WSL2. AMD (RADV/AMDVLK) and Intel (ANV) follow the same loader path; a Deck runs RADV.

### Steam Deck / SteamOS (honest status)

Not verified: no Deck or SteamOS here, so none of this is claimed to work.

- SteamOS 3.8+ qualifies on its own merits (kernel 6.8, RADV, Debian 12 base): the requirements above are the
  same. Whether SteamOS itself carries an SDL3 package is unverified here, and the release does not depend on
  the answer: `$ORIGIN` puts the bundled libSDL3.so.0 first either way.
- Controls: SDL3's gamepad API reads the Deck's pad as Steam Input presents it; nothing Deck-specific in
  hid.c. Steam Deck verified=NO (no hardware).
- Gaming Mode: a non-Steam shortcut is the model (Super Odyssey's "Add to Steam"); no shortcut is made
  by the Linux setup yet (--shortcut warns).
- Screen 1280x800 and a lower resolution scale are the frame-rate levers, unmeasured.

### Updates

`Curveball-<version>-linux.zip` only, and only with a SHA-256 that matches GitHub's: an unverified
download is refused (installer/update.py). The updater replaces only what a release holds and keeps the
game files, saves and settings; the old release goes to `.update/old-<time>/` and comes back if anything
fails.

### Uninstall

Delete the setup folder: the game, the setup's state and its memory live inside it (launcher.json, logs/
in the folder; nothing in ~/.config or ~/.local/share). The dev tree's work/ installs are the same.

Still open (docs/linux.md's phase 3/4 follow-ups): a Deck profile and measurements, the offline packages
server on Linux, .desktop shortcuts, RecompLauncher's Linux side, and publishing both assets together.
