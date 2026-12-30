**Curveball 0.1.1: credits and project housekeeping. No gameplay or setup changes.**

> [!IMPORTANT]
> **No game files are included.** You need your own copy of MLB The Show 26 with the **1.0.20** update (the 1.0.15
> update still works), dumped as NSP files from **your own** Nintendo Switch, and your Switch's `prod.keys`. This
> download contains no game code, data or keys, and no tools to obtain them. The setup builds the game on your PC,
> from your files, for your own use: don't share the installed folder. This is a fan project, not affiliated with or
> endorsed by Sony Interactive Entertainment, San Diego Studio, MLB or Nintendo.

## Changes

- **README credits the original author**: Curveball is a standalone fork of
  [sam110411/fastball](https://github.com/sam110411/fastball), and the README now says so prominently.
- **Repository is standalone**: the old fork was retired; the repository carries the full history and the update channel
  is unchanged (`Manuel15160410/curveball` releases). The two pull requests that were on the fork (#1, the
  `am: message queue full` focus-queue fix, and #2, the Curveball rebrand) are archived in
  [docs/fork-prs.md](../blob/main/docs/fork-prs.md).
- **Upstream release notes preserved**: the original upstream notes (0.1.0, 0.1.1) moved to `docs/upstream/`; nothing of
  the upstream history was deleted.

## Download

| File | For |
|---|---|
| `Curveball-0.1.1-windows.zip` | Windows 10 or 11, 64-bit: **download this** |

## Updating

Start `Curveball.exe` holding **Shift** and choose **Update**, or simply download the new zip and install it over the
old folder; your game files, saves, settings and shortcuts stay.

## Notes

- No functional changes to the game, the setup or the updater. If you installed 0.1.0 and it works for you, nothing
  here affects you; staying on it is fine.
- Known issues from 0.1.0 still apply: the first matches stutter while shaders are built, busy scenes can drop below
  60 fps on slower CPUs, and the setup takes NSP files only (1.0.20 or 1.0.15).

## Reporting a problem

Open an issue on [this repository](https://github.com/Manuel15160410/curveball/issues) and attach
`MLBTS\logs\mlb.log` (it is replaced each time the game starts, so copy it right after the problem). For a setup
problem, attach the newest `logs\setup-*.log` from the setup folder.
