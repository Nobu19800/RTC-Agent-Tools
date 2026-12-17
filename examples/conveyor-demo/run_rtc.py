"""Start one configured RTC. Transport connections are established separately."""
import argparse
import os

import OpenRTM_aist as rtm


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('component', choices=['manager', 'inspection', 'sort'])
    args, rtc_options = parser.parse_known_args()

    def initialize(manager):
        if args.component == 'manager':
            import hakopy
            import HakoniwaTransport
            from ConveyorProcessManager import ConveyorProcessManagerInit

            if hakopy.init_for_external() is False:
                raise RuntimeError("Hakoniwa external initialization failed")
            HakoniwaTransport.HakoniwaTransportInit(manager)
            if os.environ.get('CONVEYOR_ROS_VERSION') == '1':
                import ROSTransport

                ROSTransport.ROSTransportInit(manager)
            else:
                import ROS2Transport

                ROS2Transport.ROS2TransportInit(manager)
            ConveyorProcessManagerInit(manager)
            name = 'ConveyorProcessManager'
        elif args.component == 'inspection':
            from InspectionRTC import InspectionRTCInit

            InspectionRTCInit(manager)
            name = 'InspectionRTC'
        else:
            from CobottaSortRTC import CobottaSortRTCInit

            CobottaSortRTCInit(manager)
            name = 'CobottaSortRTC'
        if manager.createComponent(name) is None:
            raise RuntimeError(f'RTC creation failed: {name}')

    manager = rtm.Manager.init(['conveyor-demo', *rtc_options])
    manager.setModuleInitProc(initialize)
    manager.activateManager()
    manager.runManager()


if __name__ == '__main__':
    main()
