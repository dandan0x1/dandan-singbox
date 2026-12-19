#!/usr/bin/env python3
"""Adapt a local private sing-box JSON to this Android root service contract.

SPDX-License-Identifier: GPL-3.0-only
No subscription fetching, device access, or service changes are performed.
"""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import secrets
import tempfile


def adapt(config, lan_excludes, allow_example=False):
    inbounds = config.get("inbounds")
    outbounds = config.get("outbounds")
    if not isinstance(inbounds, list) or not isinstance(outbounds, list):
        raise ValueError("source must contain inbounds and outbounds arrays")
    if not any(i.get("type") == "tun" for i in inbounds):
        raise ValueError("source must contain a TUN inbound; start with config.example.json")
    if not any(o.get("type") not in ("selector", "urltest", "direct", "block", "dns") for o in outbounds):
        raise ValueError("source must contain a proxy node")
    for node in outbounds:
        if node.get("type") in ("selector", "urltest", "direct", "block", "dns"):
            continue
        encoded = json.dumps(node)
        if not allow_example and ("REPLACE_" in encoded or node.get("server", "").endswith(".invalid")):
            raise ValueError("replace all example node credentials first; --allow-example is for syntax checks only")
    route = config.setdefault("route", {})
    rules = route.setdefault("rules", [])
    if not isinstance(rules, list):
        raise ValueError("route.rules must be an array")
    config["log"] = {"level": "warn", "timestamp": True}
    for inbound in inbounds:
        if inbound.get("type") == "mixed":
            inbound.update(listen="127.0.0.1", listen_port=7890)
        if inbound.get("type") == "tun":
            inbound.update(interface_name="singtun0", auto_route=True, auto_redirect=False,
                           strict_route=True, iproute2_table_index=20220,
                           iproute2_rule_index=9000, exclude_uid=[0])
            if lan_excludes:
                inbound["route_exclude_address"] = list(dict.fromkeys(
                    inbound.get("route_exclude_address", []) + lan_excludes))
    if not any(i.get("type") == "mixed" for i in inbounds):
        inbounds.append({"type": "mixed", "tag": "mixed-in", "listen": "127.0.0.1", "listen_port": 7890})
    config["inbounds"] = [i for i in inbounds if i.get("tag") != "android-dns4"]
    config["inbounds"].append({"type": "direct", "tag": "android-dns4", "listen": "127.0.0.1", "listen_port": 1053})
    dns_rule = {"inbound": ["android-dns4"], "action": "hijack-dns"}
    route["rules"] = [r for r in rules if r != dns_rule]
    if not any(r.get("action") == "sniff" for r in route["rules"]):
        route["rules"].insert(0, {"action": "sniff"})
    if not any(r.get("action") == "hijack-dns" and r.get("port") == 53 for r in route["rules"]):
        route["rules"].insert(0, {"port": 53, "action": "hijack-dns"})
    route["rules"].insert(0, dns_rule)
    route["auto_detect_interface"] = True
    for outbound in outbounds:
        if outbound.get("tag") == "🚀 节点选择" and "🎈 自动选择" in outbound.get("outbounds", []):
            outbound["default"] = "🎈 自动选择"
    dns = config.get("dns", {})
    if not isinstance(dns.get("servers"), list):
        raise ValueError("source must contain dns.servers; start with config.example.json")
    for server in dns["servers"]:
        if server.get("tag") == "Local-DNS":
            server.clear()
            server.update(tag="Local-DNS", type="udp", server="223.5.5.5",
                          server_port=53, routing_mark=0x2024)
        elif server.get("type") in ("udp", "tcp", "https", "tls", "quic", "h3") and not server.get("detour"):
            server["routing_mark"] = 0x2024
    api = config.setdefault("experimental", {}).setdefault("clash_api", {})
    for field in ("external_ui", "external_ui_download_url", "external_ui_download_detour"):
        api.pop(field, None)
    api["external_controller"] = "127.0.0.1:9090"
    api["secret"] = secrets.token_urlsafe(32)
    return config


def main():
    base = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=base / "config.example.json")
    parser.add_argument("--output", type=Path, default=base / "config.android.json")
    parser.add_argument("--lan-exclude", action="append", default=[], metavar="CIDR")
    parser.add_argument("--allow-example", action="store_true", help="allow non-working placeholder nodes for syntax checks")
    parser.add_argument("--force", action="store_true", help="replace an existing output file")
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("source and output must be different files")
    if args.output.exists() and not args.force:
        parser.error("output already exists; use --force to replace it")
    try:
        cidrs = [str(ipaddress.ip_network(c, strict=False)) for c in args.lan_exclude]
        config = json.loads(args.source.read_text(encoding="utf-8"))
        config = adapt(config, cidrs, args.allow_example)
        payload = json.dumps(config, ensure_ascii=False, indent=2) + "\n"
        args.output.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".private-config-", dir=args.output.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(payload)
            os.chmod(tmp, 0o600)
            if args.force:
                os.replace(tmp, args.output)
            else:
                # link() fails atomically if another writer created output meanwhile.
                os.link(tmp, args.output)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        print("Private Android configuration created (mode 600); source unchanged. No device changes performed.")
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        # Avoid echoing configuration or credentials through exception messages.
        if isinstance(exc, (json.JSONDecodeError, OSError, TypeError, KeyError, AttributeError)):
            parser.error("cannot process source/output; check paths, permissions and JSON structure")
        parser.error(str(exc))


if __name__ == "__main__":
    main()

