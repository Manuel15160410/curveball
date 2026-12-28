"""Tests for the audit's installer/detect.py checks: the x86-64-v3 CPU flags and the Vulkan device logic.

    python -I -m unittest discover -s installer/tests -v

The CPU check parses /proc/cpuinfo, so the flags are fed in; the Vulkan problem logic runs on synthetic device
lists (the real loader check is an integration test that runs where a loader exists and never raises).
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from installer import detect  # noqa: E402

CPUINFO_OK = ('processor\t: 0\n'
              'flags\t\t: fpu vme de pse tsc msr pae mce cx8 apic sep sse sse2 ssse3 sse4_1 sse4_2 popcnt '
              'avx avx2 bmi1 bmi2 f16c fma movbe abm xsave osxsave\n')
CPUINFO_NO_AVX2 = ('processor\t: 0\n'
                   'flags\t\t: fpu vme sse sse2 ssse3 sse4_1 sse4_2 popcnt abm xsave\n')
CPUINFO_AVX2_NO_BMI = ('processor\t: 0\n'
                       'flags\t\t: fpu sse sse2 ssse3 sse4_1 sse4_2 popcnt avx avx2 movbe xsave\n')
VK_1_3 = (1 << 22) | (3 << 12)
VK_1_1 = (1 << 22) | (1 << 12)
DISCRETE = {'name': 'NVIDIA GeForce RTX 3060 Ti', 'vendor': 0x10DE, 'api': VK_1_3, 'type': 2}
INTEGRATED = {'name': 'AMD Radeon Graphics', 'vendor': 0x1002, 'api': VK_1_3, 'type': 1}
SOFTWARE = {'name': 'llvmpipe (LLVM 19.1.7, 256 bits)', 'vendor': 0x1002, 'api': VK_1_3, 'type': 4}


class CpuLevel(unittest.TestCase):
    """x86_64_v3_missing(): every v3 flag is checked, the missing ones are named (Linux only: /proc/cpuinfo)."""

    def missing(self, cpuinfo_text):
        if not detect.LINUX:
            self.skipTest('the /proc/cpuinfo check is Linux-only')
        with mock.patch.object(Path, 'read_text', return_value=cpuinfo_text):
            return detect.x86_64_v3_missing()

    def test_complete_cpu_passes(self):
        self.assertEqual(self.missing(CPUINFO_OK), [])

    def test_no_avx2_reports_it(self):
        missing = self.missing(CPUINFO_NO_AVX2)
        self.assertIn('avx2', missing)

    def test_avx2_without_bmi12_f16c_fma_is_reported(self):
        # a CPU with AVX2 that still cannot run -march=x86-64-v3 code (low-power Silvermont/Gracemont parts)
        missing = self.missing(CPUINFO_AVX2_NO_BMI)
        for f in ('bmi1', 'bmi2', 'f16c', 'fma'):
            self.assertIn(f, missing)

    def test_lzcnt_alias(self):
        base = ('flags\t\t: fpu sse sse2 ssse3 sse4_1 sse4_2 popcnt avx avx2 bmi1 bmi2 f16c fma movbe xsave\n')
        self.assertIn('lzcnt', self.missing(base))
        with_abm = base.replace('xsave', 'abm xsave')
        self.assertNotIn('lzcnt', self.missing(with_abm))

    def test_unreadable_is_unknown(self):
        if not detect.LINUX:
            self.skipTest('the /proc/cpuinfo check is Linux-only')
        with mock.patch.object(Path, 'read_text', side_effect=OSError('gone')):
            self.assertIsNone(detect.x86_64_v3_missing())


class VulkanProblem(unittest.TestCase):
    """vulkan_problem(): the message says what is missing, and a software-only device is a warning-level fact."""

    def problem(self, devices):
        with mock.patch.object(detect, 'vulkan_devices', return_value=devices):
            return detect.vulkan_problem()

    def test_no_loader(self):
        p = self.problem(None)
        self.assertIn('could not', p[0])
        self.assertIn('apt install', p[1])

    def test_no_devices(self):
        p = self.problem([])
        self.assertIn('older', p[0])   # nothing to run on: the API check fails first and names the devices

    def test_old_api(self):
        old = dict(DISCRETE, api=VK_1_1)
        p = self.problem([old])
        self.assertIn('older Vulkan', p[0])
        self.assertIn('1.3', p[1])

    def test_software_only_is_a_warning_not_a_refusal(self):
        p = self.problem([SOFTWARE])
        self.assertIn('software', p[0])
        self.assertIn('60 fps', p[1])

    def test_discrete_ok(self):
        self.assertIsNone(self.problem([DISCRETE]))
        self.assertIsNone(self.problem([DISCRETE, SOFTWARE]))   # a real one wins over the fallback

    def test_integrated_ok(self):
        self.assertIsNone(self.problem([INTEGRATED]))


class Clang(unittest.TestCase):
    """clang(): new enough, or a clang-<n> beside an old one, or a version to name in the message."""

    def pick(self, have):
        run = mock.Mock(side_effect=lambda cmd, **k: mock.Mock(stdout=f'Ubuntu clang version {have[cmd[0]]}.1.0\n'))
        with mock.patch.object(detect.shutil, 'which', side_effect=lambda n: n if n in have else None), \
                mock.patch.object(detect.subprocess, 'run', run):
            return detect.clang()

    def test_new_enough(self):
        self.assertEqual(self.pick({'clang': 18}), ('clang', 18))

    def test_newer_one_beside_an_old_one(self):
        self.assertEqual(self.pick({'clang': 14, 'clang-18': 18, 'clang-20': 20}), ('clang-20', 20))

    def test_too_old(self):
        self.assertEqual(self.pick({'clang': 14}), (None, 14))

    def test_none(self):
        self.assertEqual(self.pick({}), (None, None))


class VulkanDevices(unittest.TestCase):
    """vulkan_devices() must never raise, whatever the machine has."""

    def test_returns_list_or_none(self):
        try:
            got = detect.vulkan_devices()
        except Exception as e:   # noqa: BLE001
            self.fail(f'vulkan_devices() raised: {e}')
        self.assertTrue(got is None or isinstance(got, list))

    def test_the_driver_gets_room_for_its_whole_answer(self):
        """vkGetPhysicalDeviceProperties writes 824 bytes (sizeof(VkPhysicalDeviceProperties), 64-bit). With a buffer of
        512 it wrote over Python's heap. A made-up loader stands in for the driver and fills all it may."""
        import ctypes as C
        create = C.CFUNCTYPE(C.c_int32, C.c_void_p, C.c_void_p, C.POINTER(C.c_void_p))(
            lambda ci, al, out: out.__setitem__(0, 1) or 0)
        devices = C.CFUNCTYPE(C.c_int32, C.c_void_p, C.POINTER(C.c_uint32), C.POINTER(C.c_void_p))(
            lambda inst, n, out: n.__setitem__(0, 1) or (out.__setitem__(0, 7) if out else None) or 0)
        room = []

        def fill(dev, p):
            room.append(detect.VK_PROPERTIES_BYTES)
            if room[-1] >= 824:   # never the overrun itself
                C.memset(p, 0x41, 824)
        props = C.CFUNCTYPE(None, C.c_void_p, C.c_void_p)(fill)
        table = {b'vkCreateInstance': create, b'vkEnumeratePhysicalDevices': devices, b'vkGetPhysicalDeviceProperties': props}
        proc = mock.Mock(side_effect=lambda inst, name: C.cast(table[name], C.c_void_p).value)
        with mock.patch.object(detect.ctypes, 'CDLL', return_value=mock.Mock(vkGetInstanceProcAddr=proc)):
            got = detect.vulkan_devices_inprocess()
        self.assertEqual(len(got), 1)
        self.assertGreaterEqual(room[0], 824)


if __name__ == '__main__':
    unittest.main()