"""OpenRTM orchestration for one workpiece per Calc work order."""
import math
import os
import time

import ConveyorDemo as types
import OpenRTM_aist as rtm
import RTC
import SpreadSheet


class ConveyorProcessManager(rtm.DataFlowComponentBase):
    def __init__(self, manager):
        super().__init__(manager)
        self.readers = {}
        self.writers = {}
        self.sheet = rtm.CorbaConsumer(SpreadSheet.mSpreadSheet)
        self.calc_port = rtm.CorbaPort('SpreadSheet')
        self.log = manager.getLogbuf("ConveyorProcessManager")
        self.next_order_poll = 0.0
        self.next_view_sample = 0.0
        self.next_view_progress = 0.0
        self.view_directory = os.environ.get('CONVEYOR_LIVE_MOTION_DIR')
        self.live_sync = os.environ.get('CONVEYOR_LIVE_SYNC') == '1'
        self.row = 2
        self.sequence = 0
        self.state = 'idle'
        self.work_id = ''
        self.item_id = ''
        self.requested = self.completed = 0
        self.any_rejected = False
        self.started = self.deadline = self.last_odom = 0.0
        self.odom = None
        self.odom_stamp = None
        self.origin = None
        self.stopped_samples = 0
        self.arrival = self.pose = None

    def onInitialize(self):
        values = {
            'agv_odometry': types.AgvOdometry(0, 0, '', '', *([0.0] * 13)),
            'object_detected': types.ObjectDetected('', 0, 0.0, False),
            'object_pose': types.ObjectPose('', 0, *([0.0] * 7), 1.0),
            'object_count': RTC.TimedLong(RTC.Time(0, 0), 0),
            'inspection_result': types.InspectionResult('', False, False, '', 0.0, False, 0.0, 0.0, 0.0, ''),
            'sort_result': types.SortResult('', False, 0, ''),
        }
        for name, value in values.items():
            self.readers[name] = rtm.InPort(name, value)
            self.addInPort(name, self.readers[name])
        values = {
            'belt_speed': RTC.TimedDouble(RTC.Time(0, 0), 0.0),
            'enable': RTC.TimedBoolean(RTC.Time(0, 0), False),
            'spawn_object': types.SpawnObject('', 0, '', 0),
            'agv_velocity': RTC.TimedVelocity2D(RTC.Time(0, 0), RTC.Velocity2D(0.0, 0.0, 0.0)),
            'inspect_job': types.InspectionJob(''),
            'sort_job': types.SortJob('', False, '', 0.0, 0.0, 0.0, 0),
        }
        for name, value in values.items():
            self.writers[name] = rtm.OutPort(name, value)
            self.addOutPort(name, self.writers[name])
        if not self.calc_port.registerConsumer('spreadsheet', 'SpreadSheet::mSpreadSheet', self.sheet):
            return RTC.RTC_ERROR
        self.addPort(self.calc_port)
        return RTC.RTC_OK

    def onActivated(self, ec_id):
        try:
            self.distance = float(os.environ['CONVEYOR_AGV_DISTANCE_M'])
            self.speed = float(os.environ['CONVEYOR_AGV_SPEED_MPS'])
            self.stop_distance = float(os.environ.get('CONVEYOR_AGV_STOP_DISTANCE_M', self.distance))
            self.feed_distance = float(os.environ.get('CONVEYOR_AGV_FEED_DISTANCE_M', '0.06'))
            self.feed_stop_distance = float(os.environ.get('CONVEYOR_AGV_FEED_STOP_DISTANCE_M', '0.046'))
            self.sort_timeout = float(os.environ.get('CONVEYOR_SORT_TIMEOUT_S', '60'))
        except (KeyError, ValueError):
            return RTC.RTC_ERROR
        if not all(math.isfinite(v) and v > 0 for v in (self.distance, self.speed, self.sort_timeout)):
            return RTC.RTC_ERROR
        if not (0 < self.stop_distance <= self.distance
                and 0 < self.feed_stop_distance <= self.feed_distance < math.inf):
            return RTC.RTC_ERROR
        return RTC.RTC_OK

    def write(self, name, value):
        return self.writers[name].write(value)

    def velocity(self, speed):
        self.write('agv_velocity', RTC.TimedVelocity2D(
            RTC.Time(0, 0), RTC.Velocity2D(speed, 0.0, 0.0)))

    def stop_outputs(self):
        self.velocity(0.0)
        self.set_belt_enabled(False)

    def set_belt_enabled(self, enabled):
        self.write('enable', RTC.TimedBoolean(RTC.Time(0, 0), enabled))

    def onDeactivated(self, ec_id):
        self.stop_outputs()
        if self.state != 'idle':
            self.state = 'hold'
        return RTC.RTC_OK

    def start(self, sheet, now):
        row = str(self.row)
        work_id = sheet.get_string('A', row, '指示').strip()
        if not work_id or sheet.get_string('D', row, '指示').strip() not in ('', '未処理'):
            return
        product = sheet.get_string('B', row, '指示').strip()
        qty = sheet.get_string('C', row, '指示').strip()
        if (qty not in ('1', '2', '3') or len(product.encode()) >= 32
                or len(work_id.encode()) >= (64 if qty == '1' else 62)):
            sheet.set_string('D', row, '指示', '要確認')
            self.state = 'hold'
            return
        sheet.set_string('D', row, '指示', '処理中')
        self.work_id, self.started = work_id, now
        self.requested, self.completed = int(qty), 0
        self.view_work_started = time.time()
        self.any_rejected = False
        self.item_id = work_id if self.requested == 1 else f'{work_id}/1'
        self.sequence += 1
        self.arrival = self.pose = None
        self.write('belt_speed', RTC.TimedDouble(RTC.Time(0, 0), 0.008))
        if self.live_sync:
            self.publish_view_progress()
            self.transition('agv_wait', now)
        else:
            self.write('spawn_object', types.SpawnObject(work_id, self.sequence, product, 1))
            self.set_belt_enabled(True)
            self.transition('conveyor', now)

    def transition(self, state, now):
        self.state = state
        if self.live_sync and state in ('agv_move', 'agv_stop'):
            self.set_belt_enabled(state == 'agv_move')
        self.deadline = now + (self.sort_timeout if state == 'sort' else 60.0)

    def finish(self, sheet, result, qty, diagnostic, now):
        self.stop_outputs()
        if diagnostic and self.requested > 1:
            qty = self.completed
            diagnostic = f'{self.item_id}: {diagnostic}'
        row = str(self.row)
        for column, value in zip('ABCDE', (self.work_id, result, str(qty),
                                           f'{now-self.started:.3f}', diagnostic), strict=True):
            sheet.set_string(column, row, '実績', value)
        sheet.set_string('D', row, '指示', '完了' if not diagnostic else '保留')
        if diagnostic:
            self.state = 'hold'
        else:
            self.row += 1
            self.state = 'idle'

    def publish_view_odometry(self, odom):
        from LiveMotionView import publish

        yaw = math.atan2(2 * (odom.qw * odom.qz + odom.qx * odom.qy),
                         1 - 2 * (odom.qy * odom.qy + odom.qz * odom.qz))
        try:
            publish(self.view_directory, 'agv', [odom.x, odom.y, yaw])
        except (OSError, ValueError):
            # The viewer is optional and must not interrupt control.
            pass

    def publish_view_progress(self):
        if self.view_directory:
            from LiveMotionView import publish

            try:
                publish(self.view_directory, 'work', [self.requested, self.completed, self.view_work_started])
            except OSError:
                pass

    def onExecute(self, ec_id):
        now = time.monotonic()
        samples = {name: port.read() for name, port in self.readers.items() if port.isNew()}
        if 'agv_odometry' in samples:
            odom = samples['agv_odometry']
            stamp = (odom.sec, odom.nanosec)
            if stamp != self.odom_stamp:
                self.odom, self.odom_stamp, self.last_odom = odom, stamp, now
                if self.view_directory and now >= self.next_view_sample:
                    self.next_view_sample = now + 0.1
                    self.publish_view_odometry(odom)
        try:
            self.advance(self.sheet._ptr(), samples, now)
        except Exception as exc:
            self.log.RTC_ERROR(f'{self.state}: {type(exc).__name__}: {exc}')
            if self.state != 'idle':
                self.state = 'hold'
            self.stop_outputs()
            return RTC.RTC_ERROR
        return RTC.RTC_OK

    def advance(self, sheet, samples, now):
        if self.live_sync and self.requested and now >= self.next_view_progress:
            self.next_view_progress = now + 0.1
            self.publish_view_progress()
        if self.state == 'hold':
            self.stop_outputs()
            return
        if self.state == 'idle':
            if now >= self.next_order_poll:
                self.next_order_poll = now + 0.25
                self.start(sheet, now)
            return
        if now > self.deadline:
            self.finish(sheet, '異常', 0, f'{self.state} timeout', now)
            return
        if self.state == 'conveyor':
            for port, field in (('object_detected', 'arrival'), ('object_pose', 'pose')):
                value = samples.get(port)
                if value and (value.work_id, value.sequence_id) == (self.work_id, self.sequence):
                    setattr(self, field, value)
            if self.arrival and self.arrival.detected and self.pose and self.arrival.sim_time == self.pose.sim_time:
                self.write('enable', RTC.TimedBoolean(RTC.Time(0, 0), False))
                self.transition('agv_wait', now)
        elif (self.state == 'agv_wait' and self.odom and now-self.last_odom <= 0.5
              and (not self.live_sync or (math.hypot(self.odom.vx, self.odom.vy) < 0.01
                                           and abs(self.odom.wz) < 0.02))):
            # The deployment supplies a fixed straight route with the base aligned at dispatch.
            self.origin = self.odom
            self.transition('agv_move', now)
        elif self.state in ('agv_move', 'agv_stop'):
            self.advance_agv(samples, now, sheet)
        elif self.state == 'inspection':
            result = samples.get('inspection_result')
            if result and result.work_id == self.item_id:
                if not result.ok or not result.position_valid:
                    self.finish(sheet, '異常', 0, result.diagnostic or 'position unavailable', now)
                    return
                self.inspection_outcome = '合格' if result.accepted else '不合格'
                job = types.SortJob(
                    self.item_id, result.accepted, result.classification, result.x, result.y, result.z,
                    self.completed + 1)
                if not self.write('sort_job', job):
                    self.finish(sheet, '異常', 0, 'sort job delivery failed', now)
                    return
                self.transition('sort', now)
        elif self.state == 'sort':
            result = samples.get('sort_result')
            if result and result.work_id == self.item_id:
                if not result.ok or result.quantity != 1:
                    self.finish(sheet, '異常', 0, result.diagnostic or 'sort failed', now)
                    return
                self.completed += 1
                if self.live_sync:
                    self.publish_view_progress()
                self.any_rejected |= self.inspection_outcome == '不合格'
                if self.completed == self.requested:
                    outcome = '不合格' if self.any_rejected else '合格'
                    self.finish(sheet, outcome, self.completed, '', now)
                else:
                    self.item_id = f'{self.work_id}/{self.completed + 1}'
                    self.transition('agv_wait', now)

    def advance_agv(self, samples, now, sheet):
        o, start = self.odom, self.origin
        if now-self.last_odom > 0.5 or o.frame_id != start.frame_id:
            self.finish(sheet, '異常', 0, 'odometry unavailable', now)
            return
        if self.state == 'agv_move':
            cutoff = self.feed_stop_distance if self.completed else self.stop_distance
            if math.hypot(o.x-start.x, o.y-start.y) < cutoff:
                self.velocity(self.speed)
                return
            self.stopped_samples = 0
            self.transition('agv_stop', now)
        self.velocity(0.0)
        if 'agv_odometry' in samples and self.last_odom == now:
            stopped = math.hypot(o.vx, o.vy) < 0.01 and abs(o.wz) < 0.02
            self.stopped_samples = self.stopped_samples + 1 if stopped else 0
            if self.stopped_samples >= 3:
                if not self.write('inspect_job', types.InspectionJob(self.item_id)):
                    self.finish(sheet, '異常', 0, 'inspection job delivery failed', now)
                    return
                self.transition('inspection', now)


def ConveyorProcessManagerInit(manager):
    from ConveyorSerializers import ConveyorPduSerializersInit, ConveyorRos2SerializersInit

    ConveyorPduSerializersInit(manager)
    if os.environ.get('CONVEYOR_ROS_VERSION') == '1':
        from ConveyorRos1Serializers import ConveyorRos1SerializersInit
        ConveyorRos1SerializersInit(manager)
    else:
        ConveyorRos2SerializersInit(manager)
    name = 'ConveyorProcessManager'
    manager.registerFactory(rtm.Properties(defaults_str=[
        'implementation_id', name, 'type_name', name, 'category', 'Conveyor',
        'activity_type', 'PERIODIC', 'language', 'Python', '',
    ]), ConveyorProcessManager, rtm.Delete)
