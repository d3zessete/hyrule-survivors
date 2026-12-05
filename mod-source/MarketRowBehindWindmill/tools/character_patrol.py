"""A bounded, animated patrol for the bowling operator's kinematic body."""
import hashlib
import math
from pathlib import Path
import struct
import uuid

from character_idle import command_roots
import character_talk

ROOT = 'MarketRowWindmill_BowlingPatrol'
ADULT_ROOT = 'MarketRowWindmill_AdultBowlingPatrol'
ADULT_OPERATOR = 'BowlingOperatorAdult'
OPERATOR_HOME_FLAG = 'MarketRowWindmill_BowlingOperatorHome'
ADULT_LOOP_POINTS = 6
ADULT_HOME_POINTS = 5
WALK = 'Walk'
RUN = 'Run'
WAIT = 'Wait'
PAUSE_FRAMES = 90
TURN_FRAMES = 2
ARRIVAL_DISTANCE = .08
WALK_LOOP = 'Def_Move_Walk'
WALK_LOOP_NODE = 152
TEMPLATE = Path(__file__).with_name('assets') / 'BowlingPatrol.root.ainb'
ADULT_TEMPLATE = TEMPLATE.with_name('AdultBowlingPatrol.root.ainb')
TEMPLATE_SHA256 = '7428baa9a5d5c213f1a1c516491b9fb40909bfe8e394aafdeeba85b0bb1bfc8d'
ADULT_SHA256 = '46ee07f97e206fd98aea340a052462e8175502bf94662cc97b5ea0cd8b813208'
SPEED_SLOT = 140140.0
RUN_SPEED_SLOT = 140141.0
TARGET_SLOTS = ((151151., 152152.), (153153., 154154.), (155155., 156156.))
WALKS_AT = 170009
WALK_MINUTE = 170010
NIGHT = 170011
RETURNS_AT = 170012


def walking_animation(data):
    """Route the private Walk command straight to the stock level walk loop."""
    stock = command_roots(data)
    count, commands = struct.unpack_from('<II', data, 12)
    nodes = commands + count * 48
    pool = struct.unpack_from('<I', data, 0x3c)[0]
    kind, _, body = struct.unpack_from('<H2xII', data, nodes + WALK_LOOP_NODE * 36)
    clip = pool + struct.unpack_from('<I', data, body + 4)[0]
    if stock[WALK] != 137 or kind != 3 or data[clip:data.index(b'\0', clip)].decode() != WALK_LOOP:
        raise ValueError('Unexpected stock walk graph or loop clip')
    patched = bytearray(data)
    for off in range(commands, nodes, 48):
        name = pool + struct.unpack_from('<I', data, off)[0]
        if data[name:name + len(WALK) + 1] == b'Walk\0':
            struct.pack_into('<H', patched, off + 44, WALK_LOOP_NODE)
            return bytes(patched)
    raise ValueError('Missing native Walk command')


def terrace_slots(index):
    return tuple(float(171001 + 3 * index + axis) for axis in range(3))


def terrace_checkpoint(index):
    return f'InnWaypoint{index + 1:02d}Reached'


def bind_checkpoints(actor, indices, files, components, api):
    table = f'Component/Blackboard/BlackboardParamTable/{actor}.engine__component__BlackboardParamTable.bgyml'
    board = f'Component/Blackboard/BlackboardInfo/{actor}.engine__component__BlackboardInfo.bgyml'
    files[table] = api.byml.dumps({'BlackboardParamBoolArray': [
        {'BBKey': terrace_checkpoint(i), 'InitVal': False, 'IsInstanceParam': False,
         'IsRecord': False, 'IsSafeParamForExternalTools': False} for i in indices]})
    files[board] = api.byml.dumps({'BlackboardParamTables': [api.fmt.work(table)]})
    components['BlackboardRef'] = '?' + board
    return board, table


def graph(*, adult=False, terrace=None):
    nodes = []
    actor, legs = terrace or (character_talk.ADULT_OPERATOR if adult else character_talk.OPERATOR, 3)
    root_name = actor if terrace else ADULT_ROOT if adult else ROOT

    def value(name, default):
        return {'Name': name, 'Default Value': default, 'Flags': []}

    def inp(name, default, source=-1, output=0, classname=None):
        p = value(name, default)
        p.update({'Node Index': source, 'Output Index': output})
        if source < 0:
            p['Flags'] = ['Uses Default']
        if classname:
            p['Classname'] = classname
        return p

    def node(kind, name='', *, inputs=None, outputs=None, props=None, children=(), queries=()):
        index = len(nodes)
        is_query = name.startswith('Query')
        n = {'Node Type': kind, 'Node Index': index, 'Name': name,
             'GUID': str(uuid.uuid5(uuid.NAMESPACE_URL, f'{root_name}/{index}/{name}')),
             'Flags': ['Is Query'] if is_query else [], 'Queries': list(queries), 'Attachments': [],
             'Properties': props or ({'Bool': [value('OutputOnlyOnEnter', False)]} if is_query else {}),
             'Parameters': {'Inputs': inputs or {}, 'Outputs': outputs or {}},
             'XLink Actions': [], 'Plugs': {}}
        if children:
            n['Plugs']['Child'] = [{'Node Index': i, 'Name': ''} for i in children]
        nodes.append(n)
        return index

    looping = {
        'Int': [value(k, 0) for k in ('BusyPolicy', 'NumLoop', 'PlayPolicy', 'ResultPolicy')],
        'Bool': [value(k, k == 'IsLoop') for k in ('IsDelayJudge', 'IsLoop', 'IsUpdateNextInFrame')]}
    root = node('Element_Simultaneous', props={'Int': [value('EndPolicy', 0), value('ResultPolicy', 0)]})
    body = node('UserDefined', 'QueryPhysicsGetRigidBodyByControllerAndBodyName',
                inputs={'String': [inp('ControllerName', 'Body'), inp('RigidBodyName', 'Physical')]},
                outputs={'Pointer': [
                    {'Name': 'RigidBody', 'Classname': 'phive::RigidBody', 'Is Output': False},
                    {'Name': 'RigidBodyConst', 'Classname': 'const phive::RigidBody', 'Is Output': True},
                    {'Name': 'RigidBodyEntity', 'Classname': 'const phive::RigidBodyEntity', 'Is Output': False},
                    {'Name': 'RigidBodySensor', 'Classname': 'const phive::RigidBodySensor', 'Is Output': False}]})
    position = node('UserDefined', 'QueryPhysicsGetRigidBodyPosition',
                    inputs={'Pointer': [inp('RigidBodyConst', None, body, 1, 'const phive::RigidBody'),
                                        inp('RigidBodyEntity', None, classname='const phive::RigidBodyEntity')]},
                    outputs={'Vector3F': [{'Name': 'LastPosition', 'Is Output': True},
                                         {'Name': 'NextPosition', 'Is Output': False}]}, queries=[body])
    def velocity(source=-1, once=False):
        return node('UserDefined', ('OneShot' if once else 'Execute') + 'PhysicsRigidBodySetVelocityMps',
                    inputs={'Vector3F': [inp('AngularVelocity', [0., 0., 0.]),
                                         inp('LinearVelocity', [0., 0., 0.], source)]},
                    queries=[] if source < 0 else [source])

    def animate(command, busy=False):
        fade = 2. if command in (WALK, RUN) else -1.
        return node('UserDefined', 'ExecuteASPlayByPlug',
                    inputs={'String': [inp('ASCommand', command), inp('Partial', '')],
                            'Float': [inp('DefaultMorphFrame', fade), inp('ForceFadeInFrame', fade), inp('PlayRate', 1.)],
                            'Bool': [inp('BusyUntilFinished', busy), inp('IsAllSlot', True),
                                     inp('IsIgnoreSameCommand', True), inp('RestorePlayRateOnLeave', False)]})

    def less_or_equal(left, right, query):
        return node('UserDefined', 'QueryMathLessOrEqualF32',
                    inputs={'Float': [inp('F32', *left), inp('F32Base', *right)]},
                    outputs={'Bool': [{'Name': 'Bool', 'Is Output': True}]}, queries=[query])

    def gate(left, right, query):
        reached = less_or_equal(left, right, query)
        return node('UserDefined', 'ExecuteGenericBoolForceResult',
                    inputs={'Bool': [inp('Bool', False, reached)]}, queries=[reached],
                    props={'Int': [value('FalseResult', 0), value('TrueResult', 2)]})

    def stage(actions, finish):
        # The elevator uses the same simultaneous task and completion gate.
        success = node('UserDefined', 'ExecuteGenericSetResultSuccess')
        task = node('Element_Simultaneous', children=[success, *actions],
                    props={'Int': [value('EndPolicy', 0), value('ResultPolicy', 1)]})
        return node('Element_Simultaneous', children=[task, finish],
                    props={'Int': [value('EndPolicy', 0), value('ResultPolicy', 0)]})

    def select(test, on, off):
        index = node('Element_BoolSelector', inputs={'Bool': [inp('Input', False, test)]}, queries=[test],
                     props={'Int': [value('CalculateTiming', 0)],
                            'Bool': [value(k, False) for k in ('ChildFrameSync', 'InputValue', 'IsNoSelectWhenChildBusy')]})
        nodes[index]['Plugs']['Child'] = [{'Node Index': on, 'Name': 'True'}, {'Node Index': off, 'Name': 'False'}]
        return index

    def transform(point, facing, point_source=-1, facing_source=-1):
        rotation = node('UserDefined', 'QueryMakeMatrixFromUpFront',
                        inputs={'Bool': [inp('IgnoreError', False)],
                                'Vector3F': [inp('Front', facing, facing_source), inp('Up', [0., 1., 0.])]},
                        outputs={'Pointer': [{'Name': 'Mat33F', 'Classname': 'const sead::Matrix33f', 'Is Output': True}]},
                        queries=[] if facing_source < 0 else [facing_source])
        matrix = node('UserDefined', 'QueryMat33AndTransToMat34',
                      inputs={'Vector3F': [inp('Vector', point, point_source)],
                              'Pointer': [inp('Mat33F', None, rotation, classname='const sead::Matrix33f')]},
                      outputs={'Pointer': [{'Name': 'Mat34F', 'Classname': 'const sead::Matrix34f', 'Is Output': True}]},
                      queries=[rotation] if point_source < 0 else [point_source, rotation])
        return node('UserDefined', 'ExecutePhysicsRigidBodyChangePositionAndRotation',
                    inputs={'Pointer': [inp('Mat34F', None, matrix, classname='const sead::Matrix34f')]}, queries=[matrix])

    def travel(index, command=WALK):
        target = terrace_slots(index) if terrace or adult else (TARGET_SLOTS[index][0], 0., TARGET_SLOTS[index][1])
        delta = node('UserDefined', 'QueryMathSubVector3f',
                     inputs={'Vector3F': [inp('InputA', target), inp('InputB', [0., 0., 0.], position)]},
                     outputs={'Vector3F': [{'Name': 'Result', 'Is Output': True}]}, queries=[position])
        horizontal = node('UserDefined', 'QueryMathMakeXZVector3f',
                          inputs={'Vector3F': [inp('Vector', [0., 0., 0.], delta)]},
                          outputs={'Vector3F': [{'Name': 'Vector', 'Is Output': True}]}, queries=[delta])
        def normalize(source):
            return node('UserDefined', 'QueryMathNormalizeVector',
                        inputs={'Vector3F': [inp('Vector3f', [0., 0., 0.], source)]},
                        outputs={'Float': [{'Name': 'Magnitude', 'Is Output': True}],
                                 'Vector3F': [{'Name': 'Vector3f', 'Is Output': True}]}, queries=[source])

        heading = normalize(horizontal)
        unit = normalize(delta) if terrace or adult else heading
        speed_slot = RUN_SPEED_SLOT if command == RUN else SPEED_SLOT
        speed = node('UserDefined', 'QueryMathMulF32AndVector3f',
                     inputs={'Float': [inp('F32', speed_slot)], 'Vector3F': [inp('Vector', [0., 0., 0.], unit)]},
                     outputs={'Vector3F': [{'Name': 'Vector', 'Is Output': True}]}, queries=[unit])
        # AINB output indices are per type. The direction and the magnitude
        # each use index zero in their respective output lists.
        # Apply the full rigid-body transform while stopped, using the same
        # position/rotation pair as the native minigame NPC graph.
        turn = transform([0., 0., 0.], [0., 0., 1.], position, heading)
        finish = gate((0., unit), (.15 if command == RUN else ARRIVAL_DISTANCE,), unit)
        move = stage([animate(command), velocity(speed)], finish)
        enter, leave = velocity(once=True), velocity(once=True)
        phase = node('Element_SplitTiming')
        nodes[phase]['Plugs']['Child'] = [{'Node Index': i, 'Name': name}
                                          for i, name in ((enter, 'Enter'), (move, 'Update'), (leave, 'Leave'))]
        return stage([turn], timer(TURN_FRAMES)), phase

    def timer(frames):
        return node('UserDefined', 'ExecuteGenericWaitFramByPlug',
                    inputs={'Int': [inp('S32', frames)]}, props={'Bool': [value('IsBusy', False)]})

    def between(start, end):
        return node('UserDefined', 'QueryIsCurrentTimeInSpecifiedTimeRange',
                    inputs={'Int': [inp('EndTme', end), inp('StartTime', start)]},
                    outputs={'Bool': [{'Name': 'IsInRange', 'Is Output': True}]})

    def idle(command):
        return node('Element_Simultaneous', children=(velocity(), animate(command, busy=True)),
                    props={'Int': [value('EndPolicy', 0), value('ResultPolicy', 0)]})

    def checkpoint(index, command=WALK):
        # The actor blackboard survives a Talk event re-entering the AI root.
        key = terrace_checkpoint(index)
        fields = {'Int': [value('BlackboardType', 0)], 'String': [value('BlackboardKey', key)]}
        reached = node('UserDefined', 'QueryBlackboardGetBool',
                       props=dict(fields, Bool=[value('OutputOnlyOnEnter', False)]),
                       outputs={'Bool': [{'Name': 'Bool', 'Is Output': True}]})
        mark = node('UserDefined', 'ExecuteBlackboardSetBool', inputs={'Bool': [inp('Bool', True)]},
                    props=dict(fields, Bool=[value('ExecuteOnce', True), value('IsIgnoreNotExistsError', False)]))
        leg = node('Element_Sequential', props=character_talk.sequence(False), children=(*travel(index, command), mark))
        return select(reached, node('UserDefined', 'ExecuteGenericSetResultSuccess'), leg)

    if terrace:
        def walk(start, end, command, wait):
            steps = [checkpoint(i, command) for i in range(start, end)]
            return node('Element_Sequential', props=character_talk.sequence(False), children=[*steps, idle(wait)])

        outbound = walk(0, legs, RUN, 'Act_Normal_Wait')
        inbound = walk(legs, 2 * legs, WALK, 'Act_Itchy')
        clock = node('UserDefined', 'QueryWorldGetCurrentTime', outputs={'Int': [
            {'Name': 'Hour', 'Is Output': True}, {'Name': 'Minute', 'Is Output': True}]})

        def time_check(command, args):
            check = node('UserDefined', command, inputs={'Int': args}, queries=[clock],
                         outputs={'Bool': [{'Name': 'Bool', 'Is Output': True}]})
            nodes[check]['Plugs']['Int'] = [{'Node Index': clock, 'Name': arg['Name']}
                                            for arg in args if arg['Node Index'] == clock]
            return check

        morning = time_check('QueryMathEqualS32', [inp('S32', RETURNS_AT), inp('S32Base', 0, clock)])
        first_hour = time_check('QueryMathEqualS32', [inp('S32', WALKS_AT), inp('S32Base', 0, clock)])
        too_early = time_check('QueryMathLessS32', [inp('S32', 0, clock, 1), inp('S32Base', WALK_MINUTE)])
        early = node('UserDefined', 'QueryLogicalConjunction', queries=[first_hour, too_early],
                     inputs={'Bool': [inp('ValueA', False, first_hour), inp('ValueB', False, too_early)]},
                     outputs={'Bool': [{'Name': 'Result', 'Is Output': True}]})
        nodes[early]['Plugs']['Generic'] = [{'Node Index': index, 'Name': name}
                                            for index, name in ((first_hour, 'ValueA'), (too_early, 'ValueB'))]
        evening = select(early, idle('Act_Itchy'), outbound)
        daily = select(between(WALKS_AT, NIGHT), evening, idle('Act_Itchy'))
        movement = select(morning, inbound, daily)
    elif adult:
        walk_home = ADULT_LOOP_POINTS + ADULT_HOME_POINTS
        pickup = walk_home + ADULT_HOME_POINTS
        circuit = node('Element_Sequential', props=looping,
                       children=[step for i in range(ADULT_LOOP_POINTS) for step in travel(i)])
        arrived = node('UserDefined', 'OneShotSetNonStructGameDataBool',
                       inputs={'Int': [inp('GameDataIndex', -1)], 'Bool': [inp('Value', True)],
                               'String': [inp('GameDataFullName', OPERATOR_HOME_FLAG)]},
                       props={'Bool': [value('ExecuteEveryFrame', False)]})
        closing = node('Element_Sequential', props=character_talk.sequence(False), children=[
            *(checkpoint(i) for i in range(ADULT_LOOP_POINTS, walk_home)), arrived, idle(WAIT)])
        opening = node('Element_Sequential', props=character_talk.sequence(False), children=[
            *(checkpoint(i) for i in range(walk_home, pickup)), circuit])
        clock = node('UserDefined', 'QueryWorldGetCurrentTime', outputs={'Int': [
            {'Name': 'Hour', 'Is Output': True}, {'Name': 'Minute', 'Is Output': False}]})

        def at_hour(hour):
            check = node('UserDefined', 'QueryMathEqualS32', queries=[clock],
                         inputs={'Int': [inp('S32', hour), inp('S32Base', 0, clock)]},
                         outputs={'Bool': [{'Name': 'Bool', 'Is Output': True}]})
            nodes[check]['Plugs']['Int'] = [{'Node Index': clock, 'Name': 'S32Base'}]
            return check

        in_event = node('UserDefined', 'QueryEventMemberIsEventMemver',
                        outputs={'Bool': [{'Name': 'IsEventMember', 'Is Output': True}]})
        daily = select(at_hour(20), closing, select(at_hour(10), opening, circuit))
        movement = select(in_event, idle(WAIT), daily)
    else:
        # A looping idle can outlive the pause timer.
        motion = node('Element_Sequential', props=looping, children=[
            child for i in range(3) for child in (stage([velocity(), animate(WAIT)], timer(PAUSE_FRAMES)),
                                                  *travel(i))])
        in_event = node('UserDefined', 'QueryEventMemberIsEventMemver',
                        outputs={'Bool': [{'Name': 'IsEventMember', 'Is Output': True}]})
        stopped = node('Element_Simultaneous', children=(velocity(), animate(WAIT, busy=True)),
                       props={'Int': [value('EndPolicy', 0), value('ResultPolicy', 0)]})
        movement = select(in_event, stopped, motion)
    nodes[root]['Flags'] = ['Is Root Node']
    nodes[root]['Plugs']['Child'] = [{'Node Index': movement, 'Name': ''}]
    data = {'Version': 0x408, 'Filename': root_name + '.root', 'Category': 'AI',
            'Blackboard ID': 0, 'Parent Blackboard ID': 0,
            'Commands': [{'Name': 'Root', 'GUID': str(uuid.uuid5(uuid.NAMESPACE_URL, f'{root_name}/root')),
                          'Root Node Index': root}],
            'Nodes': nodes, 'Blackboard': {'F32': []}, 'Expressions': {}, 'Replacement Table': [], 'Modules': [],
            'Unknown Section 0x58': {}, 'Has Section 0x6C': True}
    return character_talk.add_interaction(data, actor)


def render(waypoints, speed):
    if len(waypoints) != 3 or not 0. < speed <= 1.5 or not all(math.isfinite(v) for p in waypoints for v in p):
        raise ValueError('Patrol needs three waypoints and a walking speed up to 1.5 m/s')
    values = {SPEED_SLOT: (speed, 3)}
    for i, (start, end) in enumerate(zip(waypoints, waypoints[1:] + waypoints[:1])):
        dx, dz = end[0] - start[0], end[2] - start[2]
        length = math.hypot(dx, dz)
        if end[1] != start[1] or length < .5:
            raise ValueError('Patrol legs must be level and at least half a metre long')
        values.update({slot: (v, 1) for slot, v in zip(TARGET_SLOTS[i], (end[0], end[2]))})
    return patch_template(TEMPLATE, TEMPLATE_SHA256, values)


def render_adult(waypoints, home_route, speed):
    if len(waypoints) != ADULT_LOOP_POINTS or len(home_route) != ADULT_HOME_POINTS or not 0. < speed <= 1.5:
        raise ValueError('Expected six circuit points and five points to the right house')
    destinations = [*waypoints[1:], waypoints[0], *home_route, *reversed(home_route[:-1]), waypoints[0]]
    values = {SPEED_SLOT: (speed, len(destinations))}
    for i, position in enumerate(destinations):
        values.update({slot: (coordinate, 1) for slot, coordinate in zip(terrace_slots(i), position, strict=True)})
    return patch_template(ADULT_TEMPLATE, ADULT_SHA256, values)


def patch_template(template, digest, values):
    data = template.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('Unexpected bowling patrol AI template')
    patched = bytearray(data)
    for marker, (value, count) in values.items():
        needle = struct.pack('<f', marker)
        offsets = [i for i in range(0, len(data) - 3, 4) if data[i:i + 4] == needle]
        if len(offsets) != count:
            raise ValueError(f'Unexpected number of template constants for {marker}')
        for offset in offsets:
            struct.pack_into('<f', patched, offset, value)
    return bytes(patched)


def render_terrace(template, waypoints, start, night, morning, evening_speed):
    """Fit both directions of the walk to the terrace and bridge."""
    patched = bytearray(template)

    def replace(kind, marker, value, count=1):
        needle = struct.pack('<' + kind, marker)
        offsets = [i for i in range(0, len(template) - 3, 4) if template[i:i + 4] == needle]
        if len(offsets) != count:
            raise ValueError(f'Unexpected terrace route template marker {marker}')
        for offset in offsets:
            struct.pack_into('<' + kind, patched, offset, value)

    destinations = [*waypoints[1:], *reversed(waypoints[:-1])]
    for index, target in enumerate(destinations):
        for marker, value in zip(terrace_slots(index), target, strict=True):
            replace('f', marker, value)
    legs = len(waypoints) - 1
    replace('f', SPEED_SLOT, 1.35, legs)
    replace('f', RUN_SPEED_SLOT, evening_speed, legs)
    replace('i', WALKS_AT, start[0], 2)
    replace('i', WALK_MINUTE, start[1])
    for marker, hour in ((NIGHT, night), (RETURNS_AT, morning)):
        replace('i', marker, hour)
    return bytes(patched)


if __name__ == '__main__':
    import ainb
    for adult, path in ((False, TEMPLATE), (True, ADULT_TEMPLATE)):
        source = graph(adult=adult)
        data = ainb.AINB.from_dict(source).to_binary()
        assert len(ainb.AINB.from_binary(data).nodes) == len(source['Nodes'])
        path.write_bytes(data)
        print(path.name, hashlib.sha256(data).hexdigest())
