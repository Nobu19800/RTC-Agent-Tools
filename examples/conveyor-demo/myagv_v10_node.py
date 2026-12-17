"""ROS 2 driver for the legacy myAGV serial protocol."""
import argparse
import math
import time

import rclpy
import serial
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node


HEADER = bytes.fromhex('fe fe')
REPORT_START = bytes.fromhex('fe fe 01 06 01 08')
FRAME_SIZE = 29
COMMAND_TIMEOUT = 0.25


def read_frames(buffer, *, include_raw=False):
    while True:
        start = buffer.find(HEADER)
        if start < 0:
            buffer[:] = buffer[-1:] if buffer.endswith(HEADER[:1]) else b''
            return
        del buffer[:start]
        if len(buffer) < FRAME_SIZE:
            return
        payload = buffer[2:FRAME_SIZE]
        if sum(payload[:-1]) & 255 == payload[-1]:
            del buffer[:FRAME_SIZE]
            velocity = tuple((v - 128) / 100 for v in payload[:3])
            yield (velocity, HEADER + payload) if include_raw else velocity
        else:
            del buffer[0]


def speed_frame(velocity):
    values = bytes(128 + int(round(value * 100)) for value in velocity)
    return HEADER + values + bytes((sum(values) & 255,))


class MyAgvV10(Node):
    def __init__(self, port, enable_motion, *, serial_port=None,
                 node_name='myagv_odometry_node'):
        super().__init__(node_name)
        self.enable_motion = enable_motion
        self.buffer = bytearray()
        self.command = (0., 0., 0.)
        self.command_at = self.sample_at = self.sent_at = float('-inf')
        self.x = self.y = self.yaw = 0.
        self.moving = False
        self.motion_fault = False
        self.last_sent_command = (0., 0., 0.)
        self.publisher = self.create_publisher(Odometry, 'odom', 20)
        self.create_subscription(Twist, 'cmd_vel', self.receive_command, 10)
        self.serial = serial_port
        if self.serial is None:
            self.serial = serial.Serial(port=None, baudrate=115200, timeout=0,
                                        write_timeout=0.1, exclusive=True)
            self.serial.port = port
            self.serial.rts = False
            self.serial.open()
        try:
            self.serial.reset_input_buffer()
            self.serial.write(REPORT_START)
            self.create_timer(0.02, self.step)
        except Exception:
            self.serial.close()
            raise

    def receive_command(self, message):
        velocity = (message.linear.x, message.linear.y, message.angular.z)
        now = time.monotonic()
        if self.enable_motion and not self.motion_fault and now-self.sample_at < COMMAND_TIMEOUT:
            self.command = tuple(max(-0.1, min(0.1, v)) for v in velocity) if all(
                math.isfinite(v) for v in velocity) else (0., 0., 0.)
            self.command_at = now

    def step(self):
        now = time.monotonic()
        self.buffer.extend(self.serial.read(min(4096, self.serial.in_waiting)))
        samples = list(read_frames(self.buffer, include_raw=True))
        if samples:
            self.publish_sample(samples[-1][0], now)
        if self.enable_motion and self.moving and not self.motion_fault:
            excessive = next(((velocity, frame) for velocity, frame in samples
                              if math.hypot(*velocity[:2]) > 0.10 or abs(velocity[2]) > 0.15),
                             None)
            if excessive is not None or now-self.sample_at > COMMAND_TIMEOUT:
                previous_command = speed_frame(self.last_sent_command)
                self.motion_fault = True
                self.command_at = float('-inf')
                self.send_command((0., 0., 0.), now)
                self.get_logger().error(
                    'Motion disabled until restart: excessive measured speed'
                    f' (vx, vy, wz={excessive[0]}, tx={previous_command.hex(" ")},'
                    f' rx={excessive[1].hex(" ")})'
                    if excessive is not None else
                    'Motion disabled until restart: telemetry lost')
        if self.enable_motion:
            fresh = (not self.motion_fault
                     and max(now-self.command_at, now-self.sample_at) <= COMMAND_TIMEOUT)
            if not fresh:
                self.command_at = float('-inf')
            command = self.command if fresh else (0., 0., 0.)
            due = now-self.sent_at >= 0.1
            stopping = any(self.last_sent_command) and not any(command)
            if stopping or (due and (any(command) or self.moving)):
                self.moving = self.moving or any(command)
                self.send_command(command, now)

    def send_command(self, command, now):
        self.write_velocity(command)
        self.last_sent_command = command
        self.sent_at = now

    def write_velocity(self, command):
        self.serial.write(speed_frame(command))

    def publish_sample(self, velocity, now):
        vx, vy, wz = velocity
        dt = now - self.sample_at
        if dt <= COMMAND_TIMEOUT:
            self.x += (vx*math.cos(self.yaw) - vy*math.sin(self.yaw))*dt
            self.y += (vx*math.sin(self.yaw) + vy*math.cos(self.yaw))*dt
            self.yaw += wz*dt
        self.sample_at = now
        msg = Odometry()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = 'odom'
        msg.child_frame_id = 'base_footprint'
        msg.pose.pose.position.x = self.x
        msg.pose.pose.position.y = self.y
        msg.pose.pose.orientation.z = math.sin(self.yaw/2)
        msg.pose.pose.orientation.w = math.cos(self.yaw/2)
        msg.twist.twist.linear.x, msg.twist.twist.linear.y, msg.twist.twist.angular.z = velocity
        self.publisher.publish(msg)

    def close(self):
        try:
            if self.moving:
                for _ in range(3):
                    self.write_velocity((0., 0., 0.))
                    time.sleep(0.05)
        finally:
            self.serial.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', default='/dev/ttyS0')
    parser.add_argument('--enable-motion', action='store_true')
    args = parser.parse_args()
    rclpy.init()
    node = None
    try:
        node = MyAgvV10(args.port, args.enable_motion)
        node.get_logger().info('Serial and ROS endpoints initialized. Waiting for legacy telemetry.')
        rclpy.spin(node)
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        pass
    finally:
        if node is not None:
            try:
                node.close()
            finally:
                node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
