"""Private Koume and Kotake actors for the Shadow Temple ferry ride."""
import json
import math
from pathlib import Path
import struct

import character_talk as talk
import fortress_visit as graphs
import pedestal_quest as quest
import volvagia

SPEECH = 'HousingEncounter_FerryWitchesArrival'
EVENT = talk.event_name(SPEECH)
PAGES = (
    'This is not fun anymore, Koume.\nAs cozy as it is here, we have\nduties elsewhere.',
    'And you, child, remember our\nnames, so we can visit you in\nyour nightmares! Hohohohoho!',
)
INTRO = 'HousingEncounter_FerryWitchesIntro'
INTRO_EVENT = talk.event_name(INTRO)
INTRO_PAGES = (
    'Look at that, Kotake! You wanted\nto collect bones and despair in\nthis place, but instead we found\nsomething even nicer.',
    'Something tender.',
    'Fresh meat. Hehehehehe!',
)
EVENT_DONOR = 'Dm_SY_BancChangeGo'
INTRO_EVENT_DONOR = EVENT_DONOR
INTRO_FLAG = 'HousingEncounter_FerryWitchesIntro'
REVEAL_FRAMES = 100.
LEAVE_FLAG = 'HousingEncounter_FerryWitchesLeave'
HULL_X = 'HousingEncounter_FerryHullX'
LEAVE_FRAMES = 60.
SHIP_ACTOR = 'Obj_ShadowTemple_PaddleShip_A_01'
SHIP_PACK = f'Pack/Actor/{SHIP_ACTOR}.pack.zs'
SHIP_BODY_CONTROLLER = 'BodyDisableCGOForNavMesh'
STERN_BARRIER = 'FerrySternBarrier'
WALL_DONOR = 'FldObj_AirWall_All'
WALL_SHAPE = f'Phive/ShapeParam/{WALL_DONOR}_Body_0.phive__ShapeParam.bgyml'
KOTAKE = 'Enemy_DungeonBoss_Kotake'
KOUME = 'Enemy_DungeonBoss_Koume'
WITCHES = (
    (KOUME, 'HousingEncounter_FerryKoume', 9701282887062769813, 1),
    (KOTAKE, 'HousingEncounter_FerryKotake', 5726548152459125545, -1),
)
STOCK_BRAIN = KOTAKE + '.brain.root'
STOCK_ACTION = KOTAKE + '.action.root'
STOCK_FOLLOW = KOTAKE + '.utility.postsensor.root'
BSA_DONOR = f'Component/BSAParam/{KOTAKE}.game__component__BSAParam.bgyml'


def flank_offset(layout, course, side):
    stagger = side * layout['flank_stagger_m']
    if side > 0:
        stagger += layout['koume_lead_m']
    return (math.copysign(1., course) * stagger,
            layout['height_above_ship_m'], side * layout['flank_distance_m'])


def add_stern_barrier(ship_files, raw, resource, api, center, size):
    byml, fmt = api.byml, api.fmt
    controller_path = fmt.controller_path(SHIP_ACTOR)
    unit_path = (f'Phive/RigidBodyControllerEntityParam/{SHIP_ACTOR}_Physical'
                 '.phive__RigidBodyControllerEntityParam.bgyml')
    body_path = f'Phive/RigidBodyEntityParam/{SHIP_ACTOR}_{STERN_BARRIER}.phive__RigidBodyEntityParam.bgyml'
    shape_path = f'Phive/ShapeParam/{SHIP_ACTOR}__{STERN_BARRIER}.phive__ShapeParam.bgyml'
    controller = byml.loads(ship_files[controller_path])
    units = byml.loads(ship_files[unit_path])
    physical, = [unit for unit in units['RigidBodyControllerUnitAry'] if unit['Name'] == 'Physical']
    units['RigidBodyControllerUnitAry'].append(dict(
        physical, Name=STERN_BARRIER, ShapeName=STERN_BARRIER, IsAddToWorldOnReset=False,
        IsTrackingActor=True, IsSkipTrackingWhenNoHit=False,
    ))
    for key, path in (('RigidBodyEntityNamePathAry', body_path), ('ShapeNamePathAry', shape_path)):
        controller[key].append({'Name': STERN_BARRIER, 'FilePath': fmt.work(path)})
    donor_body, = [ref['FilePath'] for ref in controller['RigidBodyEntityNamePathAry'] if ref['Name'] == 'Physical']
    native_body = byml.loads(ship_files[donor_body.removeprefix('Work/').removesuffix('.gyml') + '.bgyml'])
    body = dict(native_body, ShapeName=STERN_BARRIER, SubLayerEntity='AirWall')

    donor = api.zstool.Sarc(raw(f'Pack/Actor/{WALL_DONOR}.pack.zs'))
    shape = byml.loads(donor.read(WALL_SHAPE))
    half = [length / 2 for length in size]
    lower = [coord - radius for coord, radius in zip(center, half, strict=True)]
    upper = [coord + radius for coord, radius in zip(center, half, strict=True)]
    x, y, z = size
    shape['AutoCalc'].update(Min=fmt.f3(lower), Max=fmt.f3(upper), Center=fmt.f3(center), Volume=x * y * z,
                             Tensor=fmt.f3([(y*y + z*z)/12, (x*x + z*z)/12, (x*x + y*y)/12]))
    shape['Box'][0].update(OffsetTranslation=fmt.f3(center), HalfExtents=fmt.f3(half))
    shape['Box'][0]['MaterialPresets'].append('Unridable')
    for path, data in ((controller_path, controller), (unit_path, units), (body_path, body), (shape_path, shape)):
        binary = byml.dumps(data)
        resource.need(path, len(binary) + max(resource.get(path) - len(ship_files.get(path, b'')), 8192))
        ship_files[path] = binary
    return {'actor': SHIP_ACTOR, 'body': STERN_BARRIER, 'shape': shape_path, 'local_min': lower, 'local_max': upper,
            'source_actor': WALL_DONOR, 'source_shape': WALL_SHAPE, 'source_hash': 13978786736786410404,
            'source_scene': 'Banc/WaterTemple/WaterTemple_Static.bcett.byml.zs'}


def packs(files, raw, resource, tables, api, center, size):
    from encounters import clone_pack

    stock_ship = raw(SHIP_PACK)
    sarc = api.zstool.Sarc(stock_ship)
    ship_files = {path: sarc.read(path) for path in sarc.names()}
    ship_ai = f'AI/{SHIP_ACTOR}.root.ainb'
    ship_files[ship_ai] = (talk.ASSETS / f'{SHIP_ACTOR}.root.ainb').read_bytes()
    barrier = add_stern_barrier(ship_files, raw, resource, api, center, size)
    files[SHIP_PACK] = api.zsmod.sarc_pack(ship_files, like=stock_ship)
    resource.need(ship_ai, len(ship_files[ship_ai]) + 8192)
    resource.need(SHIP_PACK, resource.get(SHIP_PACK) + len(files[SHIP_PACK]) - len(stock_ship))

    for stock, actor, *_ in WITCHES:
        def edit(source, components, param, private):
            def bsa(settings):
                # Use the native Wait verb, with a private continuous flight
                # action. Spirit Temple boss messages and cutscenes stay there.
                for field, suffix, donor in (('BrainAinPath', '.brain.root', STOCK_BRAIN),
                                             ('ActionSlotMainAin', '.action.root', STOCK_ACTION),
                                             ('PostSensorUtilityAinPath', '.utility.postsensor.root', STOCK_FOLLOW)):
                    path = private(f'AI/{source}{suffix}.ainb',
                                   lambda _: (talk.ASSETS / f'{actor}{suffix}.ainb').read_bytes(),
                                   donor=f'AI/{donor}.ainb')
                    settings[field] = 'Work/AI/Root/Enemy/' + Path(path).stem + '.ain'
                settings['UtilityAinPath'] = ''

            components['BSARef'] = '?' + param(BSA_DONOR.replace(KOTAKE, source), bsa, donor=BSA_DONOR)
            components.update(BattlePresentationRef='', AttentionSenderRef='')

        path, data = clone_pack(stock, resource, tables, raw, api, edit, name=actor)
        files[path] = data
    return barrier


def compile_assets(romfs, destination, departure_flag):
    from ainb import AINB
    from evfl.common import ActorIdentifier
    from build_row import byml, zsmod, zstool
    import ferry_bubbles

    stock = romfs / 'Pack'
    dicts = zsmod.dicts_by_id(stock / 'ZsDic.pack.zs')

    def pack(actor):
        return zstool.Sarc(zsmod.unzs((stock / 'Actor' / f'{actor}.pack.zs').read_bytes(), dicts)[0])

    def ai(sarc, stem):
        return AINB.from_binary(sarc.read(f'AI/{stem}.ainb')).as_dict()

    def loose(stem):
        return AINB.from_binary((romfs / 'AI' / f'{stem}.ainb').read_bytes()).as_dict()['Nodes']

    def save(graph):
        binary = AINB.from_dict(graph).to_binary()
        if AINB.from_binary(binary).as_dict()['Nodes'] != graph['Nodes']:
            raise ValueError(f'{graph["Filename"]} failed its round-trip check')
        (destination / f'{graph["Filename"]}.ainb').write_bytes(binary)

    kotake = pack(KOTAKE)
    native_brain = ai(kotake, STOCK_BRAIN)
    brain_nodes = native_brain['Nodes']
    ranged = ai(kotake, 'Kotake.action.rangedattack.module')['Nodes']
    warp = ai(kotake, 'Kotake.action.warp.module')['Nodes']
    schedule = loose('AIScheduleFlyMoveToDefault.actionseq.root')
    animation = loose('DungeonBossVolvagia.action.flymove.module')
    generic = loose('MiniGameNpcCommon.event.root')
    force_position = ai(pack('Enemy_Anubis'), 'Enemy_Anubis.root')['Nodes'][59]
    floats = ai(pack('ChallengeSystemActor'), 'ChallangeSystemActor.event.root')['Nodes']
    manager = ai(pack('Enemy_KotakeKoumeBattleManager'), 'Enemy_KotakeKoumeBattleManager.root')
    ship = ai(pack(SHIP_ACTOR), SHIP_ACTOR + '.root')
    rock = ai(pack(volvagia.STOCK), volvagia.FLY_DONOR)['Nodes']
    config = json.loads((Path(__file__).resolve().parents[1] / 'row.json').read_text())['shadow_ferry']
    layout = config['witches']
    map_path = romfs / f'Banc/{quest.SHADOW}/{quest.SHADOW}_Static.bcett.byml.zs'
    scene = byml.loads(zsmod.unzs(map_path.read_bytes(), dicts)[0])
    hull, = [a for a in scene['Actors'] if a['Gyaml'] == SHIP_ACTOR]
    rail, = [r for r in scene['Rails'] if r['Hash'] == hull['Rails'][0]['Dst']]
    start, end = (p['Translate'] for p in rail['Points'])
    direction = end[0] - start[0]
    landing_direction = (math.copysign(1., direction), 0., 0.)
    ship_nodes = ship['Nodes'][:]
    sailing, rail_x = publish_ship_x(ship, ship_nodes, departure_flag, schedule[5], animation[23], floats[37],
                                    schedule[16], brain_nodes[10])
    waves = ferry_bubbles.route_waves(start[0], end[0], hull['Dynamic']['Actor_RailLiftMoveSpeed'])
    native_beam = ai(pack('Twinrova_Bullet_FireBeam'), 'Twinrova_Bullet_FireBeam.root')['Nodes']
    ferry_bubbles.compile_cadence(ship, sailing, rail_x, waves, brain_nodes[10], animation[1],
                                  native_beam[7], schedule[16], generic[128])
    deck, = [a['Translate'] for a in scene['Actors'] if a['Gyaml'] == SHIP_ACTOR + '_Attention']
    red_layout = config['bubble_waves']['Red']
    deck_offset = (deck[0] - start[0] + landing_direction[0] * red_layout['target_lead_m'],
                   deck[1] - start[1] + red_layout['target_height_m'], 0.)
    red = pack(ferry_bubbles.STOCK_RED)
    global_ai = zstool.Sarc(zsmod.unzs((stock / 'AI.Global.Product.111.pack.zs').read_bytes(), dicts)[0])
    for graph in ferry_bubbles.red_graphs(lambda path: AINB.from_binary(red.read(path)).as_dict(),
                                         lambda path: AINB.from_binary(global_ai.read(path)).as_dict(),
                                         start, deck_offset, floats[48], generic[227], schedule[46]):
        save(graph)
    castle = 'Dm_Land_CrumblingGanonCastle_A_01'
    wall_switch = ai(pack(castle), castle + '.root')['Nodes']
    compile_wall_switch(ship, sailing, brain_nodes[10], wall_switch[42], wall_switch[28], wall_switch[29])
    flanks = [flank_offset(layout, direction, side) for _, _, _, side in WITCHES]
    save(ship)
    for (_, actor, _, _), flank in zip(WITCHES, flanks, strict=True):
        brain = talk.graph(actor + '.brain.root.ainb', 'Root')
        brain['Nodes'].clear()
        wait = graphs.add_node(brain, brain_nodes[6])
        wait['Flags'] = ['Is Root Node']
        save(brain)
        save(follow_graph(actor, start, flank, floats[48], generic[227], schedule[46], force_position))
        save(flight_graph(actor, departure_flag, landing_direction,
                          brain_nodes, ranged, warp, schedule, animation, generic[233],
                          manager, ship_nodes, rock))

    def system_text(chart, *, farewell=False):
        speaker, = chart.actors
        speaker.identifier = ActorIdentifier('SystemTextNPC')
        del speaker.params.data['ExceptionalBindType']
        if farewell:
            from evfl.util import make_index
            import outfit_state
            from waystone_travel import EventGraph

            graph = EventGraph(chart)
            entry, = chart.entry_points
            link = graph.switch('CheckLinkOutfit', 'GameDataActor', 'EventQueryIsGameDataBool',
                                {1: entry.main_event.v}, {'GameDataName': outfit_state.ACTIVE, 'Index': -1})
            child = graph.switch('CheckChildLink', 'Player_Event', 'EventQueryPlayerIsChild', {0: link})
            entry.main_event = make_index(child)

    for actor, pages in ((INTRO, INTRO_PAGES), (SPEECH, PAGES)):
        binary = talk.flowchart(actor, talk.message_file(actor), talk.pages_table(pages),
                                configure=lambda chart: system_text(chart, farewell=actor == SPEECH))
        (destination / Path(talk.flow_path(actor)).name).write_bytes(binary)
    return waves


def add_query_node(graph, template, name):
    if template['Name'] != name:
        raise ValueError(f'Unexpected ferry witch AI donor for {name}')
    node = graphs.add_node(graph, template)
    node.update(Queries=[], Plugs={}, Flags=[flag for flag in node['Flags'] if flag != 'Is Root Node'])
    return node


def bind_query(node, name, source, port=0):
    volvagia.replace_input(node, name, source=source['Node Index'], port=port)
    kind = next(kind for kind, slots in node['Parameters']['Inputs'].items()
                if any(slot['Name'] == name for slot in slots))
    output = source['Parameters']['Outputs'][kind][port]
    output['Is Output'] = True
    if node['Node Type'] == 'Element_BoolSelector':
        node['Plugs']['Generic'][-1].update({'Unknown 1': 0, 'Unknown 2': 0})
    else:
        node['Plugs']['Generic'].pop()
        if not node['Plugs']['Generic']:
            del node['Plugs']['Generic']
        source['Plugs'].setdefault('Generic', []).append({'Node Index': node['Node Index'], 'Name': output['Name']})


def compile_wall_switch(graph, sailing, selector, find_body, add_body, remove_body):
    body = add_query_node(graph, find_body, 'QueryPhysicsGetRigidBodyByControllerAndBodyName')
    volvagia.replace_input(body, 'ControllerName', value=SHIP_BODY_CONTROLLER)
    volvagia.replace_input(body, 'RigidBodyName', value=STERN_BARRIER)
    enable = add_query_node(graph, add_body, 'OneShotPhysicsRigidBodyRequestAddToWorldByInput')
    disable = add_query_node(graph, remove_body, 'OneShotPhysicsRigidBodyRequestRemoveFromWorldByInput')
    for action in (enable, disable):
        bind_query(action, 'RigidBody', body)
    gate = add_query_node(graph, selector, '')
    bind_query(gate, 'Input', sailing)
    gate['Plugs']['Child'] = [{'Name': name, 'Node Index': node['Node Index']}
                             for name, node in (('True', enable), ('False', disable))]
    graph['Nodes'][0]['Plugs']['Child'].append({'Name': '', 'Node Index': gate['Node Index']})


def publish_ship_x(graph, nodes, departure_flag, position, elements, store, conjunction, selector):
    """Publish the rail position while sailing and hold it as the ferry sinks."""
    position = add_query_node(graph, position, 'QueryActorGetPosition')
    elements = add_query_node(graph, elements, 'QueryMathVector3fGetElements')
    bind_query(elements, 'Vector', position)
    store = add_query_node(graph, store, 'OneShotSetNonStructGameDataFloat')
    store['Properties']['Bool'][0]['Default Value'] = True
    volvagia.replace_input(store, 'GameDataFullName', value=HULL_X)
    bind_query(store, 'Value', elements)
    child = add_query_node(graph, nodes[11], 'QueryGetNonStructGameDataBool')
    volvagia.replace_input(child, 'GameDataFullName', value=quest.CHILD)
    departure = add_query_node(graph, nodes[11], 'QueryGetNonStructGameDataBool')
    volvagia.replace_input(departure, 'GameDataFullName', value=departure_flag)
    sailing = add_query_node(graph, conjunction, 'QueryLogicalConjunction')
    bind_query(sailing, 'ValueA', child)
    bind_query(sailing, 'ValueB', departure)
    gate = add_query_node(graph, selector, '')
    bind_query(gate, 'Input', sailing)
    noop = add_query_node(graph, nodes[2], 'ExecuteGenericDummyAction')
    gate['Plugs']['Child'] = [{'Name': label, 'Node Index': node['Node Index']}
                             for label, node in (('True', store), ('False', noop))]
    nodes[0]['Plugs']['Child'].append({'Name': '', 'Node Index': gate['Node Index']})
    return sailing, elements


def follow_graph(actor, rail_start, offset, load, make_vector, add_vector, force_position):
    """Hold a fixed flank position off the hull during the post-sensor update."""
    path = actor + '.utility.postsensor.root.ainb'
    graph = talk.graph(path, 'Root')
    graph['Nodes'] = [talk.node(path, 0, 'Element_Sequential', props=talk.sequence(True), children=(1,))]
    move = add_query_node(graph, force_position, 'ExecuteActorForceSetPos')

    hull = hull_position(graph, rail_start, load, make_vector)
    flank = offset_position(graph, hull, offset, add_vector)
    bind_query(move, 'Destination', flank)
    return graph


def f32(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def hull_position(graph, rail_start, load, make_vector):
    live_x = add_query_node(graph, load, 'QueryGetNonStructGameDataFloat')
    volvagia.replace_input(live_x, 'GameDataFullName', value=HULL_X)
    hull = add_query_node(graph, make_vector, 'QueryMathMakeVector3fFromXYZ')
    bind_query(hull, 'X', live_x)
    for axis, coord in zip(('Y', 'Z'), rail_start[1:], strict=True):
        volvagia.replace_input(hull, axis, value=f32(coord))
    return hull


def offset_position(graph, hull, offset, add_vector):
    position = add_query_node(graph, add_vector, 'QueryMathAddVector3f')
    bind_query(position, 'InputA', hull)
    volvagia.replace_input(position, 'InputB', value=tuple(map(f32, offset)))
    return position


def flight_graph(actor, departure_flag, landing_direction, brain, ranged, warp, schedule,
                 animation, face_donor, manager, ship, rock):
    filename = actor + '.action.root'
    graph = talk.graph(filename + '.ainb', 'Wait')
    graph['Nodes'].clear()

    def add(template, name):
        return add_query_node(graph, template, name)

    def props(node, **values):
        for slots in node['Properties'].values():
            for slot in slots:
                if slot['Name'] in values:
                    slot['Default Value'] = values.pop(slot['Name'])
        if values:
            raise ValueError(f'Unknown {node["Name"]} properties {values}')
        return node

    def make(kind, name, inputs=None, properties=None):
        index = len(graph['Nodes'])
        node = talk.node(filename, index, kind, name, inputs=inputs, props=properties)
        graph['Nodes'].append(node)
        return node

    bind = bind_query

    def children(node, *steps):
        volvagia.children(node, *(step['Node Index'] for step in steps))
        return node

    def both(*steps):
        node = add(brain[13], '')
        return children(node, *steps)

    def branches(node, **steps):
        node['Plugs']['Child'] = [{'Name': name, 'Node Index': step['Node Index']} for name, step in steps.items()]
        return node

    def timer(frames):
        return props(add(rock[105], 'ExecuteGenericCounter'), BaseFrameTime=float(frames))

    def play(command, *, wait=False):
        return props(add(animation[2], 'ExecuteASPlay'), ASCommand=command, PlayRate=1.,
                     BusyUntilFinished=wait)

    root = add(brain[0], '')
    root['Flags'] = ['Is Root Node']
    invincible = make('UserDefined', 'OneShotLifeSetInvincible',
                      {'Bool': [talk.input_value('Bool', True)]},
                      {'Bool': [talk.prop('ExecuteEveryFrame', False)]})
    gravity = make('UserDefined', 'OneShotPhysicsCctSetGravityScale',
                   {'Float': [talk.input_value('GravityScale', 0.)]},
                   {'Bool': [talk.prop('ExecuteEveryFrame', False)]})
    fade_in = add(warp[1], 'OneShotStartModelAlphaFadeIn')
    volvagia.replace_input(fade_in, 'FadeFrame', value=24)

    idle = add(brain[5], 'ExecuteGenericDummyAction')

    perception = add(manager['Nodes'][1], 'EnemyCommmon.PerceptionTargetSearchAndSet.module')
    branches(perception, TargetFound=idle, TargetNotFound=idle)
    graph['Modules'] = [m for m in manager['Modules'] if m['Path'] == perception['Name'] + '.ainb']
    target = add(brain[9], 'QueryTargetGetTargetInfoActor')
    target['Parameters']['Outputs']['Bool'][2]['Is Output'] = True
    target['Parameters']['Outputs']['Vector3F'][0]['Is Output'] = True
    position = add(schedule[5], 'QueryActorGetPosition')
    direction = add(animation[8], 'QueryMathCalcDirAndDistToTarget')
    bind(direction, 'StartPosition', position)
    bind(direction, 'TargetPosition', target, 0)
    face = add(face_donor, 'ExecutePhysicsSetForwardDir')
    bind(face, 'Vector', direction)
    # Stock beam emitters track broom bones. Aim those at Link's height
    # independently of the witch's horizontal body facing.
    broom_aim = add(ranged[37], 'ExecuteLookIKActivateAndSetLookTarget')
    center_aim = add(ranged[103], 'ExecuteLookIKActivateAndSetLookTarget')
    bind(broom_aim, 'LookPos', target)
    bind(center_aim, 'LookPos', target)
    look = add(brain[10], '')
    bind(look, 'Input', target, 2)
    branches(look, **{'True': both(face, broom_aim, center_aim), 'False': idle})

    def flag(name):
        node = add(ship[11], 'QueryGetNonStructGameDataBool')
        volvagia.replace_input(node, 'GameDataFullName', value=name)
        return node

    face_landing = add(face_donor, 'ExecutePhysicsSetForwardDir')
    volvagia.replace_input(face_landing, 'Vector', value=landing_direction)
    pin_translation = add(ship[25], 'ExecuteAnimeDrivenMoveSetEnableLinearMoveTemp')
    flight = add(brain[10], '')
    bind(flight, 'Input', flag(departure_flag))
    branches(flight, **{'True': both(pin_translation, perception, look, play('Fly')),
                        'False': both(play('Fly'), face_landing)})
    level_of_detail = add(ship[28], 'ExecuteLODHoldDisableCounter')
    fade_out = add(warp[2], 'OneShotStartModelAlphaFadeOut')
    spin_out = both(play('Warp_Lost', wait=True), fade_out, timer(LEAVE_FRAMES))
    activity = add(brain[10], '')
    bind(activity, 'Input', flag(LEAVE_FLAG))
    branches(activity, **{'True': spin_out, 'False': flight})
    branches(root, Enter=both(invincible, gravity, fade_in, play('Warp_Advent', wait=True)),
             Update=both(activity, level_of_detail),
             Leave=idle)
    return graph
