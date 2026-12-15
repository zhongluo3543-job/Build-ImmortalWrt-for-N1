from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = spec_from_file_location('build_log', ROOT / 'scripts/build.py')
build = module_from_spec(spec)
spec.loader.exec_module(build)


class BuildTests(unittest.TestCase):
    def test_no_echo_false_positive(self):
        self.assertIsNone(build.ERROR.search('gcc foo.c; echo "ERROR: module missing"; exit 1; fi'))
        self.assertIsNotNone(build.ERROR.search('ERROR: unable to select packages:'))
        self.assertIsNotNone(build.STAGE.search(' make[2] -C package/feeds/packages/wget compile'))

    def test_exit_status_and_full_log(self):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / 'build.log'
            command = [sys.executable, '-c', 'print("hidden gcc line"); print("ERROR: actual failure"); raise SystemExit(7)']
            with contextlib.redirect_stdout(io.StringIO()):
                status = build.stream_build(command, directory, log)
            self.assertEqual(status, 7)
            self.assertIn('hidden gcc line', log.read_text())

    def test_sources_locked(self):
        data = json.loads((ROOT / 'scripts/sources.json').read_text())
        for item in data['sources'].values():
            self.assertRegex(item['ref'], r'^[0-9a-f]{40}$')
        self.assertEqual(data['sources']['packages']['url'], 'https://github.com/immortalwrt/packages.git')
        self.assertEqual(data['sources']['luci']['url'], 'https://github.com/immortalwrt/luci.git')
        self.assertEqual(data['sources']['armbian']['url'], 'https://github.com/ophub/amlogic-s9xxx-armbian.git')
        self.assertRegex(data['kernel']['sha256'], r'^[0-9a-f]{64}$')
        self.assertNotIn('small-package', data['sources'])

    def test_config_honk_and_network_firmware(self):
        with tempfile.TemporaryDirectory() as directory:
            cwd = Path(directory)
            (cwd / 'firmware').mkdir()
            result = subprocess.run([sys.executable, str(ROOT / 'scripts/configure.py')], cwd=cwd, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            config = (cwd / 'firmware/.config').read_text()
            for package in ('honk', 'luci-app-honk', 'v2ray-geoip', 'v2ray-geosite', 'wget-ssl', 'wifi-scripts', 'rtl8821ce-firmware', 'kmod', 'luci-theme-argon', 'btrfs-progs'):
                self.assertIn(f'CONFIG_PACKAGE_{package}=y', config)


if __name__ == '__main__':
    unittest.main()
