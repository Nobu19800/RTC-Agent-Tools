"""Run the legacy myAGV ROS 2 node with pymycobot 3.3.5."""
import argparse

import rclpy
from pymycobot.myagv import MyAgv

from myagv_v10_node import MyAgvV10, speed_frame


class MyAgvPymycobot(MyAgvV10):
    def __init__(self, agv, enable_motion):
        self.agv = agv
        # Use the shared fixed-length decoder because 3.3.5 overreads reports.
        port = agv._serial_port
        port.timeout = 0
        port.write_timeout = 0.1
        super().__init__(None, enable_motion, serial_port=port,
                         node_name='myagv_pymycobot_telemetry')

    def write_velocity(self, command):
        encoded = speed_frame(command)[2:5]
        if encoded == bytes((128, 128, 128)):
            self.agv.stop()
        else:
            # One packet, so ROS callbacks and the watchdog can keep running.
            self.agv._mesg(*encoded)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', default='/dev/ttyS0')
    parser.add_argument('--enable-motion', action='store_true')
    args = parser.parse_args()
    rclpy.init()
    node = None
    agv = None
    try:
        agv = MyAgv(args.port, baudrate=115200)
        if args.enable_motion and not callable(getattr(agv, '_mesg', None)):
            raise RuntimeError('Motion requires the pymycobot 3.3.5 single-frame API')
        node = MyAgvPymycobot(agv, args.enable_motion)
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        try:
            if node is not None:
                try:
                    node.close()
                finally:
                    node.destroy_node()
            elif agv is not None:
                agv._serial_port.close()
        finally:
            rclpy.try_shutdown()


if __name__ == '__main__':
    main()
