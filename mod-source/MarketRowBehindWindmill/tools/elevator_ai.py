"""Private, rider-triggered kinematic lift AI; no global AI pack is modified.

The checked-in AINB template is compiled from graph() with ainb 0.2.17.
Unique float constants are patched by the ordinary ROMFS builder.
Recompile with: python3 elevator_ai.py --compile (requires the ainb package).
"""
import hashlib
import math
import struct
import uuid
from pathlib import Path

TEMPLATE = Path(__file__).with_name('assets') / 'ElevatorRide.root.ainb'
SLOTS = {'bottom': 20202.0, 'top': 40404.0, 'speed': 50505.0, 'negative_speed': -50505.0}
SLOTS.update(dict(zip(('call_bottom_x', 'call_bottom_y', 'call_bottom_z', 'call_top_x', 'call_top_y', 'call_top_z', 'radius'),
                      (60606.0, 70707.0, 80808.0, 90909.0, 110110.0, 120120.0, 130130.0))))
# Filled by --compile; checked before patching so offsets cannot drift silently.
TEMPLATE_SHA256 = 'afc9113e5d036c2d7847d3a8a7a2b1aedb7cef70f081b82d2a3f6e77b883e890'


def graph(*, cycle_pause_frames=None, cycle_axis='Y', cycle_body='Body', one_way_flag=None):
    """Build the boarding lift or a platform that cycles along one axis.

    The task/gate simultaneous pattern follows native UpDownLiftMove nodes
    3/5/9. ResultPolicy 1 lets the task's first success child supply its result;
    the outer group remains busy until the separate contact/height gate ends.
    """
    nodes = []
    axis = 'XYZ'.index(cycle_axis)
    rider_lift = cycle_pause_frames is None and one_way_flag is None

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

    def node(kind, name='', inputs=None, outputs=None, props=None, children=(), queries=()):
        index = len(nodes)
        n = {'Node Type': kind, 'Node Index': index, 'Name': name,
             'GUID': str(uuid.uuid5(uuid.NAMESPACE_URL, f'market-row/elevator/{index}/{name}')),
             'Flags': ['Is Query'] if name.startswith('Query') else [],
             'Queries': list(queries), 'Attachments': [], 'Properties': props or {},
             'Parameters': {'Inputs': inputs or {}, 'Outputs': outputs or {}},
             'XLink Actions': [], 'Plugs': {}}
        if children:
            n['Plugs']['Child'] = [{'Node Index': c, 'Name': ''} for c in children]
        nodes.append(n)
        return index

    sim = {'Int': [value('EndPolicy', 0), value('ResultPolicy', 0)]}
    task = {'Int': [value('EndPolicy', 0), value('ResultPolicy', 1)]}
    root = node('Element_Sequential', props={
        'Int': [value(k, 0) for k in ('BusyPolicy', 'NumLoop', 'PlayPolicy', 'ResultPolicy')],
        'Bool': [value(k, k == 'IsLoop' and one_way_flag is None)
                 for k in ('IsDelayJudge', 'IsLoop', 'IsUpdateNextInFrame')]})
    body = node('UserDefined', 'QueryPhysicsGetRigidBodyByControllerAndBodyName',
                inputs={'String': [inp('ControllerName', 'Body'),
                                   inp('RigidBodyName', 'Physical' if rider_lift else cycle_body)]},
                outputs={'Pointer': [
                    {'Name': 'RigidBody', 'Classname': 'phive::RigidBody', 'Is Output': True},
                    {'Name': 'RigidBodyConst', 'Classname': 'const phive::RigidBody', 'Is Output': False},
                    {'Name': 'RigidBodyEntity', 'Classname': 'const phive::RigidBodyEntity', 'Is Output': True},
                    {'Name': 'RigidBodySensor', 'Classname': 'const phive::RigidBodySensor', 'Is Output': False}]},
                props={'Bool': [value('OutputOnlyOnEnter', False)]})
    if rider_lift:
        contact = node('UserDefined', 'QueryPhysicsHasContactWithinCertainAngle',
                       inputs={'Float': [inp('Angle', 25.0)], 'Vector3F': [inp('BaseNormal', [0.0, 1.0, 0.0])],
                               'Pointer': [inp('RigidBodyEntity', None, body, 2, 'const phive::RigidBodyEntity'),
                                           inp('RigidBodySensor', None, classname='const phive::RigidBodySensor')]},
                       outputs={'Bool': [{'Name': 'Bool', 'Is Output': True}],
                                'Vector3F': [{'Name': 'normal', 'Is Output': False}]},
                       props={'Int': [value('CheckLayerHitMaskEntity', 22), value('CheckLayerHitMasksensor', 0),
                                      value('NormalTargetMode', 0)], 'Bool': [value('OutputOnlyOnEnter', False)]},
                       queries=[body])
        clear = node('UserDefined', 'QueryInvertBool', inputs={'Bool': [inp('Bool', False, contact)]},
                     outputs={'Bool': [{'Name': 'Bool', 'Is Output': True}]}, queries=[contact],
                     props={'Bool': [value('OutputOnlyOnEnter', False)]})
        player = node('UserDefined', 'QueryDungeonGetPlayerPos',
                      outputs={'Vector3F': [{'Name': 'Position', 'Is Output': True}, {'Name': 'Speed', 'Is Output': False}],
                               'Pointer': [{'Name': 'Rot', 'Classname': 'const sead::Matrix33f', 'Is Output': False}]},
                      props={'Bool': [value('OutputOnlyOnEnter', False)]})
    position = node('UserDefined', 'QueryPhysicsGetRigidBodyPosition',
                    inputs={'Pointer': [inp('RigidBodyConst', None, body, 1, 'const phive::RigidBody'),
                                        inp('RigidBodyEntity', None, classname='const phive::RigidBodyEntity')]},
                    outputs={'Vector3F': [{'Name': 'LastPosition', 'Is Output': True},
                                         {'Name': 'NextPosition', 'Is Output': False}]}, queries=[body],
                    props={'Bool': [value('OutputOnlyOnEnter', False)]})
    height = node('UserDefined', 'QueryMathVector3fGetElements',
                  inputs={'Vector3F': [inp('Vector', [0.0, 0.0, 0.0], position)]},
                  outputs={'Float': [{'Name': 'f32_' + k, 'Is Output': k == cycle_axis} for k in 'XYZ']},
                  queries=[position], props={'Bool': [value('OutputOnlyOnEnter', False)]})

    def call(level):
        distance = node('UserDefined', 'QueryMathCalcVectorDistance',
                        inputs={'Vector3F': [inp('FromVector', [0.0, 0.0, 0.0], player),
                                            inp('ToVector', [SLOTS[f'call_{level}_{k}'] for k in 'xyz'])]},
                        outputs={'Float': [{'Name': 'F32', 'Is Output': True}]}, queries=[player],
                        props={'Bool': [value('OutputOnlyOnEnter', False), value('IsCalcSquareDistance', False),
                                        value('IsCalcXZDistance', False)]})
        near = node('UserDefined', 'QueryMathLessF32',
                    inputs={'Float': [inp('F32', 0.0, distance), inp('F32Base', SLOTS['radius'])]},
                    outputs={'Bool': [{'Name': 'Bool', 'Is Output': True}]}, queries=[distance],
                    props={'Bool': [value('OutputOnlyOnEnter', False)]})
        return node('UserDefined', 'QueryLogicalDisjunction',
                    inputs={'Bool': [inp('ValueA', False, contact), inp('ValueB', False, near)]},
                    outputs={'Bool': [{'Name': 'Result', 'Is Output': True}]}, queries=[contact, near],
                    props={'Bool': [value('OutputOnlyOnEnter', False)]})

    def gate(source):
        return node('UserDefined', 'ExecuteGenericBoolForceResult',
                    inputs={'Bool': [inp('Bool', False, source)]}, queries=[source],
                    props={'Int': [value('FalseResult', 0), value('TrueResult', 2)]})

    def velocity(speed=0.0, once=False):
        # Set a bounded world velocity, never a catch-up target position. A
        # reused timer's old PercentComplete can no longer launch the rider.
        linear = [0.0] * 3
        linear[axis] = speed
        return node('UserDefined', ('OneShot' if once else 'Execute') + 'PhysicsRigidBodySetVelocityMps',
                    inputs={'Vector3F': [inp('AngularVelocity', [0.0, 0.0, 0.0]),
                                        inp('LinearVelocity', linear)]})

    def stage(motion, finish):
        success = node('UserDefined', 'ExecuteGenericSetResultSuccess')
        action = node('Element_Simultaneous', props=task, children=[success, motion])
        return node('Element_Simultaneous', props=sim, children=[action, finish])

    def travel(up):
        limit = node('UserDefined', 'QueryMathLessOrEqualF32',
                     inputs={'Float': ([inp('F32', SLOTS['top']), inp('F32Base', 0.0, height, axis)] if up else
                                       [inp('F32', 0.0, height, axis), inp('F32Base', SLOTS['bottom'])])},
                     outputs={'Bool': [{'Name': 'Bool', 'Is Output': True}]}, queries=[height],
                     props={'Bool': [value('OutputOnlyOnEnter', False)]})
        move = stage(velocity(SLOTS['speed'] if up else SLOTS['negative_speed']), gate(limit))
        enter, leave = velocity(once=True), velocity(once=True)
        phase = node('Element_SplitTiming')
        nodes[phase]['Plugs']['Child'] = [{'Node Index': i, 'Name': k} for i, k in
                                          ((enter, 'Enter'), (move, 'Update'), (leave, 'Leave'))]
        return phase

    if one_way_flag is not None:
        request = node('UserDefined', 'QueryGetNonStructGameDataBool', inputs={
            'Bool': [dict(inp('IsDirect', False), Flags=['Uses Default', 'Is Output'])],
            'Int': [dict(inp('GameDataIndex', -1), Flags=['Uses Default', 'Is Output'])],
            'String': [inp('GameDataFullName', one_way_flag)],
        }, outputs={'Bool': [{'Name': 'Value', 'Is Output': True}]},
           props={'Bool': [value('DispError', False), value('OutputOnlyOnEnter', False)]})
        steps = (gate(request), travel(False))
    elif rider_lift:
        # Arrival contact must clear before the next boarding trigger is armed.
        # This lets the rider step off instead of immediately reversing the lift.
        arm_bottom = stage(velocity(), gate(clear))
        wait_bottom = stage(velocity(), gate(call('top')))
        rise = travel(True)
        arm_top = stage(velocity(), gate(clear))
        wait_top = stage(velocity(), gate(call('bottom')))
        descend = travel(False)
        steps = (arm_bottom, wait_bottom, rise, arm_top, wait_top, descend)
    else:
        def pause():
            return node('UserDefined', 'ExecuteGenericCounter',
                        props={'Int': [value('ResultBeforeFinish', 0), value('ResultOnFinish', 2)],
                               'Float': [value('BaseFrameTime', cycle_pause_frames), value('RandomTimeMax', 0.)]},
                        outputs={'Float': [{'Name': port, 'Is Output': False}
                                           for port in ('ElapsedFrameTime', 'PercentComplete', 'RemainingFrameTime')]})

        steps = (pause(), travel(True), pause(), travel(False))
    nodes[root]['Flags'] = ['Is Root Node']
    nodes[root]['Plugs']['Child'] = [{'Node Index': c, 'Name': ''} for c in steps]
    return {'Version': 0x408, 'Filename': 'MarketRowWindmill_Elevator.root', 'Category': 'AI',
            'Blackboard ID': 0, 'Parent Blackboard ID': 0,
            'Commands': [{'Name': 'Root', 'GUID': str(uuid.uuid5(uuid.NAMESPACE_URL, 'market-row/elevator/root')),
                          'Root Node Index': root}], 'Nodes': nodes,
            # Explicit empty table makes the compiler emit the v0x408 56-byte
            # header, including U32. Its absent-table fallback is only 48 bytes.
            'Blackboard': {'F32': []}, 'Expressions': {}, 'Replacement Table': [], 'Modules': [],
            'Unknown Section 0x58': {}, 'Has Section 0x6C': True}


def render(bottom, top, speed, call_points, radius):
    if (not all(math.isfinite(v) for v in [*bottom, *top, speed, *call_points[0], *call_points[1], radius])
            or bottom[0] != top[0] or bottom[2] != top[2] or top[1] <= bottom[1] or not 0 < speed <= 2
            or radius <= 0 or math.dist(*call_points) <= 2 * radius):
        raise ValueError('Lift needs a vertical route, 0 < speed <= 2 m/s, and separate landing call zones')
    original = TEMPLATE.read_bytes()
    if hashlib.sha256(original).hexdigest() != TEMPLATE_SHA256:
        raise ValueError('Unexpected elevator AI template; recompile and review before use')
    values = {'bottom': bottom[1], 'top': top[1], 'speed': speed, 'negative_speed': -speed}
    values.update({f'call_{level}_{axis}': position[i] for level, position in zip(('bottom', 'top'), call_points)
                   for i, axis in enumerate('xyz')})
    values['radius'] = radius
    return patch_constants(original, graph(), values)


def patch_constants(original, template, values, slots=SLOTS):
    output = bytearray(original)

    def count(value, marker):
        if isinstance(value, dict):
            return sum(count(v, marker) for v in value.values())
        if isinstance(value, list):
            return sum(count(v, marker) for v in value)
        return int(type(value) is float and value == marker)
    for key, replacement in values.items():
        marker = slots[key]
        needle = struct.pack('<f', marker)
        offsets = [i for i in range(0, len(original) - 3, 4) if original[i:i + 4] == needle]
        if len(offsets) != count(template, marker):
            raise ValueError(f'Unexpected template constants for {key}: {offsets}')
        for offset in offsets:
            output[offset:offset + 4] = struct.pack('<f', replacement)
    return bytes(output)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compile', action='store_true', required=True)
    parser.parse_args()
    import ainb
    TEMPLATE.parent.mkdir(exist_ok=True)
    ainb.AINB.from_dict(graph()).save_ainb(str(TEMPLATE.parent), TEMPLATE.name)
    assert len(ainb.AINB.from_file(str(TEMPLATE)).nodes) == len(graph()['Nodes'])
    print('Template SHA256:', hashlib.sha256(TEMPLATE.read_bytes()).hexdigest())
