"""Read-only live telemetry for the MuJoCo conveyor viewer."""
import json
import math
import time
from pathlib import Path


def publish(directory, name, values):
    path = Path(directory) / f'{name}.json'
    pending = path.with_suffix('.tmp')
    pending.write_text(json.dumps([time.time(), *values], allow_nan=False), encoding='utf-8')
    pending.replace(path)


def publish_arm_start(directory, index):
    # An event file is never replaced while the viewer may have it open.
    name = f'arm_start-{time.time_ns()}'
    (Path(directory) / f'{name}.json').write_text(
        json.dumps([time.time(), index]), encoding='utf-8')


def next_arm_start(directory, now, since, started):
    for path in sorted(Path(directory).glob('arm_start-*.json')):
        cue = read(directory, path.stem, 1, now, 180, since)
        if cue and cue[0] in (1, 2, 3) and int(cue[0])-1 not in started:
            return int(cue[0])-1
    return None


def read(directory, name, size, now, max_age=1, since=0):
    try:
        stamp, *values = json.loads((Path(directory) / f'{name}.json').read_text(encoding='utf-8'))
        if len(values) == size and stamp >= since and 0 <= now - stamp < max_age and all(map(math.isfinite, values)):
            return values
    except (OSError, ValueError, TypeError):
        pass
    return None
