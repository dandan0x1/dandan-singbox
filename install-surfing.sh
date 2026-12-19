#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if ! command -v python3 >/dev/null 2>&1; then
  printf '%s\n' '需要 Python 3.9+。请先从 https://www.python.org/downloads/ 安装 Python。' >&2
  exit 1
fi
export PYTHONDONTWRITEBYTECODE=1
exec python3 "$SCRIPT_DIR/scripts/install_surfing.py" "$@"
