"""A playable Sacred Realm finale using the Chamber of Sages."""
import math
from pathlib import Path

from encounters import clone_pack
import character_talk as talk
import light_temple_encounters as combat
import light_temple_finale as finale
import light_temple_realm_story as story


AREA = 'LightTemple_SacredRealm'
STOCK = 'SageRoom'
SCORE = 'BGM_Dm_SageRoom_0000'
START = 'LightTempleRealmEntrance'
OPENING_GAZE = 'LightTemple_GanondorfGaze'
OPENING_EYE_HEIGHT = 2.42
ARRIVAL = 'LightTemple_RealmArrival'
MODULE = 'Logic/LightTemple_SacredRealmBattle.logic.module.ainb'
# Keep the two existing saved positions reserved for earlier builds.
BATTLE_STARTED = 'LightTemple_RealmBattleStarted'
BATTLE_DEFEATED = 'LightTemple_RealmPhantomDefeated'
LEGACY_FLAGS = (BATTLE_STARTED, BATTLE_DEFEATED)
BOSS_REVEALED = 'LightTemple_RealmBossRevealed'
FACES_VISIBLE = 'LightTemple_RealmFacesVisible'
FIRST_CLASH = 'LightTemple_RealmFirstClash'
CLASH_SHOWN = 'LightTemple_RealmClashShown'
WOUNDED = 'LightTemple_RealmFirstWound'
WOUND_SHOWN = 'LightTemple_RealmWoundShown'
PHASE_ONE_DONE = 'LightTemple_RealmPhaseOneDone'
FIRST_FALL_SHOWN = 'LightTemple_RealmFirstFallShown'
PHASE_TWO_READY = 'LightTemple_RealmPhaseTwoReady'
PHASE_TWO_DONE = 'LightTemple_RealmPhaseTwoDone'
FINALE_SHOWN = 'LightTemple_RealmFinaleShown'
FINALE_STANDING = 'LightTemple_RealmFinalStandingPose'
FINALE_POSE = 'LightTemple_GanondorfFinalPose'
KNOCKDOWN_POSE = 'LightTemple_GanondorfKnockdownPose'
KNOCKDOWN_POSE_VISIBLE = 'LightTemple_RealmKnockdownPoseVisible'
# Keep the old recovery double's Boolean slot reserved in existing saves.
RECOVERY_POSE_VISIBLE = 'LightTemple_RealmRecoveryPoseVisible'
TRIFORCE_VISIBLE = 'LightTemple_RealmTriforceVisible'
FAIRY_RESCUE = 'LightTemple_RealmFairyRescue'
TELEPORT_DUE = 'LightTemple_RealmTeleportDue'
PURSUING = 'LightTemple_RealmPursuing'
FINAL_WARNING_READY = 'LightTemple_RealmFinalWarningReady'
FINAL_WARNING_SHOWN = 'LightTemple_RealmFinalWarningShown'
FAIRIES_BANISHED = 'LightTemple_RealmFairiesBanished'
FAIRY_BANISH_COUNT = 'LightTemple_RealmFairyBanishCount'
FAIRY = 'LightTemple_RealmFairy'
SPEAKING_FAIRY = 'LightTemple_RealmSpeakingFairy'
FAIRY_SOURCE = 'Obj_Fairy'
OUTER_FAIRIES, INNER_FAIRIES, MIDDLE_FAIRIES = 10, 6, 6
FAIRY_INSTANCES = tuple(f'Fairy{i:02d}' for i in range(1, OUTER_FAIRIES + INNER_FAIRIES + MIDDLE_FAIRIES + 1))
FAIRY_BANISH_ORDER = (*FAIRY_INSTANCES[OUTER_FAIRIES:], *FAIRY_INSTANCES[:OUTER_FAIRIES])
BATTLE_MILESTONES = (
    (FIRST_CLASH, CLASH_SHOWN, CLASH_SHOWN),
    (WOUNDED, WOUND_SHOWN, WOUND_SHOWN),
    (PHASE_ONE_DONE, FIRST_FALL_SHOWN, PHASE_TWO_READY),
    (FINAL_WARNING_READY, FINAL_WARNING_SHOWN, FINAL_WARNING_SHOWN),
    (PHASE_TWO_DONE, FINALE_SHOWN, None),
)
STORY_FLAGS = (BOSS_REVEALED, FACES_VISIBLE, FIRST_CLASH, CLASH_SHOWN, WOUNDED, WOUND_SHOWN,
               PHASE_ONE_DONE, FIRST_FALL_SHOWN, PHASE_TWO_READY, PHASE_TWO_DONE, FINALE_SHOWN,
               combat.phantom.WOUND_LATCH, TRIFORCE_VISIBLE, FAIRY_RESCUE, TELEPORT_DUE,
               FINAL_WARNING_READY, FINAL_WARNING_SHOWN, FINALE_STANDING, PURSUING, FAIRIES_BANISHED)
FLAGS = (*LEGACY_FLAGS, *STORY_FLAGS, KNOCKDOWN_POSE_VISIBLE, RECOVERY_POSE_VISIBLE)
MIRAGES = tuple('LightTemple_RealmMirage' + name for name in ('Sheik', 'Nabooru', 'Ruto', 'Darunia', 'Saria', 'Impa'))
PLATFORM = 'LightTemple_RealmPlatform'
DECK = 'LightTemple_RealmDeckCollision'
EDGE = 'LightTemple_RealmEdgeBarrier'
TRIFORCE = 'LightTemple_RealmTriforce'
TRIFORCE_SCALE = .1575
PACK_ACTORS = (PLATFORM, DECK, EDGE, TRIFORCE, FAIRY, SPEAKING_FAIRY, combat.phantom.STANDING_ACTOR,
               combat.phantom.DIALOGUE_ACTOR,
               combat.phantom.OPENING_VOICE, story.FAIRY_NOTE, *MIRAGES)
FLOWS = (ARRIVAL, *story.MILESTONES, story.REVIVE, story.NAVI_HINT, finale.ESCAPE)
RAURU_PROJECT = 'Dm_SageRoom_0005_Npc_Hylia_MU_Rauru'
RAURU_AS = f'AS/{RAURU_PROJECT}.root.asb'
IDLE = 'Rauru-loopA'
PLATFORM_SOURCE = 'Land_SageRoom_Base_A_01'
PLATFORM_SHAPE = PLATFORM_SOURCE + '__Physical'
PLATFORM_HASH = 4508210412473462298
BACKDROP_HASH = 12013939319111085107
START_HASH = 14751212893459957355
FLOOR_Y = 100.16573333740234
messages = story.messages


def triforce_path(config):
    x, z = config['phantom_xz']
    # Keep the flight path anchored to the strike marks. The ending pose is
    # placed separately to meet the last point of the path.
    return [[x + dx, FLOOR_Y + height, z + dz] for dx, height, dz in
            ((-2.5, .32, .08), (-2.5, 2.38, .08), (-.85, 1.98, .08), (-.22, 2.00, .0))]


def opening_ganondorf(config, link):
    x, z = config['phantom_xz']
    dx, dz = x - link[0], z - link[2]
    distance = math.hypot(dx, dz)
    shift = config['opening_pose_screen_right_m'] / distance
    return [x - shift * dz, link[1] + combat.phantom.FOOT_CLEARANCE, z + shift * dx]


def ending_ganondorf(config):
    x, z = config['phantom_xz']
    # Link faces +X after the blow, so -Z is his left.
    return [x + config['ending_pose_back_m'], FLOOR_Y + combat.phantom.FOOT_CLEARANCE,
            z - config['ending_pose_left_m']]


def fairy_positions(center):
    for index in range(OUTER_FAIRIES):
        angle = math.tau * (index + .5) / OUTER_FAIRIES
        radius = (13.0, 15.0, 17.0)[index % 3]
        height = (2.3, 3.25, 4.4, 5.6)[index % 4]
        yield [center[0] + radius * math.cos(angle), center[1] + height,
               center[2] + radius * math.sin(angle)]
    for index in range(INNER_FAIRIES):
        angle = math.tau * (index + .5) / INNER_FAIRIES
        radius = 8.9
        height = (1.85, 2.6, 3.35)[index % 3]
        yield [center[0] + radius * math.cos(angle), center[1] + height,
               center[2] + radius * math.sin(angle)]
    # The first new fairy appears in the foreground of the speaking fairy's shot.
    near_angle = math.pi / OUTER_FAIRIES
    yield [center[0] + 14.6 * math.cos(near_angle) - 1.28 * math.sin(near_angle), center[1] + 2.95,
           center[2] + 14.6 * math.sin(near_angle) + 1.28 * math.cos(near_angle)]
    for index in range(1, MIDDLE_FAIRIES):
        angle = near_angle + math.tau * index / MIDDLE_FAIRIES
        radius = 11.3
        height = (2.6, 3.45, 4.2)[index % 3]
        yield [center[0] + radius * math.cos(angle), center[1] + height,
               center[2] + radius * math.sin(angle)]


def camera_params(actor, position, target, frames, fovy):
    return {
        'IsWaitEnd': True, 'MoveTime': frames, 'PosVectorSetType': 3, 'AtVectorSetType': 3,
        'Actor1ActorName': actor, 'Actor2ActorName': actor,
        'Actor1InstanceName': '', 'Actor2InstanceName': '',
        'PosVector': position, 'AtVector': target,
        'IsIgnorePosVectorReferenceActorRot': False, 'IsIgnoreAtVectorReferenceActorRot': False,
        'IsPosVectorReferenceActorPosOnce': True, 'IsAtVectorReferenceActorPosOnce': False,
        'TargetFovy': fovy, 'FovySetType': 0, 'CameraCollisionMode': 1,
        'CameraCollisionLookAtActor': 0, 'CameraCollisionLookAtActorOffset': [0., 1., 0.],
        'LookAtDis': -1., 'MoveTotargetPosType': 0, 'MoveToTargetPosCalcMode': 0,
        'MoveTimeLater': 0, 'DelayLater': 0, 'StartAccelerateRate': 0., 'EndRecelerateRate': 0.,
        'IsLinearMove': False, 'LatShiftRange': 0., 'LongShiftRange': 0.,
        'EnableCameraAlpha': True, 'IsEnableRevertFast': False,
    }


def compile_assets(destination, romfs, config):
    from ainb import AINB
    import build_row as api
    import fortress_visit as logic
    from light_temple_puzzle import BOOL_COUNT_DONOR, FOREST_SWITCH, SPIRIT_RELAY, SPIRIT_WALL

    dictionaries = api.zsmod.dicts_by_id(romfs / 'Pack/ZsDic.pack.zs')
    stock = romfs / 'Banc/SageRoom/SageRoom_Dynamic.bcett.byml.zs'
    scene = api.byml.loads(api.zsmod.unzs(stock.read_bytes(), dictionaries)[0])
    link, = [actor['Translate'] for actor in scene['Actors'] if actor['Hash'] == START_HASH]
    static = romfs / 'Banc/SageRoom/SageRoom_Static.bcett.byml.zs'
    scene = api.byml.loads(api.zsmod.unzs(static.read_bytes(), dictionaries)[0])
    platform, = [actor['Translate'] for actor in scene['Actors'] if actor['Hash'] == PLATFORM_HASH]
    story.compile_assets(destination, config, link, (platform[0], link[1], platform[2]))
    talk.compile_assets(finale.ESCAPE, destination, talk.message_file(finale.ESCAPE), ('Unused',),
                        configure=finale.configure_escape)

    def read(path):
        return AINB.from_binary((romfs / path).read_bytes()).as_dict()

    graph = read(SPIRIT_RELAY)
    _, actor, both, *_ = graph['Nodes']
    reader = next(n for n in read(FOREST_SWITCH)['Nodes'] if n['Name'] == 'HoldGameDataGetBoolSimple')
    wall_nodes = read(SPIRIT_WALL)['Nodes']
    request = wall_nodes[2]
    delay = next(node for node in wall_nodes if node['Name'] == 'HoldGeneralDelayBool')
    read_int, compare_int = (read(BOOL_COUNT_DONOR)['Nodes'][i] for i in (15, 16))
    if (read_int['Name'], compare_int['Name']) != ('HoldGameDataGetIntSimple', 'OperateCompareInt'):
        raise ValueError('Unexpected Water Temple integer logic')
    graph.update(Filename=Path(MODULE).stem, Nodes=[], Modules=[], Blackboard={'F32': []})

    def add(template):
        node = logic.add_node(graph, template)
        node['Queries'].clear()
        node['Plugs'].clear()
        for slot in node['Parameters']['Inputs'].get('Bool', ()):
            slot.update({'Node Index': -1, 'Output Index': 0, 'Flags': ['Uses Default']})
        return node

    def flag(name):
        node = add(reader)
        node['Parameters']['Inputs']['Int'][0]['Default Value'] = -1
        node['Parameters']['Inputs']['String'][0]['Default Value'] = name
        return node['Node Index'], 0

    def controller(actor_name, create, delete):
        node = add(actor)
        params = node['Properties']['String']
        next(prop for prop in params if prop['Name'] == 'InstanceName')['Default Value'] = actor_name
        logic.bind_bool(node, 'Logic_Create', create)
        logic.bind_bool(node, 'Logic_Delete', delete)

    def gate(first, second):
        index, _ = logic.bool_gate(graph, both, first, second)
        node = graph['Nodes'][index]
        node['Queries'] = list(dict.fromkeys(node['Queries']))
        ports = node['Parameters']['Outputs']['Bool']
        for port in ports:
            port['Is Output'] = True
        return tuple((index, next(i for i, port in enumerate(ports) if port['Name'] == value))
                     for value in ('True', 'False'))

    revealed = flag(BOSS_REVEALED)
    _, concealed = gate(revealed, revealed)
    battle = flag(BATTLE_STARTED)
    _, waiting = gate(battle, battle)
    fighting, _ = gate(revealed, battle)
    final_pose = flag(FINALE_STANDING)
    _, before_final_pose = gate(final_pose, final_pose)
    active_boss, _ = gate(fighting, before_final_pose)
    posing, hidden_pose = gate(revealed, waiting)
    escape = finale.MapLogic(romfs, MODULE)
    escape.graph = graph
    running = escape.flag(finale.ESCAPING)
    casting = escape.delay(running, finale.ESCAPE_CAST_DELAY)
    active_boss, hidden_boss = escape.gate(active_boss, casting, either=True)
    _, grace = escape.gate(casting, casting)
    final_pose, before_final_pose = gate(final_pose, grace)
    controller(combat.phantom.ACTOR, active_boss, hidden_boss)
    controller(combat.phantom.STANDING_ACTOR, posing, hidden_pose)
    controller(FINALE_POSE, final_pose, before_final_pose)
    showing = flag(KNOCKDOWN_POSE_VISIBLE)
    controller(KNOCKDOWN_POSE, *gate(showing, showing))
    falling = escape.flag(finale.ESCAPE_FALLING)
    exit_open, support = escape.gate(running, falling, either=True)
    for side in range(6):
        controller(f'PlatformEdge{side}', support, exit_open)
    below_deck, _ = escape.gate(running, falling)
    escape.request(finale.ESCAPE, below_deck)
    controller(MIRAGES[0], concealed, revealed)
    faces = flag(FACES_VISIBLE)
    _, gone = gate(faces, faces)
    for mirage in MIRAGES[1:]:
        controller(mirage, faces, gone)
    triforce, hidden = gate(flag(FINALE_SHOWN), flag(TRIFORCE_VISIBLE))
    controller(TRIFORCE, triforce, hidden)
    banishing = flag(FAIRIES_BANISHED)
    banish_count = add(read_int)
    banish_count['Parameters']['Inputs']['String'][0]['Default Value'] = FAIRY_BANISH_COUNT
    count_id = banish_count['Node Index']
    for threshold, fairy in enumerate(FAIRY_BANISH_ORDER):
        compare = add(compare_int)
        actual, threshold_pin = compare['Parameters']['Inputs']['Int']
        actual['Node Index'] = count_id
        threshold_pin['Default Value'] = threshold
        compare['Queries'] = [count_id]
        compare['Plugs']['Int'] = [{'Node Index': count_id, 'Name': 'Int_A'}]
        greater = next(i for i, port in enumerate(compare['Parameters']['Outputs']['Bool'])
                       if port['Name'] == 'A_Bigger')
        compare['Parameters']['Outputs']['Bool'][greater]['Is Output'] = True
        gone, present = gate(banishing, (compare['Node Index'], greater))
        controller(fairy, present, gone)

    def trigger(flow, ready, shown, prerequisite):
        triggered = flag(ready)
        read = flag(shown)
        _, unseen = gate(read, read)
        condition, _ = gate(triggered, unseen)
        if prerequisite:
            condition, _ = gate(condition, flag(prerequisite))
        settle = add(delay)
        settle['Parameters']['Inputs']['Float'][0]['Default Value'] = 14.
        logic.bind_bool(settle, 'Bool', condition)
        settle['Parameters']['Outputs']['Bool'][0]['Is Output'] = True
        node = add(request)
        prop = next(p for p in node['Properties']['String'] if p['Name'] == 'InstanceName')
        prop['Default Value'] = story.request_actor(flow)
        logic.bind_bool(node, 'EventRequestTrigger', (settle['Node Index'], 0))

    prerequisite = BATTLE_STARTED
    for flow, (ready, shown, released) in zip(story.MILESTONES, BATTLE_MILESTONES, strict=True):
        trigger(flow, ready, shown, prerequisite)
        prerequisite = released
    rescue, _ = gate(flag(FAIRY_RESCUE), battle)
    _, final = gate(flag(PHASE_TWO_DONE), flag(PHASE_TWO_DONE))
    rescue, _ = gate(rescue, final)
    revive = add(request)
    prop = next(p for p in revive['Properties']['String'] if p['Name'] == 'InstanceName')
    prop['Default Value'] = story.request_actor(story.REVIVE)
    logic.bind_bool(revive, 'EventRequestTrigger', rescue)

    binary = AINB.from_dict(graph).to_binary()
    if AINB.from_binary(binary).to_binary() != binary:
        raise ValueError('Sacred Realm battle logic failed its round trip')
    (destination / Path(MODULE).name).write_bytes(binary)


def place_fairies(spawn, static, center, maps, tables, resource, raw, api):
    def decorative(_, components, param, private):
        # Keep the native flight BSA. Leave no capture prompt, inventory
        # contents, despawn-on-touch sensor, or player perception.
        for component in ('AttentionSenderRef', 'PouchContentRef', 'SensorHitRef',
                          'PerceptionReceiverRef', 'GameLifeConditionRef', 'DeathRef', 'LifeRef'):
            components[component] = ''

    for actor in (FAIRY, SPEAKING_FAIRY):
        path, data = clone_pack(FAIRY_SOURCE, resource, tables, raw, api, decorative, name=actor)
        maps[path] = data
    fairies = []
    for index, (instance, position) in enumerate(zip(FAIRY_INSTANCES, fairy_positions(center), strict=True)):
        actor = FAIRY if index else SPEAKING_FAIRY
        placement = spawn(static, actor, instance, position)
        static['Actors'][-1]['Name'] = instance
        fairies.append(dict(placement, actor=actor, instance=instance))
    return fairies


def prepare_triforce(maps, tables, resource, raw, api):
    from light_temple import EVENT_NPC, SAGES
    from mansion_garden import RELIEF

    pack, asset = api.static_props.make(TRIFORCE, RELIEF, None, tables, resource, raw, api,
                                         radii={'calc': 32., 'display': 32., 'load': 48.})
    path, data = next(iter(pack.items()))
    archive = api.zstool.Sarc(data)
    files = {name: archive.read(name) for name in archive.names()}
    performer = api.zstool.Sarc(raw(f'Pack/Actor/{SAGES[0][1]}.pack.zs')).read(EVENT_NPC)
    files[EVENT_NPC] = performer
    actor_path = api.fmt.actor_path(TRIFORCE)
    actor = api.byml.loads(files[actor_path])
    actor['Components']['EventPerformerRef'] = '?' + EVENT_NPC
    files[actor_path] = api.byml.dumps(actor)
    maps[path] = api.zsmod.sarc_pack(files)
    resource.need(EVENT_NPC, max(resource.get(EVENT_NPC), len(performer) + 8192))
    resource.need(actor_path, max(resource.get(actor_path), len(files[actor_path]) + 8192))
    resource.need(path, max(resource.get(path), len(maps[path]) + 65536))
    return asset


def prepare_deck(apothem, maps, tables, resource, raw, api):
    from lake_details import make_runtime_actor

    radius = apothem / math.cos(math.pi / 6)
    depth = .7
    hexagon = [(radius * math.cos(math.tau * i / 6 + math.pi / 6),
                radius * math.sin(math.tau * i / 6 + math.pi / 6)) for i in range(6)]
    vertices = [[x, y, z] for y in (-depth, 0.) for x, z in hexagon]
    bounds = {key: [reduce_axis(axis) for axis in zip(*vertices, strict=True)]
              for key, reduce_axis in (('min', min), ('max', max))}
    packs, _, _ = make_runtime_actor(DECK, combat.AIR_WALL, None, tables, resource, raw, api,
                                     {'calc': 50., 'display': 50., 'load': 75.}, slab_bounds=bounds)
    path, binary = next(iter(packs.items()))
    pack = api.zstool.Sarc(binary)
    files = {name: pack.read(name) for name in pack.names()}
    vector = api.fmt.f3
    zero = vector([0.] * 3)
    in_plane = 5. * radius ** 2 / 24.
    across = in_plane + depth ** 2 / 12.
    auto = dict(Axis=zero, Center=vector([0., -depth / 2, 0.]), Min=vector(bounds['min']),
                Max=vector(bounds['max']), Tensor=vector([across, 2 * in_plane, across]),
                Volume=2. * math.sqrt(3.) * apothem ** 2 * depth)
    shape_path = api.paths(DECK)['shape']
    files[shape_path] = api.byml.dumps(dict(AutoCalc=auto, Polytope=[dict(
        AutoCalc=auto, Vertices=[vector(v) for v in vertices], OffsetRotation=zero, OffsetTranslation=zero,
        NameHash=api.byml.U32(0), MassDistributionFactor=1., MaterialPresets=['Material_Wood'])]))
    maps[path] = api.zsmod.sarc_pack(files, like=binary)
    resource.need(shape_path, len(files[shape_path]) + 8192)
    resource.need(path, len(maps[path]) + 65536)
    return bounds


def build(config, maps, tables, starts, registry, resource, raw, scene_path, banc_path, api):
    from community_hall import runtime_air_wall
    from farore_well import identity, place_start
    from lake_details import place
    from light_temple import DARK_WITNESS_MAGIC
    from mansion_garden import RELIEF_HASH

    byml = api.byml
    native_static, native_dynamic = (scene_path(STOCK, layer) for layer in ('Static', 'Dynamic'))
    stock = {a['Hash']: a for path in (native_static, native_dynamic) for a in byml.loads(raw(path))['Actors']}
    platform, backdrop, template = (stock[hash_] for hash_ in (PLATFORM_HASH, BACKDROP_HASH, START_HASH))
    if (platform['Gyaml'], backdrop['Gyaml'], template['Gyaml']) != (
            PLATFORM_SOURCE, 'Land_SageRoom_Base_A_02', 'StartPos'):
        raise ValueError('Unexpected Chamber of Sages placement')

    collision_pack, collision = api.static_props.make(PLATFORM, PLATFORM_SOURCE, PLATFORM_SHAPE, tables,
                                                       resource, raw, api, body_layer='GroundHighResSmooth')
    maps.update(collision_pack)
    maps.update(runtime_air_wall(EDGE, combat.AIR_WALL, combat.WALL_SHAPE, tables, resource, raw, api,
                                 hit_mask='HitOnlyPlayer'))
    apothem = config['platform_apothem_m']
    wall_depth_scale = .08
    # The stock wall is four metres deep before its scale is applied.
    floor_apothem = apothem - 2. * wall_depth_scale
    deck_bounds = prepare_deck(floor_apothem, maps, tables, resource, raw, api)
    mirage_sources = story.build_mirages(maps, tables, resource, raw, api)
    story.build_fairy_note(maps, tables, resource, raw, api)
    triforce_asset = prepare_triforce(maps, tables, resource, raw, api)

    work = f'Work/Banc/Scene/LightTemple/{AREA}.bcett.json'
    static = {'Actors': [], 'FilePath': work, 'PhiveHeader': {'PlacementGroups': []}}
    dynamic = {'Actors': [], 'FilePath': work}
    used, srts = identity((static, dynamic))

    def spawn(scene, actor, label, position, yaw=0., scale=None):
        return place(scene, actor, f'{AREA}/{label}', position, [0., yaw, 0.], scale or [1.] * 3, used, srts, api)

    platform_placement = spawn(static, PLATFORM, PLATFORM, platform['Translate'])
    spawn(static, backdrop['Gyaml'], backdrop['Gyaml'], backdrop['Translate'])
    for actor in stock.values():
        if actor['Gyaml'].startswith('EftLoc_SageRoom_'):
            spawn(dynamic, actor['Gyaml'], str(actor['Hash']), actor['Translate'],
                  actor.get('Rotate', [0.] * 3)[1], actor.get('Scale'))

    wall_scale = [(2 * apothem * math.tan(math.pi / 6) + .2) / 4., config['wall_height_m'] / 4., wall_depth_scale]
    walls = []
    px, base, pz = platform['Translate']
    position = template['Translate']
    if not math.isclose(position[1], FLOOR_Y, abs_tol=.01):
        raise ValueError('Sacred Realm arrival floor moved')
    deck = spawn(static, DECK, DECK, [px, position[1] - combat.phantom.DECK_CLEARANCE, pz])
    for side in range(6):
        angle = side * math.tau / 6
        dx, dz = apothem * math.cos(angle), apothem * math.sin(angle)
        walls.append(spawn(static, EDGE, f'PlatformEdge{side}', [px + dx, base - .65, pz + dz],
                           math.atan2(-dx, -dz), wall_scale))

    common = api.zstool.Sarc(raw('Pack/AI.Global.Product.111.pack.zs'))
    combat.phantom.prepare(maps, tables, resource, raw, api, common, [px, position[1], pz], apothem)
    combat.phantom.prepare_cutscene_poses(maps, tables, resource, raw, api)
    combat.phantom.prepare_opening_voice(maps, tables, resource, raw, api)
    x, z = config['phantom_xz']
    yaw = math.atan2(x - position[0], z - position[2])
    facing_link = math.atan2(position[0] - x, position[2] - z)
    boss = spawn(static, combat.phantom.ACTOR, combat.phantom.ACTOR,
                 [x, position[1] + combat.phantom.FOOT_CLEARANCE, z], facing_link)
    static['Actors'][-1]['Dynamic'] = {'Drop__DropTable': 'None'}
    opening_boss = opening_ganondorf(config, position)
    pose_yaw = facing_link + math.radians(config['opening_pose_left_turn_degrees']
                                          - config['standing_pose_right_turn_degrees'])
    # Counter the cutscene clip's lateral root offset in its corrected frame.
    pose_base = api.local_offset(opening_boss, [0., pose_yaw, 0.], [-config['standing_pose_left_m'], 0., 0.])
    standing = spawn(static, combat.phantom.STANDING_ACTOR, combat.phantom.STANDING_ACTOR, pose_base, pose_yaw)
    guard_yaw = facing_link - math.radians(config['standing_pose_right_turn_degrees'])
    guard_base = api.local_offset(boss['position'], [0., guard_yaw, 0.], [-config['standing_pose_left_m'], 0., 0.])
    guard = spawn(static, combat.phantom.STANDING_ACTOR, KNOCKDOWN_POSE, guard_base, guard_yaw)
    dialogue = spawn(static, combat.phantom.DIALOGUE_ACTOR, combat.phantom.DIALOGUE_ACTOR,
                     story.dialogue_standby())
    ending_boss = ending_ganondorf(config)
    ending_yaw = -math.pi / 2 - math.radians(config['standing_pose_right_turn_degrees'])
    ending_base = api.local_offset(ending_boss, [0., ending_yaw, 0.], [-config['standing_pose_left_m'], 0., 0.])
    ending_pose = spawn(static, combat.phantom.STANDING_ACTOR, FINALE_POSE, ending_base, ending_yaw)
    gaze_position = [opening_boss[0], opening_boss[1] + OPENING_EYE_HEIGHT, opening_boss[2]]
    gaze = spawn(static, 'DestinationAnchor', OPENING_GAZE, gaze_position)
    static['Actors'][-1]['Name'] = OPENING_GAZE
    # The opening event binds its performers before changing the boss visibility flag.
    voice = spawn(static, combat.phantom.OPENING_VOICE, combat.phantom.OPENING_VOICE, gaze_position)
    right, inner = (2.5, 2.9), (3.6, 1.5)
    approach = .5 / math.dist(right, inner)
    ruto = tuple(a + (b - a) * approach for a, b in zip(right, inner, strict=True))
    # Positive local X is screen-left when Link is facing Ganondorf.
    impa = api.local_offset([inner[0], 0., inner[1]], [0., yaw, 0.], [config['impa_left_m'], 0., 0.])[::2]
    mirage_spots = [(0., 0.), (2.5, -2.9), ruto, (3.6, -1.5), (4.1, 0.), impa]
    motion = triforce_path(config)
    triforce = spawn(static, TRIFORCE, TRIFORCE, motion[0], scale=[TRIFORCE_SCALE] * 3)
    references = [(combat.phantom.ACTOR, boss), (combat.phantom.STANDING_ACTOR, standing),
                  (FINALE_POSE, ending_pose), (KNOCKDOWN_POSE, guard), (TRIFORCE, triforce)]
    mirages = []
    for actor, (dx, dz) in zip(MIRAGES, mirage_spots, strict=True):
        placement = spawn(static, actor, actor, [x + dx, position[1], z + dz], facing_link)
        references.append((actor, placement))
        source = mirage_sources[actor]
        mirages.append(dict(placement, actor=actor, source_actor=source, source_pack=f'Pack/Actor/{source}.pack.zs',
                            collision_shape=None))
    references.extend((f'PlatformEdge{side}', wall) for side, wall in enumerate(walls))
    for flow in (*story.MILESTONES, story.REVIVE, finale.ESCAPE):
        request = story.request_actor(flow)
        placement = spawn(static, 'EventRequestActor', request, position)
        static['Actors'][-1]['Dynamic'] = {'RequestEventName': talk.event_name(flow)}
        references.append((request, placement))
    center = [px, position[1], pz]
    spawn(static, story.FAIRY_NOTE, story.FAIRY_NOTE, center)
    fairies = place_fairies(spawn, static, center, maps, tables, resource, raw, api)
    references.extend((fairy['instance'], fairy) for fairy in fairies)
    wave_emitter = spawn(static, DARK_WITNESS_MAGIC, 'FairyBanishmentWave', center)
    spawn(static, story.MAGIC_SOUND_ACTOR, story.MAGIC_SOUND_ACTOR, [px, FLOOR_Y + 1., pz])
    from fortress_visit import work_path

    references = ({'Id': actor, 'Path': actor, 'Reference': api.byml.U64(placed['hash'])}
                  for actor, placed in references)
    group = api.windmill_elevator.fresh_id(f'{AREA}/Battle', used)
    static['AiGroups'] = [{'Hash': group, 'Logic': work_path(MODULE), 'References': list(references)}]
    maps[MODULE] = (talk.ASSETS / Path(MODULE).name).read_bytes()
    resource.need(MODULE, len(maps[MODULE]) + 65536)
    rotation = [0., yaw, 0.]
    starts[AREA] = {}
    arrival_hash = place_start(starts[AREA], START, f'{AREA}/{START}', static, dynamic, position, rotation, api,
                               template=template)
    starts[AREA][''] = dict(starts[AREA][START])

    maps.update({scene_path(AREA, 'Static'): byml.dumps(static), scene_path(AREA, 'Dynamic'): byml.dumps(dynamic)})
    banc = byml.loads(raw(banc_path(STOCK)))
    banc.update(Banc={'Main': work}, IsEnableBakeAO=False, IsEnableBakeLight=False, IsEnableBakeLightResource=False,
                IsEnableBakeTextureLOD=False, IsGenerateAutogenGameData=False, IsForceSwitchChildOrAdult=True)
    path = banc_path(AREA)
    maps[path] = byml.dumps(banc)
    resource.need(path, len(maps[path]) + 8192)
    donor, = [row for row in registry if row['__RowId'] == STOCK]
    registry.append(dict(donor, __RowId=AREA, BancMain=work))
    return dict(area=AREA, stock_area=STOCK, opening_event=talk.event_name(ARRIVAL),
                platform=dict(platform_placement, **collision, source_scene=native_static, source_hash=PLATFORM_HASH),
                deck=dict(deck, actor=DECK, bounds=deck_bounds, apothem_m=floor_apothem),
                boundary=dict(actor=EDGE, shape=combat.WALL_SHAPE, source_scene=combat.FOREST,
                              source_hash=combat.SIDE_ROOM_WALL_HASH, walls=walls),
                arrival=dict(hash=arrival_hash, name=START, position=position, rotation=rotation,
                             source_scene=native_dynamic, source_hash=START_HASH),
                battle=dict(boss=dict(boss, actor=combat.phantom.ACTOR, source_actor=combat.phantom.SOURCE,
                                      source_scene=combat.phantom.SOURCE_SCENE, source_hash=combat.phantom.SOURCE_HASH,
                                      shape=combat.phantom.SHAPE, model_source=combat.phantom.APPEARANCE),
                            standing=dict(standing, actor=combat.phantom.STANDING_ACTOR,
                                          apparent_position=opening_boss,
                                          gaze=dict(gaze, actor='DestinationAnchor', name=OPENING_GAZE),
                                          clip=combat.phantom.STANDING_CLIP, source_as=combat.phantom.STANDING_SOURCE_AS),
                            ending_pose=dict(ending_pose, actor=combat.phantom.STANDING_ACTOR,
                                             apparent_position=ending_boss),
                            knockdown_pose=dict(guard, actor=combat.phantom.STANDING_ACTOR,
                                                visibility_flag=KNOCKDOWN_POSE_VISIBLE),
                            recovery_pose=dict(actor=combat.phantom.ACTOR, command='Wait',
                                               clip=combat.phantom.RECOVERY_CLIP,
                                               animation=combat.phantom.MOTION_ANIMATION + '.zs'),
                            dialogue_pose=dict(dialogue, actor=combat.phantom.DIALOGUE_ACTOR, collision_shape=None,
                                               source_as=combat.phantom.STANDING_SOURCE_AS),
                            opening_voice=dict(voice, actor=combat.phantom.OPENING_VOICE),
                            module=MODULE, group=group, started=BATTLE_STARTED,
                            phases=tuple((ready, index * combat.phantom.HITS_PER_PHASE)
                                         for index, (ready, _, _) in enumerate(BATTLE_MILESTONES, 1)),
                            events={flow: talk.event_name(flow) for flow in story.MILESTONES}),
                mirages=mirages, fairies=fairies, revival_event=talk.event_name(story.REVIVE),
                wave_emitter=dict(wave_emitter, actor=DARK_WITNESS_MAGIC),
                return_flow=talk.event_name(story.FALL),
                triforce=dict(triforce, **triforce_asset, source_scene=scene_path('Market_Adult', 'Static'),
                              source_hash=RELIEF_HASH, visibility_flag=TRIFORCE_VISIBLE, path=motion))
