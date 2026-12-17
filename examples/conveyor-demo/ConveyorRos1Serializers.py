"""ROS 1 wire conversions used by ConveyorProcessManager."""

import ConveyorDemo
import OpenRTM_aist as rtm
import RTC

from genpy import DeserializationError, SerializationError
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
import ROSMessageInfo
from ROSSerializer import ros_deserialize, ros_serialize


class Ros1TwistCodec(rtm.ByteDataStreamBase):
    def serialize(self, data):
        msg = Twist()
        msg.linear.x, msg.linear.y, msg.angular.z = data.data.vx, data.data.vy, data.data.va
        try:
            return self.SERIALIZE_OK, ros_serialize(msg)
        except SerializationError:
            return self.SERIALIZE_ERROR, b''


class Ros1OdometryCodec(rtm.ByteDataStreamBase):
    def deserialize(self, payload, data):
        try:
            if len(payload) < 4 or int.from_bytes(payload[:4], 'little') != len(payload) - 4:
                return self.SERIALIZE_ERROR, data
            msg = ros_deserialize(payload, Odometry)
        except DeserializationError:
            return self.SERIALIZE_ERROR, data
        p, q = msg.pose.pose.position, msg.pose.pose.orientation
        v, w = msg.twist.twist.linear, msg.twist.twist.angular
        return self.SERIALIZE_OK, ConveyorDemo.AgvOdometry(
            msg.header.stamp.secs, msg.header.stamp.nsecs, msg.header.frame_id,
            msg.child_frame_id, p.x, p.y, p.z, q.x, q.y, q.z, q.w,
            v.x, v.y, v.z, w.x, w.y, w.z)


def ConveyorRos1SerializersInit(manager=None):
    for name, rtc_type, ros_type, codec in (
        ('ros:geometry_msgs/Twist', RTC.TimedVelocity2D, Twist, Ros1TwistCodec),
        ('ros:nav_msgs/Odometry', ConveyorDemo.AgvOdometry, Odometry, Ros1OdometryCodec),
    ):
        rtm.SerializerFactories.instance().addSerializer(name, codec, rtc_type)
        ROSMessageInfo.ROSMessageInfoList.instance().addInfo(
            name, ROSMessageInfo.ROSMessageInfo(ros_type))
