# Connecting RTCs to ROS 1 nodes

## Design and deployment

- Set `data.moduleKind: ros1` for a ROS 1 node in Designer v2. Record the deployment host, ROS Master URL, topic names, message types, and directions in the design. Check the node kind and connections in the saved session readback.
- For Python RTCs, check the existing OpenRTM-aist Python `ROSTransport`. Connect typed RTC DataPorts using converters for the required directions and add only the missing conversions. This path needs no standalone adapter. First check that the deployment's Python can import `rosgraph`, `rospy`, `roslib`, `genpy`, and the required ROS 1 message classes.
- In a multi-host deployment, verify reachability to the ROS Master and to the XML-RPC and TCPROS addresses and ports advertised by each peer. Check the return path when using WSL2 NAT.

## myAGV 2023 Jetson Nano verification example

1. Use the installed ROS 1 Noetic `myagv_odometry_node` as provided. Identify its executable and launch settings, and check for another driver using the serial port before startup.
2. Start without publishing motion commands. Check the `/cmd_vel` subscription, the advertised `/odom` publisher, and actual message delivery separately. The installed revision tested uses the first 200 samples for gyro calibration. Its first output arrived after about 15 seconds. Allow about 30 seconds when checking that revision.
3. For a direct connection, convert `RTC::TimedVelocity2D` to `geometry_msgs/Twist` on `/cmd_vel` and convert `nav_msgs/Odometry` on `/odom` to `ConveyorDemo::AgvOdometry`. See the [existing converters](../../../examples/conveyor-demo/ConveyorRos1Serializers.py) and [connection settings](../../../examples/conveyor-demo/connect_transports.py). Set `CONVEYOR_ROS_VERSION=1` when starting the process-manager RTC and pass `--ros-version 1` to the connection script. Verify that the RTC process loads `ROSTransport`.
4. Report ROS 1-only verification separately from end-to-end verification with the deployed RTC. For the end-to-end check, confirm actual odometry reaches the RTC and an explicit zero command reaches the ROS 1 node. Operate the vehicle only when separately instructed.
5. When testing motion, record the command and reported velocity, and verify the stop after a zero command. To assess distance accuracy, compare the stopped odometry displacement with a floor measurement. Keep the speed samples or their sum and count if a mean is needed.
