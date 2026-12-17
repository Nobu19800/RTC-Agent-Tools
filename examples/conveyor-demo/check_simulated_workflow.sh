#!/usr/bin/env bash
set -eo pipefail
src=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
insp="$src/../orin-image-service"
: "${CONVEYOR_COOKBOOK_RECIPE:?Set the cookbook recipe directory}"
: "${CONVEYOR_OPENRTM_DEPS:?Set the service-port OpenRTM prefix}"
: "${CONVEYOR_CALC_IDL:?Set the path to the upstream SpreadSheet.idl}"
out=$(mktemp -d)
export CONVEYOR_CALC_PID_FILE="$out/calc-process-group"
cleanup() {
    if [[ -n ${plant_pid:-} ]]; then
        kill "$plant_pid" 2>/dev/null || true
        wait "$plant_pid" 2>/dev/null || true
    fi
    if [[ -s "$CONVEYOR_CALC_PID_FILE" ]]; then
        calc_group=$(cat "$CONVEYOR_CALC_PID_FILE")
        if [[ $calc_group =~ ^[1-9][0-9]+$ ]]; then
            kill -TERM -- "-$calc_group" 2>/dev/null || true
        fi
    fi
    rm -r -- "$out"
}
trap cleanup EXIT
d="$CONVEYOR_OPENRTM_DEPS"
arm="$d/OpenRTM-aist/src/lib/rtm/ext/rtmManipulator"
cd "$out"
omniidl -bpython -I"$insp" -I"$arm" -I"$d/OpenRTM-aist/src/lib/rtm/idl" \
    "$insp/InspectionCapture.idl" "$insp/ConveyorInspection.idl" \
    "$src/ConveyorDemoTypes.idl" "$CONVEYOR_CALC_IDL" \
    "$arm/ManipulatorCommonInterface_DataTypes.idl" \
    "$arm/ManipulatorCommonInterface_Common.idl" "$arm/ManipulatorCommonInterface_Middle.idl"
extra_pythonpath=${PYTHONPATH:-}
source "${HAKO_FOUNDATION:-$HOME/hakoniwa-wsl-run/work-wsl/foundation}/activate" >/dev/null
p="$d/python"
export PYTHONPATH="$HAKONIWA_HOME/share/hakoniwa/python:$HAKONIWA_HOME/install/python/lib/python3.12/site-packages:$out:$insp:$p:$p/OpenRTM_aist:$p/OpenRTM_aist/utils:$p/OpenRTM_aist/RTM_IDL:$d/OpenRTM-aist-Python/OpenRTM_aist/examples/ServiceTransport/ORiN2:${PICK_VENV:-$HOME/.venvs/cookbook-pick}/lib/python3.12/site-packages${PYTHONPATH:+:$PYTHONPATH}${extra_pythonpath:+:$extra_pythonpath}"
if [[ " $* " == *" --native-pdu "* ]]; then
    printf '{"shm_type":"mmap","core_mmap_path":"%s","asset_timeout_usec":30000000}
' "$out" > "$out/core.json"
    export HAKO_CONFIG_PATH="$out/core.json"
    cd "$src"
    plant_options=()
    if [[ ${CONVEYOR_LIVE_VIEW:-0} == 1 ]]; then
        plant_options+=(--view)
    fi
    plant_log=${CONVEYOR_PLANT_LOG:-"$out/plant.log"}
    /usr/bin/python3 "$src/ConveyorPlant.py" "${plant_options[@]}" > "$plant_log" 2>&1 &
    plant_pid=$!
    for _ in {1..100}; do
        grep -q 'WAIT RUNNING' "$plant_log" && break
        kill -0 "$plant_pid" 2>/dev/null || { cat "$plant_log"; exit 1; }
        sleep 0.05
    done
    hako-cmd start
    for _ in {1..100}; do
        grep -q 'start simulation' "$plant_log" && break
        kill -0 "$plant_pid" 2>/dev/null || { cat "$plant_log"; exit 1; }
        sleep 0.05
    done
fi
/usr/bin/python3 "$src/check_simulated_workflow.py" "$@"
