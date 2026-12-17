"""Inspection RTC with an in-process ORiN2 camera service Consumer."""

import importlib
import math
import os
import sys

import ConveyorDemo
import OpenRTM_aist as rtm
import RTC
from omniORB import CORBA

from N10ImageServiceTransport import INTERFACE, TRANSPORT, N10ImageServiceTransportInit


PROFILE = [
    'implementation_id', 'InspectionRTC',
    'type_name', 'InspectionRTC',
    'description', 'Image inspection via the N10-W02 ORiN2 service',
    'version', '1.0.0',
    'category', 'Inspection',
    'activity_type', 'PERIODIC',
    'max_instance', '1',
    'language', 'Python',
    'lang_type', 'SCRIPT',
    '',
]


class InspectionRTC(rtm.DataFlowComponentBase):
    def __init__(self, manager):
        super().__init__(manager)
        self._job = ConveyorDemo.InspectionJob('')
        self._result = ConveyorDemo.InspectionResult(
            '', False, False, '', 0.0, False, 0.0, 0.0, 0.0, '')
        self._input = rtm.InPort('inspect_job', self._job)
        self._output = rtm.OutPort('inspection_result', self._result)
        self._capture_port = rtm.CorbaPort('capture')
        self._camera = rtm.CorbaConsumer(ConveyorDemo.InspectionCapture)
        self._connector_id = None
        self._inspect = None

    def onInitialize(self):
        self.addInPort('inspect_job', self._input)
        self.addOutPort('inspection_result', self._output)
        if not self._capture_port.registerConsumer('capture', INTERFACE, self._camera):
            return RTC.RTC_ERROR
        self.addPort(self._capture_port)
        return RTC.RTC_OK

    def onActivated(self, ec_id):
        detector = os.environ.get('CONVEYOR_INSPECTION_DETECTOR', '')
        module, separator, function = detector.partition(':')
        backend = os.environ.get('CONVEYOR_CAMERA_BACKEND', '')
        if not (module and separator and function and backend in ('cao', 'mock')):
            return RTC.RTC_ERROR
        try:
            inspect = getattr(importlib.import_module(module), function)
        except (ImportError, AttributeError):
            return RTC.RTC_ERROR
        if not callable(inspect):
            return RTC.RTC_ERROR
        options = rtm.Properties()
        options.setProperty('service.orin.backend', backend)
        if backend == 'mock':
            options.setProperty('service.orin.mock_image_hex',
                                os.environ.get('CONVEYOR_MOCK_IMAGE_HEX', ''))
        if not self._capture_port.setConsumerInterface('capture', INTERFACE, TRANSPORT, options):
            return RTC.RTC_ERROR
        code, profile = self._capture_port.connect(RTC.ConnectorProfile('n10-image', '', [], []))
        if code != RTC.RTC_OK:
            return RTC.RTC_ERROR
        self._connector_id = profile.connector_id
        self._inspect = inspect
        return RTC.RTC_OK

    def onDeactivated(self, ec_id):
        return self._disconnect()

    def onFinalize(self):
        return self._disconnect()

    def _disconnect(self):
        self._inspect = None
        if self._connector_id is None:
            return RTC.RTC_OK
        code = self._capture_port.disconnect(self._connector_id)
        if code == RTC.RTC_OK:
            self._connector_id = None
        return code

    def onExecute(self, ec_id):
        if not self._input.isNew():
            return RTC.RTC_OK
        job = self._input.read()
        result = self._inspect_job(job.work_id)
        self._output.write(result)
        return RTC.RTC_OK

    def _inspect_job(self, work_id):
        failure = ConveyorDemo.InspectionResult(
            work_id, False, False, '', 0.0, False, 0.0, 0.0, 0.0, '')
        try:
            image = self._camera._ptr().capture(work_id)
        except (ConveyorDemo.CaptureError, CORBA.SystemException):
            failure.diagnostic = 'image acquisition failed'
            return failure
        try:
            accepted, classification, confidence, position = self._inspect(image, work_id)
            if type(accepted) is not bool or not isinstance(classification, str):
                raise ValueError('invalid classification')
            if not math.isfinite(confidence) or not 0 <= confidence <= 1:
                raise ValueError('invalid confidence')
            x, y, z = position if position is not None else (0.0, 0.0, 0.0)
            if not all(math.isfinite(value) for value in (x, y, z)):
                raise ValueError('invalid position')
        except Exception:
            failure.diagnostic = 'image inspection failed'
            return failure
        return ConveyorDemo.InspectionResult(
            work_id, True, accepted, classification, confidence,
            position is not None, x, y, z, '')


def InspectionRTCInit(manager):
    N10ImageServiceTransportInit(manager)
    manager.registerFactory(rtm.Properties(defaults_str=PROFILE), InspectionRTC, rtm.Delete)


def _create_component(manager):
    InspectionRTCInit(manager)
    manager.createComponent('InspectionRTC')


def main():
    manager = rtm.Manager.init(sys.argv)
    manager.setModuleInitProc(_create_component)
    manager.activateManager()
    manager.runManager()


if __name__ == '__main__':
    main()
