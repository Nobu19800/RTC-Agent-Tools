"""Apply or verify the ROS and Hakoniwa single-port bindings."""
import argparse
import sys
from pathlib import Path

from pdu_contract import CHANNELS

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from single_port_connections import operate


def settings(ros_version=2):
    for name, channel in CHANNELS.items():
        if name in ('sort_request', 'sort_complete'):
            continue
        yield (f'conveyor-pdu-{name}', name, 'out' if channel.input_to_plant else 'in', {
            'dataport.interface_type': 'hakoniwa',
            'dataport.dataflow_type': 'push',
            'dataport.subscription_type': 'flush',
            'dataport.marshaling_type': f'hakoniwa:conveyor/{name}',
            'dataport.hakoniwa.robot': 'Conveyor',
            'dataport.hakoniwa.channel': str(channel.id),
            'dataport.hakoniwa.pdu_size': str(channel.layout.size),
        })
    for port, direction, topic, codec in (
        ('agv_velocity', 'out', '/cmd_vel', 'Twist'),
        ('agv_odometry', 'in', '/odom', 'Odometry'),
    ):
        if ros_version == 1:
            geometry = 'geometry_msgs' if codec == 'Twist' else 'nav_msgs'
            yield (f'conveyor-ros1-{port}', port, direction, {
                'dataport.interface_type': 'ros',
                'dataport.dataflow_type': 'push',
                'dataport.subscription_type': 'flush',
                'dataport.marshaling_type': f'ros:{geometry}/{codec}',
                'dataport.ros.topic': topic.lstrip('/'),
            })
            continue
        yield (f'conveyor-ros2-{port}', port, direction, {
            'dataport.interface_type': 'ros2',
            'dataport.dataflow_type': 'push',
            'dataport.subscription_type': 'flush',
            'dataport.marshaling_type': f'ros2:conveyor/{codec}',
            'dataport.fast-rtps.topic': topic,
        })


def main():
    import OpenRTM_aist as rtm

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['connect', 'check', 'disconnect'])
    parser.add_argument('rtc_uri', help='NameService URI of ConveyorProcessManager')
    parser.add_argument('--ros-version', type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    manager = rtm.Manager.init(['conveyor-connect', '-o', 'naming.enable:NO',
                                '-o', 'manager.corba_servant:NO'])
    try:
        components = manager.getNaming().string_to_component(args.rtc_uri)
        if len(components) != 1:
            raise RuntimeError('RTC URI must resolve to one component')
        operate(components[0], list(settings(args.ros_version)), args.action)
    finally:
        manager.shutdown()


if __name__ == '__main__':
    main()
