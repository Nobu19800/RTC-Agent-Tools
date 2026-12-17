"""Start one side of the real conveyor demo using a fresh NameService."""
import os
import sys
import time
from pathlib import Path

import CosNaming
import OpenRTM_aist as rtm
import RTC


run = Path(os.environ['CONVEYOR_LIVE_MOTION_DIR'])
host = os.environ['CONVEYOR_WSL_IP']
hostname = os.environ['CONVEYOR_NAMING_HOST']


def manager_address(role):
    return f"{host}:36223" if role == 'wsl' else f"{os.environ['CONVEYOR_WINDOWS_IP']}:36222"


def lookup(manager, name):
    root = manager.getORB().string_to_object(
        f'corbaloc:iiop:{host}:2820/NameService')._narrow(CosNaming.NamingContext)
    return root.resolve([CosNaming.NameComponent(hostname, 'host_cxt'),
                         CosNaming.NameComponent(name, 'rtc')])._narrow(RTC.RTObject)


def connect(out, inp, name, *, data=False):
    nv = []
    if data:
        for key, value in (('interface_type', 'corba_cdr'), ('dataflow_type', 'push'),
                           ('subscription_type', 'flush')):
            rtm.NVUtil.appendStringValue(nv, 'dataport.' + key, value)
    status, result = out.connect(RTC.ConnectorProfile(name, '', [out, inp], nv))
    if status != RTC.RTC_OK:
        raise RuntimeError(f'{name}: {status}')
    for port in (out, inp):
        if not any(p.connector_id == result.connector_id for p in port.get_connector_profiles()):
            raise RuntimeError(f'{name}: connector readback failed')


def activate(component):
    obj = component.getObjRef()
    ec = obj.get_owned_contexts()[0]
    if ec.activate_component(obj) != RTC.RTC_OK or ec.get_component_state(obj) != RTC.ACTIVE_STATE:
        raise RuntimeError(f'Activation failed: {component.getInstanceName()}')


def deactivate(component):
    obj = component.getObjRef()
    ec = obj.get_owned_contexts()[0]
    if ec.get_component_state(obj) == RTC.ACTIVE_STATE:
        if ec.deactivate_component(obj) != RTC.RTC_OK:
            raise RuntimeError(f'Deactivation failed: {component.getInstanceName()}')


def wait_for(name, seconds=90):
    deadline = time.monotonic() + seconds
    while not (run / name).is_file():
        if (run / 'stop').exists() or time.monotonic() >= deadline:
            raise RuntimeError(f'Wait interrupted: {name}')
        time.sleep(.2)


def windows(manager):
    from CobottaSortRTC import CobottaSortRTCInit
    from InspectionRTC import InspectionRTCInit

    wait_for('calc-ready')
    InspectionRTCInit(manager)
    CobottaSortRTCInit(manager)
    inspection = manager.createComponent('InspectionRTC')
    sort = manager.createComponent('CobottaSortRTC')
    if not inspection or not sort:
        raise RuntimeError('Camera/arm RTC creation failed')
    process = lookup(manager, 'ConveyorProcessManager0')
    ports = {p.get_port_profile().name.rsplit('.', 1)[-1]: p for p in process.get_ports()}
    for name, source, target in (
        ('inspect_job', ports['inspect_job'], inspection._input.getPortRef()),
        ('inspection_result', inspection._output.getPortRef(), ports['inspection_result']),
        ('sort_job', ports['sort_job'], sort.input.getPortRef()),
        ('sort_result', sort.output.getPortRef(), ports['sort_result']),
    ):
        connect(source, target, name, data=True)
    try:
        activate(inspection)
        activate(sort)
        (run / 'windows-ready').touch()
        while not (run / 'stop-windows').exists():
            time.sleep(.2)
    finally:
        deactivate(sort)
        deactivate(inspection)


def wsl(manager):
    import uno
    import xmlrpc.client
    import hakopy
    import HakoniwaTransport
    import ROSTransport
    from ConveyorProcessManager import ConveyorProcessManagerInit
    from connect_transports import operate, settings
    from RealCalc import real_calc

    wait_for('ros-ready')
    if hakopy.init_for_external() is False:
        raise RuntimeError('Hakoniwa external initialization failed')
    HakoniwaTransport.HakoniwaTransportInit(manager)
    ROSTransport.ROSTransportInit(manager)
    ConveyorProcessManagerInit(manager)
    process = manager.createComponent('ConveyorProcessManager')
    if process is None:
        raise RuntimeError('Process manager creation failed')
    operate(process.getObjRef(), list(settings(1)), 'connect')
    with real_calc(manager, interactive=True) as (peer, doc, office):
        connect(process.calc_port.getPortRef(), peer, 'live-calc')
        sheet = doc.Sheets.getByIndex(0)
        sheet.getCellRangeByName('C2').String = '3'
        (run / 'calc-ready').touch()
        try:
            wait_for('windows-ready')
            p = xmlrpc.client.ServerProxy(os.environ['ROS_MASTER_URI'])
            pubs, subs, _ = p.getSystemState('/live_start')[2]
            if (dict(pubs).get('/odom') != ['/myagv_odometry_node']
                    or dict(pubs).get('/cmd_vel') != ['/rtcomp']
                    or '/myagv_odometry_node' not in dict(subs).get('/cmd_vel', [])):
                raise RuntimeError('Unexpected ROS publishers or subscribers')
            if sheet.getCellRangeByName('A2').String:
                raise RuntimeError('A2 must be blank at activation')
            activate(process)
            if (run / 'stop').exists():
                return
            (run / 'ready').touch()
            while not (run / 'stop').exists() and office.poll() is None:
                time.sleep(.2)
        finally:
            deactivate(process)
            (run / 'manager-stopped').touch()
            if office.poll() is None and sheet.getCellRangeByName('A2').String:
                doc.storeAsURL(uno.systemPathToFileUrl(str(run / 'results.ods')), ())
            # Keep the VPN and NameService available until the supervisor stops the driver.
            deadline = time.monotonic() + 255
            while not (run / 'release-wsl').exists() and time.monotonic() < deadline:
                time.sleep(.2)


def main():
    role = sys.argv[1]
    manager = rtm.Manager.init([
        'live-conveyor', '-o', f'corba.nameservers:{host}:2820',
        '-o', f'corba.endpoints:{manager_address(role)}',
        '-o', 'naming.formats:%h.host_cxt/%n.rtc',
        '-o', 'exec_cxt.deactivation_timeout:180',
        '-o', 'exec_cxt.periodic.rate:20', '-o', 'exec_cxt.activation_timeout:10',
        '-o', 'corba.args:-ORBclientCallTimeOutPeriod 3500',
    ])
    manager.activateManager()
    manager.runManager(True)
    (wsl if role == 'wsl' else windows)(manager)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(1)
    os._exit(0)
