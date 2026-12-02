#!/usr/bin/env bash
set -euo pipefail
[[ $# == 1 && $1 =~ ^[a-zA-Z0-9_-]+$ ]] || {
    echo 'Usage: bash console_output.sh COMPONENT_ID' >&2
    exit 2
}
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
exec tail -n 20 -F -- "logs/$1.log"
