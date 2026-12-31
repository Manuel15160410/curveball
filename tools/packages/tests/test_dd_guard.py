"""Curveball: the copies of the Diamond Dynasty team, the player's tool, and turning Diamond Dynasty off
(dd_guard.py, dd_tool.py). No game files needed."""
import contextlib
import io
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_packages import make_game  # noqa: E402

import dd_cosmetics  # noqa: E402
import dd_guard  # noqa: E402
import dd_tool  # noqa: E402
import ddbridge  # noqa: E402


def team(stubs):
    return {'version': 1, 'starting_stubs': stubs, 'team': {'location': 'Caracas', 'name': 'Leones'}}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.game = make_game(Path(tmp.name) / 'install')
        self.romfs = self.game / 'game' / 'romfs'
        self.data = self.game / 'profile' / 'offline-packages'
        self.data.mkdir(parents=True, exist_ok=True)
        self.state = self.data / dd_guard.STATE
        self.log = []

    def save(self, stubs):
        self.state.write_text(json.dumps(team(stubs)), encoding='utf-8')

    def stubs(self):
        return json.loads(self.state.read_text(encoding='utf-8'))['starting_stubs']

    def day(self, n, stubs):
        self.save(stubs)
        return dd_guard.backup(self.data, time.struct_time((2026, 12, n, 12, 0, 0, 0, 0, 0)))


class Copies(Base):
    def test_no_team_no_copy(self):
        self.assertIsNone(dd_guard.backup(self.data))
        dd_guard.protect(self.data, self.log.append)
        self.assertEqual((dd_guard.copies(self.data), self.log), ([], []))

    def test_same_team_is_copied_once(self):
        self.save(1)
        first = dd_guard.backup(self.data)
        self.assertEqual(dd_guard.backup(self.data), first)
        self.assertEqual(len(dd_guard.copies(self.data)), 1)

    def test_two_teams_of_one_second_are_both_kept(self):
        now = time.localtime()
        for stubs in (1, 2):
            self.save(stubs)
            dd_guard.backup(self.data, now)
        self.assertEqual(len(dd_guard.copies(self.data)), 2)

    def test_many_starts_in_one_day_leave_the_days_before(self):
        for n in range(1, 21):
            self.day(n, n)
        for i in range(12):
            self.save(100 + i)
            dd_guard.backup(self.data, time.struct_time((2026, 12, 21, 13, i, 0, 0, 0, 0)))
        have = dd_guard.copies(self.data)
        self.assertEqual(sum('20261221' in p.name for p in have), dd_guard.NEWEST)
        self.assertEqual(len({p.name[9:17] for p in have}), dd_guard.DAYS)

    def test_other_files_in_the_folder_stay(self):
        self.save(1)
        dd_guard.backup(self.data)
        own = self.data / dd_guard.FOLDER / 'mi equipo.json'
        own.write_text('x')
        for n in range(1, 25):
            self.day(n, n + 1)
        self.assertTrue(own.exists())


class Damaged(Base):
    def test_newest_good_copy_comes_back(self):
        self.day(1, 10)
        self.day(2, 20)
        newest = self.day(3, 30)
        newest.write_bytes(b'\0' * 50)
        for broken in (b'', b'\0' * 200, b'{"version": 1, "tea', b'\xff\xfe', b'[]'):
            self.state.write_bytes(broken)
            dd_guard.protect(self.data, self.log.append)
            self.assertEqual(self.stubs(), 20)
        aside = list(self.data.glob('dd-state.damaged-*.json'))
        self.assertEqual(len(aside), 5)
        self.assertIn('put back', self.log[-1])

    def test_without_a_copy_the_file_is_left_alone(self):
        self.state.write_bytes(b'{"version"')
        dd_guard.protect(self.data, self.log.append)
        self.assertEqual(self.state.read_bytes(), b'{"version"')
        self.assertIn('left as it is', self.log[-1])


class Off(Base):
    def test_game_files_are_as_before(self):
        catalog = self.romfs / 'FRONTEND' / 'RTTS' / 'INVENTORYDATA.XML'
        raw = catalog.read_bytes()
        logos = self.romfs / 'CROSS' / 'DEFAULTLOGO' / 'DD_DEFAULTLOGO.BIN'
        logos.parent.mkdir(parents=True)
        logos.write_bytes(b'mine')
        logos.with_name(logos.name + '.dd-orig').write_bytes(b'stock')
        with mock.patch.object(dd_cosmetics, 'catalog_lines', return_value=['\t\t<item id="860001"/>']):
            dd_cosmetics.install_catalog(self.romfs, self.log.append)
        self.assertNotEqual(catalog.read_bytes(), raw)
        self.assertEqual(len(dd_guard.undo(self.romfs, self.log.append)), 2)
        self.assertEqual((catalog.read_bytes(), logos.read_bytes()), (raw, b'stock'))
        self.assertEqual(dd_guard.undo(self.romfs, self.log.append), [])

    def test_never_used_nothing_is_written(self):
        before = {p: p.stat().st_mtime_ns for p in self.romfs.rglob('*')}
        ddbridge.init(self.romfs, self.data)
        self.assertEqual({p: p.stat().st_mtime_ns for p in self.romfs.rglob('*')}, before)
        self.assertFalse((self.game / 'profile' / 'cache').exists())


class FirstStart(Base):
    """The runtime makes profile/cache/0 only after this server is up."""
    def start(self, *lines):
        (self.game / 'mlb.cfg').write_text('\n'.join(('MLB_DIAMOND_DYNASTY=1', *lines)), encoding='utf-8')
        ddbridge.init(self.romfs, self.data)
        return (self.game / 'profile' / 'cache' / '0').is_dir()

    def test_the_cache_folder_is_made(self):
        self.assertTrue(self.start())

    def test_not_with_the_cache_storage_off(self):
        self.assertFalse(self.start('MLB_CACHE_STORAGE=0'))


class Tool(Base):
    def run_tool(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = dd_tool.main(['--game', str(self.game), *args])
        return code, out.getvalue() + err.getvalue()

    def test_back_to_a_copy_and_forward_again(self):
        self.day(1, 10)
        self.day(2, 20)
        self.save(30)
        code, said = self.run_tool('restaurar', '2')
        self.assertEqual((code, self.stubs()), (0, 10), said)
        self.assertIn('01/12/2026', said)
        self.run_tool('restaurar', '1')         # what was there before is the newest copy
        self.assertEqual(self.stubs(), 30)

    def test_the_oldest_copy_survives_its_own_restore(self):
        for n in range(1, dd_guard.DAYS + 1):
            self.day(n, n)
        self.save(99)
        self.assertEqual(self.run_tool('restaurar', str(len(dd_guard.copies(self.data))))[0], 0)
        self.assertEqual(self.stubs(), 1)

    def test_wrong_number(self):
        self.day(1, 10)
        for n in ((), ('0',), ('2',)):
            self.assertEqual(self.run_tool('restaurar', *n)[0], 1)
        self.assertEqual(self.stubs(), 10)

    def test_not_while_the_game_runs(self):
        self.day(1, 10)
        self.save(20)
        with mock.patch.object(dd_tool, 'running', return_value=True):
            self.assertEqual(self.run_tool('restaurar', '1')[0], 1)
        self.assertEqual(self.stubs(), 20)

    def test_status(self):
        self.assertIn('todavía no hay ninguno', self.run_tool('estado')[1])
        self.save(1234)
        self.assertIn('Caracas Leones, 1.234 Stubs', self.run_tool('estado')[1])
        self.state.write_bytes(b'')
        self.assertIn('DAÑADO', self.run_tool('estado')[1])

    def test_pictures_left_to_download(self):
        art = self.game / 'content' / 'card-art'
        art.mkdir(parents=True)
        self.assertEqual(dd_tool.missing_pictures(art.parent), 0)
        (art / 'manifest.json').write_text('{"totals": {"pending": 30, "failed": 2}}')
        self.assertEqual(dd_tool.missing_pictures(art.parent), 32)


if __name__ == '__main__':
    unittest.main()
