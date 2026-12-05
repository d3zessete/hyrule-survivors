"""Bring the owned horse to the lake after the destination has loaded."""

import io
import math

import carpenter_flags as flags
import lake_epona_shore as shore
import pedestal_quest as quest
import young_epona_retreat_target as retreat
import young_epona_rider as rider
import young_epona_water

PONY = 'Animal_Epona_Child'
ADULT = 'Animal_Epona_Adult'
RIDE_SENDER = f'Component/AttentionSenderParam/{PONY}.game__component__AttentionSenderParam.bgyml'
HORSE_SENDER = 'Component/AttentionSenderParam/Animal_Horse.game__component__AttentionSenderParam.bgyml'
RIDE_CLIENTS = {'Animal_Horse_Ride': 'eraHorse_Ride', 'Animal_Horse_Ride2': 'eraHorse_Ride2',
                'Animal_Horse_JumpRide': 'Horse_JumpRide'}
EARNED = 'Get_Epona_IsCompleted_Exp'
# Keep the old warp flag's transient record in place for existing builds.
RETIRED_LAKE_FLAG = 'LakeHylia_PonyAtWaystone'
PONY_AT_RANCH = 'LakeHylia_PonyAtRanch_Exp'
RANCH_UNLOCK = 'Goto_HyruleCastle_IsAfter_Step03_02_Exp'
HORSE_SLOT = 'OwnedHorseList.ActorName'
SAVE_LOAD = 'Sequence/OnLoadGameSaveData.module.ainb'
SCENE_LOAD = 'Sequence/LoadBancParam.module.ainb'
AGE_SEQUENCES = (SAVE_LOAD, SCENE_LOAD)
SONG_FLOW = 'Event/EventFlow/Dm_SY_Ocarina_EponaSong.bfevfl.zs'


def arrival_transform(config, stone, api, *, adult=False):
    offset = config['epona']['adult_right_offset_m' if adult else 'right_offset_m']
    position = api.local_offset([stone['position'][0], config['ground_y'], stone['position'][2]],
                                stone['rotation'], [offset, .03, 0.])
    # Keep the new heading independent of the side of the stone we park on.
    yaw = math.degrees(stone['rotation'][1]) + config['epona']['turn_degrees']
    return position, (yaw + 180.) % 360. - 180.


def ranch_expression(stock_expressions):
    expressions = {entry['Hash']: entry['Values'] for entry in stock_expressions}
    ranch = expressions[flags.name_hash(RANCH_UNLOCK)]
    earned = expressions[flags.name_hash(EARNED)]
    return [*map(tuple, ranch), *map(tuple, earned), (5,), (3,)]


def summon_at_stone(graph, position, yaw, following, *, horse_actor=ADULT):
    from evfl.common import ActorIdentifier

    # Use the same named instance and participation sequence as
    # Dm_SY_BancChangeArrive.WaitingEpona_WarpIfClose.
    horse = graph.actor(horse_actor)
    horse.identifier = ActorIdentifier(horse_actor, horse_actor + '_Owned')
    horse.params.data['EventMemberCreateMethod'] = 3
    park = graph.action('ParkOwnedEpona', horse_actor, 'EventWarpToTargetPosAndRot',
                        {'IsWaitEnd': True, 'Position': position, 'YAngle': yaw, 'ClothWarpMode': -1}, following)
    participate = graph.action('BindOwnedEpona', horse_actor, 'EventTriggerParticipateEvent', {}, park)
    # Let the loading fade finish even if the native horse request finds no valid spawn.
    ready = following
    for attempt in reversed(range(12)):
        nearby = graph.switch(f'CheckOwnedEpona{attempt}', 'GameSystemActor',
                              'EventQueryIsOwnedHorseInCurrentScene', {0: participate, 1: ready})
        ready = graph.action(f'WaitForOwnedEpona{attempt}', 'GameSystemActor', 'EventWait',
                             {'IsWaitEnd': True, 'Frames': 15}, nearby)
    caller = {'CallerActorName': 'Player_Event', 'CallerInstanceName': ''}
    summon = graph.action('SummonOwnedEpona', 'GameSystemActor', 'EventCreateAndCallOwnedHorse',
                          dict(caller, IsWaitEnd=False), ready)
    allow_prepare = graph.action('WaitForEponaPreparation', 'GameSystemActor', 'EventWait',
                                 {'IsWaitEnd': True, 'Frames': 15}, summon)
    prepare = graph.action('PrepareOwnedEpona', 'GameSystemActor',
                           'EventTriggerStartToPrepareForCallOwnedHorse', caller, allow_prepare)
    owned = graph.switch('HasOwnedEpona', 'GameSystemActor', 'EventQueryHasOwnedHorse',
                         {0: prepare, 1: following})
    return graph.switch('CanSummonEponaHere', 'GameSystemActor', 'EventQueryIsCurrentSceneEnableRide',
                        {0: owned, 1: following})


def select_owned_epona_for_era(stock, on_load_banc, load_impl, change_banc, *, from_save):
    from ainb import AINB
    from fortress_visit import add_node

    graph = AINB.from_binary(stock).as_dict()
    banc_nodes = AINB.from_binary(on_load_banc).as_dict()['Nodes']
    player_nodes = AINB.from_binary(load_impl).as_dict()['Nodes']
    setter = AINB.from_binary(change_banc).as_dict()['Nodes'][15]
    root = graph['Nodes'][graph['Commands'][0]['Root Node Index']]
    steps = root['Plugs']['Child']
    index = 2 if from_save else 1
    target = graph['Nodes'][steps[2 if from_save else 0]['Node Index']]
    if from_save:
        if target['Name'] != 'AfterLoadSaveData.module':
            raise ValueError('Expected native save data initialization')
    elif graph['Nodes'][target['Plugs']['Child'][0]['Node Index']]['Name'] != 'SeqOneShotLoadBancParam':
        raise ValueError('Expected native destination metadata before horse initialization')

    slot = add_node(graph, banc_nodes[30])
    inputs = slot['Parameters']['Inputs']
    inputs['String'][0]['Default Value'] = HORSE_SLOT
    inputs['Int'][0]['Default Value'] = 0
    inputs['Bool'][0]['Default Value'] = True
    end = add_node(graph, player_nodes[66])['Node Index']

    def select_epona(previous, replacement):
        change = add_node(graph, setter)
        inputs = change['Parameters']['Inputs']
        inputs['Int'][0]['Default Value'] = 0
        inputs['String'][0]['Default Value'] = HORSE_SLOT
        inputs['String'][1]['Default Value'] = replacement
        select = add_node(graph, banc_nodes[34])
        slot_index = slot['Node Index']
        select['Queries'] = [slot_index]
        select['Parameters']['Inputs']['String'][0]['Node Index'] = slot_index
        select['Plugs']['String'][0]['Node Index'] = slot_index
        select['Plugs']['Child'] = [{'Condition': previous, 'Name': '', 'Node Index': change['Node Index']},
                                   {'Is Default': True, 'Name': '', 'Node Index': end}]
        return select['Node Index']

    def by_bool(query, when_true, when_false):
        selector = add_node(graph, player_nodes[42])
        selector['Queries'] = [query]
        selector['Parameters']['Inputs']['Bool'][0]['Node Index'] = query
        selector['Plugs']['Generic'][0]['Node Index'] = query
        options = {'True': when_true, 'False': when_false}
        for branch in selector['Plugs']['Child']:
            branch['Node Index'] = options[branch['Name']]
        return selector['Node Index']

    as_child, as_adult = select_epona(ADULT, PONY), select_epona(PONY, ADULT)
    # Use the same direct GameData read the native player loader uses.
    game_age = add_node(graph, player_nodes[19])['Node Index']
    selected = by_bool(game_age, as_child, as_adult)
    if not from_save:
        banc = add_node(graph, player_nodes[21])
        forced, child = (add_node(graph, player_nodes[i]) for i in (20, 23))
        for query in (forced, child):
            query['Queries'] = [banc['Node Index']]
            query['Parameters']['Inputs']['Pointer'][0]['Node Index'] = banc['Node Index']
        banc['Plugs']['Generic'][0]['Node Index'] = forced['Node Index']
        forced_age = by_bool(child['Node Index'], as_child, as_adult)
        destination = by_bool(forced['Node Index'], forced_age, selected)
        # Match the native player's manual-age override and forced scene rules.
        debug = add_node(graph, player_nodes[30])
        manual = add_node(graph, player_nodes[29])
        debug['Plugs']['Generic'][0]['Node Index'] = manual['Node Index']
        manual['Queries'] = [debug['Node Index']]
        manual['Parameters']['Inputs']['Pointer'][0]['Node Index'] = debug['Node Index']
        selected = by_bool(manual['Node Index'], selected, destination)
    steps.insert(index, {'Name': '', 'Node Index': selected})
    # Version 0x408 needs the blackboard header even when there are no entries.
    binary = AINB.from_dict(dict(graph, Blackboard=graph['Blackboard'] or {'F32': []})).to_binary()
    if AINB.from_binary(binary).as_dict() != graph:
        raise ValueError('The horse age sequence failed its round-trip check')
    return binary


def patch_eponas_song(stock):
    from evfl import EventFlow
    from evfl.enums import Version
    from evfl.util import make_rindex
    from waystone_travel import ERA, EventGraph

    flow = EventFlow()
    flow.read(stock)
    chart = flow.flowchart
    if flow.version != Version.V4 or chart is None or chart.name != 'Dm_SY_Ocarina_EponaSong':
        raise ValueError('Expected the stock V4 Epona’s Song flow')
    graph = EventGraph(chart)
    for label in ('EponaSong', 'StartToPrepareCallOwnedHorse'):
        entry = next(entry for entry in chart.entry_points if entry.name == label)
        age = entry.main_event.v.data
        if age.actor_query.v.v != 'EventQueryIsGameDataBool' or age.params.data['GameDataName'] != ERA:
            raise ValueError(f'Unexpected era check in Epona’s Song {label}')
        cases = {0: age.cases[1].v}
        if 0 in age.cases:
            cases[1] = age.cases[0].v
        earned = graph.switch(label + 'HasEarnedEpona', 'GameDataActor', 'EventQueryIsGameDataBoolExp',
                              cases, {'GameDataName': EARNED})
        age.cases[0] = make_rindex(earned)
    output = io.BytesIO()
    if not flow.write(output):
        raise ValueError('Could not write Epona’s Song')
    binary = output.getvalue()
    EventFlow().read(binary)
    return binary


def add_rider_animations(maps, actor_info, resource, raw, api):
    # Keep normal bone-name binding against the active child rig. The new
    # project changes poses only and reuses the native timing and events.
    player = 'Player_Child'
    path = f'Pack/Actor/{player}.pack.zs'
    original = maps[path]
    pack = api.zstool.Sarc(original)
    files = {name: pack.read(name) for name in pack.names()}
    components = api.byml.loads(files[api.fmt.actor_path(player)])['Components']
    settings_path = components['AnimationRef'][1:]
    settings = api.byml.loads(files[settings_path])
    child, adult = (next(row for row in actor_info if row['__RowId'] == name)
                    for name in (player, 'Player_Adult'))
    settings['AnimationResources'].append({'ModelProjectName': rider.CHILD_PROJECT})
    files[settings_path] = api.byml.dumps(settings)
    maps[path] = api.zsmod.sarc_pack(files, like=original)
    resource.need(settings_path, len(files[settings_path]) + 8192)
    resource.need(path, resource.get(path) + max(0, len(maps[path]) - len(original)))
    child['AnimationResources'] = settings['AnimationResources']
    child['InstanceHeapSize'] = max(child['InstanceHeapSize'], adult['InstanceHeapSize'])
    maps[rider.ANIMATION] = rider.build(raw)
    maps[rider.EVENTS] = raw(rider.STOCK_EVENTS)
    for path, donor in ((rider.ANIMATION, rider.STOCK_ANIMATION), (rider.EVENTS, rider.STOCK_EVENTS)):
        resource.need(path, max(resource.get(donor), len(maps[path]) + 8192))


def ride_client_path(name):
    return f'Attention/ClientParam/{name}.game__attention__ClientParam.bgyml'


def bind_pony_mount(files, resource, api):
    actor_path = api.fmt.actor_path(PONY)
    actor = api.byml.loads(files[actor_path])
    sender = api.byml.loads(files[HORSE_SENDER])
    links = {}
    for gated, native in RIDE_CLIENTS.items():
        ranch_path = ride_client_path(gated)
        native_path = ride_client_path(native)
        ranch = api.byml.loads(files[ranch_path])
        client = api.byml.loads(files[native_path])
        gate, = [probe for probe in ranch['CheckList'] if probe['CheckType'] == flags.name_hash('GameData')]
        gate['CheckGameData']['GameDataPath'] = EARNED
        client['CheckList'].insert(0, gate)
        # Keep the native action and clearance probes on the moving horse.
        path = ride_client_path(f'LakeHylia_YoungEpona_{client["ClientName"]}')
        files[path] = api.byml.dumps(client)
        links[api.fmt.work(ranch_path)] = api.fmt.work(path)
        resource.need(path, max(resource.get(ranch_path), resource.get(native_path), len(files[path])) + 8192)
    sender['ClientList'] = [links.get(client, client) for client in sender['ClientList']]
    files[RIDE_SENDER] = api.byml.dumps(sender)
    resource.need(RIDE_SENDER, max(resource.get(HORSE_SENDER), len(files[RIDE_SENDER])) + 8192)
    actor['Components']['AttentionSenderRef'] = '?' + RIDE_SENDER
    files[actor_path] = api.byml.dumps(actor)
    resource.need(actor_path, len(files[actor_path]) + 8192)


def add_pony_navigation(maps, resource, raw, api):
    path = f'Pack/Actor/{PONY}.pack.zs'
    original = raw(path)
    pack = api.zstool.Sarc(original)
    files = {name: pack.read(name) for name in pack.names()}
    components = api.byml.loads(files[api.fmt.actor_path(PONY)])['Components']
    navigation_path = components['PathFindingRef'][1:]
    memory_path = components['MemoryRef'][1:]
    horse_path = components['HorseRef'][1:]
    parent = api.byml.loads(files[navigation_path])['$parent']
    # Use the normal Horse pathfinding profile and let ridden steering leave
    # the nearby navmesh boundary. Keep the pony's model, rig and brain.
    # Inherit adult Epona's obstacle sweeper so the horse can avoid hazards
    # ahead even when steering no longer follows the navmesh boundary.
    horse = api.byml.loads(files[horse_path])
    horse.pop('EnableObstacleSweeper', None)
    replacements = {navigation_path: {'$parent': parent, 'IsEnableBoundaryGather': False},
                    memory_path: dict(api.byml.loads(files[memory_path]), Limit=4),
                    horse_path: horse}
    for member, settings in replacements.items():
        files[member] = api.byml.dumps(settings)
        resource.need(member, len(files[member]) + 8192)
    bind_pony_mount(files, resource, api)
    young_epona_water.add(files, resource, raw, api)
    maps[path] = api.zsmod.sarc_pack(files, like=original)
    resource.need(path, resource.get(path) + max(0, len(maps[path]) - len(original)))


def add(village, lake, config, shared, resource, raw, scene_path, banc_path, api):
    from carpenter_construction import ON_LOAD
    from character_talk import flow_path
    import outfit_state
    import waystone_travel as travel

    maps, report = lake['maps'], lake['report']
    stone = report['fairy_waystone']
    position, yaw = arrival_transform(config, stone, api)
    adult_position, _ = arrival_transform(config, stone, api, adult=True)

    child_static_path = scene_path(travel.CHILD, 'Static')
    child_static = api.byml.loads(maps[child_static_path])
    ranch_hash = config['epona']['ranch_pony_hash']
    ranch, = [actor for actor in child_static['Actors'] if actor['Hash'] == ranch_hash and actor['Gyaml'] == PONY]
    if ranch.get('Presence') != quest.presence(RANCH_UNLOCK):
        raise ValueError('Unexpected stock presence rule for the Lon Lon Ranch pony')
    ranch['Presence'] = quest.presence(PONY_AT_RANCH)
    maps[child_static_path] = api.byml.dumps(child_static)
    child_banc = banc_path(travel.CHILD)
    settings = api.byml.loads(maps[child_banc])
    settings['IsEnableRide'] = True
    maps[child_banc] = api.byml.dumps(settings)
    water_barriers = shore.add(maps, resource, raw, scene_path, banc_path, api)
    for name in water_barriers:
        path = scene_path(name, 'Dynamic')
        if path in village['maps']:
            village['maps'][path] = maps[path]

    actor_info = api.fmt.ACTORINFO
    rows = api.byml.loads(shared[actor_info])
    add_rider_animations(maps, rows, resource, raw, api)
    add_pony_navigation(maps, resource, raw, api)
    data = api.byml.dumps(sorted(rows, key=lambda row: row['__RowId']))
    resource.need(actor_info, resource.get(actor_info) + len(data) - len(shared[actor_info]))
    shared[actor_info] = data

    # Normalize restored saves and incoming maps before native horse preloading.
    donors = tuple(raw(path) for path in (ON_LOAD, 'Sequence/LoadBancImpl.module.ainb',
                                          'Sequence/ChangeBancOnEvent.module.ainb'))
    for path in AGE_SEQUENCES:
        original = raw(path)
        sequence = select_owned_epona_for_era(original, *donors, from_save=path == SAVE_LOAD)
        maps[path] = village['maps'][path] = sequence
        resource.need(path, len(sequence) + max(resource.get(path) - len(original), 8192))

    original_song = raw(SONG_FLOW)
    maps[SONG_FLOW] = patch_eponas_song(original_song)
    resource.need(SONG_FLOW, len(maps[SONG_FLOW]) + max(resource.get(SONG_FLOW) - len(original_song), 8192))

    for actor, dress, horse in ((outfit_state.CHILD_ARRIVAL, outfit_state.dress_child, PONY),
                               (outfit_state.ADULT_ARRIVAL, outfit_state.dress_adult, ADULT)):
        parking = adult_position if horse == ADULT else position

        def before_reveal(event, reveal):
            return summon_at_stone(event, parking, yaw, reveal, horse_actor=horse)

        arrival_path = flow_path(actor)
        arrival = outfit_state.arrival_flow(actor, dress, before_reveal=before_reveal)
        maps[arrival_path] = village['maps'][arrival_path] = arrival
        resource.need(arrival_path, len(arrival) + 65536)
    stone['epona'] = dict(position=position, adult_position=adult_position, yaw=yaw,
                          source_scene=child_static_path, source_hash=ranch_hash,
                          earned_flag=EARNED, right_offset_m=config['epona']['right_offset_m'],
                          adult_right_offset_m=config['epona']['adult_right_offset_m'],
                          child_mount_sender=RIDE_SENDER, child_rider_project=rider.CHILD_PROJECT,
                          child_event=outfit_state.CHILD_ARRIVAL, adult_event=outfit_state.ADULT_ARRIVAL,
                          child_water_recovery_depth_m=young_epona_water.DEPTH_M,
                          child_water_retreat=dict(step_m=retreat.RETREAT_STEP_M, stop_below_m=retreat.SHALLOW_M,
                                                   max_distance_m=retreat.MAX_RETREAT_M),
                          water_barriers=water_barriers, song=SONG_FLOW)
