"""Back a mounted pony out of water without the stock rescue fade."""

import struct

from light_temple_echo import Graph


RETREAT_STEP_M = 2.
SHALLOW_M = .30
MAX_RETREAT_M = 64.
SETTLE_FRAMES = 4
ORIGIN = 'PonyWaterOrigin'
HEADING = 'PonyWaterHeading'
RAY = 'QueryPhysicsRayCastDistanceToGroundFromPosition'
WATER_DONOR = 'Kokko.action.interruptdrown.module'
MOTION_DONOR = 'AISchedule.action.ReflectFlyMove.module'
STOCK_RETURN = 'HorseReturnToSafePositionWithEvent.module'


def patch(data, common):
    nodes = data['Nodes']
    command, = data['Commands']
    if (command['Root Node Index'], nodes[0]['Node Type'], nodes[35]['Name']) != (
            0, 'Element_SplitTiming', 'OneShotActorRequestSetMtx'):
        raise ValueError('Unexpected native horse return-to-safe-position graph')

    g = Graph(data, common)

    def option(node, kind, key, value):
        prop, = [p for p in node['Properties'][kind] if p['Name'] == key]
        prop['Default Value'] = value
        return node

    entries = data['Blackboard'].setdefault('Vec3f', [])
    for key in (ORIGIN, HEADING):
        entries.append({'Blackboard Index': len(entries), 'Name': key, 'Notes': '',
                        'Inherit Mode': 'DontInherit', 'Default Value': (0., 0., 0.)})

    def write_vector(key, vector):
        node = g.native('AISchedule.decideRoamTarget.module', 'ExecuteBlackboardSetVec3fToBlackBoard', Vector=vector)
        return option(node, 'String', 'BlackboardKey', key)

    def read_vector(key):
        node = g.native('_LocalModule_8c2f0ee2e805.module', 'QueryBlackboardGetVec3f')
        return option(node, 'String', 'BlackboardKey', key)

    def unit(vector):
        flat = g.native('ActorCommon.QueryMathWhichSideIsTargetOnDotAndCross.module',
                        'QueryXYZVectorToXZVector', Input=vector)
        return g.native(MOTION_DONOR, 'QueryMathNormalizeVector', Vector3f=flat)

    def scale(vector, distance):
        return g.native(MOTION_DONOR, 'QueryMathMulF32AndVector3f', F32=distance, Vector=vector)

    def less(a, b):
        return g.native(WATER_DONOR, 'QueryMathLessF32', F32=a, F32Base=b)

    shallow_value, = struct.unpack('<f', struct.pack('<f', SHALLOW_M))
    position = g.native(MOTION_DONOR, 'QueryActorGetPosition')
    forward = g.native('ActorCommon.QueryMathCalcTargetIsInFront.module', 'QueryActorGetForwardDir')
    velocity = g.native('Enemy_BubbleBase.action.root', 'QueryPhysicsCctGetLinearVelocity')
    travel = unit(velocity)
    direction = g.select(less(.25, travel), write_vector(HEADING, travel), write_vector(HEADING, unit(forward)))
    depth = g.native(WATER_DONOR, 'QueryPhysicsCctGetWaterDepth')
    shallow = less(depth, shallow_value)
    mounted = g.native('Animal_Horse.brain.ridden.module', 'QueryRidableIsRidden')

    origin, heading = read_vector(ORIGIN), read_vector(HEADING)
    facing_shore = scale(heading, -1.)
    rotation = g.native('AISchedule.decideRoamTarget.module', 'QueryMathMakeRotFromForward', Vector=facing_shore)
    height = g.xyz(position)
    resume = g.native('Animal_Horse.CheckChangeToMoveToSafePosition.module', 'OneShotBSABrainVerbSetter')
    option(resume, 'Int', 'BrainVerb', 27)  # Return to the ordinary ridden brain.
    success = g.native('Animal_Horse.action.interruptdrown.module', 'ExecuteGenericSetResultSuccess')
    finish = g.select(mounted, g.sequence(resume, success), success)

    def cast(point, water=False):
        return g.native(WATER_DONOR, RAY, Position=point, IsIncludeWater=water, YOffset=3., RayLength=8.)

    def warp(landed):
        matrix = g.native(STOCK_RETURN, 'QueryMathVec3fMat33fToMtx34f', Translation=landed, Rotation=rotation)
        return g.native(STOCK_RETURN, 'OneShotActorRequestSetMtx', Mat34F=matrix)

    def step(distance, following):
        sample = g.xyz(g.look_at(origin, scale(heading, -distance)))
        point = g.native('Animal_Cucco.action.Stop.module', 'QueryMathMakeVector3fFromXYZ',
                         X=(sample, 0), Y=(height, 1), Z=(sample, 2))
        ground = cast(point)
        # Only the ground is needed to move. A wet spot is allowed, and its
        # live CCT depth is sampled after the warp has had time to settle.
        move = g.sequence(warp((ground, 1)), g.wait_frames(SETTLE_FRAMES),
                          g.select(shallow, finish, following, hold=True))
        return g.select(ground, move, following, output=1, hold=True)

    # Do not let an exhausted search use the stock unchecked wet landing.
    # The game's recorded landing is a fallback only if a fresh probe finds
    # less than 30 cm there; otherwise leave the rider visible and in control.
    last_landing = g.native(STOCK_RETURN, 'QueryRidableGetLastLandingMtx')
    floor, surface = cast(last_landing), cast(last_landing, water=True)
    estimated_depth = g.native('ActorCommon.QueryMathWhichSideIsTargetOn.module', 'QueryMathSubF32',
                               InputA=(surface, 1), InputB=(floor, 1))
    last_ok = g.select(less(estimated_depth, shallow_value), g.sequence(warp((floor, 1)), finish), finish)
    exhausted = g.select(floor, g.select(surface, last_ok, finish, output=1), finish, output=1)

    # Bound unloaded terrain and cliffs without starting the hidden stock
    # search. The offsets are absolute from the entry position so each probe
    # is 2 m farther back even if a ground hit or move is rejected.
    next_step = exhausted
    for count in reversed(range(1, int(MAX_RETREAT_M / RETREAT_STEP_M) + 1)):
        next_step = step(count * RETREAT_STEP_M, next_step)
    retreat = g.sequence(write_vector(ORIGIN, position), direction, next_step)
    native = nodes[0]
    root = g.select(mounted, g.select(shallow, native, retreat, hold=True), native, hold=True)
    native['Flags'].remove('Is Root Node')
    root['Flags'].append('Is Root Node')
    command['Root Node Index'] = root['Node Index']
