"""Box conveyor plant for the existing compact MuJoCo cell model."""
import argparse
import json
from contextlib import nullcontext
import math
import os
from pathlib import Path
import sys
import time

import hakopy
import mujoco

from pdu_contract import CHANNELS, decode, encode


ROBOT = 'Conveyor'
PERIOD_US = 10_000
SUBSTEPS = 5


class Plant:
    def __init__(self, model):
        self.model = model
        self.data = mujoco.MjData(model)
        self.drive = model.joint('drive')
        self.parcel = model.body('box0')
        self.parcel_joint = model.jnt_qposadr[model.body_jntadr[self.parcel.id]]
        self.drive_qpos = model.jnt_qposadr[self.drive.id]
        self.drive_qvel = model.jnt_dofadr[self.drive.id]
        self.parcel_dof = model.jnt_dofadr[model.body_jntadr[self.parcel.id]]
        self.start_pose = (-0.32, -0.14, 0.211, 1.0, 0.0, 0.0, 0.0)
        self.live_sync = os.environ.get('CONVEYOR_LIVE_SYNC') == '1'
        self.work_id = ''
        self.sequence = self.count = 0
        self.arrival = None
        # Stage the spare boxes off the conveyor for this mode.
        for index, y in ((1, 1.0), (2, 1.2)):
            body = model.body(f'box{index}')
            self.data.qpos[model.jnt_qposadr[model.body_jntadr[body.id]]+1] = y

    def read(self, name):
        channel = CHANNELS[name]
        payload = hakopy.pdu_read(ROBOT, channel.id, channel.layout.size)
        return decode(name, payload)

    def write(self, name, *values):
        channel = CHANNELS[name]
        payload = bytearray(encode(name, values))
        if not hakopy.pdu_write(ROBOT, channel.id, payload, len(payload)):
            raise RuntimeError(f'PDU write failed: {name}')

    def tick(self):
        speed, = self.read('belt_speed')
        enable, = self.read('enable')
        work, seq, _, quantity = self.read('spawn_object')
        if work and seq and (work, seq) != (self.work_id, self.sequence) and quantity == 1:
            self.data.qpos[self.parcel_joint:self.parcel_joint+7] = self.start_pose
            self.data.qvel[self.parcel_dof:self.parcel_dof+6] = 0
            self.work_id, self.sequence, self.arrival = work, seq, None
        speed = speed if enable and (self.work_id or self.live_sync) and math.isfinite(speed) and 0 <= speed <= 0.05 else 0.0
        for _ in range(SUBSTEPS):
            self.data.qpos[self.drive_qpos] %= 0.12
            self.data.qvel[self.drive_qvel] = speed
            mujoco.mj_step(self.model, self.data)
        x, y, z = self.data.xpos[self.parcel.id]
        if self.work_id and x >= -0.09 and self.arrival is None:
            qw, qx, qy, qz = self.data.xquat[self.parcel.id]
            t = hakopy.asset_current_time() / 1_000_000
            self.arrival = (t, x, y, z, qx, qy, qz, qw)
            self.count += 1
        if self.arrival:
            self.write('object_pose', self.work_id, self.sequence, *self.arrival)
            self.write('object_detected', self.work_id, self.sequence, self.arrival[0], True)
        self.write('object_count', self.count)

    def run(self, context, viewer=None):
        frame_time = time.monotonic()
        while True:
            self.tick()
            if viewer is not None:
                if not viewer.is_running():
                    return 0
                viewer.sync()
                frame_time += PERIOD_US / 1_000_000
                time.sleep(max(0.0, frame_time - time.monotonic()))
            if not hakopy.usleep(PERIOD_US):
                return 0


class SortingPlant(Plant):
    """Animate the compact arm and a virtual grasp on the simulated parcel."""

    def __init__(self, model):
        import compact_arm

        super().__init__(model)
        self.arm = compact_arm
        self.home = (-0.09, -0.14, 0.26)
        self.tcp = self.home
        self.track = []
        self.progress = 0
        self.arm_joints = [model.joint(f'J{i}').qposadr[0] for i in range(1, 7)]
        self.fingers = [model.joint(side).qposadr[0] for side in ('left', 'right')]
        self.set_arm(self.home, 0.)

    def set_arm(self, tcp, fingers):
        angles = self.arm.ik(*tcp)
        self.data.qpos[self.arm_joints] = self.data.ctrl[:6] = angles
        self.data.qpos[self.fingers] = self.data.ctrl[6:] = fingers
        self.tcp = tcp
        mujoco.mj_forward(self.model, self.data)

    def tick(self):
        super().tick()
        if not self.track:
            work_id, accepted = self.read('sort_request')
            if not self.arrival or work_id != self.work_id:
                return
            completed, _ = self.read('sort_complete')
            if completed == work_id:
                return
            x, y, z = (float(v) for v in self.data.xpos[self.parcel.id])
            tx, ty = self.arm.TRAY
            tx += -0.042 if accepted else 0.042
            pick = (x, y, z - 0.005)
            above_pick = (x, y, 0.26)
            above_tray = (tx, ty, 0.26)
            place = (tx, ty, 0.205)
            closed = self.arm.CLOSE
            self.track = [
                (above_pick, 50, 0., False, False, None),
                (pick, 100, 0., False, False, None),
                (pick, 35, closed, False, False, 'GRIP'),
                (above_pick, 100, closed, True, False, None),
                (above_tray, 360, closed, True, True, None),
                (place, 100, closed, True, False, None),
                (place, 35, 0., True, False, 'PLACED'),
                (above_tray, 100, 0., False, False, None),
                (self.home, 360, 0., False, True, 'DONE'),
            ]
            self.origin = self.tcp
            self.finger_start = 0.
        target, ticks, fingers, carried, swing, event = self.track[0]
        self.progress += 1
        u = self.progress / ticks
        blend = u*u*(3 - 2*u)
        tcp = tuple(a + (b-a)*blend for a, b in zip(self.origin, target))
        if swing:
            tcp = (*self.arm.swing(self.origin, target, blend), tcp[2])
        self.set_arm(tcp, self.finger_start + (fingers-self.finger_start)*blend)
        if carried:
            self.data.qpos[self.parcel_joint:self.parcel_joint+3] = (*tcp[:2], tcp[2]+0.005)
            self.data.qvel[self.parcel_dof:self.parcel_dof+6] = 0.
            mujoco.mj_forward(self.model, self.data)
        if self.progress == ticks:
            self.track.pop(0)
            self.progress = 0
            self.origin = target
            self.finger_start = fingers
            if event:
                position = self.data.xpos[self.parcel.id].copy()
                print(f'{event} {self.work_id}: {position.round(3)}', flush=True)
                if event == 'PLACED':
                    self.placed_at = position
                elif event == 'DONE':
                    settled = math.dist(position, self.placed_at) < 0.012
                    self.write('sort_complete', self.work_id, settled)


class LiveSortingPlant(SortingPlant):
    """Start a local physics pick when the real sorter starts its item."""

    PICK_X = -.09
    PICK_Y = -.14
    BELT_Z = .211

    def __init__(self, model, directory, ready_joints_deg=None):
        super().__init__(model)
        self.directory = directory
        if ready_joints_deg is not None:
            if len(ready_joints_deg) != 6 or not all(map(math.isfinite, ready_joints_deg)):
                raise ValueError('ready_joints_deg must contain six finite joint angles')
            angles = [math.radians(angle) for angle in ready_joints_deg]
            self.data.qpos[self.arm_joints] = self.data.ctrl[:6] = angles
        self.boxes = [model.body(f'box{i}') for i in range(3)]
        self.origin = None
        self.travel = 0.
        self.started = None
        self.started_items = set()
        self.segments = []
        self.segment_start = 0.
        self.goal = self.home
        self.run_count = 3
        for i in range(3):
            self.place_box(i, self.belt_position(i))
        mujoco.mj_forward(self.model, self.data)

    def belt_position(self, index):
        return (min(self.PICK_X, self.PICK_X - .12 - .06*index + self.travel),
                self.PICK_Y, self.BELT_Z)

    def place_box(self, index, xyz):
        joint = self.model.body_jntadr[self.boxes[index].id]
        qpos = self.model.jnt_qposadr[joint]
        dof = self.model.jnt_dofadr[joint]
        self.data.qpos[qpos:qpos+7] = (*xyz, 1., 0., 0., 0.)
        self.data.qvel[dof:dof+6] = 0.

    def start_pick(self, index):
        self.started_items.add(index)
        x, y = map(float, self.data.xpos[self.boxes[index].id][:2])
        tx, ty = self.arm.TRAY
        tx += .048 * (index - 1)
        approach = (x, y, .204)
        above_pick = (x, y, .26)
        above_tray = (tx, ty, .26)
        drop = (tx, ty, .205)
        close = self.arm.CLOSE
        self.segments = [
            (above_pick, 1.8, 0., False),
            (approach, 1.8, 0., False),
            (approach, .30, close, False),
            (above_pick, 1.8, close, False),
            (above_tray, 5.8, close, True),
            (drop, 1.8, close, False),
            (drop, .30, 0., False),
            (above_tray, 1.8, 0., False),
            (self.home, 5.8, 0., True),
        ]
        self.segment_start = self.data.time

    def servo_step(self):
        if not self.segments:
            return
        target, duration, fingers, swing = self.segments[0]
        u = min(1., (self.data.time-self.segment_start) / duration)
        blend = u*u*(3-2*u)
        tcp = tuple(a + (b-a)*blend for a, b in zip(self.goal, target))
        if swing:
            tcp = (*self.arm.swing(self.goal, target, blend), tcp[2])
        for i, angle in enumerate(self.arm.ik(*tcp)):
            step = self.arm.VMAX[i] * self.model.opt.timestep
            self.data.ctrl[i] += max(-step, min(step, angle-self.data.ctrl[i]))
        for i in range(6, 8):
            self.data.ctrl[i] += max(-.00008, min(.00008, fingers-self.data.ctrl[i]))
        if u == 1.:
            self.goal = target
            self.segment_start = self.data.time
            self.segments.pop(0)

    def tick(self):
        from LiveMotionView import next_arm_start, read

        now = time.time()
        agv = read(self.directory, 'agv', 3, now)
        work = read(self.directory, 'work', 3, now)
        if work and work[2] != self.started and not self.segments:
            self.started = work[2]
            self.run_count = int(work[0])
            self.origin = agv
            self.travel = 0.
            self.started_items.clear()
        if agv is not None:
            if self.origin is None:
                self.origin = agv
            if self.started is not None:
                dx, dy = (agv[i]-self.origin[i] for i in range(2))
                self.travel = max(0., dx*math.cos(self.origin[2])+dy*math.sin(self.origin[2]))
        for i in range(3):
            if i not in self.started_items:
                self.place_box(i, self.belt_position(i) if i < self.run_count else (0., 0., -.25))
        mujoco.mj_forward(self.model, self.data)
        if self.started is not None and not self.segments:
            index = next_arm_start(self.directory, now, self.started, self.started_items)
            if index is not None and index < self.run_count:
                self.start_pick(index)
        speed, = self.read('belt_speed')
        enabled, = self.read('enable')
        speed = speed if enabled and math.isfinite(speed) and 0 <= speed <= .05 else 0.
        for _ in range(SUBSTEPS):
            self.servo_step()
            self.data.qpos[self.drive_qpos] %= .12
            self.data.qvel[self.drive_qvel] = speed
            mujoco.mj_step(self.model, self.data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--view', action='store_true')
    parser.add_argument('--live-motion-dir', type=Path)
    parser.add_argument('--arm-calibration', type=Path)
    args = parser.parse_args()
    if args.live_motion_dir is not None and not args.view:
        parser.error('--live-motion-dir requires --view')
    recipe = Path(os.environ['CONVEYOR_COOKBOOK_RECIPE']).resolve(strict=True)
    sys.path.insert(0, str(recipe))
    from cell import model

    scene = model(compact=True)
    calibration = args.arm_calibration
    if calibration is None and args.live_motion_dir is not None:
        default = Path(__file__).resolve().parents[2] / 'work/conveyor-design/cobotta-pick-calibration.json'
        if default.is_file():
            calibration = default
    ready_joints = (json.loads(calibration.read_text(encoding='utf-8'))['ready_joints_deg']
                    if calibration is not None else None)
    plant = (LiveSortingPlant(scene, args.live_motion_dir, ready_joints) if args.live_motion_dir is not None
             else SortingPlant(scene))
    window = nullcontext()
    if args.view:
        from mujoco.viewer import launch_passive
        window = launch_passive(plant.model, plant.data, show_left_ui=False, show_right_ui=False)
    with window as viewer:
        if viewer is not None:
            viewer.cam.lookat[:] = (-0.10, -0.02, 0.22)
            viewer.cam.distance = 0.85
            viewer.cam.azimuth = 130
            viewer.cam.elevation = -30
            print('READY: live MuJoCo conveyor viewer', flush=True)
        hakopy.conductor_start(PERIOD_US, PERIOD_US)
        try:
            callbacks = dict(on_initialize=lambda _: 0, on_reset=lambda _: 0,
                             on_simulation_step=None,
                             on_manual_timing_control=lambda ctx: plant.run(ctx, viewer))
            config = str(Path(__file__).with_name('custom.json').resolve())
            if not hakopy.asset_register(ROBOT, config, callbacks, PERIOD_US, hakopy.HAKO_ASSET_MODEL_PLANT):
                raise RuntimeError('conveyor asset registration failed')
            hakopy.start()
        finally:
            hakopy.conductor_stop()


if __name__ == '__main__':
    main()
