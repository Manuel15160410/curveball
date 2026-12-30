**Curveball 0.1.0: the first release of the fork. Same game, same engine, new name — and a crash fix from day one.**

> [!IMPORTANT]
> **No game files are included.** You need your own copy of MLB The Show 26 with the **1.0.20** update (the 1.0.15
> update still works), dumped as NSP files from **your own** Nintendo Switch, and your Switch's `prod.keys`. This
> download contains no game code, data or keys, and no tools to obtain them. The setup builds the game on your PC,
> from your files, for your own use: don't share the installed folder. This is a fan project, not affiliated with or
> endorsed by Sony Interactive Entertainment, San Diego Studio, MLB or Nintendo.

Curveball is a fork of [Fastball](https://github.com/sam110411/fastball) (itself built on TotK Recomp and the Switch
recompilation community). It ships under its own name, with its own releases and update channel. It contains
everything Fastball 0.2.1 has, plus the following change:

- **Crash fix: the game died with `am: message queue full` after a burst of window focus changes** (for example when
  another window, an overlay or the user stole focus in quick succession). Focus-change messages no longer fill the
  applet message queue and the process is never aborted because of them: repeated focus events are coalesced, and a
  full queue drops the oldest message with a log line instead of an error dialog.

## Download

| File | For |
|---|---|
| `Curveball-0.1.0-windows.zip` | Windows 10 or 11, 64-bit: **download this** |

## Install

1. Unpack the zip where you want the game to live (it needs about 40 GB there) and start **`Curveball.exe`**. Windows
   may warn that the app is unrecognised (it is not signed): choose **More info**, then **Run anyway**.
2. The setup looks for your keys and game files by itself: Ryujinx's and yuzu's folders, their game folders,
   Downloads, Desktop. Check what it found, pick what is missing, choose the Road to the Show options you want, and
   press **Install**.
3. It extracts the game's data (about 38 GB), translates the game's code and compiles it for your PC. That takes about
   10 minutes; you can cancel and continue later.
4. Press **Play**. From then on, `Curveball.exe` starts the game.

## What you need

- Windows 10 or 11, 64-bit; a CPU with AVX2 (Intel 4th generation / AMD Ryzen or newer)
- A graphics card with Vulkan 1.3 and a current driver; DLSS needs an NVIDIA RTX card
- 16 GB of RAM; about 40 GB of free disk space, plus 2 GB next to the setup while it builds

## Notes

- Curveball is a separate distribution with its own release cycle; it does not replace or update any Fastball
  installation. To move from Fastball to Curveball, install Curveball fresh.
- The first matches stutter while the game prepares its shaders; they are kept, so it gets smoother as you play.
- Busy scenes can still drop below 60 fps on slower processors, batting views and the fan camera especially.
- The setup takes NSP files only (no XCI or NSZ yet), and only game versions 1.0.20 and 1.0.15.

## Reporting a problem

Open an issue on [this repository](https://github.com/Manuel15160410/curveball/issues) and attach
`MLBTS\logs\mlb.log` (it is replaced each time the game starts, so copy it right after the problem). For a setup
problem, attach the newest `logs\setup-*.log` from the setup folder.
