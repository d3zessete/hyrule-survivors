"""Minimal standing-idle AI using generic animation graphs from each body family."""
import hashlib
import struct
from pathlib import Path
import uuid

TEMPLATE = Path(__file__).with_name('assets') / 'CharacterIdle.root.ainb'
TEMPLATE_SHA256 = '14f563422bfab6c79321859e9af2a00a85092630ea08a07d4526d8e4732d67c6'
COMMAND = 'Wait'
THINK_COMMAND = 'Act_Think_Wait'
THINK_TEMPLATE = TEMPLATE.with_name('CharacterThink.root.ainb')
THINK_SHA256 = '8dbdb859ff91a5662f07f6a66df27f7810e6d9712de149dc5aa361838ff5aed6'


def root_name(command=COMMAND):
    return 'MarketRowWindmill_CharacterIdle' if command == COMMAND else 'MarketRowWindmill_CharacterThink'


def command_roots(data):
    """Read command names/root indices from this game's native ASB v0x41b table.

    Used to verify the generic Wait / Act_Wander_Wait alias, without rewriting
    any native animation graph or adding a parser dependency to normal builds.
    """
    if data[:4] != b'ASB ' or struct.unpack_from('<I', data, 4)[0] != 0x41b:
        raise ValueError('Expected native ASB version 0x41b')
    count, offset = struct.unpack_from('<II', data, 12)
    pool = struct.unpack_from('<I', data, 0x3c)[0]
    roots = {}
    for i in range(count):
        entry = offset + i * 48
        name_offset = pool + struct.unpack_from('<I', data, entry)[0]
        name = data[name_offset:data.index(b'\0', name_offset)].decode()
        roots[name] = struct.unpack_from('<H', data, entry + 44)[0]
    return roots


def direct_clip(data, command, node, name, *, replacement=None):
    """Point one command in a private AS graph at a native animation node."""
    roots = command_roots(data)
    count, commands, node_count = struct.unpack_from('<III', data, 12)
    if command not in roots or not 0 <= node < node_count:
        raise ValueError(f'Invalid animation mapping for {command}')
    nodes = commands + 48 * count
    pool = struct.unpack_from('<I', data, 0x3c)[0]
    kind, _, body = struct.unpack_from('<H2xII', data, nodes + 36 * node)
    if kind != 3:
        raise ValueError(f'Expected native animation clip {name}')
    clip = pool + struct.unpack_from('<I', data, body + 4)[0]
    if data[clip:data.index(b'\0', clip)].decode() != name:
        raise ValueError(f'Expected native animation clip {name}')
    patched = bytearray(data)
    for entry in range(commands, nodes, 48):
        string = pool + struct.unpack_from('<I', data, entry)[0]
        if data[string:data.index(b'\0', string)].decode() == command:
            struct.pack_into('<H', patched, entry + 44, node)
            if replacement is not None:
                struct.pack_into('<I', patched, body + 4, len(patched) - pool)
                patched.extend(replacement.encode() + b'\0')
            return bytes(patched)
    raise ValueError(f'Missing animation command {command}')


def hold_wait_frame(data, frame):
    """Hold a frame in the Phantom Ganon Wait clip's private timer."""
    count, commands = struct.unpack_from('<II', data, 12)
    nodes = commands + 48 * count
    clip = command_roots(data)['Wait']
    kind, _, body = struct.unpack_from('<H2xII', data, nodes + 36 * clip)
    if kind != 3 or data[body + 0x20:body + 0x2c] != b'\0' * 10 + b'\1\0':
        raise ValueError('Expected a Wait clip with one frame controller')
    link, = struct.unpack_from('<I', data, body + 0x2c)
    timer, = struct.unpack_from('<I', data, link)
    kind, _, address = struct.unpack_from('<H2xII', data, nodes + 36 * timer)
    if kind != 12 or struct.unpack_from('<f4xf4xf', data, address + 4) != (1., 0., 20.):
        raise ValueError('Unexpected native Wait frame controller')
    patched = bytearray(data)
    struct.pack_into('<f4xf', patched, address + 4, 0., frame)
    if frame > 20.:
        struct.pack_into('<f', patched, address + 20, -1.)
    return bytes(patched)


def graph(command=COMMAND):
    def param(name, value):
        return {'Name': name, 'Default Value': value, 'Flags': ['Uses Default'],
                'Node Index': -1, 'Output Index': 0}
    node = {'Node Type': 'UserDefined', 'Node Index': 0, 'Name': 'ExecuteASPlayByPlug',
            'GUID': str(uuid.uuid5(uuid.NAMESPACE_URL, 'market-row/character-idle/action')),
            'Flags': ['Is Root Node'], 'Queries': [], 'Attachments': [], 'Properties': {},
            'Parameters': {'Inputs': {
                'String': [param('ASCommand', command), param('Partial', '')],
                'Float': [param('DefaultMorphFrame', -1.0), param('ForceFadeInFrame', -1.0), param('PlayRate', 1.0)],
                'Bool': [param('BusyUntilFinished', True), param('IsAllSlot', True),
                         param('IsIgnoreSameCommand', True), param('RestorePlayRateOnLeave', False)]}, 'Outputs': {}},
            'XLink Actions': [], 'Plugs': {}}
    return {'Version': 0x408, 'Filename': root_name(command) + '.root', 'Category': 'AI',
            'Blackboard ID': 0, 'Parent Blackboard ID': 0,
            'Commands': [{'Name': 'Root', 'GUID': str(uuid.uuid5(uuid.NAMESPACE_URL, 'market-row/character-idle/root')),
                          'Root Node Index': 0}], 'Nodes': [node],
            'Blackboard': {'F32': []}, 'Expressions': {}, 'Replacement Table': [], 'Modules': [],
            'Unknown Section 0x58': {}, 'Has Section 0x6C': True}


def render(command=COMMAND):
    path, digest = {COMMAND: (TEMPLATE, TEMPLATE_SHA256), THINK_COMMAND: (THINK_TEMPLATE, THINK_SHA256)}[command]
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('Unexpected character-idle AI template; recompile and review before use')
    return data


if __name__ == '__main__':
    import ainb
    for command, path in [(COMMAND, TEMPLATE), (THINK_COMMAND, THINK_TEMPLATE)]:
        path.write_bytes(ainb.AINB.from_dict(graph(command)).to_binary())
        assert len(ainb.AINB.from_binary(path.read_bytes()).nodes) == 1
        print(command, hashlib.sha256(path.read_bytes()).hexdigest())
