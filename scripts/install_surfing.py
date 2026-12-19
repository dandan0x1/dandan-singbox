#!/usr/bin/env python3
"""Prepare and install a fresh Surfing v7.10.0 module using Python 3.9+ stdlib.

No host execution of bundled binaries. Device actions are only reached after the
plan is confirmed. User YAML is copied byte-for-byte; this is not a YAML parser.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

VERSION = "v7.10.0"
VERSION_CODE = "1656"
REPOSITORY = "GitMetaio/Surfing"
ASSET_NAME = "Surfing_v7.10.0_release.zip"
ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "surfing"
MAX_ARCHIVE = 512 * 1024 * 1024
MAX_FILE = 256 * 1024 * 1024
MAX_TOTAL = 1024 * 1024 * 1024
MAX_ENTRIES = 12000
CONFIG = "box_bll/clash/config.yaml"
CORE = "box_bll/bin/clash"
BINARIES = {CORE, "box_bll/bin/busybox", "box_bll/bin/curl"}
DATABASES = {"box_bll/clash/Country.mmdb", "box_bll/clash/GeoIP.dat",
             "box_bll/clash/GeoSite.dat", "box_bll/clash/geoip.dat",
             "box_bll/clash/geosite.dat", "box_bll/clash/country.mmdb",
             "box_bll/clash/ASN.mmdb"}
RUNTIME_ROOT = {"LICENSE", "module.prop", "customize.sh", "Surfing_service.sh",
                "uninstall.sh", "META-INF/com/google/android/update-binary",
                "META-INF/com/google/android/updater-script", "webroot/index.html",
                "box_bll/block.list", CONFIG, "box_bll/clash/etc/hosts",
                "box_bll/clash/etc/自定义规则.list"}
RUNTIME_SCRIPTS = {"box.block", "box.config", "box.inotify", "box.iptables",
                   "box.service", "ctr.inotify", "net.inotify", "service.lock", "start"}
STATIC_EXTENSIONS = {".html", ".js", ".css", ".svg", ".ico", ".png", ".jpg",
                     ".jpeg", ".webp", ".woff", ".woff2", ".ttf", ".webmanifest"}


class InstallError(Exception):
    """Safe-to-display error; never contains captured external output."""


def require(condition, message):
    if not condition:
        raise InstallError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def private_write(path, data):
    """Create a new private file; do not overwrite a symlink or existing file."""
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)


def bounded_read(path, maximum=MAX_ARCHIVE):
    with open(path, "rb") as stream:
        data = stream.read(maximum + 1)
    require(len(data) <= maximum, "Input exceeds the permitted size.")
    return data


def request_bytes(url, maximum):
    require(url.startswith("https://"), "Download must use HTTPS.")
    request = urllib.request.Request(url, headers={"User-Agent": "Surfing-stdlib-installer/1",
                                                   "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        require(response.geturl().startswith("https://"), "Insecure download redirect refused.")
        data = response.read(maximum + 1)
    require(len(data) <= maximum, "Download exceeds the permitted size.")
    return data


def discover_asset():
    """List releases: upstream's latest endpoint may refer to a different version."""
    for page in range(1, 21):
        url = "https://api.github.com/repos/%s/releases?per_page=100&page=%d" % (REPOSITORY, page)
        releases = json.loads(request_bytes(url, 8 * 1024 * 1024))
        require(isinstance(releases, list), "Unexpected GitHub release response.")
        for release in releases:
            if release.get("draft"):
                continue
            # The pinned asset and internal module version are authoritative even
            # when upstream uses commit-based release tags.
            assets = [a for a in release.get("assets", []) if a.get("name") == ASSET_NAME]
            if assets:
                require(len(assets) == 1, "Ambiguous release asset.")
                asset = assets[0]
                require(0 < asset.get("size", 0) <= MAX_ARCHIVE, "Invalid release asset size.")
                url = asset.get("browser_download_url", "")
                require(url.startswith("https://github.com/%s/releases/download/" % REPOSITORY),
                        "Unexpected release download location.")
                return asset
        if len(releases) < 100:
            break
    raise InstallError("Pinned v7.10.0 release asset not found; supply --base-zip from upstream.")


def load_base(args):
    expected = args.base_sha256
    if args.base_zip:
        data = bounded_read(args.base_zip)
        if not expected:
            print("Local base has no supplied SHA-256; its origin is your responsibility.")
    else:
        require(not expected, "--base-sha256 requires --base-zip.")
        print("Discovering the pinned v7.10.0 asset from upstream release listings...")
        asset = discover_asset()
        data = request_bytes(asset["browser_download_url"], MAX_ARCHIVE)
        require(len(data) == asset["size"], "Release download size mismatch.")
        github_digest = asset.get("digest")
        if github_digest:
            require(re.fullmatch(r"sha256:[0-9a-fA-F]{64}", github_digest) is not None,
                    "Unsupported GitHub asset digest.")
            expected = github_digest.split(":", 1)[1]
        else:
            print("GitHub does not publish a digest for this asset; HTTPS only, not independently authenticated.")
    if expected:
        require(re.fullmatch(r"[0-9a-fA-F]{64}", expected) is not None, "Invalid SHA-256 argument.")
        require(digest(data) == expected.lower(), "Base ZIP SHA-256 mismatch.")
        print("Base ZIP SHA-256 verified.")
    return data


def checked_zip(data, allow_case_distinct=False):
    """Validate every path before reading selected entries. Never extractall()."""
    require(len(data) <= MAX_ARCHIVE, "ZIP exceeds the permitted size.")
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
        entries = archive.infolist()
        require(len(entries) <= MAX_ENTRIES, "ZIP has too many entries.")
        names = set()
        files = set()
        total = 0
        for entry in entries:
            name = entry.filename
            original = entry.orig_filename
            clean = name[:-1] if name.endswith("/") else name
            parts = clean.split("/")
            require(name == original and clean and not name.startswith("/") and
                    "\\" not in name and ":" not in name and
                    all(part not in ("", ".", "..") for part in parts) and
                    all(ord(c) >= 32 and ord(c) != 127 for c in name), "Unsafe ZIP path refused.")
            key = clean if allow_case_distinct else clean.casefold()
            require(key not in names, "Duplicate ZIP path refused.")
            names.add(key)
            mode = entry.external_attr >> 16
            kind = stat.S_IFMT(mode)
            require(kind in (0, stat.S_IFREG, stat.S_IFDIR) and not stat.S_ISLNK(mode),
                    "ZIP links or special files are not permitted.")
            require(not (entry.flag_bits & 1), "Encrypted ZIP entries are not permitted.")
            require(entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                    "Unsupported ZIP compression.")
            require(0 <= entry.file_size <= MAX_FILE, "ZIP member exceeds the permitted size.")
            require(entry.file_size <= max(entry.compress_size, 1) * 1000,
                    "Excessive ZIP compression ratio refused.")
            total += entry.file_size
            require(total <= MAX_TOTAL, "ZIP expanded size exceeds the permitted limit.")
            if not entry.is_dir():
                files.add(key)
        for name in names:
            parts = name.split("/")
            require(not any("/".join(parts[:i]) in files for i in range(1, len(parts))),
                    "ZIP file/directory collision refused.")
        return archive
    except (zipfile.BadZipFile, NotImplementedError) as exc:
        raise InstallError("Invalid ZIP archive.") from exc


def validate_prop(data):
    text = data.decode("utf-8")
    pairs = {}
    for line in text.splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            require(key not in pairs, "Duplicate module property.")
            pairs[key] = value.strip()
    require(pairs.get("id") == "Surfing" and pairs.get("versionCode") == VERSION_CODE and
            re.fullmatch(r"v?7\.10\.0(?: \([^\r\n]*\))?", pairs.get("version", "")),
            "Base/source module must be Surfing 7.10.0, versionCode 1656.")


def runtime_source(name):
    return name in RUNTIME_ROOT or (name.startswith("box_bll/scripts/") and
                                   name.split("/")[-1] in RUNTIME_SCRIPTS and name.count("/") == 2)


def dependency(name):
    if name in BINARIES | DATABASES | {"SurfingTile.zip"}:
        return True
    prefix = "box_bll/clash/webroot/Zash/"
    if name.startswith(prefix):
        relative = name[len(prefix):]
        return ("/" not in relative or relative.startswith("assets/") and relative.count("/") == 1) and (
            PurePosixPath(name).suffix.lower() in STATIC_EXTENSIONS or relative == "THIRD_PARTY_NOTICES.md")
    # Deliberately exclude original configs, providers, caches, logs and backups.
    return False


def validate_elf(data):
    require(len(data) >= 20 and data[:6] == b"\x7fELF\x02\x01" and data[18:20] == b"\xb7\x00",
            "Required binary is not a little-endian AArch64 ELF.")


def automate_customizer(data):
    text = data.decode("utf-8")
    function = "choose_volume_key() {\n"
    invocation = "\nchoose_language\n"
    require(text.count(function) == 1 and text.count(invocation) == 1,
            "Original customize.sh contract changed; automatic choices refused.")
    text = text.replace(function, function + "  return 1 # desktop installer: deterministic default choices\n", 1)
    text = text.replace(invocation, '\nLANG_EN=false\nui_print "Desktop installer: Chinese; no hosts mount"\n', 1)
    return text.encode("utf-8")


def validate_config_contract(data):
    """Accept only explicit block syntax for fields used by original iptables.

    This deliberately is not general YAML parsing. Core -t remains mandatory.
    Complex YAML representations of these protected fields fail closed.
    """
    text = data.decode("utf-8-sig")
    require("\t" not in text, "Config must use spaces and explicit block mappings.")
    required = {"mixed-port": "7890", "redir-port": "7891", "tproxy-port": "1536"}
    sections = {}
    current = None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith("- ") and current and current not in set(required) | {"dns", "tun"}:
            # The upstream template uses valid indentless block sequences for
            # proxies, groups and rules. They cannot redefine a root key.
            sections[current].append(line)
            continue
        if not line.startswith(" "):
            match = re.fullmatch(r"([A-Za-z0-9_-]+):(?:[ ]*(.*))?", line)
            require(match is not None, "Unsupported top-level YAML syntax; use the documented block template.")
            key, value = match.groups()
            require(key not in sections, "Duplicate top-level config field refused.")
            current = key
            sections[key] = [value or ""]
        elif current:
            sections[current].append(line)
    for key, expected in required.items():
        require(key in sections and len(sections[key]) == 1 and
                re.fullmatch(re.escape(expected) + r"[ ]*(?:#.*)?", sections[key][0]),
                "Config must explicitly set mixed-port 7890, redir-port 7891 and tproxy-port 1536.")
    for key, fields in (("dns", {"enable": "true", "listen": "0.0.0.0:1053"}),
                        ("tun", {"enable": "false"})):
        block = sections.get(key, [])
        require(block and (not block[0] or block[0].startswith("#")),
                "Config requires explicit dns and tun block mappings without aliases.")
        values = {}
        for line in block[1:]:
            require(not re.match(r"\s*<<[ ]*:", line), "Config merges in dns/tun are not supported.")
            match = re.match(r"^  ([A-Za-z0-9_-]+):[ ]*(.*)$", line)
            if match and match.group(1) in fields:
                require(match.group(1) not in values, "Duplicate protected dns/tun field refused.")
                values[match.group(1)] = match.group(2)
        for field, expected in fields.items():
            pattern = r"(?:" + re.escape(expected) + "|'" + re.escape(expected) + "'|\"" + re.escape(expected) + r'\")[ ]*(?:#.*)?'
            # Booleans must be YAML booleans, never quoted strings.
            if field == "enable":
                pattern = re.escape(expected) + r"[ ]*(?:#.*)?"
            require(field in values and re.fullmatch(pattern, values[field]),
                    "Config requires dns.enable true, dns.listen 0.0.0.0:1053 and tun.enable false "
                    "in explicit two-space block mappings.")


def assemble(base_data, config_data, interactive=False, source=SOURCE):
    with checked_zip(base_data) as base:
        require("module.prop" in base.namelist(), "Base ZIP lacks module.prop.")
        validate_prop(base.read("module.prop"))
        require(BINARIES | {"SurfingTile.zip"} <= set(base.namelist()),
                "Base ZIP lacks required core, BusyBox, curl or SurfingTile.zip.")
        payload = {name: base.read(name) for name in base.namelist() if dependency(name) and not name.endswith("/")}
    for name in BINARIES:
        validate_elf(payload[name])
    with checked_zip(payload["SurfingTile.zip"]) as tile:
        require(set(tile.namelist()) == {"com.github.surfing.apk", "version"},
                "Unexpected SurfingTile archive contents.")
        apk = tile.read("com.github.surfing.apk")
        require(apk.startswith(b"PK"), "SurfingTile APK is missing or invalid.")
        # APK resource names are case-sensitive (official APK has res/2F.xml
        # and res/2f.xml). It remains in memory and is never host-extracted.
        with checked_zip(apk, allow_case_distinct=True) as apk_zip:
            require("AndroidManifest.xml" in apk_zip.namelist() and "classes.dex" in apk_zip.namelist(),
                    "SurfingTile APK lacks required Android files.")
    manifest = json.loads((source / "SOURCE_MANIFEST.json").read_text(encoding="utf-8"))
    overlay = {}
    for entry in manifest["files"]:
        name = entry["path"]
        if runtime_source(name):
            path = source / name
            require(not path.is_symlink() and path.resolve().is_relative_to(source.resolve()),
                    "Source runtime path escapes the source tree.")
            content = bounded_read(path, MAX_FILE)
            require(digest(content) == entry["sha256"], "Source manifest hash mismatch; run release checks.")
            overlay[name] = content
    require(RUNTIME_ROOT <= set(overlay) and {"box_bll/scripts/" + n for n in RUNTIME_SCRIPTS} <= set(overlay),
            "Source manifest lacks required runtime files.")
    validate_prop(overlay["module.prop"])
    require(overlay["customize.sh"] == (source / "customize.sh").read_bytes(), "Customizer mismatch.")
    payload.update(overlay)
    payload[CONFIG] = config_data
    if not interactive:
        payload["customize.sh"] = automate_customizer(payload["customize.sh"])
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(payload):
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | (0o755 if name in BINARIES or name.endswith(".sh") or
                                  name.startswith("box_bll/scripts/") or name.endswith("update-binary") else 0o600)) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, payload[name])
    return output.getvalue(), payload


class Adb:
    def __init__(self, executable, serial=None):
        self.executable = executable
        self.serial = serial

    def run(self, arguments, stage, timeout=60):
        command = [self.executable] + (["-s", self.serial] if self.serial else []) + list(arguments)
        try:
            result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    timeout=timeout, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise InstallError(stage + " failed (command unavailable or timed out); external output hidden.") from exc
        require(result.returncode == 0, stage + " failed; external output hidden to protect credentials.")
        return result.stdout.decode("utf-8", errors="replace").strip()

    def root(self, command, stage, timeout=60):
        # ADB shell re-parses its arguments: quote the full su command string once.
        return self.run(["shell", "su -c " + shlex.quote(command)], stage, timeout)

    def select(self):
        output = self.run(["devices"], "ADB device discovery")
        rows = []
        for line in output.splitlines():
            fields = line.split()
            if len(fields) == 2 and fields[0] != "List" and not line.startswith("*"):
                rows.append((fields[0], fields[1]))
        if self.serial:
            selected = [state for serial, state in rows if serial == self.serial]
            require(len(selected) == 1, "Requested ADB device is not connected.")
            require(selected[0] == "device", "Requested device is unauthorized/offline; unlock and authorize USB debugging.")
        else:
            require(rows, "No ADB device found; connect and authorize USB debugging.")
            require(len(rows) == 1, "Multiple ADB devices found; select one using --serial.")
            self.serial, state = rows[0]
            require(state == "device", "ADB device is unauthorized/offline; unlock and authorize USB debugging.")

    def preflight(self, manager="auto"):
        self.select()
        require(re.search(r"\buid=0\b", self.root("id", "Root authorization")),
                "ADB su is not root; authorize Shell in your root manager first.")
        abi = self.run(["shell", "getprop ro.product.cpu.abi"], "ABI check")
        sdk = self.run(["shell", "getprop ro.build.version.sdk"], "Android version check")
        user = self.run(["shell", "am get-current-user"], "Android user check")
        require(abi == "arm64-v8a", "Only arm64-v8a devices are supported.")
        require(sdk.isdigit() and int(sdk) >= 29, "Android 10 (API 29) or newer is required.")
        require(user == "0", "Switch to Android owner user 0 before installation.")
        # Machine-readable exit status only; never display private module properties.
        conflict = self.root(
            "if [ -e /data/adb/box_bll ] || [ -e /data/adb/modules/Surfing ] || "
            "[ -e /data/adb/modules_update/Surfing ] || [ -e /data/adb/singbox-root ]; then echo existing; exit 0; fi; "
            "if pm path --user 0 com.github.surfing >/dev/null 2>&1; then echo existing_apk; exit 0; fi; "
            "for p in /proc/[0-9]*; do [ \"$(stat -c %u \"$p\" 2>/dev/null)\" = 0 ] || continue; "
            "n=$(cat \"$p/comm\" 2>/dev/null); case \"$n\" in sing-box|singbox|clash|mihomo|xray|v2ray) echo process; exit 0;; esac; done; "
            "for d in /data/adb/modules/* /data/adb/modules_update/*; do "
            "[ -f \"$d/module.prop\" ] || continue; "
            "if grep -Eiq 'surfing|clash|mihomo|sing.?box|box4|v2ray|xray|proxy|透明代理' \"$d/module.prop\"; "
            "then echo module; exit 0; fi; done; echo clean", "Conflict check")
        require(conflict == "clean", "Existing Surfing/runtime, root proxy process or proxy module detected. "
                "Fresh installs only: back up and remove conflicting installations manually; no upgrade or automatic removal.")
        choices = {
            "magisk": (["magisk", "/sbin/magisk", "/debug_ramdisk/magisk"], "--install-module"),
            "ksu": (["ksud", "/data/adb/ksud", "/data/adb/ksu/bin/ksud"], "module install"),
            "apatch": (["apd", "/data/adb/apd", "/data/adb/ap/bin/apd"], "module install"),
        }
        found = []
        for name, (paths, action) in choices.items():
            if manager != "auto" and name != manager:
                continue
            for path in paths:
                quoted = shlex.quote(path)
                resolved = self.root("p=$(command -v %s 2>/dev/null); [ -n \"$p\" ] && [ -x \"$p\" ] && printf '%%s' \"$p\"; true" % quoted,
                                     "Root manager CLI discovery")
                if resolved and re.fullmatch(r"/[A-Za-z0-9_./-]+", resolved):
                    usable = self.root(shlex.quote(resolved) + " --help >/dev/null 2>&1 && echo usable; true",
                                       "Root manager CLI availability")
                    require(usable == "usable", "Root manager CLI is present but cannot run --help successfully.")
                    found.append((name, resolved, action))
                    break
        require(found, "No supported root manager CLI found. Install/authorize Magisk, KernelSU or APatch first.")
        require(len(found) == 1, "Multiple manager CLIs found; choose --manager magisk, ksu or apatch.")
        return found[0]


def confirm(prompt, token):
    try:
        answer = input(prompt)
    except (EOFError, KeyboardInterrupt):
        raise InstallError("Confirmation unavailable; no installation performed.")
    require(answer == token, "Confirmation declined; no installation performed.")


def verify_install(adb):
    result = adb.root(
        "ok=0; for d in /data/adb/modules_update/Surfing /data/adb/modules/Surfing; do "
        "[ -f \"$d/module.prop\" ] || continue; "
        "grep -qx 'id=Surfing' \"$d/module.prop\" && grep -qx 'versionCode=1656' \"$d/module.prop\" "
        "&& grep -Eq '^version=v?7[.]10[.]0( |$)' \"$d/module.prop\" && ok=1; done; "
        "[ \"$ok\" = 1 ] && [ -x /data/adb/box_bll/bin/clash ] && "
        "[ -s /data/adb/box_bll/clash/config.yaml ] && pm path --user 0 com.github.surfing >/dev/null 2>&1 "
        "&& echo verified", "Post-install verification")
    require(result == "verified", "Installer returned but module/runtime/APK verification failed. "
            "Do not reboot blindly; inspect the root manager on the phone. Installation may be partial.")


def install(adb, manager, package, payload, interactive=False):
    stage = "/data/local/tmp/surfing-install-" + secrets.token_hex(12)
    quoted = shlex.quote(stage)
    primary = None
    try:
        adb.root("umask 077; mkdir %s && chmod 700 %s" % (quoted, quoted), "Create private device staging")
        # shell owns the push destination; root-created directory otherwise rejects adb push.
        adb.root("chown 2000:2000 " + quoted, "Set staging ownership")
        adb.run(["push", str(package), stage + "/module.zip"], "Stage module ZIP", 180)
        core = package.parent / "clash"
        private_write(core, payload[CORE])
        adb.run(["push", str(core), stage + "/clash"], "Stage validation core", 180)
        # Preserve runtime-relative provider/rule/database paths in an isolated
        # working directory. No files from beside the user's config are copied.
        testdata = package.parent / "testdata"
        testdata.mkdir(mode=0o700)
        for name, content in sorted(payload.items()):
            prefix = "box_bll/clash/"
            if not name.startswith(prefix) or not (name == CONFIG or name in DATABASES or name.startswith(prefix + "etc/")):
                continue
            relative = PurePosixPath(name[len(prefix):])
            local = testdata.joinpath(*relative.parts)
            for parent in reversed(local.parents):
                if parent == testdata or testdata in parent.parents:
                    parent.mkdir(mode=0o700, exist_ok=True)
            private_write(local, content)
        adb.run(["push", str(testdata), stage + "/testdata"], "Stage private validation data", 180)
        adb.root("chmod 700 %s/clash %s/testdata && chmod 600 %s/testdata/config.yaml %s/module.zip && "
                 "cd %s/testdata && %s/clash -t -d %s/testdata -f %s/testdata/config.yaml" % ((quoted,) * 8),
                 "Mihomo configuration validation (no routes changed)", 180)
        print("Core configuration validation passed. Invoking the original manager installation lifecycle...")
        if interactive:
            print("Watch the phone: original installer requests volume-key choices (10 second windows).")
        else:
            print("Automatic module choices: Chinese; do not mount hosts; fresh install.")
        _, executable, action = manager
        adb.root("%s %s %s/module.zip" % (shlex.quote(executable), action, quoted),
                 "Root manager module installation (may leave a partial install on failure)", 600)
        verify_install(adb)
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            # stage is generated above, never from user input.
            adb.root("rm -rf -- " + quoted, "Remove private device staging")
        except InstallError:
            if primary is None:
                raise InstallError("Installation verified, but staging cleanup failed; remove the temporary "
                                   "surfing-install directory under /data/local/tmp manually.")
            print("Warning: device staging cleanup failed; remove surfing-install staging under /data/local/tmp manually.")


def reboot_and_verify(adb):
    confirm("Type REBOOT to reboot the phone now: ", "REBOOT")
    adb.run(["reboot"], "Reboot request")
    deadline = time.monotonic() + 180
    time.sleep(5)
    while time.monotonic() < deadline:
        try:
            if adb.run(["shell", "getprop sys.boot_completed"], "Boot check", 10) == "1":
                verify_install(adb)
                print("Boot completed and installed files/APK verified. Network routing remains unverified.")
                return
        except InstallError:
            pass
        time.sleep(3)
    print("Reboot requested; boot/file verification timed out. Unlock the phone and verify its root manager manually.")


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--base-zip", type=Path, help="Local official Surfing v7.10.0 ZIP; otherwise discover from GitHub release list")
    result.add_argument("--base-sha256", help="Expected SHA-256 for the local base ZIP")
    result.add_argument("--config", type=Path, help="Your Mihomo YAML, copied unchanged and never printed")
    result.add_argument("--prepare-only", action="store_true", help="Assemble locally without ADB; missing config uses non-operational placeholder")
    result.add_argument("--output", type=Path, help="Required new destination ZIP for --prepare-only; contains private config")
    result.add_argument("--adb", help="Platform-tools adb executable (otherwise PATH)")
    result.add_argument("--serial", help="Target ADB device serial")
    result.add_argument("--manager", choices=("auto", "magisk", "ksu", "apatch"), default="auto")
    result.add_argument("--yes", action="store_true", help="Explicit consent to the displayed installation plan; no INSTALL prompt")
    result.add_argument("--interactive-module", action="store_true", help="Keep original volume-key choices; watch the phone")
    result.add_argument("--reboot", action="store_true", help="Offer reboot after verification; still requires separate REBOOT confirmation")
    return result


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        require(sys.version_info >= (3, 9), "Python 3.9 or newer is required.")
        require(not args.output or args.prepare_only, "--output is only supported with --prepare-only.")
        require(not args.prepare_only or args.output, "--prepare-only requires --output pointing to a new private ZIP.")
        require(not args.prepare_only or not args.reboot, "--reboot cannot be used with --prepare-only.")
        if not args.config and not args.prepare_only:
            require(sys.stdin.isatty(), "Operational installation requires --config with your Mihomo YAML.")
            name = input("Path to your Mihomo YAML (contents will not be printed): ").strip()
            if len(name) >= 2 and name[0] == name[-1] and name[0] in ("'", '"'):
                name = name[1:-1]
            require(bool(name), "Operational installation requires a config file.")
            args.config = Path(name).expanduser()
        if args.config:
            args.config = args.config.expanduser()
            config_data = bounded_read(args.config, 16 * 1024 * 1024)
            require(config_data.strip(), "Config is empty.")
            if not args.prepare_only:
                require(not any(marker in config_data.lower() for marker in
                                (b"example.invalid", b"replace_with_", b"your_uuid", b"your_password")),
                        "Config contains known placeholder values; supply a working Mihomo config. "
                        "Local file providers must already exist among packaged runtime dependencies.")
                validate_config_contract(config_data)
        else:
            config_data = (SOURCE / CONFIG).read_bytes()
            print("PREPARE ONLY: using the public placeholder config; this package is NOT operational.")
        print("Your YAML stays unchanged. Ensure the controller listens only on loopback and uses a strong secret; "
              "this installer cannot reliably audit YAML authentication. Never expose an unauthenticated UI.")
        base = load_base(args)
        package_data, payload = assemble(base, config_data, args.interactive_module)
        with tempfile.TemporaryDirectory(prefix="surfing-install-") as temporary:
            temp = Path(temporary)
            os.chmod(temp, 0o700)
            package = temp / "module.zip"
            private_write(package, package_data)
            if args.prepare_only:
                private_write(args.output, package_data)
                print("Prepared private ZIP (mode 600). No device contacted, no core executed, no operational validation.")
                return 0
            executable = args.adb or shutil.which("adb")
            require(executable, "ADB platform-tools not found. Install platform-tools and add adb to PATH, or use --adb.")
            adb = Adb(str(executable), args.serial)
            manager = adb.preflight(args.manager)
            print("PLAN: fresh Surfing 7.10.0 / 1656; arm64 Android 10+ owner user 0; manager=" + manager[0])
            print("Target ADB device: " + adb.serial)
            print("Stage private ZIP/core/config, run Mihomo -t, install module + SurfingTile APK, verify and clean staging.")
            print("Root installer changes /data/adb and Android package state. Failures may leave a partial installation.")
            print("Choices: " + ("original volume-key prompts; watch phone" if args.interactive_module else
                                 "automatic Chinese; no hosts mount") + "; no automatic reboot.")
            if not args.yes:
                confirm("Type INSTALL to apply this plan: ", "INSTALL")
            require(adb.preflight(args.manager) == manager,
                    "Device manager changed during confirmation; restart installation.")
            install(adb, manager, package, payload, args.interactive_module)
            print("Module/runtime/APK verified. Reboot is required to activate; no routing or network connectivity claim.")
            if args.reboot:
                reboot_and_verify(adb)
        return 0
    except (InstallError, OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        # Unexpected library/OS messages can include private paths or external data.
        message = str(exc) if isinstance(exc, InstallError) else "Input, archive, filesystem or network operation failed; details hidden to protect private data."
        print("Error: " + message, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Cancelled. No automatic rollback; check manager state if installation had started.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
