"""Fixed-width PDU wire contracts shared by the RTC codecs and MuJoCo asset."""

from dataclasses import dataclass
import struct


@dataclass(frozen=True)
class Channel:
    id: int
    layout: struct.Struct
    fields: tuple
    input_to_plant: bool


CHANNELS = {
    'belt_speed': Channel(0, struct.Struct('<d'), ('data',), True),
    'enable': Channel(1, struct.Struct('<?'), ('data',), True),
    'spawn_object': Channel(2, struct.Struct('<64sI32sI'),
                            ('work_id', 'sequence_id', 'product', 'quantity'), True),
    'object_detected': Channel(3, struct.Struct('<64sId?'),
                               ('work_id', 'sequence_id', 'sim_time', 'detected'), False),
    'object_pose': Channel(4, struct.Struct('<64sI8d'),
                           ('work_id', 'sequence_id', 'sim_time', 'x', 'y', 'z',
                            'qx', 'qy', 'qz', 'qw'), False),
    'object_count': Channel(5, struct.Struct('<i'), ('data',), False),
    'sort_request': Channel(6, struct.Struct('<64s?'), ('work_id', 'accepted'), True),
    'sort_complete': Channel(7, struct.Struct('<64s?'), ('work_id', 'success'), False),
}


def encode(name, values):
    channel = CHANNELS[name]
    encoded = []
    for token, value in zip(channel.fields, values, strict=True):
        if token in ('work_id', 'product'):
            limit = 64 if token == 'work_id' else 32
            value = value.encode('utf-8')
            if len(value) >= limit or b'\0' in value:
                raise ValueError(f'invalid {token}')
        encoded.append(value)
    return channel.layout.pack(*encoded)


def decode(name, payload):
    channel = CHANNELS[name]
    return tuple(value.split(b'\0', 1)[0].decode('utf-8') if isinstance(value, bytes) else value
                 for value in channel.layout.unpack(payload))
