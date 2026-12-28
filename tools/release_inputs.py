"""The inputs of a release that come from the game or from a developer's Windows, made without either (curveball).

    python -I tools/release_inputs.py

tools/make_release.py and make_release_linux.py compile the runtime library against four headers of work/gen and link one
Windows import library. None of them holds game code, but recomp/gen.py writes them next to the generated C, so only a PC
with the game could make a release. This writes the same files from what the repository and a published release have:

    work/gen/layout.h, layout.json    the modules' addresses, from their sizes (recomp/layout.py; a player's log shows them)
    work/gen/patches.h                the switches of tools/data/patches-1.0.20.txt (recomp/patches.py)
    work/gen/prompt_icons.h           the button icons, read out of 0.1.1's libmlbrt.a: tools/make_prompts.py draws them with
                                      a font only Windows 10 and 11 have. It has not changed since; when it does, run it on
                                      such a PC and make the release there
    work/deps/lib/vulkan-1.lib        0.1.1's (tools/fetch_deps.py makes it from a graphics driver's vulkan-1.dll)

.github/workflows/release-draft.yml runs it on GitHub's machines.
"""
import hashlib
import io
import json
import struct
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'recomp'))
sys.path.insert(0, str(ROOT / 'tools'))
import layout  # noqa: E402
import patches  # noqa: E402

GEN, DEPS = ROOT / 'work' / 'gen', ROOT / 'work' / 'deps'
SDK_SIZE = 0xc5e000   # the sdk module's image, the same in 1.0.15 and 1.0.20
OLD_URL = 'https://github.com/Manuel15160410/curveball/releases/download/v0.1.1/Curveball-0.1.1-windows.zip'
OLD_SHA256 = '8f6a55110ca53470e5f871abf5d88673bfee61d9772309363d2ea3f3ffd62497'
ICONS_SHA256 = 'f682c9e7aa5c09ec70f92713c05181e85f1f7b6eee77ba0e0a3be09197c37f1d'   # tools/make_prompts.py as 0.1.1 had it (line ends as in git)


def old_release():
    path = ROOT / 'work' / 'toolchain' / 'release-dl' / 'Curveball-0.1.1-windows.zip'
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != OLD_SHA256:
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(OLD_URL, timeout=300) as r:
            data = r.read()
        if hashlib.sha256(data).hexdigest() != OLD_SHA256:
            sys.exit(f'{OLD_URL}: not the pinned file')
        path.write_bytes(data)
    return zipfile.ZipFile(path)


def member(archive, name):
    """One object of a GNU ar archive."""
    f = io.BytesIO(archive)
    if f.read(8) != b'!<arch>\n':
        sys.exit('libmlbrt.a: not an archive')
    names = b''
    while len(h := f.read(60)) == 60:
        size = int(h[48:58])
        data = f.read(size)
        f.seek(size & 1, 1)
        n = h[:16].rstrip()
        if n == b'//':
            names = data
            continue
        if n[:1] == b'/' and n[1:].isdigit():
            at = int(n[1:])
            n = names[at:names.index(b'\n', at)]
        if n.rstrip(b'/').decode() == name:
            return data
    sys.exit(f'libmlbrt.a holds no {name}')


def arrays(obj):
    """{name: bytes} of the prompt_ tables of a COFF object: each ends where the next symbol of its section starts."""
    nsec, _, symtab, nsym, opt, _ = struct.unpack_from('<HIIIHH', obj, 2)
    secs = [struct.unpack_from('<8sIIIIIIHHI', obj, 20 + opt + 40 * i) for i in range(nsec)]
    strings = symtab + 18 * nsym
    syms, i = [], 0
    while i < nsym:
        raw, value, sec, _, _, aux = struct.unpack_from('<8sIhHBB', obj, symtab + 18 * i)
        if raw[:4] == b'\0\0\0\0':
            at = strings + struct.unpack('<I', raw[4:])[0]
            raw = obj[at:obj.index(b'\0', at)]
        syms.append((sec, value, raw.rstrip(b'\0').decode()))
        i += 1 + aux
    out = {}
    for sec, value, name in syms:
        if not name.startswith('prompt_') or sec < 1:
            continue
        size, start = secs[sec - 1][3], secs[sec - 1][4]
        end = min([v for s, v, _ in syms if s == sec and v > value] + [size])
        out[name] = obj[start + value:start + end]
    return out


def icons(archive):
    script = (ROOT / 'tools' / 'make_prompts.py').read_bytes().replace(b'\r\n', b'\n')
    if hashlib.sha256(script).hexdigest() != ICONS_SHA256:
        sys.exit('tools/make_prompts.py changed since 0.1.1: draw the icons with it on Windows 10 or 11')
    import make_prompts as mp   # the textures the icons go over (needs numpy and Pillow, as the script does)
    t = arrays(member(archive, 'prompts.o'))
    u16 = {k: struct.unpack(f'<{len(t[k]) // 2}H', t[k]) for k in ('prompt_patches', 'prompt_runs', 'prompt_sets')}
    # A table is followed by padding or a string: how long each really is follows from what the others say of it.
    patch, runs = [], 0
    for r in zip(*[iter(u16['prompt_patches'])] * 3):
        if r[0] != runs or not r[1]:
            break
        patch.append(r)
        runs += r[1]
    run = list(zip(*[iter(u16['prompt_runs'])] * 4))[:runs]
    blocks = sum(r[2] for r in run)
    nsets = len(mp.SETS)
    ok = []
    for n in range(1, len(u16['prompt_sets']) // nsets + 1):   # the sets draw the same textures' cells, each once
        rows = [u16['prompt_sets'][i * n:(i + 1) * n] for i in range(nsets)]
        if (all(len(set(r)) == n and max(r) < len(patch) for r in rows)
                and set().union(*rows) == set(range(len(patch)))
                and len({tuple(sorted(patch[i][2] for i in r)) for r in rows}) == 1):
            ok.append(rows)
    at = 0
    for r in run:
        if r[3] != at or not r[2]:
            sys.exit('the icon tables of 0.1.1 do not fit together')
        at += r[2]
    if len(ok) != 1 or not 0 <= len(t['prompt_blocks']) - 16 * blocks < 16 or max(p[2] for p in patch) >= len(mp.TARGETS):
        sys.exit('the icon tables of 0.1.1 do not fit together')
    sets = ok[0]

    def table(rows):
        return [f'    {{{", ".join(map(str, r))}}},' for r in rows]
    out = ['// The tables of tools/make_prompts.py, read out of 0.1.1 by tools/release_inputs.py. Do not edit.',
           '#pragma once', '#include <stdint.h>', '',
           f'enum {{ PROMPT_BLOCKS = {blocks}, PROMPT_RUNS = {runs}, PROMPT_PATCHES = {len(patch)}, PROMPT_SETS = {nsets}, '
           f'PROMPT_SET_PATCHES = {len(sets[0])}, PROMPT_TARGETS = {len(mp.TARGETS)} }};',
           'static const uint64_t prompt_target_hash[PROMPT_TARGETS] = {',
           *[f'    {x.hash:#018x}ull,' for x in mp.TARGETS], '};',
           f'static const uint16_t prompt_target_size[PROMPT_TARGETS] = {{{", ".join(str(x.size) for x in mp.TARGETS)}}};',
           'static const uint8_t prompt_blocks[PROMPT_BLOCKS * 16] = {']
    data = t['prompt_blocks'][:16 * blocks]
    out += ['    ' + ','.join(map(str, data[i:i + 48])) + ',' for i in range(0, len(data), 48)]
    out += ['};', 'static const uint16_t prompt_runs[PROMPT_RUNS][4] = {', *table(run), '};',
            'static const uint16_t prompt_patches[PROMPT_PATCHES][3] = {', *table(patch), '};',
            'static const uint16_t prompt_sets[PROMPT_SETS][PROMPT_SET_PATCHES] = {', *table(sets), '};']
    (GEN / 'prompt_icons.h').write_text('\n'.join(out) + '\n', encoding='ascii')
    print(f'prompt_icons.h: {len(patch)} icons, {blocks} blocks, {nsets} sets')


def main():
    size = int(json.loads((ROOT / 'tools' / 'data' / 'expected-1.0.20.json').read_text())['main_image_size'], 16)
    mods = [('main', layout.FIRST_BASE, size), ('sdk', layout.align_up(layout.FIRST_BASE + size), SDK_SIZE)]
    layout.write(mods, GEN)
    table = patches.load(ROOT / 'tools' / 'data' / 'patches-1.0.20.txt', mods)
    (GEN / 'patches.h').write_text(patches.header_text(table, 'curveball'), encoding='ascii')
    print('layout.h: ' + ', '.join(f'{n} {b:#x}+{s:#x}' for n, b, s in mods) + f'; patches.h: page {table.page:#x}')
    with old_release() as z:
        top = z.namelist()[0].split('/')[0]
        icons(z.read(f'{top}/runtime/libmlbrt.a'))
        (DEPS / 'lib').mkdir(parents=True, exist_ok=True)
        (DEPS / 'lib' / 'vulkan-1.lib').write_bytes(z.read(f'{top}/runtime/deps/lib/vulkan-1.lib'))


if __name__ == '__main__':
    main()
