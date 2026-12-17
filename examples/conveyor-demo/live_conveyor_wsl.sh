#!/usr/bin/env bash
set -eo pipefail
src=$(cd "$(dirname "$0")" && pwd)
run=$(wslpath -u "$1")
work=$(realpath "$src/../../work/conveyor-design")
insp="$src/../orin-image-service"
d="$HOME/rtc-agent-deps/service-port"
arm="$d/OpenRTM-aist/src/lib/rtm/ext/rtmManipulator"
tmp=$(mktemp -d)
cleanup() {
    for pid in "${plant:-}" "${names:-}"; do
        if [[ -n $pid ]]; then kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; fi
    done
    if [[ -s "$tmp/calc-group" ]]; then
        group=$(cat "$tmp/calc-group")
        if [[ $group =~ ^[1-9][0-9]+$ ]]; then kill -TERM -- "-$group" 2>/dev/null || true; fi
    fi
    if [[ -n ${owned_vpn:-} ]]; then sudo -n ip link del "$owned_vpn"; fi
    rm -r -- "$tmp"
}
trap cleanup EXIT
owned_vpn=$(bash "$src/live_conveyor_vpn.sh" local)
source "$HOME/hakoniwa-wsl-run/work-wsl/foundation/activate"
export CONVEYOR_LIVE_MOTION_DIR="$run" CONVEYOR_LIVE_SYNC=1
export CONVEYOR_WSL_IP=$(ip -4 route get 192.168.0.3 | sed -n 's/.* src \([0-9.]*\).*/\1/p')
export CONVEYOR_NAMING_HOST=$(hostname)
export CONVEYOR_WINDOWS_IP=$(ip -4 route show default | awk 'NR==1 {print $3}')
[[ -n $CONVEYOR_WSL_IP && -n $CONVEYOR_WINDOWS_IP ]]
export ROS_MASTER_URI=http://10.203.77.2:11329 ROS_IP=10.203.77.1
export CONVEYOR_ROS_VERSION=1 CONVEYOR_AGV_DISTANCE_M=.12 CONVEYOR_AGV_STOP_DISTANCE_M=.106
export CONVEYOR_AGV_SPEED_MPS=.06 CONVEYOR_SORT_TIMEOUT_S=900
export CONVEYOR_OOORTCS="$work/OOoRTCs" SAL_USE_VCLPLUGIN=gen ORBnativeCharCodeSet=UTF-8
export CONVEYOR_COOKBOOK_RECIPE="$(realpath "$src/../../../..")/hakoniwa-cookbook/recipes/conveyor-pick"
export CONVEYOR_CALC_PID_FILE="$tmp/calc-group"
export PYTHONPATH="$run/idl:$src:$insp:$src/../hakoniwa_transport:$d/python:$d/python/OpenRTM_aist:$d/python/OpenRTM_aist/utils:$d/python/OpenRTM_aist/RTM_IDL:$d/python/OpenRTM_aist/ext/transport/ROSTransport:$HOME/rtc-agent-deps/noetic-python:$HOME/rtc-agent-deps/rtctree-conveyor:$HAKONIWA_HOME/share/hakoniwa/python:$HAKONIWA_HOME/install/python/lib/python3.12/site-packages:$HOME/.venvs/cookbook-pick/lib/python3.12/site-packages${PYTHONPATH:+:$PYTHONPATH}"
mkdir -p "$run/idl" "$tmp/names"
cd "$run/idl"
omniidl -bpython -I"$insp" -I"$arm" -I"$d/OpenRTM-aist/src/lib/rtm/idl" \
    "$insp/InspectionCapture.idl" "$insp/ConveyorInspection.idl" "$src/ConveyorDemoTypes.idl" \
    "$work/SpreadSheet.idl" "$arm"/ManipulatorCommonInterface_{DataTypes,Common,Middle}.idl
cd "$src"
printf '{"shm_type":"mmap","core_mmap_path":"%s","asset_timeout_usec":30000000}\n' "$tmp" > "$tmp/core.json"
export HAKO_CONFIG_PATH="$tmp/core.json"
if [[ -n $(ss -ltnH 'sport = :2820 or sport = :36223') ]]; then
    echo 'Conveyor WSL ports already in use' >&2
    exit 1
fi
omniNames -start 2820 -always -datadir "$tmp/names" > "$run/names.log" 2>&1 &
names=$!
/usr/bin/python3 -u ConveyorPlant.py --view --live-motion-dir "$run" \
    --arm-calibration "$work/cobotta-pick-calibration.json" > "$run/plant.log" 2>&1 &
plant=$!
for _ in {1..150}; do
    grep -q 'WAIT RUNNING' "$run/plant.log" && break
    [[ ! -e "$run/stop" ]]
    kill -0 "$plant" "$names"
    sleep .2
done
grep -q 'WAIT RUNNING' "$run/plant.log"
hako-cmd start
for _ in {1..100}; do
    grep -q 'start simulation' "$run/plant.log" && break
    [[ ! -e "$run/stop" ]]
    kill -0 "$plant" "$names"
    sleep .2
done
grep -q 'start simulation' "$run/plant.log"
printf '%s\n%s\n%s\n' "$CONVEYOR_WSL_IP" "$CONVEYOR_WINDOWS_IP" "$CONVEYOR_NAMING_HOST" > "$run/hosts.tmp"
mv "$run/hosts.tmp" "$run/hosts"
/usr/bin/python3 -u live_conveyor_rtc.py wsl &
rtc=$!
while kill -0 "$rtc" 2>/dev/null; do
    if ! kill -0 "$plant" "$names" 2>/dev/null; then touch "$run/stop"; fi
    sleep .2
done
wait "$rtc"
