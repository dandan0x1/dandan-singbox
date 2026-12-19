"""Offline tests: synthetic archives and mocked subprocess only; never run adb."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest import mock
import warnings
import zipfile

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "install_surfing.py"
SPEC = importlib.util.spec_from_file_location("install_surfing", SCRIPT)
m = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)
GOOD_CONFIG = (b"mixed-port: 7890\nredir-port: 7891\ntproxy-port: 1536\n"
               b"dns:\n  enable: true\n  listen: 0.0.0.0:1053\ntun:\n  enable: false\n")


def archive(entries):
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w", zipfile.ZIP_DEFLATED) as output:
        for name, data in entries:
            output.writestr(name, data)
    return result.getvalue()


def base_zip(extra=(), version=None):
    elf = b"\x7fELF\x02\x01" + bytes(12) + b"\xb7\x00" + bytes(32)
    apk = archive([("AndroidManifest.xml", b"test manifest"), ("classes.dex", b"dex test")])
    tile = archive([("com.github.surfing.apk", apk), ("version", b"versionCode=1\n")])
    return archive([("module.prop", version or (m.SOURCE / "module.prop").read_bytes()),
                    ("SurfingTile.zip", tile)] + [(name, elf) for name in sorted(m.BINARIES)] + list(extra))


class ZipSecurityTests(unittest.TestCase):
    def test_unsafe_paths(self):
        for name in ("../escape", "/absolute", "a/../b", "a/./b", "a//b", "C:/bad", "a\\b", "bad\x00hidden", "a\nb"):
            data = archive([(name.replace("\x00", "X"), b"x")])
            if "\x00" in name:
                data = data.replace(b"badXhidden", b"bad\x00hidden")
            with self.subTest(name=name), self.assertRaises(m.InstallError):
                m.checked_zip(data)

    def test_duplicate_and_case_collisions(self):
        for names in (("x", "x"), ("X", "x"), ("a/", "a")):
            with self.subTest(names=names), warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                with self.assertRaises(m.InstallError):
                    m.checked_zip(archive([(name, b"") for name in names]))

    def test_case_distinct_apk_resources_allowed_only_explicitly(self):
        data = archive([("res/2F.xml", b"one"), ("res/2f.xml", b"two")])
        with self.assertRaises(m.InstallError):
            m.checked_zip(data)
        with m.checked_zip(data, allow_case_distinct=True) as package:
            self.assertEqual(package.read("res/2F.xml"), b"one")
            self.assertEqual(package.read("res/2f.xml"), b"two")

    def test_file_parent_collision(self):
        with self.assertRaises(m.InstallError):
            m.checked_zip(archive([("a", b"file"), ("a/b", b"child")]))

    def test_symlink_and_special_files(self):
        for kind in (stat.S_IFLNK, stat.S_IFIFO, stat.S_IFCHR):
            info = zipfile.ZipInfo("link")
            info.create_system = 3
            info.external_attr = (kind | 0o777) << 16
            with self.subTest(kind=kind), self.assertRaises(m.InstallError):
                m.checked_zip(archive([(info, b"target")]))

    def test_file_count_and_size_limits(self):
        data = archive([("a", b"ab"), ("b", b"b")])
        for constant, value in (("MAX_ENTRIES", 1), ("MAX_FILE", 1), ("MAX_TOTAL", 2), ("MAX_ARCHIVE", 1)):
            with self.subTest(constant=constant), mock.patch.object(m, constant, value), self.assertRaises(m.InstallError):
                m.checked_zip(data)

    def test_compression_bomb_ratio(self):
        with self.assertRaises(m.InstallError):
            m.checked_zip(archive([("bomb", bytes(2 * 1024 * 1024))]))

    def test_corrupt_zip(self):
        with self.assertRaises(m.InstallError):
            m.checked_zip(b"not zip")


class AssemblyTests(unittest.TestCase):
    def test_config_contract_ports_dns_tun_and_complex_yaml(self):
        m.validate_config_contract(GOOD_CONFIG)
        m.validate_config_contract((m.SOURCE / m.CONFIG).read_bytes())
        for original, replacement in ((b"7890", b"7899"), (b"7891", b"7899"),
                                      (b"1536", b"1537"), (b"0.0.0.0:1053", b"127.0.0.1:53"),
                                      (b"enable: true", b"enable: false"),
                                      (b"enable: false", b"enable: true"),
                                      (b"dns:", b"dns: *alias"), (b"dns:", b"dns: {enable: true}"),
                                      (b"  listen:", b"  <<: *alias\n  listen:")):
            with self.subTest(replacement=replacement), self.assertRaises(m.InstallError):
                m.validate_config_contract(GOOD_CONFIG.replace(original, replacement))

    def test_source_whitelist_and_config_unchanged(self):
        private = b"# synthetic credential marker\nsecret: 'test-only'\n"
        original = (m.SOURCE / "customize.sh").read_bytes()
        data, payload = m.assemble(base_zip([
            (m.CONFIG, b"bad original config"), ("box_bll/clash/config.yaml.bak", b"backup"),
            ("box_bll/clash/cache.db", b"cache"), ("box_bll/clash/proxies/private.yaml", b"provider"),
            (".github/workflows/release.yml", b"workflow"), ("docs/private.txt", b"docs"),
            ("box_bll/clash/webroot/Zash/index.html", b"dashboard"),
            ("box_bll/clash/webroot/Zash/private.yaml", b"private"),
        ]), private)
        with zipfile.ZipFile(io.BytesIO(data)) as output:
            self.assertEqual(output.read(m.CONFIG), private)
            self.assertEqual(output.read("box_bll/clash/webroot/Zash/index.html"), b"dashboard")
            self.assertFalse(any(name.endswith((".bak", "cache.db", "private.yaml")) or
                                 name.startswith((".github/", "docs/", "upstream-reference/"))
                                 for name in output.namelist()))
            self.assertIn(b"return 1 # desktop installer", output.read("customize.sh"))
            self.assertNotIn(b"\nchoose_language\n", output.read("customize.sh"))
        self.assertEqual((m.SOURCE / "customize.sh").read_bytes(), original)
        self.assertEqual(payload[m.CONFIG], private)

    def test_interactive_keeps_original_script(self):
        _, payload = m.assemble(base_zip(), b"test", interactive=True)
        self.assertEqual(payload["customize.sh"], (m.SOURCE / "customize.sh").read_bytes())

    def test_customizer_contract_change_fails_closed(self):
        with self.assertRaises(m.InstallError):
            m.automate_customizer(b"choose_volume_key() {\n}\nchoose_language changed\n")

    def test_wrong_version_and_missing_binary(self):
        with self.assertRaises(m.InstallError):
            m.assemble(base_zip(version=b"id=Surfing\nversion=v8.0.0\nversionCode=1656\n"), b"test")
        with self.assertRaises(m.InstallError):
            m.assemble(archive([("module.prop", (m.SOURCE / "module.prop").read_bytes())]), b"test")

    def test_arm64_binary_required(self):
        with self.assertRaises(m.InstallError):
            m.validate_elf(b"not ELF")

    def test_hash_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory)
            (source / "SOURCE_MANIFEST.json").write_text(json.dumps({"files": [
                {"path": "customize.sh", "sha256": "0" * 64}]}))
            (source / "customize.sh").write_bytes(b"bad source")
            with self.assertRaisesRegex(m.InstallError, "hash mismatch"):
                m.assemble(base_zip(), b"test", source=source)


class DiscoveryTests(unittest.TestCase):
    def test_release_list_not_latest_and_pinned_asset(self):
        asset = {"name": m.ASSET_NAME, "size": 123,
                 "browser_download_url": "https://github.com/GitMetaio/Surfing/releases/download/commit/" + m.ASSET_NAME}
        data = json.dumps([{"tag_name": "v9.0.0", "assets": [{"name": "Surfing_v9.0.0_release.zip"}]},
                           {"tag_name": "release-a0ee0a9", "assets": [asset]}]).encode()
        with mock.patch.object(m, "request_bytes", return_value=data) as request:
            self.assertEqual(m.discover_asset(), asset)
            self.assertIn("/releases?per_page=100&page=1", request.call_args.args[0])
            self.assertNotIn("latest", request.call_args.args[0])

    def test_github_digest_verified(self):
        asset = {"size": 3, "browser_download_url": "https://example.test/asset", "digest": "sha256:" + "0" * 64}
        args = m.parser().parse_args([])
        with mock.patch.object(m, "discover_asset", return_value=asset), mock.patch.object(m, "request_bytes", return_value=b"zip"), self.assertRaisesRegex(m.InstallError, "SHA-256 mismatch"):
            m.load_base(args)


class AdbTests(unittest.TestCase):
    def test_unauthorized_multiple_and_serial(self):
        device = m.Adb("fake-adb")
        with mock.patch.object(device, "run", return_value="List of devices attached\none unauthorized\n"):
            with self.assertRaisesRegex(m.InstallError, "unauthorized"):
                device.select()
        device = m.Adb("fake-adb")
        with mock.patch.object(device, "run", return_value="List of devices attached\none device\ntwo device\n"):
            with self.assertRaisesRegex(m.InstallError, "Multiple"):
                device.select()
            device.serial = "two"
            device.select()
            self.assertEqual(device.serial, "two")

    def test_subprocess_output_never_leaks(self):
        result = subprocess.CompletedProcess([], 1, b"secret config", b"private URL")
        with mock.patch.object(m.subprocess, "run", return_value=result) as run:
            with self.assertRaises(m.InstallError) as error:
                m.Adb("fake-adb", "test").root("id", "Root authorization")
            self.assertNotIn("secret", str(error.exception))
            self.assertNotIn("private URL", str(error.exception))
            self.assertEqual(run.call_args.kwargs["stdout"], subprocess.PIPE)
            self.assertEqual(run.call_args.args[0], ["fake-adb", "-s", "test", "shell", "su -c id"])

    def preflight(self, root_answers=None, abi="arm64-v8a", sdk="29", user="0", manager="auto"):
        adb = m.Adb("fake-adb", "test")
        roots = iter(root_answers or ["uid=0(root)", "clean", "/sbin/magisk", "", "", "", "", "", ""])
        with mock.patch.object(adb, "select"), mock.patch.object(adb, "root", side_effect=lambda command, stage: "usable" if stage == "Root manager CLI availability" else next(roots)), \
                mock.patch.object(adb, "run", side_effect=[abi, sdk, user]):
            return adb.preflight(manager)

    def test_preflight_checks_and_manager_selection(self):
        self.assertEqual(self.preflight(), ("magisk", "/sbin/magisk", "--install-module"))
        for options in ({"abi": "x86_64"}, {"sdk": "28"}, {"user": "10"},
                        {"root_answers": ["uid=2000(shell)"]},
                        {"root_answers": ["uid=0(root)", "existing"]}):
            with self.subTest(options=options), self.assertRaises(m.InstallError):
                self.preflight(**options)

    def test_multiple_managers_rejected(self):
        with self.assertRaisesRegex(m.InstallError, "Multiple manager"):
            self.preflight(["uid=0(root)", "clean", "/sbin/magisk", "/data/adb/ksu/bin/ksud", "", "", ""])

    def test_standard_ksu_apatch_cli_locations(self):
        for name, executable in (("ksu", "/data/adb/ksud"), ("apatch", "/data/adb/apd")):
            with self.subTest(manager=name):
                self.assertEqual(self.preflight(["uid=0(root)", "clean", "", executable], manager=name),
                                 (name, executable, "module install"))

    def test_core_failure_prevents_installer_and_cleans_staging(self):
        adb = mock.Mock(spec=m.Adb)
        commands = []
        def root(command, stage, *args):
            commands.append(command)
            if " -t " in command:
                raise m.InstallError("Synthetic core validation failure")
            return ""
        adb.root.side_effect = root
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory) / "module.zip"
            m.private_write(package, b"synthetic package")
            with self.assertRaisesRegex(m.InstallError, "Synthetic core"):
                m.install(adb, ("magisk", "/sbin/magisk", "--install-module"), package,
                          {m.CORE: b"synthetic core", m.CONFIG: b"synthetic config"})
        self.assertTrue(any(" -t " in command for command in commands))
        self.assertFalse(any("--install-module" in command for command in commands))
        self.assertTrue(commands[-1].startswith("rm -rf -- /data/local/tmp/surfing-install-"))

    def test_cleanup_failure_preserves_primary_error(self):
        adb = mock.Mock(spec=m.Adb)
        adb.root.side_effect = [m.InstallError("primary"), m.InstallError("cleanup")]
        with self.assertRaisesRegex(m.InstallError, "primary"), contextlib.redirect_stdout(io.StringIO()):
            m.install(adb, ("magisk", "/sbin/magisk", "--install-module"), Path("unused"), {})

    def test_verified_install_order_and_no_reboot(self):
        adb = mock.Mock(spec=m.Adb)
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(m, "verify_install") as verify:
            package = Path(directory) / "module.zip"
            m.private_write(package, b"synthetic package")
            m.install(adb, ("magisk", "/sbin/magisk", "--install-module"), package,
                      {m.CORE: b"synthetic core", m.CONFIG: b"synthetic config",
                       "box_bll/clash/etc/custom.list": b"DOMAIN,example.test"})
            self.assertEqual((Path(directory) / "testdata/etc/custom.list").read_bytes(), b"DOMAIN,example.test")
            calls = [call.args[0] for call in adb.root.call_args_list]
            self.assertTrue(any("/testdata -f " in command and "cd " in command for command in calls))
            self.assertLess(next(i for i, command in enumerate(calls) if " -t " in command),
                            next(i for i, command in enumerate(calls) if "--install-module" in command))
            verify.assert_called_once_with(adb)
            self.assertFalse(any(call.args[0] == ["reboot"] for call in adb.run.call_args_list))


class CliTests(unittest.TestCase):
    def test_declined_confirmation_never_mutates(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "input.yaml"
            config.write_bytes(GOOD_CONFIG)
            with mock.patch.object(m, "load_base", return_value=b"base"), \
                    mock.patch.object(m, "assemble", return_value=(b"zip", {})), \
                    mock.patch.object(m, "Adb") as adb_class, mock.patch.object(m, "install") as install, \
                    mock.patch("builtins.input", return_value="NO"), contextlib.redirect_stdout(io.StringIO()), \
                    contextlib.redirect_stderr(io.StringIO()):
                adb_class.return_value.preflight.return_value = ("magisk", "/sbin/magisk", "--install-module")
                adb_class.return_value.serial = "synthetic-device"
                self.assertEqual(m.main(["--config", str(config), "--adb", "fake-adb"]), 1)
                install.assert_not_called()
                adb_class.return_value.run.assert_not_called()
                adb_class.return_value.root.assert_not_called()

    def test_prepare_without_config_never_contacts_device(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "prepared.zip"
            with mock.patch.object(m, "load_base", return_value=base_zip()), mock.patch.object(m, "Adb") as adb, \
                    mock.patch.object(m.subprocess, "run") as process, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(m.main(["--prepare-only", "--output", str(output)]), 0)
                adb.assert_not_called()
                process.assert_not_called()
            self.assertTrue(output.is_file())
            if os.name != "nt":
                self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o600)
            with zipfile.ZipFile(output) as package:
                self.assertEqual(package.read(m.CONFIG), (m.SOURCE / m.CONFIG).read_bytes())

    def test_existing_output_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "keep.zip"
            output.write_bytes(b"keep")
            with mock.patch.object(m, "load_base", return_value=base_zip()), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(m.main(["--prepare-only", "--output", str(output)]), 1)
            self.assertEqual(output.read_bytes(), b"keep")

    def test_missing_config_noninteractive_fails_before_download(self):
        with mock.patch.object(m.sys.stdin, "isatty", return_value=False), mock.patch.object(m, "load_base") as download, \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(m.main(["--yes"]), 1)
            download.assert_not_called()

    def test_placeholder_config_cannot_install(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "input.yaml"
            for placeholder in (b"server: example.invalid", b"secret: REPLACE_WITH_SECRET"):
                config.write_bytes(placeholder)
                with mock.patch.object(m, "load_base") as download, contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(m.main(["--config", str(config), "--yes"]), 1)
                    download.assert_not_called()


if __name__ == "__main__":
    unittest.main()
