#!/system/bin/sh
BASE=/data/adb/singbox-root
BIN="$BASE/sing-box"
PIDFILE="$BASE/run/sing-box.pid"
umask 077
mkdir -p "$BASE/run"

flush_dns_cache() {
    # Stable Android 17 IDnsResolver transaction 11 is flushNetworkCache(netId).
    dumpsys dnsresolver | while read -r key value rest; do
        [ "$key" = "NetId:" ] || continue
        case "$value" in ''|*[!0-9]*) continue ;; esac
        service call dnsresolver 11 i32 "$value"
    done > "$BASE/run/dns-flush.log" 2>&1
}

dns_cleanup() {
    for proto in udp tcp; do
        while /system/bin/ip6tables -w 5 -t filter -D OUTPUT -p "$proto" --dport 53 -j SBR_DNS_FALLBACK 2>/dev/null; do :; done
    done
    /system/bin/ip6tables -w 5 -t filter -F SBR_DNS_FALLBACK 2>/dev/null
    /system/bin/ip6tables -w 5 -t filter -X SBR_DNS_FALLBACK 2>/dev/null
    for xt in /system/bin/iptables /system/bin/ip6tables; do
        for proto in udp tcp; do
            while "$xt" -w 5 -t mangle -D OUTPUT -p "$proto" --dport 53 -j SBR_DNS 2>/dev/null; do :; done
        done
        "$xt" -w 5 -t mangle -F SBR_DNS 2>/dev/null
        "$xt" -w 5 -t mangle -X SBR_DNS 2>/dev/null
    done
    for proto in udp tcp; do
        while /system/bin/iptables -w 5 -t nat -D OUTPUT -p "$proto" --dport 53 -j SBR_DNS 2>/dev/null; do :; done
    done
    /system/bin/iptables -w 5 -t nat -F SBR_DNS 2>/dev/null
    /system/bin/iptables -w 5 -t nat -X SBR_DNS 2>/dev/null
    while /system/bin/ip6tables -w 5 -t mangle -D PREROUTING -m mark --mark 0x2025/0xffffffff -j SBR_DNS_IN 2>/dev/null; do :; done
    /system/bin/ip6tables -w 5 -t mangle -F SBR_DNS_IN 2>/dev/null
    /system/bin/ip6tables -w 5 -t mangle -X SBR_DNS_IN 2>/dev/null
    ip -4 rule del pref 8999 fwmark 0x2025/0xffffffff lookup 20221 2>/dev/null
    ip -6 rule del pref 8999 fwmark 0x2025/0xffffffff lookup 20221 2>/dev/null
    ip -4 route del default dev singtun0 table 20221 2>/dev/null
    ip -6 route flush table 20221 2>/dev/null
    return 0
}

dns_enable() {
    # Intercept Android's IPv4 system resolver without changing its settings.
    /system/bin/iptables -w 5 -t nat -N SBR_DNS || return 1
    /system/bin/iptables -w 5 -t nat -A SBR_DNS -m mark --mark 0x2024/0xffffffff -j RETURN || return 1
    for proto in udp tcp; do
        /system/bin/iptables -w 5 -t nat -A SBR_DNS -p "$proto" -j REDIRECT --to-ports 1053 || return 1
        /system/bin/iptables -w 5 -t nat -I OUTPUT 1 -p "$proto" --dport 53 -j SBR_DNS || return 1
    done
    # IPv6 link-local DNS redirection fails on this device. Fail fast so Android
    # uses its IPv4 resolver, which is intercepted above; keep IPv6 traffic enabled.
    /system/bin/ip6tables -w 5 -t filter -N SBR_DNS_FALLBACK || return 1
    /system/bin/ip6tables -w 5 -t filter -A SBR_DNS_FALLBACK -m mark --mark 0x2024/0xffffffff -j RETURN || return 1
    /system/bin/ip6tables -w 5 -t filter -A SBR_DNS_FALLBACK -j REJECT --reject-with icmp6-port-unreachable || return 1
    for proto in udp tcp; do
        /system/bin/ip6tables -w 5 -t filter -I OUTPUT 1 -p "$proto" --dport 53 -j SBR_DNS_FALLBACK || return 1
    done
}

running_pid() {
    [ -f "$PIDFILE" ] || return 1
    p=$(cat "$PIDFILE")
    case "$p" in ''|*[!0-9]*) return 1 ;; esac
    [ "$(readlink /proc/$p/exe 2>/dev/null)" = "$BIN" ] || return 1
    kill -0 "$p" 2>/dev/null || return 1
    echo "$p"
}

stop_core() {
    dns_cleanup
    p=$(running_pid) || { flush_dns_cache; echo stopped; return 0; }
    kill -TERM "$p" || return 1
    n=0
    while kill -0 "$p" 2>/dev/null && [ "$n" -lt 100 ]; do
        sleep 0.1
        n=$((n + 1))
    done
    if kill -0 "$p" 2>/dev/null; then
        echo "Graceful stop timed out; inspect before forcing exit."
        return 1
    fi
    rm -f "$PIDFILE"
    flush_dns_cache
    echo stopped
}

case "$1" in
    check)
        cd "$BASE" || exit 1
        exec "$BIN" check -c "$BASE/config.json"
        ;;
    start)
        [ ! -f "$BASE/disable" ] || { echo disabled; exit 1; }
        if running_pid; then exit 0; fi
        for module in Surfing box4; do
            if [ -d "/data/adb/modules/$module" ] && [ ! -f "/data/adb/modules/$module/disable" ]; then
                echo "Refusing startup: $module is enabled"
                exit 1
            fi
        done
        if pidof clash mihomo sing-box >/dev/null 2>&1; then
            echo "Refusing startup: another proxy core is running"
            exit 1
        fi
        mkdir "$BASE/run/start.lock" 2>/dev/null || exit 1
        trap 'rmdir "$BASE/run/start.lock" 2>/dev/null' EXIT
        cd "$BASE" || exit 1
        "$BIN" check -c "$BASE/config.json" > "$BASE/run/check.log" 2>&1 || exit 1
        [ ! -f "$BASE/run/core.log" ] || mv "$BASE/run/core.log" "$BASE/run/core.previous.log"
        /system/bin/nohup "$BIN" run -c "$BASE/config.json" > "$BASE/run/core.log" 2>&1 < /dev/null &
        echo $! > "$PIDFILE"
        sleep 3
        running_pid || exit 1
        dns_cleanup
        if ! dns_enable; then
            stop_core
            exit 1
        fi
        flush_dns_cache
        ;;
    stop) stop_core ;;
    restart) stop_core && "$0" start ;;
    status) running_pid || { echo stopped; exit 1; } ;;
    disable)
        touch "$BASE/disable"
        stop_core
        ;;
    enable)
        rm -f "$BASE/disable"
        "$0" start
        ;;
    *) echo "Usage: $0 {check|start|stop|restart|status|enable|disable}"; exit 2 ;;
esac
