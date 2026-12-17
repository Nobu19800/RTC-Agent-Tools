"""Deterministic simulated responses for the conveyor integration check."""

import time


def inspect_fixture(image, work_id):
    if image != b'conveyor-camera-fixture':
        raise ValueError('unexpected camera fixture')
    return True, 'pink-block', 1.0, (0.12, -0.03, 0.25)


def sort_fixture(common, middle, job):
    import JARA_ARM

    position = [[1.0, 0.0, 0.0, job.x], [0.0, 1.0, 0.0, job.y],
                [0.0, 0.0, 1.0, job.z]]
    target = JARA_ARM.CarPosWithElbow(position, 0.0, 0)
    if common.servoON().id != 0:
        return False, 'simulated servo enable failed'
    try:
        if middle.setSpeedCartesian(5).id != 0 or middle.moveLinearCartesianAbs(target).id != 0:
            return False, 'simulated arm motion failed'
        status, actual = middle.getFeedbackPosCartesian()
        return status.id == 0 and actual.carPos == target.carPos, 'simulated pose comparison'
    finally:
        common.servoOFF()


def sort_in_plant(common, middle, job):
    import hakopy
    from pdu_contract import CHANNELS, decode, encode

    ok, diagnostic = sort_fixture(common, middle, job)
    if not ok:
        return False, diagnostic
    request = CHANNELS['sort_request']
    payload = bytearray(encode('sort_request', (job.work_id, job.accepted)))
    if not hakopy.pdu_write('Conveyor', request.id, payload, len(payload)):
        return False, 'sort request PDU failed'
    reply = CHANNELS['sort_complete']
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        payload = hakopy.pdu_read('Conveyor', reply.id, reply.layout.size)
        if isinstance(payload, (bytes, bytearray)) and len(payload) == reply.layout.size:
            work_id, success = decode('sort_complete', payload)
            if work_id == job.work_id:
                return success, '' if success else 'simulated placement failed'
        time.sleep(0.05)
    return False, 'simulated placement timed out'
