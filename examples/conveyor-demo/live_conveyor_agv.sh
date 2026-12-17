#!/usr/bin/env bash
set -eo pipefail
source /opt/ros/noetic/setup.bash
source "$HOME/myagv_ros/devel/setup.bash"
export ROS_MASTER_URI=http://10.203.77.2:11329 ROS_IP=10.203.77.2
stop="/tmp/rtc-conveyor-$1.stop"
if ss -ltnH 'sport = :11329' | grep -q .; then
    echo 'Port 11329 is already in use' >&2
    exit 1
fi
owned_vpn=$(printf %s "$3" | base64 -d | bash -s -- remote)
roscore -p 11329 &
master=$!
cleanup() {
    kill -INT "$master" 2>/dev/null || true
    wait "$master" || true
    if [[ -n $owned_vpn ]]; then sudo -n ip link del "$owned_vpn"; fi
    rm -f -- "$stop"
}
trap cleanup EXIT
for _ in {1..50}; do
    [[ ! -e "$stop" ]] || exit 0
    if timeout 2 rosparam list >/dev/null 2>&1; then break; fi
    kill -0 "$master"
    sleep .2
done
timeout 2 rosparam list >/dev/null
for _ in {1..8}; do
    [[ ! -e "$stop" ]] || exit 0
    if ping -I 10.203.77.2 -c 1 -W 1 10.203.77.1 >/dev/null; then break; fi
done
ping -I 10.203.77.2 -c 1 -W 2 10.203.77.1 >/dev/null
python3 -u -c "$(printf %s "$2" | base64 -d)" "$stop"
