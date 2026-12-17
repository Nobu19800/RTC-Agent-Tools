#!/usr/bin/env bash
set -eo pipefail

if [[ ${1:-} != --clean-environment ]]; then
    exec env -i HOME="$HOME" USER="${USER:-$(id -un)}" PATH=/usr/bin:/bin LANG=C.UTF-8 \
        bash "$0" --clean-environment
fi

source /opt/ros/galactic/setup.bash
if [[ $ROS_DISTRO != galactic ]]; then
    echo 'ROS 2 Galactic setup failed.' >&2
    exit 1
fi
for tool in git colcon cmake g++; do
    command -v "$tool" >/dev/null || { echo "Missing build tool: $tool" >&2; exit 1; }
done
for package in ament_cmake rclcpp tf2 tf2_ros sensor_msgs geometry_msgs nav_msgs; do
    ros2 pkg prefix "$package" >/dev/null || { echo "Missing Galactic package: $package" >&2; exit 1; }
done

workspace="$HOME/myagv_galactic_ws"
repo="$workspace/src/myagv_ros2"
upstream=https://github.com/elephantrobotics/myagv_ros2.git
mkdir -p "$workspace/src"
if [[ ! -e $repo ]]; then
    git clone --depth 1 --branch galactic-JN "$upstream" "$repo"
fi
if [[ $(git -C "$repo" remote get-url origin) != "$upstream" ||
      $(git -C "$repo" branch --show-current) != galactic-JN ]]; then
    echo "Unexpected repository or branch: $repo" >&2
    exit 1
fi
git -C "$repo" rev-parse HEAD
cd "$workspace"
colcon build --base-paths "$repo/myagv_odometry" --packages-select myagv_odometry \
    --executor sequential --cmake-args -DBUILD_TESTING=OFF
source "$workspace/install/local_setup.bash"
prefix=$(ros2 pkg prefix myagv_odometry)
test "$prefix" = "$workspace/install/myagv_odometry"
test -x "$prefix/lib/myagv_odometry/myagv_odometry_node"
ros2 pkg executables myagv_odometry | grep -Fx 'myagv_odometry myagv_odometry_node'
