#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
action=${1:?operation required}
id=${2:?RTC ID required}
[[ $id =~ ^[a-zA-Z0-9_-]+$ ]]
if [[ $action == start ]]; then
    mkdir -p logs
    exec >>"logs/$id-launch.out" 2>>"logs/$id-launch.err"
fi
source "./config/$id.sh"

state_root=$HOME/.cache/rtc-agent-tools/"$context"
mkdir -p -m 700 -- "$state_root" ./logs
state=$state_root/$id.pid
input=$state_root/$id.stdin
exec 9>"$state_root/$id.lock"
flock -x 9

identity() (
    { read -r stat < "/proc/$1/stat"; } 2>/dev/null || exit 1
    read -ra fields <<< "${stat##*) }"
    [[ ${fields[0]} != Z ]] || exit 1
    printf '%s\n' "${fields[19]}"
)

owned() {
    [[ -f $state ]] || return 1
    read -r pid started < "$state"
    [[ $pid =~ ^[0-9]+$ && $started == "$(identity "$pid")" ]]
}

stop_timing() {
    local ended
    ended=$(date +%s%3N)
    printf '%s\t%s\t%dms\n' "$id" "$1" "$((ended - stop_started))" >> logs/stop-timing.tsv
}

case $action in
    check)
        owned
        if [[ $# == 3 ]]; then
            [[ $3 =~ ^[0-9]+$ ]]
            ss -H -ltnp "sport = :$3" | grep -F "pid=$pid," >/dev/null
        fi
        ;;
    start)
        if owned; then exit 0; fi
        [[ -d $workdir ]]
        command -v "${command[0]}" >/dev/null
        rm -f -- "$state" "$input"
        if [[ $stdin_mode == fifo ]]; then
            mkfifo -m 600 -- "$input"
            exec 8<>"$input"
        else
            exec 8</dev/null
        fi
        rtc_conf=$PWD/config/$id.conf
        if [[ -n $base_config || ${#preloads[@]} -gt 0 ]]; then
            if [[ -n $base_config && $base_config != /* ]]; then
                base_config=$workdir/$base_config
            fi
            merged=$state_root/$id.conf
            {
                if [[ -n $base_config ]]; then
                    cat -- "$base_config"
                    printf '\n'
                fi
                cat -- "$rtc_conf"
                if (( ${#preloads[@]} > 0 )); then
                    existing=
                    if [[ -n $base_config ]]; then
                        existing=$(sed -nE 's/^[[:space:]]*manager\.modules\.preload[[:space:]]*[:=][[:space:]]*(.*)$/\1/p' "$base_config" | tail -n 1)
                    fi
                    modules=$(IFS=,; printf '%s' "${preloads[*]}")
                    printf 'manager.modules.preload: %s%s\n' "${existing:+$existing,}" "$modules"
                fi
            } > "$merged"
            rtc_conf=$merged
        fi
        log=$PWD/logs/$id.log
        options=(-f "$rtc_conf")
        if [[ -n $component_config_key ]]; then
            component_config=$PWD/config/$id.component.conf
            if [[ ${component_config_relative:-0} == 1 ]]; then
                component_config=$(realpath --relative-to="$workdir" -- "$component_config")
            fi
            options+=(-o "$component_config_key:$component_config")
        fi
        (
            cd -- "$workdir"
            exec nohup env "${environment[@]}" "${command[@]}" "${options[@]}"
        ) <&8 >>"$log" 2>&1 8<&- 9>&- &
        pid=$!
        started=$(identity "$pid")
        printf '%s %s\n' "$pid" "$started" > "$state"
        # Keep a foreground WSL invocation attached until this RTC exits.
        flock -u 9
        wait "$pid"
        ;;
    input)
        owned
        [[ $stdin_mode == fifo && -p $input ]]
        timeout 2 bash -c 'printf "%s\n" "$1" > "$2"' bash "${3:?input required}" "$input"
        ;;
    term)
        stop_started=$(date +%s%3N)
        trap 'stop_timing process_term' EXIT
        if [[ -f $state ]]; then
            if owned; then
                [[ $(readlink -f "/proc/$pid/exe") == "$(readlink -f "$(command -v "${command[0]}")")" ]]
                kill -TERM "$pid"
                for ((attempt=0; attempt<20; attempt++)); do
                    if ! owned; then break; fi
                    sleep 0.5
                done
                if owned; then
                    echo "RTC $id is still running (PID $pid)." >&2
                    exit 1
                fi
            fi
            rm -f -- "$state" "$input"
        fi
        ;;
    wait-exit|terminate-after-unregister)
        stop_started=$(date +%s%3N)
        trap 'stop_timing process_wait' EXIT
        for ((attempt=0; attempt<20; attempt++)); do
            if ! owned; then
                rm -f -- "$state" "$input"
                exit 0
            fi
            sleep 0.5
        done
        if [[ $action == terminate-after-unregister ]] && owned &&
            [[ $(readlink -f "/proc/$pid/exe") == "$(readlink -f "$(command -v "${command[0]}")")" ]]; then
            stop_timing before_term
            kill -TERM "$pid"
            for ((attempt=0; attempt<20; attempt++)); do
                if ! owned; then
                    rm -f -- "$state" "$input"
                    exit 0
                fi
                sleep 0.5
            done
        fi
        echo "RTC $id is still running (PID $pid)." >&2
        exit 1
        ;;
    *)
        exit 2
        ;;
esac
