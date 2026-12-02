#!/usr/bin/env bash
set -euo pipefail
[[ $# == 2 ]] || { echo 'Usage: bash console_input.sh COMPONENT_ID VALUE' >&2; exit 2; }
exec bash "$(dirname -- "${BASH_SOURCE[0]}")/wsl_rtc_process.sh" input "$@"
