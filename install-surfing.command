#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)" || exit 1
bash "$SCRIPT_DIR/install-surfing.sh" "$@"
result=$?
printf '\n%s\n' '按回车关闭此窗口。'
read -r _
exit "$result"
