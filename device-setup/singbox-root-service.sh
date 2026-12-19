#!/system/bin/sh
# Magisk service.d entry: start only after successful manual verification.
BASE=/data/adb/singbox-root
(
    until [ "$(getprop sys.boot_completed)" = 1 ]; do sleep 3; done
    [ ! -f "$BASE/disable" ] || exit 0
    # Avoid competing with either of the previously installed proxy modules.
    for module in Surfing box4; do
        if [ -d "/data/adb/modules/$module" ] && [ ! -f "/data/adb/modules/$module/disable" ]; then
            echo "Refusing startup: $module is enabled" > "$BASE/run/boot.log"
            exit 1
        fi
    done
    "$BASE/singboxctl.sh" start > "$BASE/run/boot.log" 2>&1
) &
