"""Curveball: the player's Diamond Dynasty team is one file, <data>/dd-state.json. This keeps dated copies of it in
<data>/dd-backups, puts the newest one back when the file can't be read (a power cut while it was written), and undoes
what Diamond Dynasty changed in the game files when it is turned off.

ddbridge.py calls protect() before it loads the team and undo() when Diamond Dynasty is off; dd_tool.py is the
player's side of it. Standard library only."""
import json
import os
import re
import time
from pathlib import Path

STATE = 'dd-state.json'
FOLDER = 'dd-backups'
NAME = re.compile(r'dd-state-(\d{8})-(\d{6})(?:-\d+)?\.json')
NEWEST, DAYS = 5, 10        # kept: the newest copies, and the last one of each of the last days played


def read(path):
    """The team in `path`. ValueError: the file is damaged; OSError: there is none, or it can't be opened."""
    try:
        state = json.loads(Path(path).read_bytes().decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(f'{Path(path).name} is damaged ({e})') from None
    if not isinstance(state, dict) or 'version' not in state:
        raise ValueError(f'{Path(path).name} is not a Diamond Dynasty team')
    return state


def copies(data):
    """The copies, newest first."""
    folder = Path(data) / FOLDER
    if not folder.is_dir():
        return []
    return sorted((p for p in folder.iterdir() if NAME.fullmatch(p.name)), key=lambda p: p.name, reverse=True)


def write(path, raw):
    scratch = path.with_name(path.name + '.tmp')
    with open(scratch, 'wb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(scratch, path)


def free_name(folder, stem):
    """folder/stem.json, or with a number behind it when there is one of this second already."""
    path, n = folder / f'{stem}.json', 2
    while path.exists():
        path, n = folder / f'{stem}-{n}.json', n + 1
    return path


def backup(data, now=None):
    """A copy of the team. -> its path; the newest copy's when that is the same; None without a team.
    ValueError: the team is damaged, and is not copied."""
    path = Path(data) / STATE
    if not path.exists():
        return None
    read(path)
    raw, have = path.read_bytes(), copies(data)
    if have and have[0].read_bytes() == raw:
        return have[0]
    folder = path.parent / FOLDER
    folder.mkdir(exist_ok=True)
    target = free_name(folder, time.strftime('dd-state-%Y%m%d-%H%M%S', now or time.localtime()))
    write(target, raw)
    tidy(data)
    return target


def tidy(data):
    """Leaves the NEWEST copies and the last one of each of the last DAYS days that have one."""
    have, days = copies(data), {}
    for p in have:
        days.setdefault(NAME.fullmatch(p.name).group(1), p)
    keep = set(have[:NEWEST]) | set(list(days.values())[:DAYS])
    for p in have:
        if p not in keep:
            p.unlink()


def restore(data, source):
    """The copy `source` becomes the team. The team that is there now is copied first, or put aside when damaged."""
    read(source)
    raw = Path(source).read_bytes()     # before backup(): its tidy() may drop this copy
    path = Path(data) / STATE
    try:
        backup(data)
    except ValueError:
        put_aside(path)
    write(path, raw)


def put_aside(path):
    target = free_name(path.parent, time.strftime('dd-state.damaged-%Y%m%d-%H%M%S'))
    os.replace(path, target)
    return target


def protect(data, log=print):
    """At every start, before the team is loaded. A damaged team is put aside and the newest good copy takes its place;
    without a copy it stays as it is, and Diamond Dynasty stays off rather than starting a new team over it."""
    path = Path(data) / STATE
    if not path.exists():
        return
    try:
        backup(data)
        return
    except OSError as e:
        log(f'diamond dynasty: no copy of the team made ({e})')
        return
    except ValueError as e:
        log(f'diamond dynasty: {e}')
    for copy in copies(data):
        try:
            read(copy)
        except (OSError, ValueError):
            continue
        aside = put_aside(path)
        write(path, copy.read_bytes())
        log(f'diamond dynasty: the team of {copy.name} put back; the damaged file is {aside.name}')
        return
    log('diamond dynasty: no good copy of the team to put back; the file is left as it is')


def undo(romfs, log=print):
    """Diamond Dynasty is off: its items out of the game's item catalog, and the game's own club logos back. Nothing
    is written when there is nothing of it. The player's logos stay in <data>/dd-logo.bin for the next time."""
    import dd_cosmetics
    romfs, done = Path(romfs), []
    catalog = romfs / 'FRONTEND' / 'RTTS' / 'INVENTORYDATA.XML'
    if catalog.is_file() and f'<!-- {dd_cosmetics.MARK} start -->'.encode() in catalog.read_bytes():
        dd_cosmetics.install_catalog(romfs, lambda line: None, remove=True)
        done.append('item catalog')
    logos = romfs / 'CROSS' / 'DEFAULTLOGO' / 'DD_DEFAULTLOGO.BIN'
    original = logos.with_name(logos.name + '.dd-orig')
    if original.is_file() and logos.is_file() and original.read_bytes() != logos.read_bytes():
        write(logos, original.read_bytes())
        dd_cosmetics._sync_index(romfs, logos)
        done.append('club logos')
    if done:
        log(f'diamond dynasty: off, the game\'s own {" and ".join(done)} put back')
    return done
