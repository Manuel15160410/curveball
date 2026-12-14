# Fork pull requests (archive)

This repository descends from the fork `Manuel15160410/curveball` of
[`sam110411/fastball`](https://github.com/sam110411/fastball) (itself built on TotK Recomp and the Switch
recompilation community). The fork has been retired; these are the two pull requests it
saw, reproduced verbatim so the record is not lost with the old fork's pages. Merge commits are part of this
repository's history.

## Pull request #1 — `fix(am): la cola de mensajes del applet manager llenaba y mataba el juego`

- Author: Manuel15160410 · Opened: 2026-12-13 · Merged: 2026-12-13T20:18:57Z
- Merge commit: `163ae4fa3610031c5809246d52155ba9f68123d2`
- Commit: `82e33984d77be3fb86c3f6b4d727ea3925bbeaeb`
- Base: `main` · Head: `dev`

**Body:**

```markdown
fix(am): coalesce focus messages instead of fatal on a full queue

WM_ACTIVATEAPP can arrive in bursts (overlays, focus theft, Alt-Tab);
each one pushed a FOCUS_STATE_CHANGED into the application's applet
message queue. The queue holds 16 messages and rt_fatal killed the game
when it filled ('am: message queue full'), e.g. mid-match after a run of
focus changes, which the game saw as the window crashing or pausing.

Focus changes carry no payload: the application re-reads the live focus
state (GetCurrentFocusState), so pending focus messages beyond the first
tell it nothing new. Coalesce them, and if the queue is full drop the
oldest message instead of aborting the process; the first drop is
logged, then every 64th.
```

Investigation (done while answering the report "el juego se pausa o crashea y aparece un error"):

- `mlb(1).log` (Fastball 0.1.5) ends with `FATAL: am: message queue full` right after a burst of
  `gfx: window lost/gained the focus` events; `mlb(3).log` (Fastball 0.2.0) shows the same pattern plus a
  144 s worst frame (frame 21681), during which the game cannot drain the queue.
- The port pushed one `FOCUS_STATE_CHANGED` message per `WM_ACTIVATEAPP` into a fixed 16-slot queue
  (`runtime/mlb/am.c`) and called `rt_fatal` when it filled.
- Fix: coalesce pending focus messages; on a full queue, drop the oldest and log instead of aborting.
- Verification: `clang -fsyntax-only` on `runtime/mlb/am.c`; no full game run was possible in the analysis
  environment. The screenshot's `main.npdm` loader error was a separate, unrelated problem (extracted game files were
  missing from disk).

## Pull request #2 — `Curveball 0.1.0: fork rebrand and own release`

- Author: Manuel15160410 · Opened: 2026-12-13T21:38:02Z · Merged: 2026-12-13T21:38:24Z
- Merge commit: `e35d1d5228a7f7a754a8cb774d9eab0d9358b518`
- Commit: `455b774c213efff731e148c84c7bf7fb285492e2`
- Base: `main` · Head: `dev`

**Body:**

```markdown
Rebrand Fastball -> Curveball for the fork's own first release:

- Rename the project everywhere user-visible: window title, installer, launcher (Curveball.exe), docs, README, SECURITY, layout entries (curveball-install.json, Curveball-<version>-windows.zip).
- The updater now watches Manuel15160410/curveball releases only; the legacy MLBTS-Setup single-zip path is removed (a fresh fork has no 0.1.x installed base).
- recomplauncher.json points at the fork; release tooling drops the legacy MLBTS-Setup zip (only Curveball-<version>-windows.zip).
- VERSION 0.1.0, new docs/release-notes-0.1.0.md (replaces the upstream Fastball 0.1.0 notes in this file; the old text stays in git history).
- No functional changes to the game, the setup logic or the license/attribution files.

Build and verification of the release artifacts happen on the machine that runs make_release.py.
```

The Curveball 0.1.0 release was built from `e35d1d5` and verified with the repository's release process
(`python -I tools/make_release.py`): content check clean, bundled Python, Tcl/Tk payload, `installer.gui`
self-test and setup smoke run all passed. The asset is attached to the `v0.1.0` release.
