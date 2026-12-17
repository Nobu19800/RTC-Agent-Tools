#!/usr/bin/env bash
set -eo pipefail

source /opt/ros/galactic/setup.bash
[[ $ROS_DISTRO == galactic ]]
original="$HOME/myagv_galactic_ws/src/myagv_ros2"
workspace=$(mktemp -d "$HOME/myagv_telemetry_ws.XXXXXXXX")
source_dir="$workspace/src/myagv_odometry"
mkdir -p "$source_dir"
git -C "$original" archive HEAD myagv_odometry | tar -x -C "$workspace/src"
git -C "$original" rev-parse HEAD

python3 - "$source_dir/src/myAGV.cpp" <<'PY'
import pathlib
import sys

path = pathlib.Path(sys.argv[1])
source = path.read_text(encoding='utf-8')
for declaration in ('void MyAGV::restore()', 'void MyAGV::writeSpeed(double movex, double movey, double rot)'):
    signature = declaration + '\n{'
    if source.count(signature) != 1:
        raise SystemExit(f'Unexpected upstream source: {declaration}')
    start = source.index(signature) + len(signature)
    end = source.index('\n}', start)
    source = source[:start] + '\n    // Disabled in the telemetry-only build.' + source[end:]
for call in ('    restore(); //first restore,abort current err,don\'t restore',
             '        writeSpeed(linearX, linearY, angularZ);'):
    if source.count(call) != 1:
        raise SystemExit(f'Unexpected upstream call site: {call}')
    source = source.replace(call, '')
path.write_text(source, encoding='utf-8')
PY

cd "$workspace"
colcon build --base-paths "$source_dir" --packages-select myagv_odometry \
    --executor sequential --cmake-args -DBUILD_TESTING=OFF
source "$workspace/install/local_setup.bash"
[[ $(ros2 pkg prefix myagv_odometry) == "$workspace/install/myagv_odometry" ]]
echo "Telemetry workspace: $workspace"
export ROS_DOMAIN_ID=73
export ROS_LOCALHOST_ONLY=0
exec timeout --signal=INT --kill-after=5 180 \
    "$workspace/install/myagv_odometry/lib/myagv_odometry/myagv_odometry_node"
