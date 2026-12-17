"""Exercise the N10-W02 provider through an OpenRTM single-port connection."""
import RTC
import OpenRTM_aist as rtm
from omniORB import CORBA
import ConveyorDemo
from N10ImageServiceTransport import INTERFACE, N10ImageServiceTransportInit


def main():
    manager = rtm.Manager.init(['n10-image-check', '-o', 'naming.enable:NO',
                                '-o', 'logger.enable:NO', '-o', 'manager.shutdown_auto:NO'])
    manager.activateManager()
    manager.getPOA()._get_the_POAManager().activate()
    N10ImageServiceTransportInit(manager)
    port = rtm.CorbaPort('capture')
    consumer = rtm.CorbaConsumer(ConveyorDemo.InspectionCapture)
    assert port.registerConsumer('capture', INTERFACE, consumer)
    options = rtm.Properties()
    options.setProperty('service.orin.backend', 'mock')
    options.setProperty('service.orin.mock_image_hex', '00ff807f')
    assert port.setConsumerInterface('capture', INTERFACE, 'orin2', options)
    try:
        for _ in range(2):
            code, profile = port.connect(RTC.ConnectorProfile('camera', '', [], []))
            assert code == RTC.RTC_OK
            assert consumer._ptr().capture('work-1') == bytes.fromhex('00ff807f')
            try:
                consumer._ptr().capture('')
            except ConveyorDemo.CaptureError as error:
                assert error.reason == 'work_id is required'
            else:
                raise AssertionError('missing CaptureError')
            assert port.disconnect(profile.connector_id) == RTC.RTC_OK
            assert CORBA.is_nil(consumer.getObject())
    finally:
        port.disconnect_all()
        manager.shutdown()
    print('PASS: payload, IDL exception, disconnect and reconnect')


if __name__ == '__main__':
    main()
