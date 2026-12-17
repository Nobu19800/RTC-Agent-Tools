"""Pick and sort the 40 × 20 × 15 mm workpiece using taught cell coordinates."""

from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import time
import uuid


WORKPIECE_M = (0.040, 0.020, 0.015)


def require_ok(status):
    if status.id != 0:
        raise RuntimeError(f'JARA_ARM status {status.id}: {status.comment}')


def wait_until(check, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(0.05)
    raise TimeoutError('position or gripper feedback timed out')


@contextmanager
def cao_hand(server):
    """Keep the CAO hand references on the calling COM thread."""
    import pythoncom
    from win32com.client import DispatchEx, VARIANT

    pythoncom.CoInitializeEx(pythoncom.COINIT_MULTITHREADED)
    engine = workspace = controller = None
    name = 'ConveyorHand_' + uuid.uuid4().hex
    try:
        engine = DispatchEx('CAO.CaoEngine', clsctx=pythoncom.CLSCTX_LOCAL_SERVER)
        workspace = engine.Workspaces.Item(0)
        controller = workspace.AddController(name, 'CaoProv.DENSO.RC8', '', 'Server=' + server)
        empty = VARIANT(pythoncom.VT_EMPTY, None)

        def execute(command, point=None):
            argument = empty if point is None else VARIANT(pythoncom.VT_I4, point)
            return controller.Execute(command, argument)

        yield execute
    finally:
        try:
            if controller is not None:
                workspace.Controllers.Remove(name)
        finally:
            controller = workspace = engine = None
            pythoncom.CoUninitialize()


def vector(values, size):
    if len(values) != size or not all(math.isfinite(value) for value in values):
        raise ValueError('invalid calibrated coordinate')
    return tuple(values)


def matrix(rotation, xyz):
    return [list(row) + [value] for row, value in zip(rotation, xyz, strict=True)]


def taught_pose(record, figure):
    if record['work'] != 0 or record['tool'] != 0:
        raise ValueError('taught pose must use Work0 and Tool0')
    x, y, z, rx, ry, rz, flag = vector(record['tcp_pose_mm_deg'], 7)
    if flag != figure:
        raise ValueError('taught pose figure mismatch')
    cx, cy, cz = (math.cos(math.radians(v)) for v in (rx, ry, rz))
    sx, sy, sz = (math.sin(math.radians(v)) for v in (rx, ry, rz))
    rotation = (
        (cz*cy, cz*sy*sx-sz*cx, cz*sy*cx+sz*sx),
        (sz*cy, sz*sy*sx+cz*cx, sz*sy*cx-cz*sx),
        (-sy, cy*sx, cy*cx),
    )
    return (x / 1000, y / 1000, z / 1000), rotation


def pick_path(config, pick, drop, ready, rotation, clearance, figure, place):
    """Return approach, loaded transfer, and empty return poses."""
    if 'taught_pick_reference' not in config:
        z = max(pick[2], drop[2], ready[2]) + clearance
        above = lambda p: (p[0], p[1], z)
        return (
            [(p, rotation) for p in (above(ready), above(pick), pick)],
            [(p, rotation) for p in (above(pick), above(drop), drop)],
            [(p, rotation) for p in (above(drop), above(ready), ready)],
        )
    _, pick_rotation = taught_pose(config['taught_pick_reference'], figure)
    retreat, retreat_rotation = taught_pose(config['taught_retreat_reference'], figure)
    if place is not None:
        drop, drop_rotation = taught_pose(place, figure)
    else:
        drop_rotation = rotation
    z = retreat[2]
    if z < max(pick[2], drop[2]) + clearance:
        raise ValueError('taught retreat does not provide configured clearance')
    above = lambda p: (p[0], p[1], z)
    if 'transport_z_m' in config:
        height = config['transport_z_m']
        if not math.isfinite(height) or not max(pick[2], drop[2]) + clearance <= height <= z:
            raise ValueError('transport height does not provide configured clearance')
        pick_height = config.get('pick_approach_z_m', height)
        if not math.isfinite(pick_height) or not pick[2] + clearance <= pick_height <= height:
            raise ValueError('pick approach height does not provide configured clearance')
        transport = (retreat[0], retreat[1], height)
        pick_transfer = (retreat[0], retreat[1], pick_height)
        over_pick = (pick[0], pick[1], pick_height)
        over_drop = (drop[0], drop[1], height)
        lift_to_transport = [] if pick_transfer == transport else [(transport, pick_rotation)]
        return (
            [(above(ready), rotation), (retreat, rotation), (retreat, retreat_rotation),
             (retreat, pick_rotation), (pick_transfer, pick_rotation),
             (over_pick, pick_rotation), (pick, pick_rotation)],
            [(over_pick, pick_rotation), (pick_transfer, pick_rotation), *lift_to_transport,
             (transport, drop_rotation), (over_drop, drop_rotation), (drop, drop_rotation)],
            [(over_drop, drop_rotation), (transport, drop_rotation),
             (transport, pick_rotation), (retreat, pick_rotation),
             (retreat, retreat_rotation), (retreat, rotation),
             (above(ready), rotation), (ready, rotation)],
        )
    return (
        [(above(ready), rotation), (retreat, rotation), (retreat, retreat_rotation),
         (retreat, pick_rotation), (above(pick), pick_rotation), (pick, pick_rotation)],
        [(above(pick), pick_rotation), (retreat, pick_rotation), (retreat, retreat_rotation),
         (retreat, drop_rotation), (above(drop), drop_rotation), (drop, drop_rotation)],
        [(above(drop), drop_rotation), (retreat, drop_rotation), (retreat, retreat_rotation),
         (retreat, rotation), (above(ready), rotation), (ready, rotation)],
    )


def run(common, middle, job):
    """Execute one calibrated pick-and-sort cycle."""
    if os.environ.get('CONVEYOR_ARM_BACKEND') != 'cao':
        return False, 'This routine requires the CAO hand backend'
    try:
        config = json.loads(Path(os.environ['CONVEYOR_PICK_CALIBRATION']).read_text(encoding='utf-8'))
        lower, upper = (vector(config[k], 3) for k in ('pick_center_min_m', 'pick_center_max_m'))
        center = vector((job.x, job.y, job.z), 3)
        if any(not lo <= x <= hi for x, lo, hi in zip(center, lower, upper, strict=True)):
            return False, 'workpiece center outside the calibrated pick area'
        offset = vector(config['center_to_tcp_m'], 3)
        ready = vector(config['ready_tcp_m'], 3)
        if job.placement_index not in (1, 2, 3):
            return False, 'invalid placement index'
        place = None
        if job.accepted:
            if job.placement_index == 1:
                place = config.get('taught_place_reference')
            else:
                place = config[f'taught_place_{job.placement_index}_reference']
        drop = vector(config['accept_tcp_m' if job.accepted else 'reject_tcp_m'], 3) if place is None else None
        rotation = [vector(row, 3) for row in config['tcp_rotation']]
        if len(rotation) != 3:
            raise ValueError('invalid rotation matrix')
        clearance, tolerance, timeout = (config[k] for k in ('clearance_m', 'position_tolerance_m', 'timeout_s'))
        move_timeout = config.get('move_timeout_s', timeout)
        if not all(math.isfinite(v) and v > 0 for v in (clearance, tolerance, timeout, move_timeout)):
            raise ValueError('invalid clearance, tolerance or timeout')
        if clearance <= WORKPIECE_M[2] or tolerance >= min(clearance / 2, WORKPIECE_M[1] / 2):
            raise ValueError('calibration is inconsistent with the workpiece size')
        close_point, open_point, speed, figure = (config[k] for k in
            ('grip_point', 'release_point', 'arm_speed_percent', 'figure'))
        if any(type(p) is not int or p < 0 for p in (close_point, open_point, figure)):
            raise ValueError('invalid gripper point or figure')
        if type(speed) is not int or not 1 <= speed <= 100:
            raise ValueError('invalid arm speed')
        if config['finger_axis'] != 'workpiece_short_side' or not (
            WORKPIECE_M[1] < config['release_opening_m']):
            raise ValueError('gripper opening or orientation is not calibrated for the workpiece')
        server = os.environ['RC8_HOST']
        if not server or any(ch in server for ch in ';,=\r\n'):
            raise ValueError('invalid controller host')
        pick = tuple(x + dx for x, dx in zip(center, offset, strict=True))
        approach, transfer, returning = pick_path(
            config, pick, drop, ready, rotation, clearance, figure, place)
    except (KeyError, OSError, TypeError, ValueError):
        return False, 'missing or invalid pick calibration'

    import JARA_ARM

    view_directory = os.environ.get('CONVEYOR_LIVE_MOTION_DIR')
    def reached(target, attitude):
        status, feedback = middle.getFeedbackPosCartesian()
        require_ok(status)
        return (feedback.structFlag == figure
                and all(abs(feedback.carPos[i][3] - target[i]) <= tolerance for i in range(3))
                and all(abs(feedback.carPos[i][j] - attitude[i][j]) <= 0.02
                        for i in range(3) for j in range(3)))

    def move(target, attitude, check_hold=None):
        def arrived():
            if check_hold is not None and not check_hold():
                raise RuntimeError('workpiece hold lost')
            return reached(target, attitude)

        if check_hold is not None and not check_hold():
            raise RuntimeError('workpiece hold lost before movement')
        pose = JARA_ARM.CarPosWithElbow(matrix(attitude, target), 0.0, figure)
        require_ok(middle.moveLinearCartesianAbs(pose))
        wait_until(arrived, move_timeout)

    if not reached(ready, rotation):
        return False, 'arm is outside the taught start pose'
    with cao_hand(server) as hand:
        stage = 'read initial gripper state'
        try:
            if hand('HandHoldState') is not False or hand('HandBusyState') is not False or hand('HandInposState') is not True:
                return False, 'gripper must be idle, empty and at its taught open position'
            stage = 'servoON'
            require_ok(common.servoON())
            stage = 'setSpeedCartesian'
            require_ok(middle.setSpeedCartesian(speed))
            if view_directory:
                from LiveMotionView import publish_arm_start
                try:
                    publish_arm_start(view_directory, job.placement_index)
                except OSError as exc:
                    print(f'Viewer start event failed for {job.work_id}: {exc}', flush=True)
            for index, target in enumerate(approach, 1):
                stage = f'approach waypoint {index}'
                move(*target)
            stage = 'grip and verify hold'
            hand('HandChuck', close_point)
            wait_until(lambda: hand('HandHoldState') is True and hand('HandBusyState') is False, timeout)
            for index, target in enumerate(transfer, 1):
                stage = f'transfer waypoint {index}'
                move(*target, check_hold=lambda: hand('HandHoldState') is True)
            stage = 'release and verify opening'
            hand('HandUnChuck', open_point)
            wait_until(lambda: hand('HandBusyState') is False
                       and hand('HandHoldState') is False and hand('HandInposState') is True, timeout)
            for index, target in enumerate(returning, 1):
                stage = f'return waypoint {index}'
                move(*target)
            return True, ''
        except Exception as exc:
            for stop in (middle.stop, lambda: hand('HandStop')):
                try:
                    stop()
                except Exception:
                    pass
            return False, f'{stage}: {exc}'

