"""Windows RTC exposing sort job/result and JARA_ARM Common/Middle consumers."""
import importlib
import os

import ConveyorDemo as types
import JARA_ARM
import OpenRTM_aist as rtm
import RTC


class CobottaSortRTC(rtm.DataFlowComponentBase):
    def __init__(self, manager):
        super().__init__(manager)
        self.input = rtm.InPort('sort_job', types.SortJob('', False, '', 0.0, 0.0, 0.0, 0))
        self.output = rtm.OutPort('sort_result', types.SortResult('', False, 0, ''))
        self.arm = {}
        self.connectors = []
        self.work_ids = set()
        self.routine = None

    def onInitialize(self):
        self.addInPort('sort_job', self.input)
        self.addOutPort('sort_result', self.output)
        for name in ('common', 'middle'):
            type_name = 'ManipulatorCommonInterface_' + name.capitalize()
            consumer = rtm.CorbaConsumer(getattr(JARA_ARM, type_name))
            port = rtm.CorbaPort(name)
            if not port.registerConsumer(name, 'JARA_ARM::'+type_name, consumer):
                return RTC.RTC_ERROR
            self.addPort(port)
            self.arm[name] = port, consumer
        return RTC.RTC_OK

    def onActivated(self, ec_id):
        setting = os.environ.get('CONVEYOR_SORT_ROUTINE', '')
        backend = os.environ.get('CONVEYOR_ARM_BACKEND', '')
        if backend not in ('mock', 'cao') or ':' not in setting:
            return RTC.RTC_ERROR
        module, name = setting.split(':', 1)
        try:
            routine = getattr(importlib.import_module(module), name)
        except (ImportError, AttributeError):
            return RTC.RTC_ERROR
        if not callable(routine):
            return RTC.RTC_ERROR
        server = os.environ.get('RC8_HOST', '')
        if backend == 'cao' and not server:
            return RTC.RTC_ERROR
        props = rtm.Properties()
        props.setProperty('service.orin.backend', backend)
        props.setProperty('service.orin.robot', 'Arm0')
        props.setProperty('service.orin.server', server)
        props.setProperty('service.orin.allow_motion', os.environ.get('CONVEYOR_ARM_ALLOW_MOTION', 'false'))
        for name, (port, _) in self.arm.items():
            if not port.setConsumerInterface(name, 'JARA_ARM::ManipulatorCommonInterface_'+name.capitalize(), 'orin2', props):
                self.disconnect()
                return RTC.RTC_ERROR
            code, profile = port.connect(RTC.ConnectorProfile(name, '', [], []))
            if code != RTC.RTC_OK:
                self.disconnect()
                return RTC.RTC_ERROR
            self.connectors.append((port, profile.connector_id))
        self.routine = routine
        return RTC.RTC_OK

    def disconnect(self):
        self.routine = None
        self.connectors = [(port, id) for port, id in self.connectors
                           if port.disconnect(id) != RTC.RTC_OK]
        return RTC.RTC_ERROR if self.connectors else RTC.RTC_OK

    def onDeactivated(self, ec_id):
        return self.disconnect()

    def onFinalize(self):
        return self.disconnect()

    def onExecute(self, ec_id):
        if not self.input.isNew():
            return RTC.RTC_OK
        job = self.input.read()
        if not job.work_id or job.work_id in self.work_ids:
            return RTC.RTC_OK
        self.work_ids.add(job.work_id)
        try:
            if os.environ.get('CONVEYOR_ARM_ALLOW_MOTION') != 'true':
                raise RuntimeError('motion disabled')
            common, middle = (self.arm[name][1]._ptr() for name in ('common', 'middle'))
            ok, diagnostic = self.routine(common, middle, job)
            ok = ok is True
            self.output.write(types.SortResult(job.work_id, ok, int(ok), str(diagnostic)))
        except Exception:
            self.output.write(types.SortResult(job.work_id, False, 0, 'sort routine failed or disabled'))
        return RTC.RTC_OK


def CobottaSortRTCInit(manager):
    from OrinArmServiceTransport import OrinArmServiceTransportInit

    OrinArmServiceTransportInit(manager)
    name = 'CobottaSortRTC'
    manager.registerFactory(rtm.Properties(defaults_str=[
        'implementation_id', name, 'type_name', name, 'category', 'Conveyor',
        'activity_type', 'PERIODIC', 'language', 'Python',
        # RC8 connection setup can exceed OpenRTM's default 0.5 s.
        'exec_cxt.activation_timeout', '10.0', '',
    ]), CobottaSortRTC, rtm.Delete)
