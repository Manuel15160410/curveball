"""Assemble the Linux setup release (docs/linux.md, phase 4) from this checkout, and zip it.

    python3 -I tools/make_release_linux.py [--out work/release] [--no-zip] [--from-worktree]

Writes work/release/Curveball-<version>/ and Curveball-<version>-linux.zip next to it, from a clean export of the
last commit (git archive HEAD into work/release-src): uncommitted changes are never in a release, and the working
tree is not touched. --from-worktree builds from the working tree instead, for tests.

Run it on Linux (the maintainer's PC or WSL2; docs/linux.md): it needs clang, lld, ninja and python3 on PATH, and
these built beforehand, exactly like the Windows release's inputs:

    work/deps    tools/fetch_deps.py (the headers; on Linux only they are fetched). Plus lib/libSDL3.so.0, which
                 this script bundles like SDL3.dll does on Windows: build SDL 3.4.18 (the version in
                 tools/data/deps.sha256.json) from source and put its shared library there. Ubuntu 24.04 and
                 SteamOS have no SDL3 package, so the player's PC must not need one.
    work/xlate   tools/build_xlate.py (the linux-x64 shader translator; its identity must match the sources)
    work/gen     recomp/gen.py: only its shared headers (layout.h, patches.h) are read, to compile the runtime
                 library; none of the generated C goes into the release

The folder (the Windows one's docs/release.md, minus what Windows needs and Linux does not):

    Curveball          installer/launcher/curveball, the shell launcher: starts the setup or the game
    VERSION            VERSION plus the commit (0.1.2+abcdef): the setup's release string
    README.txt         the Linux requirements (kernel 6.7+, glibc, Vulkan 1.3, clang/lld/ninja, python3+numpy+lz4)
    licenses/, LICENSE, THIRD_PARTY_NOTICES.md
    recomp/            gen.py + .py/.txt
    tools/             build.py, romfs_dump.py, nxextract.py, ncastorage.py, swcrypto.py, hostmem.py,
                       check_content.py, data/expected-*.json, patches-*.txt, equipment/   (no packages/ in v1:
                       docs/linux.md holds the offline packages server back on Linux)
    runtime/           libmlbrt.a (tools/build.py --make-runtime-lib, the runtime alone, no game code; no PGO:
                       tools/data/runtime.profdata was trained on Windows, retraining is later), every runtime
                       header, deps/ (include/ for the compile, lib/libSDL3.so.0 to bundle)
    bin/               totk_xlate and totk_xlate.id (linux-x64)
    installer/         the setup, and icon.png

The release contains no code, data or assets of the game, and no file built from them: no mlb, no generated C, no
objects of it, no shader translations. Before zipping, every file is checked (check_content's magics,
generated-code marker and key lines; and no executable but the listed ones), the folder's python3 imports what the
setup needs, and a setup run without game files must stop at the missing files after passing the folder check.

The zip is `Curveball-<version>-linux.zip` (the launcher is the Curveball script).
"""
import argparse
import hashlib
import os
import re
import shutil
import stat
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import build_xlate  # noqa: E402
import check_content  # noqa: E402

SRC = ROOT   # the sources the release is made of: a clean export of HEAD (main() sets it), or ROOT with --from-worktree
WORK = ROOT / 'work' / 'toolchain' / 'release-work'
# tools/ the setup runs (and what they import)
TOOLS_FILES = ['build.py', 'check_content.py', 'romfs_dump.py', 'nxextract.py', 'ncastorage.py', 'swcrypto.py',
               'hostmem.py', 'data/expected-1.0.15.json', 'data/expected-1.0.20.json', 'data/patches-1.0.15.txt',
               'data/patches-1.0.20.txt']   # hostmem: recomp/gen.py sizes its workers with it
# Every script the setup runs: smoke() starts each with --help, so a missing import stops the release instead of a
# player's install. No tools/packages/server.py: the offline packages server is held back on Linux (docs/linux.md).
SETUP_SCRIPTS = ['recomp/gen.py', 'tools/build.py', 'tools/romfs_dump.py', 'tools/equipment/equipment.py']
# The only executables and libraries a release may hold (folders are prefixes); anything else stops the release
EXE_ALLOWED = ('Curveball', 'bin/totk_xlate', 'runtime/libmlbrt.a', 'runtime/deps/lib/libSDL3.so.0')
README = """Curveball {version}: MLB The Show 26 for PC (Linux)

Start Curveball. It builds the game on this PC from your own game files, into the MLBTS folder here (or a
folder you pick). Everything stays in this folder: delete it and the port is gone.

You need:
- MLB The Show 26 (NSP) and its 1.0.20 update (NSP; the 1.0.15 update works too), dumped from your own Nintendo
  Switch;
- prod.keys from your own Switch (the setup finds it in Ryujinx's or yuzu's folder by itself);
- about 40 GB free;
- Linux with kernel 6.7 or later (the write watch needs it), glibc 2.35 or later, and a graphics driver with
  Vulkan 1.3;
- clang 18 or later, lld, ninja, python3 (with tkinter for the window), numpy and lz4:
  Ubuntu 24.04+: sudo apt install clang lld ninja-build python3 python3-tk python3-numpy python3-lz4
  Ubuntu 22.04, Debian 12: the same, and a newer clang beside theirs: https://apt.llvm.org (sudo bash llvm.sh 18)
  Fedora: sudo dnf install clang lld ninja python3 python3-tk python3-numpy python3-lz4
  (or pip install numpy lz4);
- no SDL3 needed: libSDL3.so.0 ships in runtime/deps/lib and runs beside the game.

No game files, keys or code of the game are in this download, and the setup never uploads anything. The game is
built on your PC, from your files, for your own use: do not share the installed folder.

After the install, Curveball starts the game straight away. Start it with --menu for its window: Play, Repair,
Import Ryujinx save, and "Download and update" when GitHub has a new version. Settings: F1 in the game, or
flags: MLBTS/mlb --help lists them all.

Source, issues and help: https://github.com/Manuel15160410/curveball
"""


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def run(cmd, **kw):
    print('+', ' '.join(str(c) for c in cmd), flush=True)
    return subprocess.run([str(c) for c in cmd], check=True, **kw)


def copy_tree(src, dst, skip=lambda rel: False):
    for p in sorted(src.rglob('*')):
        rel = p.relative_to(src)
        if p.is_dir() or skip(rel.as_posix()):
            continue
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dst / rel)


# ---- runtime/, bin/ -------------------------------------------------------------------------------------------------

def build_runtime(out):
    deps = ROOT / 'work' / 'deps'
    gen = ROOT / 'work' / 'gen'
    if not (gen / 'layout.h').is_file():
        sys.exit('work/gen/layout.h is missing: run recomp/gen.py once (docs/runtime-port.md)')
    if not (deps / 'lib' / 'libSDL3.so.0').is_file():
        sys.exit('work/deps/lib/libSDL3.so.0 is missing: build SDL 3.4.18 from source (docs/linux.md) and put its '
                 'shared library there; the release bundles it, the player\'s distro need not have SDL3')
    # inside SRC (build.py wants its --out below its root); a fresh library each time: SRC is a new export.
    # No PGO: tools/data/runtime.profdata was trained on the Windows build; retraining on Linux is later.
    lib_out = SRC / 'work' / 'release-rtlib'
    run([sys.executable, '-I', SRC / 'tools' / 'build.py', '--make-runtime-lib', '--pgo', 'off', '--gen', gen,
         '--deps', deps, '--out', lib_out], cwd=SRC)
    rt = out / 'runtime'
    rt.mkdir(parents=True, exist_ok=True)
    shutil.copy2(lib_out / 'libmlbrt.a', rt / 'libmlbrt.a')
    for p in sorted((SRC / 'runtime').rglob('*')):   # the headers modules.c and the generated C include
        if p.is_file() and p.suffix in ('.h', '.inc'):
            dst = rt / p.relative_to(SRC / 'runtime')
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dst)
    d = rt / 'deps'
    copy_tree(deps / 'include', d / 'include')
    (d / 'lib').mkdir(parents=True, exist_ok=True)
    shutil.copy2(deps / 'lib' / 'libSDL3.so.0', d / 'lib' / 'libSDL3.so.0')


def build_bin(out):
    b = out / 'bin'
    b.mkdir(parents=True, exist_ok=True)
    xl = ROOT / 'work' / 'xlate'
    have = (xl / 'totk_xlate.id').read_text(encoding='ascii').strip() if (xl / 'totk_xlate.id').is_file() else 'none'
    if have != build_xlate.identity():
        sys.exit('work/xlate/totk_xlate is older than its sources: run tools/build_xlate.py (on Linux)')
    for f in ('totk_xlate', 'totk_xlate.id'):
        shutil.copy2(xl / f, b / f)


def build_sources(out, version):
    copy_tree(SRC / 'recomp', out / 'recomp', lambda r: not r.endswith(('.py', '.txt')) or '__pycache__' in r)
    for f in TOOLS_FILES:
        (out / 'tools' / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SRC / 'tools' / f, out / 'tools' / f)
    copy_tree(SRC / 'tools' / 'equipment', out / 'tools' / 'equipment',   # the setup's optional equipment step
              lambda r: '__pycache__' in r or r.startswith('tests/'))
    copy_tree(SRC / 'installer', out / 'installer',
              lambda r: '__pycache__' in r or r.startswith(('launcher/', 'tests/')))
    shutil.copy2(SRC / 'runtime' / 'mlb' / 'mlb.png', out / 'installer' / 'icon.png')
    lic = out / 'licenses'
    lic.mkdir(exist_ok=True)
    for src, name in ((ROOT / 'work' / 'deps' / 'licenses' / 'SDL3.txt', 'SDL3-LICENSE.txt'),
                      (ROOT / 'work' / 'deps' / 'licenses' / 'Vulkan-Headers.txt', 'Vulkan-Headers-LICENSE.txt'),
                      (SRC / 'runtime' / 'core' / 'LICENSE.totk-recomp', 'totk-recomp-LICENSE.txt'),
                      (SRC / 'runtime' / 'third_party' / 'imgui' / 'LICENSE.txt', 'imgui-LICENSE.txt')):
        shutil.copy2(src, lic / name)
    # No recomplauncher.json: the Linux layout excludes it from RELEASE_ENTRIES (its Linux side is unverified),
    # so shipping it would only leave a file the updater never moves and nothing reads.
    for name in ('LICENSE', 'THIRD_PARTY_NOTICES.md'):
        shutil.copy2(SRC / name, out / name)
    (out / 'README.txt').write_text(README.format(version=version), encoding='utf-8')
    (out / 'VERSION').write_text(version + '\n', encoding='utf-8')


def build_launcher(out):
    """The launcher is a shell script (docs/linux.md): no compiled binary, the setup's logic lives in installer/."""
    src = SRC / 'installer' / 'launcher' / 'curveball'
    if not src.is_file():
        sys.exit('installer/launcher/curveball is missing: the Linux launcher script')
    dst = out / 'Curveball'
    shutil.copy2(src, dst)
    dst.chmod(dst.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


# ---- checks ---------------------------------------------------------------------------------------------------------

def check_folder(out):
    """No game data, generated code, keys or game build in the folder; executables only where listed."""
    bad = []
    for p in sorted(out.rglob('*')):
        if not p.is_file():
            continue
        rel = p.relative_to(out).as_posix()
        data = p.read_bytes()
        for problem in check_content.problems(rel, data):
            if not problem.startswith('larger than'):
                bad.append(f'{rel}: {problem}')
        if (p.suffix.lower() in ('.exe', '.dll', '.pyd', '.a', '.so') or p.name.endswith('.so.0')
                or p.name == 'Curveball') and rel not in EXE_ALLOWED:
            bad.append(f'{rel}: an executable or library outside the allowed list')
        if p.name.lower() in ('mlb', 'mlb.exe', 'prod.keys', 'title.keys') or p.suffix.lower() in (
                '.nsp', '.xci', '.nca', '.nso', '.nsz', '.xcz'):
            bad.append(f'{rel}: must never be in a release')
        # C sources and objects: ours would be the generated code or its objects (the Linux release bundles no
        # toolchain, so nothing else may hold any)
        if p.suffix.lower() in ('.o', '.obj', '.c'):
            bad.append(f'{rel}: a C source or object in a release with no toolchain')
    if bad:
        sys.exit('make_release_linux: the folder fails the content check:\n  ' + '\n  '.join(bad[:40]))
    print('content check: clean')


def smoke(out):
    """The player's python3 (no bundled one on Linux) must run the setup: imports, --help, the window's selftest
    under xvfb when there is one, and a run without game files stopping at the missing files."""
    py = sys.executable
    # No -I on the module runs below: from 3.11 it also implies -P, and a Linux release ships no ._pth that
    # would put the folder on sys.path (the Windows release's python/ has one). The script runs add their own
    # folder, and the imports here take the two the release holds (tools/, the folder itself).
    r = subprocess.run([py, '-c', 'import sys; sys.path.insert(0, "tools"); '
                        'import numpy, lz4.block, installer.steps, nxextract, ncastorage; '
                        'print("python ok: numpy", numpy.__version__)'],
                       cwd=out, capture_output=True, text=True)
    if r.returncode:
        sys.exit('python3 check failed (install numpy and lz4: see README.txt):\n' + r.stderr)
    print(r.stdout.strip())
    for script in SETUP_SCRIPTS:
        r = subprocess.run([py, '-I', '-X', 'utf8', script, '--help'], cwd=out, capture_output=True, text=True)
        if r.returncode:
            sys.exit(f'{script} does not start with python3:\n{r.stderr[-2000:]}')
    print(f'setup scripts start: {", ".join(SETUP_SCRIPTS)}')
    if shutil.which('xvfb-run'):
        r = subprocess.run(['xvfb-run', '-a', py, '-X', 'utf8', '-m', 'installer.gui', '--selftest'], cwd=out,
                           capture_output=True, text=True, timeout=120)
        if r.returncode:
            sys.exit('window selftest failed:\n' + r.stderr)
        print('window selftest: ok (xvfb)')
    else:
        print('window selftest: skipped (no xvfb-run)')
    r = subprocess.run([py, '-X', 'utf8', '-m', 'installer.update', '--help'], cwd=out, capture_output=True,
                       text=True, timeout=60)
    if r.returncode:
        sys.exit(f'updater does not start with python3:\n{r.stderr[-2000:]}')
    # a setup run without game files: the folder check passes, then it must ask for the game files
    dest = WORK / 'smoke-dest-linux'
    shutil.rmtree(dest, ignore_errors=True)
    r = subprocess.run([py, '-X', 'utf8', '-m', 'installer', '--dest', str(dest)], cwd=out, capture_output=True,
                       text=True, timeout=120)
    if r.returncode != 1 or 'Pick the base game file' not in r.stdout:
        sys.exit(f'setup smoke run: expected it to ask for the game files, got exit {r.returncode}:\n{r.stdout[-2000:]}')
    print('setup smoke run: ok (asks for the game files)')
    shutil.rmtree(out / 'logs', ignore_errors=True)
    shutil.rmtree(dest, ignore_errors=True)


def drop_bytecode(out):
    """The .pyc files the smoke runs left behind. They were shipped in 0.1.2's first draft: they hold the full path of the
    folder the release was made in, the maintainer's user name with it, and are of no use to the player's Python."""
    for d in sorted(out.rglob('__pycache__')):
        shutil.rmtree(d, ignore_errors=True)
    left = [p.relative_to(out).as_posix() for p in out.rglob('*.pyc')]
    if left:
        sys.exit(f'bytecode left in the release: {left[:5]}')


GLIBC_MAX = (2, 35)   # what README and docs/linux.md promise: Ubuntu 22.04


def check_glibc(out):
    """The binaries run and link on the glibc the README names. Built on Ubuntu 24.04 they did not (0.1.2's first draft):
    SDL3 wanted 2.38, and clang there turns sscanf and strtol into glibc 2.38's __isoc23_ ones."""
    bad = []
    for rel in ('bin/totk_xlate', 'runtime/deps/lib/libSDL3.so.0', 'runtime/libmlbrt.a'):
        data = (out / rel).read_bytes()
        vers = {tuple(int(x) for x in m.decode().split('.')) for m in re.findall(rb'GLIBC_(\d+\.\d+)', data)}
        new = max(vers, default=(0, 0))
        if new > GLIBC_MAX:
            bad.append(f'{rel} needs glibc {new[0]}.{new[1]}')
        if b'__isoc23_' in data:
            bad.append(f'{rel} uses __isoc23_ functions (glibc 2.38)')
    if bad:
        sys.exit(f'make_release_linux: glibc {GLIBC_MAX[0]}.{GLIBC_MAX[1]} is the oldest promised: ' + '; '.join(bad) +
                 '. Build the inputs on Ubuntu 22.04 (docs/linux.md)')
    print(f'glibc check: {GLIBC_MAX[0]}.{GLIBC_MAX[1]} is enough')


def export_head():
    """A clean copy of the committed tree (git archive HEAD) in work/release-src: the release is made of exactly what
    is committed, whatever the working tree holds (work in progress stays out, and is never touched)."""
    dest = ROOT / 'work' / 'release-src'
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    tar = subprocess.run(['git', '-C', str(ROOT), 'archive', '--format=tar', 'HEAD'], check=True,
                         capture_output=True).stdout
    import io
    import tarfile
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        t.extractall(dest, filter='data')
    return dest


def version(worktree):
    r = subprocess.run(['git', '-C', str(ROOT), 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True)
    if r.returncode or not r.stdout.strip():
        sys.exit('no git version: not a git checkout')
    dirty = subprocess.run(['git', '-C', str(ROOT), 'status', '--porcelain', '--untracked-files=no'],
                           capture_output=True, text=True).stdout.strip()
    if dirty and not worktree:
        print('make_release_linux: the working tree has uncommitted changes; they are not in the release (it is '
              'built from HEAD)', file=sys.stderr)
    return ((SRC / 'VERSION').read_text(encoding='utf-8').strip() + '+' + r.stdout.strip()
            + ('.worktree' if worktree else ''))


def main():
    global SRC
    if not sys.platform.startswith('linux'):
        sys.exit('make_release_linux.py runs on Linux (the release bundles a Linux libmlbrt.a and libSDL3.so.0)')
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path, default=ROOT / 'work' / 'release')
    ap.add_argument('--no-zip', action='store_true')
    ap.add_argument('--from-worktree', action='store_true',
                    help='build from the working tree, uncommitted changes included (testing only, never published)')
    a = ap.parse_args()
    SRC = ROOT if a.from_worktree else export_head()
    ver = version(a.from_worktree)
    semver = ver.split('+')[0]
    folder = a.out / f'Curveball-{semver}'
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    build_bin(folder)
    build_runtime(folder)
    build_sources(folder, ver)
    build_launcher(folder)
    check_folder(folder)
    check_glibc(folder)
    smoke(folder)
    drop_bytecode(folder)
    size = sum(p.stat().st_size for p in folder.rglob('*') if p.is_file())
    print(f'{folder}: {size / (1 << 20):.0f} MiB, version {ver}')
    if not a.no_zip:
        zname = f'Curveball-{semver}-linux.zip'
        zpath = a.out / zname
        zpath.unlink(missing_ok=True)
        with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for p in sorted(folder.rglob('*')):
                if p.is_file():
                    z.write(p, Path(folder.name) / p.relative_to(folder))
        print(f'{zpath}: {zpath.stat().st_size / (1 << 20):.0f} MiB, sha256 {sha256_file(zpath)}')


if __name__ == '__main__':
    main()