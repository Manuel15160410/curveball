"""Finding what the player already has, so the setup window starts filled in: the keys, the game's NSP files, a Ryujinx
save, the GPU, free space. Standard library only; nothing here decrypts or reads key values.

An NSP is told apart without keys by its PFS0 entry names: the plain-text <id>.cnmt.xml (Type Application or Patch, the
title id, the version), else the ticket's name (<rights id>.tik, which starts with the title id).
"""
import ctypes
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

LINUX = sys.platform.startswith('linux')   # curveball: the Linux side of the checks below (docs/linux.md)

TITLE_BASE = 0x0100AA7024094000      # MLB The Show 26, the base game
TITLE_UPDATE = TITLE_BASE + 0x800    # its update
UPDATE_VERSIONS = {1310720: '1.0.20', 983040: '1.0.15'}   # the updates the port runs: CNMT version -> game version
NEWEST_UPDATE = max(UPDATE_VERSIONS)

APPDATA = Path(os.environ.get('APPDATA') or Path.home() / 'AppData' / 'Roaming')
# Emulators keep the player's keys here; the setup reads the file it is given and nothing else of these folders
EMULATORS = ('Ryujinx', 'yuzu', 'suyu', 'sudachi', 'citron', 'eden', 'torzu')


def keys_candidates():
    # curveball: Linux keeps the emulators' data under XDG, not %APPDATA%: Ryujinx in ~/.config/Ryujinx,
    # yuzu and the forks in ~/.local/share/<name> or ~/.config/<name>
    if LINUX:
        home = Path.home()
        out = [home / '.config' / 'Ryujinx' / 'system' / 'prod.keys', home / '.switch' / 'prod.keys']
        out += [d / e / 'keys' / 'prod.keys'
                for e in EMULATORS[1:] for d in (home / '.local' / 'share', home / '.config')]
        return out
    out = [APPDATA / 'Ryujinx' / 'system' / 'prod.keys', Path.home() / '.switch' / 'prod.keys']
    out += [APPDATA / e / 'keys' / 'prod.keys' for e in EMULATORS[1:]]
    return out


def find_keys(extra_dirs=()):
    """The first prod.keys found: next to the setup or the game files first, then the emulators' folders."""
    for d in extra_dirs:
        p = Path(d) / 'prod.keys'
        if p.is_file():
            return p
    for p in keys_candidates():
        if p.is_file():
            return p
    return None


def title_keys_for(keys):
    """title.keys beside prod.keys, when there is one (the NSPs' own tickets usually make it unnecessary)."""
    p = Path(keys).with_name('title.keys') if keys else None
    return p if p and p.is_file() else None


def pfs0_names(path):
    """[(name, offset, size)] of an NSP's PFS0, or None for another kind of file."""
    try:
        with open(path, 'rb') as f:
            hdr = f.read(16)
            if len(hdr) < 16 or hdr[:4] != b'PFS0':
                return None
            count, strsz = struct.unpack_from('<II', hdr, 4)
            if count > 4096 or strsz > 1 << 20:
                return None
            raw = f.read(count * 0x18 + strsz)
            strtab = raw[count * 0x18:]
            base = 16 + count * 0x18 + strsz
            out = []
            for i in range(count):
                off, size, noff = struct.unpack_from('<QQI', raw, i * 0x18)
                end = strtab.index(b'\0', noff)
                out.append((strtab[noff:end].decode('utf-8', 'replace'), base + off, size))
            return out
    except (OSError, ValueError, struct.error):
        return None


def identify(path):
    """{'kind': 'base'|'update'|'other', 'title': int, 'version': int|None} of an NSP, or None when unreadable."""
    entries = pfs0_names(path)
    if entries is None:
        return None
    for name, off, size in entries:
        if name.endswith('.cnmt.xml') and size < 1 << 20:
            try:
                with open(path, 'rb') as f:
                    f.seek(off)
                    text = f.read(size).decode('utf-8', 'replace')
            except OSError:
                return None
            kind = re.search(r'<Type>(\w+)</Type>', text)
            tid = re.search(r'<Id>0x([0-9a-fA-F]{16})</Id>', text)
            ver = re.search(r'<Version>(\d+)</Version>', text)
            if kind and tid:
                return classify(int(tid.group(1), 16), int(ver.group(1)) if ver else None)
    for name, _, _ in entries:   # no cnmt.xml: the ticket's rights id starts with the title id
        if name.endswith('.tik') and len(name) >= 36:
            try:
                return classify(int(name[:16], 16), None)
            except ValueError:
                pass
    return {'kind': 'other', 'title': 0, 'version': None}


def classify(title, version):
    kind = 'base' if title == TITLE_BASE else 'update' if title == TITLE_UPDATE else 'other'
    return {'kind': kind, 'title': title, 'version': version}


def game_dirs(extra=()):
    """Folders where game files usually are: the ones given, the emulators' game lists, Downloads, Desktop."""
    dirs = [Path(d) for d in extra]
    # curveball: on Linux the emulators' configs live under the XDG bases (~/.local/share, ~/.config),
    # keeping the same <emulator>/config/qt-config.ini layout Windows uses under %APPDATA%
    bases = [APPDATA] if not LINUX else [Path.home() / '.local' / 'share', Path.home() / '.config']
    for base in bases:
        try:
            cfg = json.loads((base / 'Ryujinx' / 'Config.json').read_text(encoding='utf-8'))
            dirs += [Path(d) for d in cfg.get('game_dirs', []) if isinstance(d, str)]
        except (OSError, ValueError):
            pass
        for e in EMULATORS[1:]:
            try:
                text = (base / e / 'config' / 'qt-config.ini').read_text(encoding='utf-8', errors='replace')
                dirs += [Path(m.strip()) for m in re.findall(r'^Paths\\gamedirs\\\d+\\path=(.+)$', text, re.M)]
            except OSError:
                pass
    home = Path.home()
    dirs += [home / 'Downloads', home / 'Desktop', home / 'Documents', home / 'Games']
    seen, out = set(), []
    for d in dirs:
        key = str(d).lower()
        if key not in seen and d.is_dir():
            seen.add(key)
            out.append(d)
    return out


def find_game_files(extra_dirs=(), depth=2):
    """{'base': Path|None, 'update': Path|None}: the MLB The Show 26 NSPs found in game_dirs, the update preferring
    the newest version the port runs (1.0.20, then 1.0.15). Looks depth folder levels deep, NSP and NSZ names only (it reads 16 bytes plus the entry table of each)."""
    found = {'base': None, 'update': None}
    update_ver = None

    def rank(v):   # a version the port runs over any other, then the newer
        return (v in UPDATE_VERSIONS, v or 0)

    def visit(d, level):
        nonlocal update_ver
        try:
            items = sorted(os.scandir(d), key=lambda e: e.name.lower())
        except OSError:
            return
        for e in items:
            try:
                if e.is_file() and e.name.lower().endswith('.nsp'):
                    info = identify(e.path)
                    if not info:
                        continue
                    if info['kind'] == 'base' and not found['base']:
                        found['base'] = Path(e.path)
                    elif info['kind'] == 'update' and (not found['update'] or rank(info['version']) > rank(update_ver)):
                        found['update'], update_ver = Path(e.path), info['version']
                elif e.is_dir() and level < depth and not e.name.startswith(('.', '$')):
                    visit(e.path, level + 1)
            except OSError:
                continue

    for d in game_dirs(extra_dirs):
        visit(d, 0)
        if found['base'] and update_ver == NEWEST_UPDATE:
            break
    return found


def ryujinx_save():
    """True when Ryujinx has a save of this game (mlb.exe --import-save finds and copies it)."""
    # curveball: Linux keeps Ryujinx's data under ~/.config/Ryujinx (XDG), not %APPDATA%
    base = Path.home() / '.config' / 'Ryujinx' if LINUX else APPDATA / 'Ryujinx'
    save_root = base / 'bis' / 'user' / 'save'
    if not save_root.is_dir():
        return False
    # imkvdb.arc maps (title, user) to a save folder number; the title id appears in it little-endian
    try:
        data = (base / 'bis' / 'system' / 'save' / '8000000000000000' / '0' / 'imkvdb.arc').read_bytes()
    except OSError:
        return False
    return struct.pack('<Q', TITLE_BASE) in data


def gpus():
    """The display adapters' names from the registry (DriverDesc of the display class). Empty on Linux:
    curveball: there DLSS and FSR do not run (docs/linux.md), so the setup never needs the card there
    (installer/steps.py skips the upscaler download on Linux)."""
    names = []
    try:
        import winreg
        cls = r'SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, cls) as k:
            for i in range(64):
                try:
                    sub = winreg.EnumKey(k, i)
                except OSError:
                    break
                try:
                    with winreg.OpenKey(k, sub) as s:
                        names.append(str(winreg.QueryValueEx(s, 'DriverDesc')[0]))
                except OSError:
                    continue
    except ImportError:
        pass
    return names


def nvidia_rtx(names=None):
    """An NVIDIA RTX GPU: the GPUs DLSS runs on."""
    return any('NVIDIA' in n.upper() and 'RTX' in n.upper() for n in (gpus() if names is None else names))


def fsr_gpu(names=None):
    """An AMD, NVIDIA or Intel GPU: AMD FSR 3.1 runs on every one the game runs on (FSR 4 on the Radeons AMD made it
    for, which AMD's runtime picks itself). Not a basic display adapter or a remote-desktop one."""
    return any(v in n.upper() for n in (gpus() if names is None else names)
               for v in ('AMD', 'RADEON', 'NVIDIA', 'INTEL'))


def avx2():
    """The CPU runs x86-64-v3 code (AVX2): the level the game is compiled for."""
    # curveball: Linux has no IsProcessorFeaturePresent; /proc/cpuinfo lists the CPU's flags instead
    if LINUX:
        try:
            return 'avx2' in Path('/proc/cpuinfo').read_text(encoding='utf-8', errors='replace').lower()
        except OSError:
            return True   # unreadable: assume it runs, like the Windows fallback below
    try:
        return bool(ctypes.windll.kernel32.IsProcessorFeaturePresent(40))   # PF_AVX2_INSTRUCTIONS_AVAILABLE
    except (AttributeError, OSError):
        return True


# curveball: x86-64-v3 is what tools/build.py compiles with (-march=x86-64-v3). AVX2 is necessary but not
# sufficient: the generated and runtime code may also use BMI1, BMI2, FMA, F16C, MOVBE and LZCNT, which a CPU
# can lack while having AVX2 (several Atom and low-power Silvermont/Gracemont parts do). The installer checks
# every flag the level needs and says which one is missing, instead of letting the build fail on an illegal
# instruction (docs/linux.md, "CPU").
V3_FLAGS = ('avx', 'avx2', 'bmi1', 'bmi2', 'f16c', 'fma', 'movbe', 'xsave')
V2_FLAGS = ('sse4_2', 'popcnt')   # the v2 level v3 builds on
ABM_FLAGS = ('abm', 'lzcnt')      # LZCNT: cpuinfo calls it abm (AMD, and Intel since Haswell)


def x86_64_v3_missing():
    """The x86-64-v3 CPU features this machine lacks: [] when it runs them, None when they cannot be read
    (unknown: the caller decides, as the old all-or-nothing checks did). Only Linux is covered: /proc/cpuinfo
    lists the flags, and Windows has no portable CPUID from Python (its setup keeps the AVX2 check below)."""
    flags = None
    if LINUX:
        try:
            text = Path('/proc/cpuinfo').read_text(encoding='utf-8', errors='replace').lower()
        except OSError:
            text = ''
        m = re.search(r'^flags\s*:\s*(\S.*)$', text, re.M)
        if m:
            flags = set(m.group(1).split())
    if flags is None:
        return None
    missing = [f for f in V3_FLAGS + V2_FLAGS if f not in flags]
    if not any(f in flags for f in ABM_FLAGS):
        missing.append('lzcnt')
    return missing


class VkApplicationInfo(ctypes.Structure):
    _fields_ = [('sType', ctypes.c_uint32), ('pNext', ctypes.c_void_p), ('pApplicationName', ctypes.c_char_p),
                ('applicationVersion', ctypes.c_uint32), ('pEngineName', ctypes.c_void_p),
                ('engineVersion', ctypes.c_uint32), ('apiVersion', ctypes.c_uint32)]


class VkInstanceCreateInfo(ctypes.Structure):
    _fields_ = [('sType', ctypes.c_uint32), ('pNext', ctypes.c_void_p), ('flags', ctypes.c_uint32),
                ('pApplicationInfo', ctypes.POINTER(VkApplicationInfo)),
                ('enabledLayerCount', ctypes.c_uint32), ('ppEnabledLayerNames', ctypes.POINTER(ctypes.c_char_p)),
                ('enabledExtensionCount', ctypes.c_uint32),
                ('ppEnabledExtensionNames', ctypes.POINTER(ctypes.c_char_p))]


VK_PROPERTIES_BYTES = 4096   # room for VkPhysicalDeviceProperties: 824 bytes on 64-bit


def vulkan_devices():
    """The GPUs Vulkan exposes on this machine: [{name, vendor, api, type}], [] when the loader works but has
    no device, None when Vulkan cannot start at all (loader missing, instance failed, probe unavailable).

    The walk runs in a subprocess (installer/_vulkan_probe.py): the ctypes loader walk corrupts a driver's
    state on some systems (an NVIDIA driver on Windows killed the process in the garbage collector at exit),
    and a probe that dies after printing its line is already too late to matter. The game needs a real
    device (Vulkan 1.3), so the setup checks one rather than the loader's file (docs/linux.md, "Vulkan")."""
    probe = Path(__file__).resolve().parent / '_vulkan_probe.py'
    try:
        r = subprocess.run([sys.executable, '-I', str(probe)], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    line = (r.stdout or '').strip().splitlines()[-1:] if r.stdout else []
    if r.returncode != 0 or not line:
        return None
    try:
        devices = json.loads(line[0])
    except ValueError:
        return None
    if devices is None:
        return None
    if not isinstance(devices, list):
        return None
    return devices


def vulkan_devices_inprocess():
    """The same walk inside this process (the probe's body; the setup calls the subprocess wrapper)."""



    try:
        lib = ctypes.CDLL('libvulkan.so.1' if LINUX else 'vulkan-1.dll')
    except OSError:
        return None
    lib.vkGetInstanceProcAddr.restype = ctypes.c_void_p
    lib.vkGetInstanceProcAddr.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    get_proc = lib.vkGetInstanceProcAddr
    create = get_proc(None, b'vkCreateInstance')
    if not create:
        return None
    vk_1_3 = (1 << 22) | (3 << 12)
    # The structs as the C ABI lays them out: pointers are 8-byte aligned, so plain uint32 arrays are wrong
    # (a compact one made vkCreateInstance dereference garbage and crash on Windows).
    app = VkApplicationInfo(sType=0, pNext=None, pApplicationName=None, applicationVersion=0,
                            pEngineName=None, engineVersion=0, apiVersion=vk_1_3)
    create_info = VkInstanceCreateInfo(sType=1, pNext=None, flags=0, pApplicationInfo=ctypes.pointer(app),
                                       enabledLayerCount=0, ppEnabledLayerNames=None, enabledExtensionCount=0,
                                       ppEnabledExtensionNames=None)
    instance = ctypes.c_void_p()
    fn = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.POINTER(VkInstanceCreateInfo), ctypes.c_void_p,
                          ctypes.POINTER(ctypes.c_void_p))(create)
    if fn(ctypes.byref(create_info), None, ctypes.byref(instance)) != 0:
        return None
    try:
        enum_devices = get_proc(instance, b'vkEnumeratePhysicalDevices')
        get_props = get_proc(instance, b'vkGetPhysicalDeviceProperties')
        if not enum_devices or not get_props:
            return None
        enum_fn = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32),
                                   ctypes.POINTER(ctypes.c_void_p))(enum_devices)
        count = ctypes.c_uint32(0)
        if enum_fn(instance, ctypes.byref(count), None) != 0 or count.value == 0:
            return []
        devices = (ctypes.c_void_p * count.value)()
        if enum_fn(instance, ctypes.byref(count), devices) != 0:
            return None
        props_fn = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)(get_props)
        out = []
        # The driver fills the whole VkPhysicalDeviceProperties, 824 bytes, of which this reads the first 276. The
        # buffer had 512: each call wrote 312 bytes past it into Python's heap, which is what killed the probe in the
        # garbage collector at exit on an NVIDIA driver (0.1.2 only moved the walk into a process of its own).
        buf = (ctypes.c_uint8 * VK_PROPERTIES_BYTES)()
        nul = bytes([0])
        for dev in devices:
            ctypes.memset(buf, 0, VK_PROPERTIES_BYTES)
            props_fn(dev, buf)
            words = [int.from_bytes(bytes(buf[i * 4:i * 4 + 4]), 'little') for i in range(5)]
            api, _driver, vendor, _devid, devtype = words
            name = bytes(buf[20:276]).split(nul, 1)[0].decode('utf-8', 'replace')
            out.append({'name': name, 'vendor': vendor, 'api': api, 'type': devtype})
        return out
    finally:
        # no vkDestroyInstance: this process is the installer's dependency check and exits a moment later.
        # Destroying the instance through the raw proc address corrupted the NVIDIA loader on Windows and the
        # process died in the garbage collector at exit (faulthandler: "Garbage-collecting"); the instance is
        # tiny and the loader frees it when the process goes away.
        pass


def vulkan():
    """True when a Vulkan device is available (the loader alone is not enough: software rasterizers count,
    the setup warns on them separately)."""
    devices = vulkan_devices()
    if devices is None:
        # Vulkan could not be started at all; the old presence check keeps a strange-but-working setup from
        # being refused by a check that could not run
        if LINUX:
            return any(p.exists() for p in (
                Path('/usr/lib/x86_64-linux-gnu/libvulkan.so.1'),
                Path('/usr/lib64/libvulkan.so.1'),
                Path('/usr/lib/libvulkan.so.1'),
                Path('/lib/x86_64-linux-gnu/libvulkan.so.1'),
            ))
        system = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32'
        return (system / 'vulkan-1.dll').is_file()
    return bool(devices)


VENDOR_NAMES = {0x1002: 'AMD', 0x10DE: 'NVIDIA', 0x8086: 'Intel'}
DEVKIND = {1: 'integrated', 2: 'discrete', 3: 'virtual', 4: 'software (CPU)'}


def vulkan_problem():
    """Why this machine cannot run the game's Vulkan, or None when it can: (short, hint). A software-only
    rasterizer is a warning, not a refusal (the game runs, far below a playable frame rate)."""
    devices = vulkan_devices()
    if devices is None:
        return ('Vulkan could not be started',
                'Install the Vulkan loader and a driver: Debian/Ubuntu: sudo apt install libvulkan1 '
                'mesa-vulkan-drivers (AMD/Intel) or the NVIDIA driver (which brings its own Vulkan); Fedora: '
                'sudo dnf install vulkan-loader mesa-vulkan-drivers; Arch: sudo pacman -S vulkan-icd-loader '
                'vulkan-mesa-layers (AMD/Intel) or nvidia-utils (NVIDIA). Then reboot.')
    real = [d for d in devices if d['type'] != 4]
    best = real or devices
    ok_api = [d for d in best if d['api'] >= (1 << 22) | (3 << 12)]
    if not ok_api:
        names = ', '.join(f'{d["name"]} (Vulkan {d["api"] >> 22}.{(d["api"] >> 12) & 0x3FF})' for d in best)
        return (f'the graphics devices expose an older Vulkan than the 1.3 the port needs: {names}',
                'Update the graphics driver (and Mesa, on AMD/Intel): the port needs Vulkan 1.3.')
    if not real and devices:
        names = ', '.join(d['name'] for d in devices)
        return (f'only a software Vulkan device is available: {names}',
                'A CPU rasterizer runs the game, but far below 60 fps. Install a driver for the graphics card, '
                'or continue anyway if this machine has no GPU.')
    return None


CLANG_MIN = 18   # runtime/core/simd_fp.h, in every generated file: __builtin_elementwise_sqrt and _fma


def clang():
    """The clang the Linux build uses: (program, major version). The one named clang when it is new enough, else the
    newest clang-<n> that is; (None, the version found) when there is none, (None, None) without any clang. The setup
    took any clang: with Ubuntu 22.04's (14) it extracted 37 GB and then failed on the first game file."""
    found = None
    for name in ['clang'] + [f'clang-{n}' for n in range(40, CLANG_MIN - 1, -1)]:
        path = shutil.which(name)
        if not path:
            continue
        try:
            out = subprocess.run([path, '--version'], capture_output=True, text=True, timeout=30).stdout
        except (OSError, subprocess.SubprocessError):
            continue
        m = re.search(r'clang version (\d+)', out)
        if m and int(m.group(1)) >= CLANG_MIN:
            return path, int(m.group(1))
        if m and found is None:
            found = int(m.group(1))
    return None, found


def kernel_version():
    """The running kernel as (major, minor), or None when it cannot be read (curveball: Linux). The write
    watch (userfaultfd PAGEMAP_SCAN) the port needs to play came in 6.7 (docs/linux.md)."""
    if not LINUX:
        return None
    try:
        m = re.match(r'(\d+)\.(\d+)', os.uname().release)
    except (AttributeError, OSError):
        return None
    return (int(m.group(1)), int(m.group(2))) if m else None


def glibc_version():
    """The running glibc's version string ('2.35'), or None (curveball: Linux; the prebuilt runtime library
    needs 2.35+, docs/linux.md)."""
    if not LINUX:
        return None
    try:
        lib = ctypes.CDLL('libc.so.6')
        lib.gnu_get_libc_version.restype = ctypes.c_char_p
        v = lib.gnu_get_libc_version()
        return v.decode('ascii', 'replace') if v else None
    except (OSError, AttributeError):
        return None


def free_bytes(path):
    """Free space on the disk that holds path (or its nearest existing parent)."""
    p = Path(path)
    while not p.exists() and p.parent != p:
        p = p.parent
    try:
        return shutil.disk_usage(p).free
    except OSError:
        return 0


def default_dest():
    """The suggested install folder: Games\\MLB The Show 26 on the fixed disk with the most free space."""
    # curveball: Linux has no drive letters; walk /proc/mounts and suggest the roomiest real filesystem's
    # Games folder. / is no place to install (writing there needs root); the home folder takes its place,
    # and ~/Games when nothing qualifies.
    if LINUX:
        best, best_free = None, -1
        try:
            lines = Path('/proc/mounts').read_text(encoding='utf-8', errors='replace').splitlines()
        except OSError:
            lines = []
        seen = set()
        for line in lines:
            parts = line.split()
            if len(parts) < 3:
                continue
            mnt, fstype = parts[1], parts[2]
            if fstype in ('proc', 'sysfs', 'tmpfs', 'devtmpfs', 'devpts', 'cgroup', 'cgroup2', 'pstore',
                          'debugfs', 'tracefs', 'ramfs', 'securityfs', 'binfmt_misc', 'overlay', 'squashfs'):
                continue
            if not mnt.startswith('/') or mnt in seen:
                continue
            seen.add(mnt)
            free = free_bytes(Path(mnt))
            if free > best_free:
                best, best_free = Path(mnt), free
        home = Path.home()
        return ((best if best is not None and str(best) != '/' else home) / 'Games' / 'MLB The Show 26')
    best, best_free = None, -1
    for letter in 'CDEFGHIJKLMNOPQRSTUVWXYZ':
        root = Path(f'{letter}:\\')
        try:
            if ctypes.windll.kernel32.GetDriveTypeW(str(root)) != 3:   # DRIVE_FIXED
                continue
        except (AttributeError, OSError):
            if letter != 'C':
                continue
        free = free_bytes(root)
        if free > best_free:
            best, best_free = root, free
    return (best or Path('C:\\')) / 'Games' / 'MLB The Show 26'
