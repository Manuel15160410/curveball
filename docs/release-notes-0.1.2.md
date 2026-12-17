**Curveball 0.1.2: audio fixes for busy scenes and far fewer FPS stutters while playing — testing pre-release, not
published yet.**

> [!IMPORTANT]
> **No game files are included.** You need your own copy of MLB The Show 26 with the **1.0.20** update (the 1.0.15
> update still works), dumped as NSP files from **your own** Nintendo Switch, and your Switch's `prod.keys`. This
> download contains no game code, data or keys, and no tools to obtain them. The setup builds the game on your PC,
> from your files, for your own use: don't share the installed folder. This is a fan project, not affiliated with or
> endorsed by Sony Interactive Entertainment, San Diego Studio, MLB or Nintendo.

> [!NOTE]
> **This is a pre-release for testing, not a published release.** The audio fix below has not been verified in
> gameplay yet. Please report back with `logs\mlb.log` (with `MLB_TRACE=perf` or `MLB_TRACE=audio` in `mlb.cfg`).

## What's new

- **Far fewer FPS stutters while playing**: the game's shaders and graphics pipelines are now prepared on background
  threads instead of blocking the frame, and everything a run has built is recorded and prepared at the next start.
  Before, the port gave the game a shader or a pipeline it had never seen by building it **inline on the replay
  thread** — the thread the game's frame waits on — so the first pitch, the first look at a stadium, a new player or a
  light rig froze the game for a few seconds at a time (a player's log showed frames of 0.5-8 s; reproduced on a laptop,
  the window went from 23 fps to 60 fps). The first match still stutters a little while it meets the game's shaders
  for the first time; after that they are prepared before the game starts. Details in
  [`docs/frame-rate.md`](../docs/frame-rate.md).
- **Audio no longer degrades and drops out in busy scenes** (matches, Road to the Show, Franchise). Two changes, merged
  as [PR #4](https://github.com/Manuel15160410/curveball/pull/4):
  - the audio mixer's pre-buffer before starting or resuming drops from 20 ms to the 60 ms Windows default — the same
    value Linux already needed, because 20 ms underran the output thousands of times per minute in heavy scenes;
  - the audio-out buffer grew from ~0.7 s to ~1.4 s of buffered audio, and buffer overruns are now logged every 512th
    time so they show up in `mlb.log` instead of failing silently.
  Your feedback is what confirms this actually fixes it; if it still cuts out, run once with `TOTK_AUDIO_PREFILL_MS=200`
  and attach `logs\mlb.log` to an issue.
- The README now credits the original author more prominently and the repo layout is documented (no functional change).

## Since 0.1.1

- 0.1.1 (already published) had: credits/README housekeeping and the archival of the old fork's pull requests.
- Also already included since 0.1.0 and still in: the `am: message queue full` crash fix (the game no longer dies
  when the window loses/gains focus repeatedly).

## Updating

- **From 0.1.1 or 0.1.0:** this is a pre-release, so the in-game launcher will not offer it automatically. To try it,
  download `Curveball-0.1.2-windows.zip`, unpack it and start `Curveball.exe` in it (or its **Install/Update**); or wait
  for 0.1.2 to be published, which the launcher will then find on its own.

## Download

| File | For |
|---|---|
| `Curveball-0.1.2-windows.zip` | Windows 10 or 11, 64-bit: **download this** |

## New install

1. Unpack the zip anywhere and start **`Curveball.exe`**. Windows may warn that the app is unrecognised (it is not
   signed): choose **More info**, then **Run anyway**.
2. The setup looks for your keys and game files by itself: Ryujinx's and yuzu's folders, their game folders,
   Downloads, Desktop. Check what it found, pick what is missing, and press **Install**.
3. It extracts the game's data (about 37 GB), translates the game's code and compiles it for your PC. That takes about
   10 minutes; you can cancel and continue later.
4. Press **Play**. From then on, use the **MLB The Show 26** shortcut on your desktop.

## What you need

- Windows 10 or 11, 64-bit; a CPU with AVX2 (Intel 4th generation / AMD Ryzen or newer)
- A graphics card with Vulkan 1.3 and a current driver; DLSS needs an NVIDIA RTX card
- 16 GB of RAM; about 40 GB of free disk space, plus 2 GB next to the setup while it builds

## Known issues

- **The first match still stutters** while the game meets new shaders for the first time (the ones drawn into targets
  that are drawn once, such as lighting, still hold their frame up to a few seconds); after that they are prepared
  before the game starts, so it gets smoother with every run.
- A laptop's first start takes a few seconds longer (the preparation runs before the game), and the Windows power plan
  "Balanced" costs some frame rate on laptops; "High performance" or "Best performance" is better.
- Audio can still drop out on very slow machines in the heaviest scenes (see above); the fix for that is being tested.
- Some images and lighting are still wrong or missing in places.
- The setup takes NSP files only (no XCI or NSZ yet), and only game version 1.0.20 or 1.0.15.

## Reporting a problem

Open an issue on [this repository](https://github.com/Manuel15160410/curveball/issues) and attach
`MLBTS\logs\mlb.log` (it is replaced each time the game starts, so copy it right after the problem). For a setup
problem, attach the newest `logs\setup-*.log` from the setup folder.
