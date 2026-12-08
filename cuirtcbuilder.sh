#!/usr/bin/env bash
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
for argument in "$@"; do
    if [[ $argument == --java8 ]]; then
        exec "${PYTHON:-python3}" "$root/scripts/run_cuirtcbuilder.py" "$@"
    fi
done
if [[ -z ${JAVA_HOME:-} ]]; then
    major() {
        "$1" -version 2>&1 | sed -nE 's/.*version "(1\.)?([0-9]+).*/\2/p' | head -n 1
    }
    version=$(major java || true)
    if (( ${version:-0} < 11 )); then
        newest=10
        for candidate in /usr/lib/jvm/*; do
            [[ -x $candidate/bin/java && -x $candidate/bin/javac ]] || continue
            version=$(major "$candidate/bin/java" || true)
            if (( ${version:-0} > newest )); then
                newest=$version
                JAVA_HOME=$candidate
            fi
        done
        export JAVA_HOME
    fi
fi
exec "${PYTHON:-python3}" "$root/scripts/run_cuirtcbuilder.py" "$@"
