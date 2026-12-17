"""Custom serializers for the PDU and ROS 2 boundaries."""
import struct

import ConveyorDemo
import OpenRTM_aist as rtm
import RTC

from pdu_contract import CHANNELS, decode, encode


PDU_TYPES = {
    'belt_speed': RTC.TimedDouble, 'enable': RTC.TimedBoolean,
    'spawn_object': ConveyorDemo.SpawnObject, 'object_detected': ConveyorDemo.ObjectDetected,
    'object_pose': ConveyorDemo.ObjectPose, 'object_count': RTC.TimedLong,
}


class PduCodec(rtm.ByteDataStreamBase):
    def __init__(self, name):
        self.name = name
        self.channel = CHANNELS[name]

    def serialize(self, data):
        try:
            return self.SERIALIZE_OK, encode(self.name, (getattr(data, f) for f in self.channel.fields))
        except (AttributeError, ValueError, OverflowError, TypeError, struct.error):
            return self.SERIALIZE_ERROR, b''

    def deserialize(self, payload, data):
        try:
            values = decode(self.name, payload)
        except (ValueError, TypeError, struct.error):
            return self.SERIALIZE_ERROR, data
        for field, value in zip(self.channel.fields, values, strict=True):
            setattr(data, field, value)
        if hasattr(data, 'tm'):
            data.tm = RTC.Time(0, 0)
        return self.SERIALIZE_OK, data


def ConveyorPduSerializersInit(manager=None):
    for name, data_type in PDU_TYPES.items():
        rtm.SerializerFactories.instance().addSerializer(
            'hakoniwa:conveyor/' + name, lambda name=name: PduCodec(name), data_type)


class TwistCodec(rtm.ByteDataStreamBase):
    def serialize(self, data):
        from geometry_msgs.msg import Twist
        msg = Twist()
        msg.linear.x, msg.linear.y, msg.angular.z = data.data.vx, data.data.vy, data.data.va
        return self.SERIALIZE_OK, msg


class OdometryCodec(rtm.ByteDataStreamBase):
    def deserialize(self, msg, data):
        p, q = msg.pose.pose.position, msg.pose.pose.orientation
        v, w = msg.twist.twist.linear, msg.twist.twist.angular
        return self.SERIALIZE_OK, ConveyorDemo.AgvOdometry(
            msg.header.stamp.sec, msg.header.stamp.nanosec, msg.header.frame_id,
            msg.child_frame_id, p.x, p.y, p.z, q.x, q.y, q.z, q.w,
            v.x, v.y, v.z, w.x, w.y, w.z)


def ConveyorRos2SerializersInit(manager=None):
    import ROS2MessageInfo
    from geometry_msgs.msg import Twist
    from nav_msgs.msg import Odometry
    for name, rtc, ros, codec in (
        ('ros2:conveyor/Twist', RTC.TimedVelocity2D, Twist, TwistCodec),
        ('ros2:conveyor/Odometry', ConveyorDemo.AgvOdometry, Odometry, OdometryCodec),
    ):
        rtm.SerializerFactories.instance().addSerializer(name, codec, rtc)
        ROS2MessageInfo.ROS2MessageInfoList.instance().addInfo(
            name, ROS2MessageInfo.ROS2MessageInfo(ros))
