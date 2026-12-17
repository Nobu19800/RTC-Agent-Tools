"""Exercise the conveyor workflow with real RTC ports and a local MuJoCo plant."""
import argparse
from contextlib import ExitStack
from itertools import count
import time
import os
from pathlib import Path
import sys

import ConveyorDemo as types
import OpenRTM_aist as rtm
import RTC
import SpreadSheet
import SpreadSheet__POA

from CobottaSortRTC import CobottaSortRTCInit
from ConveyorPlant import Plant
from ConveyorProcessManager import ConveyorProcessManager
from InspectionRTC import InspectionRTCInit
from pdu_contract import decode, encode


class CalcFixture(SpreadSheet__POA.mSpreadSheet):
    def __init__(self):
        self.cells = {('指示', 'A', '2'): 'work-1', ('指示', 'B', '2'): 'pink-block',
                      ('指示', 'C', '2'): '1'}

    def get_string(self, column, row, sheet):
        return self.cells.get((sheet, column, row), '')

    def set_string(self, column, row, sheet, value):
        self.cells[sheet, column, row] = value


def connect(source, target, name):
    props = rtm.Properties()
    props.setProperty('dataport.interface_type', 'corba_cdr')
    props.setProperty('dataport.dataflow_type', 'push')
    props.setProperty('dataport.subscription_type', 'flush')
    nv = []
    rtm.NVUtil.copyFromProperties(nv, props)
    code, profile = source.connect(RTC.ConnectorProfile(name, '', [source, target], nv))
    if code != RTC.RTC_OK:
        raise RuntimeError(f'connection failed: {name} ({code})')
    return profile.connector_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--calc-uri', help='NameService URI of a running OOoCalcControl using the test workbook')
    parser.add_argument('--real-calc', action='store_true')
    parser.add_argument('--native-pdu', action='store_true')
    parser.add_argument('--interactive', action='store_true', help='wait for orders in a visible Calc workbook')
    args = parser.parse_args()
    if args.interactive and not (args.real_calc and args.native_pdu):
        parser.error('--interactive requires --real-calc --native-pdu')
    os.environ.update(CONVEYOR_CAMERA_BACKEND='mock',
                      CONVEYOR_MOCK_IMAGE_HEX=b'conveyor-camera-fixture'.hex(),
                      CONVEYOR_INSPECTION_DETECTOR='simulation_fixtures:inspect_fixture',
                      CONVEYOR_ARM_BACKEND='mock', CONVEYOR_ARM_ALLOW_MOTION='true',
                      CONVEYOR_SORT_ROUTINE='simulation_fixtures:' +
                      ('sort_in_plant' if args.native_pdu else 'sort_fixture'),
                      CONVEYOR_AGV_DISTANCE_M='0.02', CONVEYOR_AGV_SPEED_MPS='0.05')
    sys.path.insert(0, str(Path(os.environ['CONVEYOR_COOKBOOK_RECIPE']).resolve(strict=True)))
    from cell import model

    clock = 0.0
    pdu = {
        'belt_speed': encode('belt_speed', (0.0,)),
        'enable': encode('enable', (False,)),
        'spawn_object': encode('spawn_object', ('', 0, '', 0)),
    }
    class LocalPlant(Plant):
        def read(self, name):
            return decode(name, pdu[name])

        def write(self, name, *values):
            pdu[name] = encode(name, values)

    if args.native_pdu:
        import hakopy
        if not hakopy.init_for_external():
            raise RuntimeError('shared-memory PDU initialization failed')
    else:
        plant = LocalPlant(model(compact=True))
        import ConveyorPlant
        ConveyorPlant.hakopy.asset_current_time = lambda: int(clock * 1_000_000)
    manager_options = ['conveyor-check', '-o', 'manager.shutdown_auto:NO',
                       '-o', 'manager.corba_servant:NO']
    if not args.calc_uri:
        manager_options += ['-o', 'naming.enable:NO']
    manager = rtm.Manager.init(manager_options)
    manager.activateManager()
    manager.getPOA()._get_the_POAManager().activate()
    name = 'ConveyorProcessManager'
    manager.registerFactory(rtm.Properties(defaults_str=['implementation_id', name, 'type_name', name, '']),
                            ConveyorProcessManager, rtm.Delete)
    InspectionRTCInit(manager)
    CobottaSortRTCInit(manager)
    process, inspection, sort = (manager.createComponent(n) for n in
                                 (name, 'InspectionRTC', 'CobottaSortRTC'))
    if None in (process, inspection, sort):
        raise RuntimeError('RTC creation failed')
    fixture = CalcFixture()
    calc_port = rtm.CorbaPort('SpreadSheet')
    resources = ExitStack()
    doc = None
    if args.real_calc:
        from RealCalc import real_calc
        peer, doc, office = resources.enter_context(real_calc(manager, interactive=args.interactive))
    elif args.calc_uri:
        refs = manager.getNaming().string_to_component(args.calc_uri)
        if len(refs) != 1:
            raise RuntimeError('Calc URI must resolve to one RTC')
        peer = next(p for p in refs[0].get_ports() if p.get_port_profile().name.endswith('.SpreadSheet'))
    else:
        calc_port.registerProvider('spreadsheet', 'SpreadSheet::mSpreadSheet', fixture)
        calc_port.activateInterfaces()
        peer = calc_port.getPortRef()
    links = []
    try:
        for out, inp, label in (
            (process.calc_port.getPortRef(), peer, 'calc'),
            (process.writers['inspect_job'].getPortRef(), inspection._input.getPortRef(), 'inspection-job'),
            (inspection._output.getPortRef(), process.readers['inspection_result'].getPortRef(), 'inspection-result'),
            (process.writers['sort_job'].getPortRef(), sort.input.getPortRef(), 'sort-job'),
            (sort.output.getPortRef(), process.readers['sort_result'].getPortRef(), 'sort-result'),
        ):
            links.append((out, connect(out, inp, label)))
        assert process.onActivated(0) == RTC.RTC_OK
        assert inspection.onActivated(0) == RTC.RTC_OK
        assert sort.onActivated(0) == RTC.RTC_OK
        sheet = process.sheet._ptr()
        originals = process.write
        velocity = 0.0

        def output(name, value):
            nonlocal velocity
            if name == 'agv_velocity':
                velocity = value.data.vx
            elif name in pdu:
                fields = ('work_id', 'sequence_id', 'product', 'quantity') if name == 'spawn_object' else ('data',)
                payload = encode(name, (getattr(value, f) for f in fields))
                if args.native_pdu:
                    from pdu_contract import CHANNELS
                    if not hakopy.pdu_write('Conveyor', CHANNELS[name].id, bytearray(payload), len(payload)):
                        raise RuntimeError(f'native PDU write failed: {name}')
                else:
                    pdu[name] = payload
            else:
                return originals(name, value)

        process.write = output
        x = 0.0
        if args.interactive:
            doc.storeAsURL(Path(os.environ['CONVEYOR_RESULT_ODS']).resolve().as_uri(), ())
            print('READY: enter a work ID in 指示!A2 and press Enter', flush=True)
        recorded_row = process.row
        for step in count() if args.interactive else range(6000):
            if args.interactive and office.poll() is not None:
                return
            clock = time.monotonic() if args.interactive else step * 0.01
            if args.native_pdu:
                from pdu_contract import CHANNELS
                for name in ('object_detected', 'object_pose'):
                    c = CHANNELS[name]
                    payload = hakopy.pdu_read('Conveyor', c.id, c.layout.size)
                    if isinstance(payload, (bytes, bytearray)) and len(payload) == c.layout.size:
                        pdu[name] = payload
                time.sleep(0.01)
            else:
                plant.tick()
            x += velocity * 0.01
            process.odom = types.AgvOdometry(step, 0, 'sim_odom', 'base_link', x, 0., 0.,
                                            0., 0., 0., 1., velocity, 0., 0., 0., 0., 0.)
            process.last_odom = clock
            samples = {'agv_odometry': process.odom}
            if 'object_detected' in pdu:
                samples['object_detected'] = types.ObjectDetected(*decode('object_detected', pdu['object_detected']))
                samples['object_pose'] = types.ObjectPose(*decode('object_pose', pdu['object_pose']))
            for port in ('inspection_result', 'sort_result'):
                reader = process.readers[port]
                if reader.isNew():
                    samples[port] = reader.read()
            process.advance(sheet, samples, clock)
            inspection.onExecute(0)
            sort.onExecute(0)
            if args.interactive:
                if process.row > recorded_row:
                    doc.store()
                    print(f'RECORDED: row {recorded_row}, {process.work_id}, {process.inspection_outcome}', flush=True)
                    recorded_row = process.row
            elif process.row == 3:
                assert sheet.get_string('B', '2', '実績') == '合格'
                assert sheet.get_string('C', '2', '実績') == '1'
                if doc is not None:
                    result_sheet = doc.Sheets.getByName('実績')
                    assert [result_sheet.getCellRangeByName(f'{column}2').String for column in 'ABC'] == ['work-1', '合格', '1']
                    uri = Path(os.environ['CONVEYOR_RESULT_ODS']).resolve().as_uri()
                    doc.storeAsURL(uri, ())
                print('PASS: work order → MuJoCo arrival → simulated AGV → inspection RTC → sort RTC → Calc result')
                return
            if process.state == 'hold':
                raise RuntimeError(f"workflow held: {sheet.get_string('E', '2', '実績')}")
        raise RuntimeError('workflow did not complete')
    finally:
        process.onDeactivated(0)
        inspection.onDeactivated(0)
        sort.onDeactivated(0)
        for port, connector in reversed(links):
            port.disconnect(connector)
        calc_port.deactivateInterfaces()
        for component in (sort, inspection, process):
            component.exit()
        resources.close()
        manager.shutdown()


if __name__ == '__main__':
    main()
