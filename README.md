# Curveball — MLB The Show 26, native on Windows

![Pitching screen](docs/img/pitching-screen.jpg)

A native Windows port of **MLB The Show 26** for Nintendo Switch, built from your own game files. It is a **standalone fork of [Fastball](https://github.com/sam110411/fastball)**, the original project by **sam110411** — created by, and maintained by, **[Manuel15160410](https://github.com/Manuel15160410)**.

> **Fan project.** Not affiliated with, endorsed by, or connected to Sony Interactive Entertainment, San Diego Studio, MLB or Nintendo. It contains **no game code, game assets or keys**. You must supply your own legally obtained copy of the game.

---

## What it is

A static recompilation of **MLB The Show 26** (Switch 1.0.20; 1.0.15 also works) into a native Windows x86-64 program. The game's ARM64 code is translated to C ahead of time, compiled with clang, and linked against a small host runtime that stands in for the Switch's operating system, GPU API and audio.

- **100+ fps** on a Ryzen 5 5600X + RTX 3060 Ti machine; boots to menus, Exhibition, Road to the Show and Franchise, all offline.
- Built for **your** PC from **your** game files; nothing is uploaded anywhere.

## Status

| | |
|---|---|
| Playable | Exhibition, Road to the Show, Franchise, menus, local saves — offline. Diamond Dynasty against the CPU, as a setup option (new in 0.1.3) |
| Game versions | 1.0.20 (latest) and 1.0.15 |
| Currently working on | Graphics correctness (some images/lighting), performance |

Out of scope: online play, Diamond Dynasty's online modes included.

## Quick start

1. Download `Curveball-<version>-windows.zip` from **[Releases](https://github.com/Manuel15160410/curveball/releases)**, unpack it somewhere (needs ~40 GB), run **`Curveball.exe`**.
2. The setup finds your game files and keys by itself (Ryujinx/yuzu folders, Downloads, Desktop…). Check what it found, fix anything missing, press **Install**.
3. After about 10 minutes press **Play**. Later runs start the game straight away (hold **Shift** for the launcher window: updates, repair, save import).

Everything stays in that folder; deleting it removes the port. Settings are flags too: `Curveball.exe --fullscreen --fps-limit 120` (see `MLBTS\mlb.exe --help`).

How the setup and the release process work: [docs/release.md](docs/release.md).

### Linux

An **experimental** native Linux setup is released since 0.1.2: download `Curveball-<version>-linux.zip` from
[Releases](https://github.com/Manuel15160410/curveball/releases) and run `./Curveball`. It has not been played on a real
Linux PC yet. The runtime uses SDL3 and Vulkan, and the setup is made by
`tools/make_release_linux.py`. On Linux you also need: kernel 6.7+ (the write watch), glibc 2.35+, and clang 18+, lld,
ninja, python3 with tkinter, numpy and lz4 from your distribution. What is verified, and what is not (Steam Deck
included), is in [docs/linux.md](docs/linux.md).

## Features

- **Native Windows** executable; **Vulkan 1.3** renderer; Switch shaders translated at run time.
- Switch saves as-is; a **Ryujinx save** can be imported (setup option, or `mlb.exe --import-save`).
- **Offline Road to the Show** purchases and packs: full equipment catalog with pictures from the start, or a local pack server — off by default.
- **Diamond Dynasty offline** (Windows, off by default): your own team, cards, packs and programs against the CPU, on a server on your PC, with automatic backups of your team. Guide in Spanish: [docs/diamond-dynasty.md](docs/diamond-dynasty.md).
- **Controllers**: Xbox and PlayStation (SDL3), one player per pad (up to 4) for local multiplayer; XInput mode optional; keyboard and mouse supported.
- **Graphics**: DLSS / DLAA, FSR 3.1 / FSR 4, FSR 1, HDR10, anisotropic filtering, colour presets, resolution/render-scale options, field-of-view.
- **Audio**: software-mixed 5.1 through WASAPI.
- **Diagnostics**: frame capture (F12), draw logs, RenderDoc support, performance overlay.
- Every setting is a `KEY=VALUE` in `mlb.cfg` or an `MLB_<KEY>` environment variable; the full list is [`runtime/mlb/cfg.c`](runtime/mlb/cfg.c).

## Requirements

| | Minimum |
|---|---|
| OS | Windows 10/11, 64-bit; Linux (see below) |
| CPU | x86-64-v3: AVX2 and also BMI1/BMI2, FMA, F16C, MOVBE, LZCNT (the setup names what is missing) |
| GPU | Vulkan 1.3 capable (an NVIDIA RTX card is needed for DLSS) |
| RAM | 16 GB recommended |
| Disk | ~40 GB for the extracted game, plus ~2 GB for the build |

You also need: the base game and the 1.0.20 (or 1.0.15) update as `.nsp` dumps from your own Switch, and your own `prod.keys` / `title.keys`. Nothing else — no game content is shipped here.

## Documentation

| Doc | What it covers |
|---|---|
| [docs/release.md](docs/release.md) | How the setup/launcher and releases work |
| [docs/release-notes-0.1.3.md](docs/release-notes-0.1.3.md) | What changed in the latest release (in Spanish) |
| [docs/diamond-dynasty.md](docs/diamond-dynasty.md) | Diamond Dynasty offline: install, play, backups, problems (in Spanish) |
| [docs/runtime-port.md](docs/runtime-port.md) | Porting notes: boot sequence, services, IPC |
| [docs/graphics-plan.md](docs/graphics-plan.md) | NVN/Vulkan graphics stack notes |
| [docs/frame-rate.md](docs/frame-rate.md) | Frame pacing and the frame-rate limit |
| [AGENTS.md](AGENTS.md) | Contributor/agent guide: layout, build, diagnostics |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to contribute |

### Building from source

Building requires the game files above and: LLVM clang + lld, Ninja, a `.venv` with Python, and .NET 10 with the Visual Studio 2022 linker (for the shader translator). See [AGENTS.md](AGENTS.md) for the exact commands (`tools/romfs_dump.py` → `recomp/gen.py` → `tools/fetch_deps.py` → `tools/build_xlate.py` → `tools/build.py`).

## Credits

Everyone whose code is in Curveball, and what they did: [CREDITS.md](CREDITS.md).

Curveball exists because of **[sam110411/fastball](https://github.com/sam110411/fastball)** — the original **Fastball** project by sam110411, with all of the game-facing reverse engineering, the setup/launcher and the packaging. Everything here is downstream of that work; if you are looking for the original release line, that is the repository to visit.

Built on the Switch recompilation community:

- **[TotK PC Recomp](https://github.com/valentderah/totk-pc-recomp)** (Valiantsin Dzerakh) — code generator, host runtime core, NVN/Vulkan graphics, audio, DLSS/FSR, in-game menu. The primary base.
- **[Astral Chain PC Recomp](https://github.com/captainj-sparrow/astral-chain-pc-recomp)** — the `audout:u` service.
- **[Super Odyssey PC Recomp](https://github.com/Simon3Sarkis/super-odyssey-pc-recomp)** and **[Savage Wind Recomp](https://github.com/Revivedx/SavageWindRecomp)** — structure, menu and performance overlay references.
- **[LAS Recomp](https://github.com/peiikai/LASRecomp)** — original lineage of the Vulkan back end.
- **[Ryujinx](https://github.com/Ryujinx/Ryujinx)** — shader translator and correctness oracle.
- **[Atmosphère](https://github.com/Atmosphere-NX/Atmosphere)** — NCA layering reference (no code copied).
- **[RenderDoc](https://github.com/baldurk/renderdoc)** — graphics debugging.

Libraries: SDL3, Vulkan-Headers, Vulkan Memory Allocator, Dear ImGui, AMD FidelityFX FSR 1, NVIDIA NGX (DLSS, not redistributed), Roboto font. Versions, licences and per-file attribution are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

**Maintained by [Manuel15160410](https://github.com/Manuel15160410).** Contributions welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Third-party code keeps its own licence and attribution header (see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)); the code adapted from TotK Recomp is MIT-licensed (`runtime/core/LICENSE.totk-recomp`). No game content is distributed with this repository.
