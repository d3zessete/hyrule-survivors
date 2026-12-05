"""Native enemies and arena placements for the Temple of Light."""
from dataclasses import dataclass
import math

import carpenter_flags
from encounters import clone_pack, set_damage_rate
import light_temple_echo as echo
import light_temple_phantom as phantom


FOREST = 'Banc/ForestTemple/ForestTemple_Static.bcett.byml.zs'
FOREST_DYNAMIC = FOREST.replace('_Static', '_Dynamic')
FIELD = 'Banc/HyruleField/HyruleField_Child_Static.bcett.byml.zs'
STALCHILD = 'Enemy_Stalchild'
STALCHILD_ACTOR = 'LightTemple_Stalchild'
STALCHILD_BATTLE = f'AI/{STALCHILD_ACTOR}_LandBattle.actionseq.root.ainb'
ORIGINAL_STALCHILD_COUNT = 10
STALCHILD_BINDINGS = tuple(f'Stalchild{index}' for index in range(1, 17))
STALCHILD_FLAGS = tuple(f'LightTemple_06_{name}Defeated' for name in STALCHILD_BINDINGS)
STALCHILD_REINFORCEMENTS = STALCHILD_FLAGS[ORIGINAL_STALCHILD_COUNT:]
NO_DIVING = 'ForbidStalchildDivingArea'
NO_DIVING_HASH = 17694660922822216490
JABU = 'Banc/InsideJabuJabuBelly/InsideJabuJabuBelly_Static.bcett.byml.zs'
JABU_DYNAMIC = JABU.replace('_Static', '_Dynamic')
TRAINING = 'Banc/GerudoTrainingGround/GerudoTrainingGround_Static.bcett.byml.zs'
SPIRIT = 'Banc/SpiritTemple/SpiritTemple_Static.bcett.byml.zs'
SUPPLY_POT = ('Obj_Pot_A_07', 'Banc/ShadowTemple/ShadowTemple_Static.bcett.byml.zs', 942717339458442898)
POT_COLLISION = 'TwnObj_Village_SheikerPot_A_S_Act_01__Collision'
GATE = 'LightTemple_PoeArenaGate'
GATE_SOURCE = 'Obj_ForestTemple_SwitchShutter_A_01'
GATE_SHAPE = GATE_SOURCE + '__Physical'
GATE_HASH = 1973927466051542970
SIDE_ROOM_WALL_HASH = 11934660628934361562
SIDE_ROOM_FENCE = 'LightTemple_GalleryRail'
SIDE_ROOM_BINDINGS = ('MemoryRoomFenceWest', 'MemoryRoomFenceEast', 'MemoryRoomBoundary')
AIR_WALL = 'FldObj_AirWall_Player'
WALL_SHAPE = 'FldObj_AirWall_Base_Body_0'
WALL_NAMES = tuple(f'PoeArenaBoundary{i}' for i in range(6))
ARENA_BINDINGS = (GATE, *WALL_NAMES)
TENTACLE_ACTOR = 'LightTemple_GreenTentacle'
BOOMERANG_DAMAGE = carpenter_flags.name_hash('Boomerang')
TENTACLE_ROOM = 9637000553460137036
GALLERY_CENTER = 5955732955485990373
POE_NODE = 'ActorLogicPoeSisters'
POE_LOGIC = 'Logic/ForestTemple_Level_Room_13_Prefab_48cb.logic.module.ainb'
TENTACLE_NODE = 'ActorLogicEnemyJabuTentacle'
TENTACLE_LOGIC = 'Logic/InsideJabuJabuBelly_Level_Room_08_Prefab_da71.logic.module.ainb'
STALFOS_LOGIC = 'Logic/SpiritTemple_Level_Room_03_Prefab_93cd.logic.module.ainb'
BUBBLE_LOGIC = 'Logic/ForestTemple_Level_Room_04_Prefab_d678.logic.module.ainb'


@dataclass(frozen=True)
class Enemy:
    binding: str
    actor: str
    source_scene: str
    source_hash: int
    shape: str
    flag: str


BETH = Enemy('Beth', 'Enemy_Poe_Beth', FOREST, 1402453324411801014, 'Enemy_Poe_Sisters_Standing',
             'LightTemple_02_BethDefeated')
AMY = Enemy('Amy', 'Enemy_Poe_Amy', FOREST, 689245914236499490, 'Enemy_Poe_Sisters_Standing',
            'LightTemple_02_AmyDefeated')
TENTACLE = Enemy('Tentacle', 'Enemy_Tentacle_Green', JABU, 13944968928138401, 'Enemy_Tentacle_Red_Arm_Weakpoint',
                 'LightTemple_03_TentacleDefeated')
LEFT = Enemy('WestDinolfos', 'Enemy_Dinolfos', TRAINING, 12467404423873689606, 'Enemy_Dinolfos_Body_0',
             'LightTemple_04_WestDinolfosDefeated')
MIDDLE = Enemy('Lizalfos', 'Enemy_Lizalfos', SPIRIT, 2735105875587449339, 'Enemy_Lizalfos_cct_Standing',
               'LightTemple_04_LizalfosDefeated')
RIGHT = Enemy('EastDinolfos', 'Enemy_Dinolfos', TRAINING, 12009423391904997210, 'Enemy_Dinolfos_Body_0',
              'LightTemple_04_EastDinolfosDefeated')
# Keep the saved defeat flag for existing Temple of Light runs.
PHANTOM = Enemy('PhantomGanon', phantom.SOURCE, phantom.SOURCE_SCENE, phantom.SOURCE_HASH, phantom.SHAPE,
                'LightTemple_02_PhantomDinolfosDefeated')
STALFOS = Enemy('Stalfos', 'Enemy_Stalfos_ForChild', SPIRIT, 17652168214795957739, 'Enemy_Stalfos_Body_0',
                'LightTemple_05_StalfosDefeated')
WEST_BUBBLE = Enemy('WestBubble', 'Enemy_Bubble_Blue', FOREST, 6231842766408940914, 'Enemy_Bubble_cct_Standing',
                    'LightTemple_05_WestBubbleDefeated')
EAST_BUBBLE = Enemy('EastBubble', 'Enemy_Bubble_Blue', FOREST, 3929721345886703075, 'Enemy_Bubble_cct_Standing',
                    'LightTemple_05_EastBubbleDefeated')
POES = (BETH, AMY)
ENEMIES = {1: POES, 2: (TENTACLE,), 3: (LEFT, MIDDLE, RIGHT), 4: (WEST_BUBBLE, STALFOS, EAST_BUBBLE)}
DEFEAT_FLAGS = tuple(enemy.flag for enemies in ENEMIES.values() for enemy in enemies)
PRIVATE = {actor: TENTACLE_ACTOR if actor == TENTACLE.actor else 'LightTemple_' + actor.removeprefix('Enemy_')
           for actor in dict.fromkeys(enemy.actor for enemies in ENEMIES.values() for enemy in enemies)}
PACK_ACTORS = (*PRIVATE.values(), phantom.ACTOR, STALCHILD_ACTOR)


def prepare(maps, tables, resource, raw, api):
    pack, _ = api.static_props.make(GATE, GATE_SOURCE, GATE_SHAPE, tables, resource, raw, api)
    maps.update(pack)

    def returning_weapon_only(binary):
        parameters = api.zstool.Byml(binary).root['ExternalDamageParameters']
        rates = {int(name, 16): rate for name, rate in parameters['DamageRates'].items()}
        if rates.get(BOOMERANG_DAMAGE, 0.) <= 0.:
            raise ValueError('The native Jabu-Jabu tentacle has no Boomerang damage rate')
        for damage_type, rate in rates.items():
            if damage_type != BOOMERANG_DAMAGE and rate:
                binary = set_damage_rate(binary, BOOMERANG_DAMAGE, damage_type, 0., api.byml)
        return binary

    def edit(source, components, param, private):
        def life(data):
            native = data['DamageParameters'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
            alias = native.replace('Enemy_Tentacle_Red', source)
            data['DamageParameters'] = api.fmt.work(private(alias, returning_weapon_only, donor=native))

        components['LifeRef'] = '?' + param(components['LifeRef'][1:], life)

    for donor, actor in PRIVATE.items():
        path, data = clone_pack(donor, resource, tables, raw, api,
                                edit if donor == TENTACLE.actor else lambda *_: None, name=actor)
        maps[path] = data

    stock = api.zstool.Sarc(raw(f'Pack/Actor/{STALCHILD}.pack.zs'))
    common = api.zstool.Sarc(raw('Pack/AI.Global.Product.111.pack.zs'))

    class Templates:
        def read(self, entry):
            return stock.read(entry) if entry in stock.names() else common.read(entry)

    battle = stalchild_battle(Templates())
    path, data = clone_pack(STALCHILD, resource, tables, raw, api,
                            lambda *args: keep_stalchild_above_ground(*args, battle=battle), name=STALCHILD_ACTOR)
    maps[path] = data


def stalchild_battle(templates):
    stock = f'{STALCHILD}_LandBattle.actionseq.root'
    graph = echo.actor_graph(f'{STALCHILD_ACTOR}_LandBattle.actionseq', templates)
    target = graph.player_position()
    body = graph.native(stock, 'QueryActorGetPosition')
    home = graph.native(stock, 'QueryActorGetHomePosition')

    def distance(position):
        return graph.native('AISchedule.action.ReflectFlyMove.module', 'QueryMathCalcVectorDistance',
                            FromVector=position, ToVector=target)

    def act(verb, goal, reach=-1.):
        return graph.native(stock, 'ExecuteBSAInvokeActionVerbWithArgs',
                            ActionVerb=verb, TargetPos=goal, DesiredDistanceFromTarget=reach,
                            UsePathfinding=False, UseNavMeshCharacterAvoidance=False,
                            UsePerceptionAvoidance=False, NotUseMoveControlSequence=True)

    # Use the stock walk, punch, and wait verbs, with a direct target on this
    # custom floor. The field sequence waits for navmesh paths and dusk.
    melee = graph.select(graph.less_equal(distance(body), 2.05), act(112, target), act(1, target, 1.65))
    graph.root(graph.select(graph.less_equal(distance(home), 8.5), melee, act(96, home)))
    return graph.binary()


def keep_stalchild_above_ground(source, components, param, private, *, battle):
    from ainb import AINB
    from pathlib import Path

    def hold_ground(binary):
        graph = AINB.from_binary(binary).as_dict()
        graph['Filename'] = f'{STALCHILD_ACTOR}.action.root'
        graph['Blackboard'] = graph['Blackboard'] or {'F32': []}
        roots = {command['Name']: command['Root Node Index'] for command in graph['Commands']}
        graph['Nodes'][roots['Disappear']]['Name'] = graph['Nodes'][roots['Wait']]['Name']
        return AINB.from_dict(graph).to_binary()

    action = private(f'AI/{source}.action.root.ainb', hold_ground)
    native_battle = STALCHILD_BATTLE.replace(STALCHILD_ACTOR, source)
    private(native_battle, lambda _: battle)

    def scheduler(data):
        land_battle = data['BrainVerbs'][0]
        path = land_battle['ActionSeqContainer'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'

        def sequence(data):
            data['ActionSeqs'][1]['AinPath'] = f'Work/AI/Root/{Path(STALCHILD_BATTLE).stem}.ain'

        land_battle['ActionSeqContainer'] = 'Work/' + param(path, sequence).removesuffix('.bgyml') + '.gyml'

    def bsa(data):
        path = data['SchedulerParamPath'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
        data['SchedulerParamPath'] = 'Work/' + param(path, scheduler).removesuffix('.bgyml') + '.gyml'
        data['ActionSlotMainAin'] = f'Work/AI/Root/{Path(action).stem}.ain'

    key = components['BSARef'].removeprefix('?')
    components['BSARef'] = '?' + param(key, bsa)


def place_stalchildren(prop, center, config, raw, api):
    donor, = [actor for actor in api.byml.loads(raw(FIELD))['Actors'] if actor['Hash'] == NO_DIVING_HASH]
    if donor['Gyaml'] != NO_DIVING:
        raise ValueError('Unexpected Hyrule Field burrow protection area')
    x, y, z = center
    field = prop(NO_DIVING, 'KeepStalchildrenAboveGround', [x, y + 3., z],
                 scale=[31., 10., 31.], bind=False)
    sx, _, sz = config['landing']
    radius = config['stalchild_ring_radius_m']
    skeletons = []
    for index, binding in enumerate(STALCHILD_BINDINGS):
        angle = config['heading'] + (index + .5) * math.tau / len(STALCHILD_BINDINGS)
        position = [sx + radius * math.sin(angle), y + .03, sz + radius * math.cos(angle)]
        yaw = math.atan2(sx - position[0], sz - position[2])
        skeletons.append(prop(STALCHILD_ACTOR, binding, position, [0., yaw, 0.],
                              dynamic={'IsStartForceBattle': True}))
    return dict(actor=STALCHILD_ACTOR, source_actor=STALCHILD, spawns=skeletons, center_xz=[sx, sz], radius_m=radius,
                above_ground=dict(field, actor=NO_DIVING, source_scene=FIELD, source_hash=NO_DIVING_HASH))


def arrival_gate(config, stock, prop, raw, api, *, gate_actor=GATE):
    native = {a['Hash']: a for a in api.byml.loads(raw(FOREST_DYNAMIC))['Actors']}
    source = stock[GATE_HASH]
    if source['Gyaml'] != GATE_SOURCE:
        raise ValueError('Unexpected Forest Temple arena gate')
    gate = prop(gate_actor, GATE, source['Translate'], source['Rotate'])
    walls = []
    cx, cz = config['arena_center_xz']
    base = stock[GALLERY_CENTER]['Translate'][1] - 1.
    for name, donor_hash in zip(WALL_NAMES, config['arena_fences'], strict=True):
        x, _, z = native[donor_hash]['Translate']
        yaw = math.atan2(cx - x, cz - z)
        width = 2 * math.hypot(cx - x, cz - z) * math.tan(math.pi / 6) + .55
        # The stock air wall is four metres wide and starts at its base.
        wall = prop(AIR_WALL, name, [x, base, z], [0., yaw, 0.],
                    scale=[width / 4., config['arena_wall_height_m'] / 4., .16])
        walls.append(dict(wall, source_scene=FOREST_DYNAMIC, fence_hash=donor_hash, shape=WALL_SHAPE))
    return dict(gate=dict(gate, actor=gate_actor, source_actor=GATE_SOURCE,
                         source_scene=FOREST, source_hash=GATE_HASH, shape=GATE_SHAPE), bounds=walls)


def side_room_gate(stock, prop):
    donor = stock[SIDE_ROOM_WALL_HASH]
    if donor['Gyaml'] != AIR_WALL:
        raise ValueError('Unexpected Forest Temple side-room threshold')
    x, y, z = donor['Translate']
    left, right, boundary = SIDE_ROOM_BINDINGS
    fences = [prop(SIDE_ROOM_FENCE, name, [x + offset, y, z], scale=[.48, 1.2, 1.])
              for name, offset in ((left, -1.12), (right, 1.12))]
    wall = prop(AIR_WALL, boundary, [x, y, z], scale=[donor['Scale'][0], 2.5, .25])
    return dict(fences=fences, boundary=dict(wall, source_scene=FOREST, source_hash=SIDE_ROOM_WALL_HASH,
                                             shape=WALL_SHAPE))


def arena_supply_spots(rails, forest, inset):
    stairs_edge = rails['stairs_edge']
    stairs_xz = forest[stairs_edge]['Translate'][::2]
    cx, cz = rails['center_xz']
    spots = []
    for edge in rails['source_hashes']:
        if edge == stairs_edge:
            continue
        x, _, z = forest[edge]['Translate']
        dx, dz = cx - x, cz - z
        radius = math.hypot(dx, dz)
        position = [x + inset * dx / radius, rails['floor_y'] + .02, z + inset * dz / radius]
        spots.append((edge, position))
    return sorted(spots, key=lambda spot: math.dist(spot[1][::2], stairs_xz))


def place_supplies(scene, area, spots, used, srts, resource, raw, api):
    from lake_details import place

    pot, source_scene, source_hash = SUPPLY_POT
    donor, = (actor for actor in api.byml.loads(raw(source_scene))['Actors'] if actor['Hash'] == source_hash)
    if donor['Gyaml'] != pot:
        raise ValueError(f'Unexpected supply pot donor for {area}')
    heart, magic = 'Obj_Heart', 'Obj_MagicJar_Small'
    for actor in (pot, heart, magic):
        if resource.get(f'Pack/Actor/{actor}.pack.zs') <= 0:
            raise ValueError(f'Missing Temple supply actor {actor}')
    pots = []
    for (edge, position), item in zip(spots, (heart, heart, magic, magic), strict=True):
        placement = place(scene, pot, f'{area}/Supply/{edge}', position, [0.] * 3, [1.] * 3, used, srts, api)
        scene['Actors'][-1]['Dynamic'] = {'Drop__DropActor': item}
        pots.append(dict(placement, actor=pot, drop=item, source_edge=edge, source_actor=pot,
                         source_scene=source_scene, source_hash=source_hash, collision_shape=POT_COLLISION))
    return pots


def add(floor, config, static, stock, prop, anchor, raw, api):
    if floor not in ENEMIES:
        return {}
    enemies = ENEMIES[floor]
    scenes = {path: {a['Hash']: a for a in api.byml.loads(raw(path))['Actors']}
              for path in {enemy.source_scene for enemy in enemies}}

    def place(enemy, position, yaw, dynamic=None):
        donor = scenes[enemy.source_scene][enemy.source_hash]
        if donor['Gyaml'] != enemy.actor:
            raise ValueError(f'Unexpected temple enemy donor for {enemy.actor}')
        placed_actor = PRIVATE[enemy.actor]
        placement = prop(placed_actor, enemy.binding, position, [0., yaw, 0.], dynamic=dynamic)
        actor = static['Actors'][-1]
        return actor, dict(placement, actor=placed_actor, source_actor=enemy.actor, source_scene=enemy.source_scene,
                           source_hash=enemy.source_hash, shape=enemy.shape, defeated=enemy.flag)

    def link(source, target):
        source.setdefault('Links', []).append({'Dst': api.byml.U64(target), 'Gyaml': 'Reference',
                                               'Name': 'Reference', 'Src': source['Hash']})

    arena = stock[GALLERY_CENTER]['Translate']
    sx, _, sz = config['landing']

    def forward(offset):
        x, z = offset
        return api.local_offset(arena, [0., config['heading'], 0.], [x, 0., z])

    def face_landing(position):
        return math.atan2(sx - position[0], sz - position[2])

    if floor == 1:
        spawns = []
        # Native Poe battles use a ground anchor and spawn above it.
        for enemy, offset in zip(POES, config['poe_offsets_xz'], strict=True):
            position = forward(offset)
            yaw = face_landing(position)
            actor, placement = place(enemy, [position[0], position[1] + .9, position[2]], yaw,
                                     {'Drop__DropTable': 'None'})
            home = anchor(enemy.binding + 'Home', position, [0., yaw, 0.], instance='PoeSistersMoveToAnchor')
            link(actor, home['hash'])
            spawns.append(dict(placement, home=home))
        return dict(enemies=spawns)

    if floor == 2:
        source = scenes[JABU][TENTACLE.source_hash]
        room, = [a for a in api.byml.loads(raw(JABU_DYNAMIC))['Actors'] if a['Hash'] == TENTACLE_ROOM]
        height = source['Translate'][1] - room['Translate'][1]
        x, _, z = forward(config['tentacle_offset_xz'])
        position = [x, arena[1] + height, z]
        _, placed = place(TENTACLE, position, face_landing(position))
        return dict(enemies=[dict(placed, source_room=TENTACLE_ROOM, source_room_scene=JABU_DYNAMIC,
                                  height_above_floor_m=height)])

    if floor == 4:
        spawns = []
        for enemy, position in zip(enemies, config['stalfos_positions'], strict=True):
            dynamic = ({'Drop__DropTable': 'None'} if enemy == STALFOS else
                       {'Bubble_WanderRange': 5., 'BubbleBase_IsEschewAbyss': True})
            _, placed = place(enemy, position, math.pi, dynamic)
            spawns.append(placed)
        return dict(enemies=spawns, side_room=side_room_gate(stock, prop))

    spawns = []
    actors = []
    for enemy, offset in zip(enemies, config['lizalfos_offsets_xz'], strict=True):
        position = forward(offset)
        actor, placed = place(enemy, position, face_landing(position), {'Drop__DropTable': 'None'})
        actors.append(actor)
        spawns.append(placed)
    link(actors[0], actors[2]['Hash'])
    link(actors[2], actors[0]['Hash'])
    return dict(enemies=spawns)
