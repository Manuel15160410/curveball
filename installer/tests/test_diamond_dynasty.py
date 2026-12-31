"""Curveball: the setup's Diamond Dynasty step (installer/steps.py) with the tools it runs played by the test."""
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from installer import steps  # noqa: E402
from installer.steps import DiamondDynasty, InstallError, Packages  # noqa: E402


class Setup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dest = Path(tmp.name)
        (self.dest / 'packages').mkdir()
        (self.dest / 'packages' / 'ddbridge.py').write_text('')
        self.ran, self.warned, self.fails = [], [], ()
        patch = mock.patch.object(steps, 'LINUX', False)
        patch.start()
        self.addCleanup(patch.stop)

    def ctx(self, installed=False, **options):
        def run_tool(step, cmd, on_line=None):
            name = next(Path(str(c)).name for c in cmd if str(c).endswith('.py'))
            self.ran.append(name)
            if name in self.fails:
                raise InstallError('no connection')
            if on_line:
                on = '=1' in self.cfg()
                on_line('the server works: ' + ('Diamond Dynasty with 5 cards' if on else 'no Diamond Dynasty'))

        rep = types.SimpleNamespace(progress=lambda *a, **k: None, log=lambda *a: None, warning=self.warned.append)
        return types.SimpleNamespace(
            options=types.SimpleNamespace(**options), dest=self.dest, game=self.dest / 'game', reporter=rep,
            state={'steps': {'diamond_dynasty': {'installed': installed}}}, run_tool=run_tool,
            layout=types.SimpleNamespace(dev=True, python=Path('python'), tools=Path('tools'), release='x'))

    def cfg(self):
        path = self.dest / 'mlb.cfg'
        return next((line for line in path.read_text(encoding='utf-8').splitlines()
                     if line.startswith('MLB_DIAMOND_DYNASTY')), '') if path.exists() else ''

    def test_added(self):
        ctx = self.ctx(diamond_dynasty=True)
        self.assertTrue(Packages.wanted(ctx))
        self.assertEqual(DiamondDynasty().run(ctx), {'installed': True})
        self.assertEqual((self.cfg(), self.warned), ('MLB_DIAMOND_DYNASTY=1', []))

    def test_without_a_connection_it_still_goes_on(self):
        self.fails = ('card_import26.py', 'get_pillow.py', 'fetch_cosmetics.py')
        self.assertEqual(DiamondDynasty().run(self.ctx(diamond_dynasty=True)), {'installed': True})
        self.assertNotIn('card_art26.py', self.ran)
        self.assertEqual((self.cfg(), len(self.warned)), ('MLB_DIAMOND_DYNASTY=1', 1))

    def test_update_with_it_off_in_the_menu(self):
        (self.dest / 'mlb.cfg').write_text('MLB_DIAMOND_DYNASTY=0\n', encoding='utf-8')
        self.assertEqual(DiamondDynasty().run(self.ctx(installed=True)), {'installed': True})
        self.assertEqual(self.cfg(), 'MLB_DIAMOND_DYNASTY=0')

    def test_removed(self):
        (self.dest / 'mlb.cfg').write_text('MLB_DIAMOND_DYNASTY=1\n', encoding='utf-8')
        for flag in ('no_diamond_dynasty', 'no_packages'):
            self.ran.clear()
            self.assertEqual(DiamondDynasty().run(self.ctx(installed=True, **{flag: True})), {'installed': False})
            self.assertEqual((self.ran, self.cfg()), (['dd_tool.py'], ''))

    def test_linux_leaves_it_out(self):
        (self.dest / 'mlb.cfg').write_text('MLB_DIAMOND_DYNASTY=1\n', encoding='utf-8')
        ctx = self.ctx(installed=True, diamond_dynasty=True)
        with mock.patch.object(steps, 'LINUX', True):
            self.assertFalse(DiamondDynasty.wanted(ctx) or Packages.wanted(ctx) or DiamondDynasty().applies(ctx))


if __name__ == '__main__':
    unittest.main()
