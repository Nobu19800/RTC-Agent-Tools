"""Own the manufacturer driver and verify fresh stationary odometry."""
import math
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import rospy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry


def main(stop):
    ending = threading.Event()

    def request_stop(*_):
        ending.set()

    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)
    rospy.init_node('conveyor_driver_guard', disable_signals=True)
    latest = [None]

    def odom(message):
        twist = message.twist.twist
        speeds = (twist.linear.x, twist.linear.y, twist.angular.z)
        latest[0] = (time.monotonic(), all(math.isfinite(v) and abs(v) < .02 for v in speeds))

    subscriber = rospy.Subscriber('/odom', Odometry, odom, queue_size=1)
    publisher = rospy.Publisher('/cmd_vel', Twist, queue_size=1)
    driver = subprocess.Popen([
        os.path.expanduser('~/myagv_ros/devel/lib/myagv_odometry/myagv_odometry_node'),
    ])
    try:
        deadline = time.monotonic() + 30
        stationary_since = None
        while not stop.exists() and not ending.wait(.05):
            if driver.poll() is not None or time.monotonic() >= deadline:
                raise RuntimeError('No fresh stationary odometry from manufacturer node')
            publisher.publish(Twist())
            sample = latest[0]
            now = time.monotonic()
            if sample and sample[1] and now - sample[0] < .3 and publisher.get_num_connections():
                if stationary_since is None:
                    stationary_since = now
                elif now - stationary_since >= 1:
                    break
            else:
                stationary_since = None
        publisher.unregister()
        if not stop.exists() and not ending.is_set():
            print('STATIONARY', flush=True)
        while not stop.exists() and not ending.wait(.2):
            if driver.poll() is not None:
                raise RuntimeError('Manufacturer node exited unexpectedly')
    finally:
        zero = rospy.Publisher('/cmd_vel', Twist, queue_size=1)
        for _ in range(20):
            zero.publish(Twist())
            time.sleep(.05)
        if driver.poll() is None:
            driver.send_signal(signal.SIGINT)
            driver.wait(timeout=15)
        zero.unregister()
        subscriber.unregister()
        rospy.signal_shutdown('conveyor run ended')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
