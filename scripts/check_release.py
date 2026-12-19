#!/usr/bin/env python3
"""Check the intended public tree; not a substitute for a private secret audit.

SPDX-License-Identifier: GPL-3.0-only
"""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ["LICENSE", "README.md", "THIRD_PARTY_NOTICES.md", "CHANGELOG.md",
            ".gitignore", "manager-apk/README.md", "manager-apk/build.sh",
            "manager-apk/.gitignore", "manager-apk/AndroidManifest.xml",
            "manager-apk/src/io/local/singboxmanager/MainActivity.java",
            "manager-apk/assets/index.html", "manager-apk/res/drawable/ic_launcher.xml",
            "device-setup/README.md", "device-setup/prepare_config.py",
            "device-setup/singboxctl.sh", "device-setup/singbox-root-service.sh",
             "device-setup/config.example.json", "scripts/check_release.py",
             "releases/singbox-manager-1.0.1.apk", "releases/SHA256SUMS",
             "surfing/README.md", "surfing/SOURCE_MANIFEST.json",
             "install-surfing.sh", "install-surfing.command", "install-surfing.bat",
             "scripts/install_surfing.py", "tests/test_install_surfing.py"]


def main():
    errors = []
    files = [p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.relative_to(ROOT).parts]
    for rel in REQUIRED:
        if not (ROOT / rel).is_file():
            errors.append("missing file: " + rel)
    expected = set(REQUIRED)
    manifest_path = ROOT / "surfing/SOURCE_MANIFEST.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for entry in manifest["files"]:
            rel = Path(entry["path"])
            if rel.is_absolute() or ".." in rel.parts:
                errors.append("unsafe Surfing source path")
                continue
            public_rel = "surfing/" + rel.as_posix()
            expected.add(public_rel)
            source = ROOT / public_rel
            if not source.is_file():
                errors.append("missing Surfing source: " + public_rel)
            elif hashlib.sha256(source.read_bytes()).hexdigest() != entry["sha256"]:
                errors.append("Surfing source differs from manifest: " + public_rel)
    for p in files:
        if p.relative_to(ROOT).as_posix() not in expected:
            errors.append("unexpected public file: " + str(p.relative_to(ROOT)))
    for p in files:
        rel = p.relative_to(ROOT)
        if p.is_symlink():
            errors.append("unexpected symlink: " + str(rel))
        if any(part in {".signing", "build", "output", "inspection", "backups", "run", "__pycache__"} for part in rel.parts):
            errors.append("private/generated directory: " + str(rel))
        if p.name in {"config.json", "config.private.json", "config.android.json", "config.private.yaml", "config.private.yml", "cache.db", ".env", "sing-box", ".DS_Store"} or p.suffix.lower() in {".p12", ".pfx", ".jks", ".keystore", ".pem", ".key", ".log", ".pyc", ".idsig", ".bak"}:
            errors.append("private/generated file: " + str(rel))
        if p.suffix != ".apk":
            raw = p.read_bytes()
            markers = [b"/" + b"Users" + b"/", b"-----BEGIN " + b"PRIVATE KEY-----", b"-----BEGIN " + b"RSA PRIVATE KEY-----"]
            if any(marker in raw for marker in markers):
                errors.append("private host path or key: " + str(rel))
    config = json.loads((ROOT / "device-setup/config.example.json").read_text(encoding="utf-8"))
    proxy = [n for n in config["outbounds"] if n["type"] not in ("selector", "urltest", "direct", "block", "dns")]
    if len(proxy) != 1 or proxy[0].get("server") != "example.invalid" or proxy[0].get("password") != "REPLACE_WITH_YOUR_NODE_PASSWORD":
        errors.append("template must contain exactly one placeholder proxy")
    if config["experimental"]["clash_api"].get("secret") != "REPLACE_WITH_RANDOM_API_SECRET":
        errors.append("template API secret must be a placeholder")
    surfing_config = ROOT / "surfing/box_bll/clash/config.yaml"
    if surfing_config.is_file():
        text = surfing_config.read_text(encoding="utf-8")
        for marker in ["server: example.invalid", "password: REPLACE_WITH_YOUR_NODE_PASSWORD",
                       "secret: REPLACE_WITH_RANDOM_API_SECRET", "allow-lan: false",
                       "external-controller: 127.0.0.1:9090"]:
            if marker not in text:
                errors.append("Surfing placeholder or local API setting missing: " + marker.split(":")[0])
    apk = ROOT / "releases/singbox-manager-1.0.1.apk"
    if apk.is_file():
        with zipfile.ZipFile(apk) as z:
            if any("config" in n.lower() or n.endswith((".p12", ".jks", ".key")) for n in z.namelist()):
                errors.append("unexpected configuration or key resource in APK")
            if z.read("assets/index.html") != (ROOT / "manager-apk/assets/index.html").read_bytes():
                errors.append("APK dashboard differs from published source")
        sums = ROOT / "releases/SHA256SUMS"
        if sums.is_file():
            expected = sums.read_text().split()[0]
            if expected != hashlib.sha256(apk.read_bytes()).hexdigest():
                errors.append("APK SHA256 mismatch")
    if errors:
        print("\n".join("FAIL: " + e for e in errors))
        return 1
    print("PASS: public file layout, Surfing source manifest, placeholder configurations, APK dashboard and checksum")
    print("Review the full tree before publishing; this check cannot identify every possible secret.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
