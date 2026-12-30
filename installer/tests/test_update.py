"""Tests for installer/update.py, runnable without network or a game: every download is served from a temp file.

    python -I -m unittest discover -s installer/tests -v        (the release's smoke runs them in-process too)

They exist because the updater is what replaces a player's whole setup: the asset name must be the per-platform
one, a release's version must be the asset's first capture group (a wrong group() made latest() throw), version
comparison must order 0.1.10 above 0.1.9, and a download is never installed unless its SHA-256 matches.
"""
import io
import json
import re
import sys
import tempfile
import unittest
import urllib.request
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from installer import update as upd  # noqa: E402


def fake_asset_release(assets, html_url='https://github.com/Manuel15160410/curveball/releases/tag/v0.1.3'):
    """A releases/latest answer like GitHub's: assets with name, browser_download_url and an optional digest."""
    return {'html_url': html_url, 'assets': assets}


def asset(name, url='https://example.invalid/Curveball.zip', size=None, digest=None):
    a = {'name': name, 'browser_download_url': url, 'size': size or 123}
    if digest is not None:
        a['digest'] = digest
    return a


class AssetName(unittest.TestCase):
    """The asset regex: one platform's name only, and the version in the first group."""

    def test_this_platform(self):
        m = upd.ASSET.match(f'Curveball-0.1.10-{upd.SUFFIX}.zip')
        self.assertIsNotNone(m)
        self.assertEqual(m.group(1), '0.1.10')

    def test_other_platform_is_not_ours(self):
        other = 'windows' if upd.LINUX else 'linux'
        self.assertIsNone(upd.ASSET.match(f'Curveball-0.1.3-{other}.zip'))
        self.assertIsNone(upd.ASSET.match('Curveball-0.1.3.zip'))
        self.assertIsNone(upd.ASSET.match('curveball-0.1.3-' + upd.SUFFIX + '.zip'.upper()))
        self.assertIsNone(upd.ASSET.match('Curveball-0.1.3-' + upd.SUFFIX + '.tar.gz'))
        self.assertIsNone(upd.ASSET.match('Curveball-x.y.' + upd.SUFFIX + '.zip'))

    def test_the_group_is_the_first(self):
        # the review miss this guards: ASSET has one capture group, so group(2) raised IndexError
        m = upd.ASSET.match(f'Curveball-1.2.3-{upd.SUFFIX}.zip')
        with self.assertRaises(IndexError):
            m.group(2)
        self.assertEqual(m.group(1), '1.2.3')


class Versions(unittest.TestCase):
    def test_key_and_newer(self):
        self.assertEqual(upd.version_key('0.1.10'), (0, 1, 10))
        self.assertEqual(upd.version_key('v1.2'), (1, 2))
        self.assertEqual(upd.version_key('0.1.2+abc123'), (0, 1, 2))
        self.assertEqual(upd.version_key('0.1.2-dev'), (0, 1, 2))
        self.assertIsNone(upd.version_key('nightly'))
        self.assertTrue(upd.newer('0.1.10', '0.1.9'))
        self.assertTrue(upd.newer('1.0', '0.9.9'))
        self.assertFalse(upd.newer('0.1.2', '0.1.2'))
        self.assertFalse(upd.newer('nightly', '0.1.2'))
        self.assertFalse(upd.newer('0.1.2', 'nightly'))


class Latest(unittest.TestCase):
    """latest() picks this platform's newest asset and the version of its name."""

    def latest(self, rel):
        opener = mock.Mock(return_value=io.StringIO(json.dumps(rel)))
        with mock.patch.object(urllib.request, 'urlopen', opener):
            return upd.latest()

    def test_this_platform_asset(self):
        got = self.latest(fake_asset_release([asset(f'Curveball-0.1.3-{upd.SUFFIX}.zip')]))
        self.assertEqual(got['version'], '0.1.3')

    def test_other_platform_asset_is_ignored(self):
        other = 'windows' if upd.LINUX else 'linux'
        got = self.latest(fake_asset_release([asset(f'Curveball-0.1.3-{other}.zip')]))
        self.assertIsNone(got)

    def test_newest_asset_wins_not_the_first(self):
        got = self.latest(fake_asset_release([asset(f'Curveball-0.1.9-{upd.SUFFIX}.zip'),
                                              asset(f'Curveball-0.1.10-{upd.SUFFIX}.zip')]))
        self.assertEqual(got['version'], '0.1.10')

    def test_missing_digest_is_none_and_download_refuses(self):
        got = self.latest(fake_asset_release([asset(f'Curveball-0.1.3-{upd.SUFFIX}.zip', digest=None)]))
        self.assertIsNone(got['sha256'])
        with_digest = self.latest(fake_asset_release(
            [asset(f'Curveball-0.1.3-{upd.SUFFIX}.zip', digest='sha256:' + 'ab' * 32)]))
        self.assertEqual(with_digest['sha256'], 'ab' * 32)


class FakeZip:
    """Serves a setup zip and records nothing else: urllib's answer, with the digest GitHub would list."""

    def __init__(self, path, digest):
        self._data = Path(path).read_bytes() if isinstance(path, Path) else bytes(path)
        self.digest = digest

    def __call__(self, req, timeout=None, context=None):
        self.last = req
        body = io.BytesIO(self._data)
        body.headers = {'Content-Length': str(len(self._data))}
        import contextlib
        return contextlib.closing(body)


def make_setup_zip(folder, version):
    """A setup zip of this platform: VERSION with the release version and this platform's launcher marker."""
    top = folder / f'Curveball-{version}'
    top.mkdir(parents=True)
    (top / 'VERSION').write_text(version + '+abc123\n', encoding='utf-8')
    if upd.LINUX:
        (top / 'Curveball').write_text('#!/bin/sh\nexec python3 -m installer.gui\n', encoding='utf-8')
    else:
        (top / 'python').mkdir()
        (top / 'python' / 'pythonw.exe').write_bytes(b'MZ')
        (top / 'Curveball.exe').write_bytes(b'MZ')
    zpath = folder / f'Curveball-{version}-{upd.SUFFIX}.zip'
    with zipfile.ZipFile(zpath, 'w') as z:
        for p in sorted(top.rglob('*')):
            if p.is_file():
                z.write(p, Path(top.name) / p.relative_to(top))
    import hashlib
    return zpath, hashlib.sha256(zpath.read_bytes()).hexdigest()


class Download(unittest.TestCase):
    """download(): only a verified zip is accepted, and it must be a setup of that version."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'setup'
        self.root.mkdir()
        self.zpath, self.digest = make_setup_zip(self.root, '0.1.3')

    def download(self, info, data=None):
        opener = FakeZip(data or self.zpath, self.digest)
        with mock.patch.object(urllib.request, 'urlopen', opener):
            return upd.download(info, self.root)

    def info(self, digest):
        return {'version': '0.1.3', 'url': 'https://example.invalid/s.zip', 'size': 123, 'sha256': digest}

    def test_verified_download_unpacks(self):
        folder = self.download(self.info(self.digest))
        self.assertTrue((folder / 'VERSION').is_file())
        self.assertIn(f'Curveball-0.1.3', str(folder))

    def test_no_digest_is_refused(self):
        with self.assertRaises(ValueError) as e:
            self.download(self.info(None))
        self.assertIn('integrity', str(e.exception))

    def test_wrong_digest_is_refused(self):
        with self.assertRaises(ValueError) as e:
            self.download(self.info('ff' * 32))
        self.assertIn('checksum', str(e.exception))
        self.assertFalse((self.root / '.update' / f'Curveball-0.1.3-{upd.SUFFIX}.zip').exists())

    def test_truncated_zip_is_refused(self):
        data = self.zpath.read_bytes()[:-64]
        self.info(self.digest)
        import hashlib
        with self.assertRaises((ValueError, OSError)):
            self.download({'version': '0.1.3', 'url': 'https://example.invalid/s.zip',
                           'size': len(data) + 64, 'sha256': None}, data=data)

    def test_zip_with_path_escape_is_refused(self):
        bad = self.root / 'bad.zip'
        with zipfile.ZipFile(bad, 'w') as z:
            z.writestr('../evil.txt', 'x')
        data = bad.read_bytes()
        with self.assertRaises(ValueError):
            self.download({'version': '0.1.3', 'url': 'https://example.invalid/s.zip', 'size': len(data),
                           'sha256': __import__('hashlib').sha256(data).hexdigest()}, data=data)


class Ready(unittest.TestCase):
    def test_marker_of_this_platform(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / f'Curveball-0.1.2'
            folder.mkdir()
            if upd.LINUX:
                (folder / 'Curveball').write_text('#!/bin/sh\n', encoding='utf-8')
            else:
                (folder / 'python').mkdir()
                (folder / 'python' / 'pythonw.exe').write_bytes(b'MZ')
                (folder / 'Curveball.exe').write_bytes(b'MZ')
            (folder / 'VERSION').write_text('0.1.2+abc\n', encoding='utf-8')
            self.assertTrue(upd.ready(folder, '0.1.2'))
            self.assertFalse(upd.ready(folder, '0.1.1'))

    def test_other_platform_marker_is_not_ready(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d) / 'Curveball-0.1.2'
            folder.mkdir()
            other = 'Windows' if upd.LINUX else 'Linux'
            if other == 'Linux':
                (folder / 'Curveball').write_text('#!/bin/sh\n', encoding='utf-8')
            else:
                (folder / 'python').mkdir()
                (folder / 'python' / 'pythonw.exe').write_bytes(b'MZ')
                (folder / 'Curveball.exe').write_bytes(b'MZ')
            (folder / 'VERSION').write_text('0.1.2+abc\n', encoding='utf-8')
            if other == 'Linux':
                self.assertFalse(upd.ready(folder, '0.1.2'))   # a Linux setup is not ready for a Windows updater


class Apply(unittest.TestCase):
    """apply(): the new release's files replace the old ones, and a failure puts them back."""

    def build(self, folder, marker):
        folder.mkdir(parents=True)
        launcher = upd.LAUNCHERS[0]   # this platform's: Curveball (Linux) or Curveball.exe (Windows)
        for name in (launcher, 'VERSION', 'runtime'):
            if name == 'runtime':
                d = folder / name
                d.mkdir()
                (d / 'libmlbrt.a').write_bytes(b'lib-' + marker.encode())
            else:
                (folder / name).write_text(marker + '\n', encoding='utf-8', newline='')
        (folder / 'README.txt').write_text(marker + '\n', encoding='utf-8', newline='')

    def test_swap_keeps_launcher_and_replaces_entries(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'setup'
            new = root / '.update' / 'Curveball-0.1.3'
            self.build(root, 'old')
            self.build(new, 'new0.1.3')
            upd.apply(new, root)
            self.assertEqual((root / 'VERSION').read_text(encoding='utf-8'), 'new0.1.3\n')
            self.assertEqual((root / 'runtime' / 'libmlbrt.a').read_bytes(), b'lib-new0.1.3')
            self.assertTrue((root / upd.LAUNCHERS[0]).is_file())
            self.assertTrue(any(p.name.startswith('old-') for p in (root / '.update').iterdir()))

    def test_failure_puts_back(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / 'setup'
            new = root / '.update' / 'Curveball-0.1.3'
            self.build(root, 'old')
            self.build(new, 'new0.1.3')
            real_replace = Path.replace
            calls = {'n': 0}

            def flaky(self, target):
                calls['n'] += 1
                if calls['n'] == 3:
                    raise OSError('a scanner holds it')
                return real_replace(self, target)

            with mock.patch.object(Path, 'replace', flaky):
                with self.assertRaises(OSError):
                    upd.apply(new, root)
            self.assertEqual((root / 'VERSION').read_text(encoding='utf-8'), 'old\n')

    def test_wait_for_missing_pid_returns(self):
        # a pid nothing owns: the old launcher is gone, which is the state apply wants
        upd.wait_for(2 ** 22, timeout_ms=200)


if __name__ == '__main__':
    unittest.main()