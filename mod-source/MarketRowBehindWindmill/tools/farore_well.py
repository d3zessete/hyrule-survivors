"""Package the carpenter pedestal quest and both ages' warp destinations."""
import math
from pathlib import Path
import zlib

import carpenter_construction as construction
import carpenter_flags as flags
from character_patrol import OPERATOR_HOME_FLAG
import carpenter_mission as mission
import carpenter_prototype as prototype
import carpenter_tent
import character_dialogue as dialogue
import character_talk as talk
import fairy_waystone
import farore_well_flow as flow
import ferry_witches
import fire_blueprint as fire
import forest_temple_warp as forest
import fortress_visit
import kakariko_gate_greeting
import light_temple_upgrades as nayru
import pedestal_quest as quest
import pt_br
import shadow_ferry

FLOW = 'Event/EventFlow/WarpEvent.bfevfl.zs'
MENU_MESSAGES = 'EventFlowMsg/WarpEvent.msbt'
START_POSITIONS = forest.START_POSITIONS
DESTINATION = quest.WELL
START_POS = quest.WELL_START
BASEMENT_ANCHOR = 2493162543086088626
CHEST, REWARD, _ = quest.chest_parts('Well')
MODEL = 'Item_FaroreWind'
DEKU_FENCE = f'{talk.PREFIX}DekuDoorFence'
MESSAGES = quest.reward_messages() | fire.MESSAGES | nayru.reward_messages()
AGE_NEUTRAL_SCENES = (forest.DESTINATION, *(spell[0] for spell in quest.SPELLS.values()), quest.GERUDO)


def place_chest(key, scene, layout, raw, resource, model, used, srts, api):
    instance, reward, flag = quest.chest_parts(key)
    room = layout.get('room_id')
    if room is not None:
        anchor = layout['room_anchor_hash']
        if not any(g.get('Dynamic', {}).get('DungeonRoomID') == room
                   and any(ref['Reference'] == anchor for ref in g['References']) for g in scene['AiGroups']):
            raise ValueError(f'Unexpected dungeon room for the {key} waypoint')
    x, y, z, yaw = layout['transform']
    position = [x, y, z]
    if 'back_depths' in layout:
        depth = model['ModelAabbMax']['Z'] - model['ModelAabbMin']['Z']
        position = api.local_offset(position, [0., math.radians(yaw), 0.],
                                    [0., 0., -depth * layout['back_depths']])
    # The courtyard well has its own waterway and ladder.
    presence = quest.presence(quest.CHILD)
    actor, group, placement = prototype.place_chest(instance, reward, (*position, yaw), scene, model,
                                                    presence, used, srts, api)
    if room is not None:
        actor['Dynamic']['DefaultDungeonRoomIndex'] = room
        placement.update(room_id=room, room_anchor_hash=anchor)
    scene['AiGroups'].append(group)
    logic = placement['logic']
    files = {logic: (talk.ASSETS / Path(logic).name).read_bytes()}
    prototype.reserve(files, resource, raw, placement['logic'], prototype.CHEST_LOGIC_DONOR)
    return files, dict(placement, unlock_flag=flag, reward_model=MODEL,
                       pickup_text=f"{quest.NEW_WAYPOINT} added to Farore's Wind!")


def identity(scenes):
    used, srts = set(), set()
    for scene in scenes:
        for actor in scene['Actors']:
            used.add(actor['Hash'])
            if 'SRTHash' in actor:
                srts.add(actor['SRTHash'])
        for kind in ('AiGroups', 'Rails'):
            used.update(item['Hash'] for item in scene.get(kind, []))
        for rail in scene.get('Rails', []):
            used.update(point['Hash'] for point in rail['Points'])
    return used, srts


def add_spirit_pit_ladder(config, donor_hash, landing, files, raw, scene_path, api):
    """Put the Shadow ferry's climbable ladder against the Spirit pit's near wall."""
    path = scene_path(quest.SPIRIT, 'Dynamic')
    static = api.byml.loads(raw(scene_path(quest.SPIRIT, 'Static')))
    dynamic = api.byml.loads(files[path])
    pit, = [actor for actor in static['Actors'] if actor['Hash'] == config['pit_anchor']
            and actor['Gyaml'] == 'Obj_Gimmick_AnswerPosAnchor']
    source_path = scene_path(quest.SHADOW, 'Dynamic')
    source, = [actor for actor in api.byml.loads(files[source_path])['Actors']
               if actor['Hash'] == donor_hash and actor['Gyaml'] == shadow_ferry.LADDER]
    used, srts = identity((static, dynamic))
    ladder = fortress_visit.clone_placement(source, 'SpiritTemple/Child/PitLadder', used, srts, api)
    position = [origin + offset for origin, offset in zip(pit['Translate'], config['offset'], strict=True)]
    ladder.update(Translate=position, Scale=config['scale'],
                  Dynamic={'DefaultDungeonRoomIndex': landing['room_id']})
    dynamic['Actors'].append(ladder)
    files[path] = api.byml.dumps(dynamic)
    return {'actor': ladder['Gyaml'], 'hash': int(ladder['Hash']), 'position': position, 'scale': ladder['Scale'],
            'room_id': landing['room_id'], 'pit_anchor': config['pit_anchor'], 'source_scene': source_path,
            'source_hash': donor_hash, 'collision_shape': 'Land_DodongoCave_Ladder_A_03__Physical'}


def place_start(starts, name, label, static, dynamic, position, rotation, api, *, template=None):
    if name in starts:
        raise ValueError(f'{name} already exists')
    used, srts = identity((static, dynamic))
    actor_id = api.windmill_elevator.fresh_id(label, used)
    srt = zlib.crc32(label.encode())
    if srt in srts:
        raise ValueError(f'Transform ID collision for {name}')
    if template is None:
        template = next(a for a in dynamic['Actors'] if a['Gyaml'] == 'StartPos' and a.get('Name') == 'EntrancePos')
    dynamic['Actors'].append(dict(template, Name=name, Hash=actor_id, Phive={'Placement': {'ID': actor_id}},
                                  SRTHash=api.byml.U32(srt), Translate=position, Rotate=rotation))
    starts[name] = {'Rot': rotation, 'Trans': position}
    return int(actor_id)


def add_arrivals(raw, resource, scene_path, api, archery, ferry, courtyard, well_encounter):
    """Add private starts without changing stock entrances or story markers."""
    byml = api.byml
    start_positions = byml.loads(raw(START_POSITIONS))
    forest_position = start_positions[forest.DESTINATION][forest.STOCK_MAIN_START]
    deku = start_positions[quest.DEKU]['Entrance']
    valley = start_positions[quest.ADULT_VALLEY][quest.CHILD_VALLEY_START]
    road_facing = [0., valley['Rot'][1] - math.pi, 0.]
    shadow_static = byml.loads(raw(scene_path(quest.SHADOW, 'Static')))
    shadow_door, = [a for a in shadow_static['Actors'] if a['Hash'] == ferry['arrival_marker']
                    and a.get('Name') == 'SwapRestartPosAnchor']
    fire_static = byml.loads(raw(scene_path(quest.FIRE, 'Static')))
    fire_dock, = [a for a in fire_static['Actors'] if a['Hash'] == fire.FIRE_START_ANCHOR]
    gerudo = byml.loads(raw(scene_path(quest.GERUDO, 'Static')))
    route, = [rail for rail in gerudo['Rails'] if rail['Hash'] == archery['route_hash'] and rail['Name'] == 'Route']
    approach, = [point for point in route['Points'] if point['Hash'] == archery['point_hash']]
    x, y, z = approach['Translate']
    archery_position = [x, y + archery['rise_m'], z]
    archery_rotation = [0., math.radians(archery['yaw_degrees']), 0.]
    east_x, east_y, east_z, east_yaw = courtyard['arrival']
    well = byml.loads(raw(scene_path(DESTINATION, 'Static')))
    pool, = [a for a in well['Actors'] if a['Hash'] == well_encounter['water_hash']
             and a['Gyaml'] == 'Obj_WaterPlane_A_01']
    x, z = well_encounter['arrival_xz']
    boss_x, _, boss_z = well_encounter['position_xyz']
    basement = [x, pool['Translate'][1] + well_encounter['drop_m'], z]
    basement_yaw = math.atan2(boss_x - x, boss_z - z)
    specs = (
        (DESTINATION, START_POS, quest.WELL_BASEMENT_ROOM, BASEMENT_ANCHOR, basement, [0., basement_yaw, 0.]),
        (forest.DESTINATION, forest.MAIN_START, forest.MAIN_ROOM, forest.MAIN_ROOM_ANCHOR,
         forest_position['Trans'], forest_position['Rot']),
        (forest.DESTINATION, forest.CHILD_START, courtyard['room_id'], courtyard['room_anchor_hash'],
         [east_x, east_y, east_z], [0., math.radians(east_yaw), 0.]),
        (quest.SHADOW, quest.SHADOW_START, quest.ROOMS[quest.SHADOW_START], ferry['arrival_room_area'],
         shadow_door['Translate'], [0., math.pi, 0.]),
        (quest.SPIRIT, quest.SPIRIT_START, quest.ROOMS[quest.SPIRIT_START], 3608457120681157584,
         [26.90, 103.34, -22.28], [0., 1.5707963267948966, 0.]),
        (quest.DEKU, quest.DEKU_START, None, 2323315277028202505, deku['Trans'], deku['Rot']),
        (quest.FIRE, quest.FIRE_START, quest.FIRE_ROOM, fire.FIRE_ROOM_ANCHOR,
         fire_dock['Translate'], [0., 3.141592653589793, 0.]),
        (quest.GERUDO, quest.GERUDO_START, None, archery['point_hash'], archery_position, archery_rotation),
        (quest.ADULT_VALLEY, quest.GERUDO_RESCUE_ROAD, None, None, valley['Trans'], road_facing),
        (quest.CHILD_VALLEY, quest.CHILD_VALLEY_START, None, None, valley['Trans'], valley['Rot']),
    )
    files, report = {}, {}
    for scene, name, room_id, anchor, position, rotation in specs:
        static_path, dynamic_path = (scene_path(scene, layer) for layer in ('Static', 'Dynamic'))
        static, dynamic = (byml.loads(files[path] if path in files else raw(path))
                           for path in (static_path, dynamic_path))
        if room_id is not None:
            if not any(g.get('Dynamic', {}).get('DungeonRoomID') == room_id
                       and any(ref['Reference'] == anchor for ref in g['References']) for g in static['AiGroups']):
                raise ValueError(f'Unexpected arrival room in {scene}')
        actor_id = place_start(start_positions[scene], name, name, static, dynamic, position, rotation, api)
        files[dynamic_path] = byml.dumps(dynamic)
        arrival = {'scene': scene, 'start_pos': name, 'hash': int(actor_id), 'room_id': room_id,
                   'room_anchor_hash': anchor, 'position': position, 'rotation': rotation}
        if name == forest.CHILD_START:
            report[scene]['child'] = arrival
        else:
            report[scene] = arrival
        if scene == DESTINATION:
            child = start_positions[scene][quest.WELL_CHILD_START]
            entrance, = [a for a in dynamic['Actors'] if a['Gyaml'] == 'StartPos'
                         and a.get('Name') == quest.WELL_CHILD_START]
            arrival['child'] = dict(start_pos=quest.WELL_CHILD_START, hash=int(entrance['Hash']),
                                    position=child['Trans'], rotation=child['Rot'])
    report[quest.GERUDO]['approach_route_hash'] = archery['route_hash']
    files[START_POSITIONS] = byml.dumps(start_positions)
    for path in files:
        prototype.reserve(files, resource, raw, path, path)
    return files, report


def add_events(maps, resource, api, speaker_pages, event_donors, *, additional_flows=()):
    from light_temple_finale import ESCAPE

    registrations = {
        flow.WELL_ARRIVE: 'FaroreWindArrive',
        quest.DEKU_BOSS_DOOR_ARRIVE: 'FaroreWindArrive',
        forest.DEPART_EVENT: 'Dm_SY_BancChangeGo',
        forest.ARRIVE_EVENT: 'FaroreWindArrive',
        quest.GERUDO_GO: 'Dm_SY_BancChangeGo',
        quest.GERUDO_ARRIVE: 'FaroreWindArrive',
        quest.CHILD_VALLEY_GO: 'Dm_SY_BancChangeGo',
        quest.CHILD_VALLEY_ARRIVE: 'FaroreWindArrive',
        quest.CHILD_FORTRESS_GO: 'Dm_SY_BancChangeGo',
        quest.CHILD_FORTRESS_ARRIVE: 'FaroreWindArrive',
        shadow_ferry.SAIL_EVENT: 'Dm_SY_BancChangeGo',
        quest.TEST_ARRIVE: 'FaroreWindArrive',
        **{pad[0]: 'Dm_SY_BancChangeGo' for pad in quest.TEST_PADS.values()},
    }
    for site in quest.RETURN_SITES:
        _, depart, arrive = quest.return_names(site)
        registrations.update({depart: 'Dm_SY_BancChangeGo', arrive: 'FaroreWindArrive'})
    speakers = {talk.event_name(speaker): speaker for speaker in (*speaker_pages, *additional_flows)}
    registrations.update(dict.fromkeys(speakers, fortress_visit.TALK_DONOR))
    registrations.update(event_donors)
    result = {}
    for path in talk.REGISTRIES:
        original = maps[path]
        rows = {row['__RowId']: row for row in api.byml.loads(original)}
        for name, donor in registrations.items():
            row = dict(rows[donor], __RowId=name)
            if path == talk.SETTINGS:
                speaker = speakers.get(name)
                entry, chart = (talk.LABEL, speaker) if speaker else (name, 'WarpEvent')
                row.update(EntryPointName=entry, FlowchartFileName=f'Work/Event/EventFlow/{chart}.evfc')
                if name == talk.event_name(ESCAPE):
                    # Scene-change events can run during a fall. Anchor this
                    # instance at Link so it can also be requested without a starter.
                    row['EventBaseSetting'] = rows['FaroreWindArrive']['EventBaseSetting']
            elif name in speakers:
                row.pop('SubFlowList', None)
            if name in rows:
                raise ValueError(f'Event already exists in {path}: {name}')
            rows[name] = row
        carpenter_tent.redirect_talk(rows, path)
        kakariko_gate_greeting.redirect_talk(rows, path)
        result[path] = api.byml.dumps([rows[key] for key in sorted(rows)])
        resource.need(path, resource.get(path) + len(result[path]) - len(original))
    return result


def add_text(maps, resource, api, speaker_pages, lake_speakers):
    import community_hall
    import organ_room_explore
    import housing_localization as localized
    import pond_playarea
    import pond_prize
    import pond_tower
    import light_temple
    import mansion_garden
    import navi_balloon

    result = {}
    additions = {dialogue.POUCH_MESSAGES: MESSAGES, MENU_MESSAGES: flow.MENU_MESSAGES,
                 community_hall.LOCATION_MESSAGES: {community_hall.AREA: community_hall.TITLE,
                                                    mansion_garden.AREA: mansion_garden.TITLE}}
    timing = prototype.BUILD_TIMING_PAGES | prototype.BUILD_TIMING_TEXT
    additions[f'{talk.message_file(prototype.ACTOR)}.msbt'] = quest.CLUES['kakariko'] | fire.PAGES | timing
    private_tables = {f'{talk.message_file(actor)}.msbt': dialogue.make_message_table(
        pages if isinstance(pages, dict) else talk.pages_table(pages)) for actor, pages in speaker_pages.items()}
    intro = f'{talk.message_file(carpenter_tent.INTRO)}.msbt'
    private_tables[intro] = dialogue.make_message_table({'Relocated': carpenter_tent.LINE})
    for journal in mission.MISSIONS.values():
        private_tables[journal.message_path] = dialogue.make_message_table(journal.messages())
    # These speaker tables are present in the archived child overlays.
    # Replace them in the combined adult build, alongside the quest text.
    replacements = {
        speaker['message_file']: dialogue.make_message_table(
            {**talk.pages_table(speaker['speech_pages'] + speaker.get('restored_speech_pages', [])),
             **speaker.get('extra_speech', {})})
        for speaker in lake_speakers
    }
    lake_carpenter = dialogue.make_message_table(prototype.ADULT_CAMP_PAGES['lake'] | prototype.CAMP_CHOICES['lake'])
    replacements[f'{talk.message_file(prototype.LAKE_ACTOR)}.msbt'] = dialogue.append_message_labels(
        lake_carpenter, quest.CLUES['lake'] | timing)
    changed = (set(additions) | set(replacements) | set(private_tables) | set(localized.LABELS)
               | localized.STORY_TRANSLATIONS.keys()
               | {localized.NPC_NAMES, navi_balloon.CHAT, kakariko_gate_greeting.MESSAGE}
               | light_temple.memories.menu_paths())
    english = {key: key.capitalize() for key in localized.NATIVE_NAMES}
    english_archive = maps.get('Mals/USen.Product.110.sarc.zs') or maps.get('Mals/EUen.Product.110.sarc.zs')
    if english_archive:
        english = localized.localized_names(api.zstool.Sarc(english_archive).read(localized.NPC_NAMES))
    delta = dict.fromkeys(changed, 0)
    for path, original in maps.items():
        if not path.startswith('Mals/'):
            continue
        sarc = api.zstool.Sarc(original)
        files = {name: sarc.read(name) for name in sarc.names()}
        before = {name: len(files.get(name, b'')) for name in changed}
        language = Path(path).name.split('.')[0][-2:]
        for name, labels in additions.items():
            if name == community_hall.LOCATION_MESSAGES:
                titles = light_temple.LOCATION_TITLES
                labels = labels | {light_temple.LOCATION: titles.get(language, titles['en'])}
            files[name] = dialogue.append_message_labels(files[name], labels)
        files[dialogue.POUCH_MESSAGES] = pond_prize.update_bag_captions(files[dialogue.POUCH_MESSAGES], dialogue)
        files.update(replacements)
        if private_tables.keys() & files.keys():
            raise ValueError('Private dialogue would replace an existing message table')
        files.update(private_tables)
        locale = Path(path).name.split('.')[0]
        files[navi_balloon.CHAT] = dialogue.append_message_labels(
            files[navi_balloon.CHAT], navi_balloon.messages(files, locale))
        files[fairy_waystone.MESSAGE] = dialogue.make_message_table(fairy_waystone.messages(language))
        sites = (pond_playarea.messages(language) | pond_tower.messages(language)
                 | light_temple.messages(language, locale=locale) | mansion_garden.messages(language)
                 | organ_room_explore.messages(language))
        sites[kakariko_gate_greeting.FLOW] = kakariko_gate_greeting.messages(language)
        for speaker, pages in sites.items():
            files[f'{talk.message_file(speaker)}.msbt'] = dialogue.make_message_table(pages)
        localized.apply(path, files, english)
        light_temple.memories.add_menu_labels(files, language)
        names = {pond_playarea.HOST + '_Name': pond_playarea.host_name(language),
                 pond_tower.HOST + '_Name': pond_tower.host_name(language),
                 mansion_garden.zelda.LINK + '_Name': mansion_garden.zelda.LINK_NAME.get(language, 'Link')}
        files[localized.NPC_NAMES] = dialogue.append_message_labels(files[localized.NPC_NAMES], names)
        if language == 'pt':
            pt_br.apply(files)
        for name, size in before.items():
            delta[name] = max(delta[name], len(files[name]) - size)
        result[path] = api.zsmod.sarc_pack(files, like=original)
        resource.need(path, resource.get(path) + len(result[path]) - len(original))
    for name, size in delta.items():
        resource.need(name, resource.get(name) + size + 8192)
    return result


def add_pedestals(village, lake, raw, scene_path, banc_path, api, landings):
    byml = api.byml
    config = village['report']['placement_adjustments']['forest_temple_warp']

    def load(path):
        return byml.loads(raw(path))

    forest_donor = forest.templates(config, load, scene_path, banc_path)
    spirit_pad, = [a for a in load(scene_path('DesertColossus_Adult', 'Dynamic'))['Actors']
                   if a['Hash'] == quest.SPIRIT_PAD_DONOR and a['Gyaml'] == quest.SPIRIT_PAD]
    preload = next(unit for unit in load(banc_path('GerudoValley_Adult'))['OptimizeChangeBancUnits']
                   if unit['BancParamName'] == quest.GERUDO)
    spirit_donor = (*forest_donor[:5], spirit_pad, preload,
                    {'Trans': landings[quest.GERUDO]['position'], 'Rot': landings[quest.GERUDO]['rotation']})
    lake_pedestal = lake['report']['carpenter_nook']['pedestal']
    forest_pad = dict(config, pad_rotation=config['outbound_pad_rotation'])
    lake_pad = dict(config, position=lake_pedestal['position'], pad_rotation=lake_pedestal['rotation'],
                    source_pad_hash=quest.SPIRIT_PAD_DONOR)
    sites = (
        (village, 'kakariko', ('KakarikoVillage_Child',), forest_pad, forest_donor,
         (forest.DESTINATION, forest.MAIN_START, forest.DEPART_EVENT, forest.ARRIVE_EVENT)),
        (lake, 'lake', ('HyruleField_Adult', 'HyruleField_Child'), lake_pad, spirit_donor,
         (quest.GERUDO, quest.GERUDO_START, quest.GERUDO_GO, quest.GERUDO_ARRIVE)),
    )
    for edition, camp, variants, settings, donor, route in sites:
        maps, report = edition['maps'], edition['report']
        layout = dict(report.get('forest_temple_warp', {}))
        for variant in variants:
            paths = [scene_path(variant, layer) for layer in ('Static', 'Dynamic')]
            static, dynamic = (byml.loads(maps[path]) if path in maps else load(path) for path in paths)
            param = banc_path(variant)
            params = byml.loads(maps[param]) if param in maps else load(param)
            counts = len(static['Actors']), len(dynamic['Actors'])
            used, srts = identity((static, dynamic))
            layout[variant] = forest.place(settings, donor, variant, static, dynamic, params, used, srts, api,
                                           flag=quest.SECRETS[camp], route=route)
            layout[variant]['donor_scene'] = 'DesertColossus_Adult' if camp == 'lake' else forest.DONOR
            maps.update(dict(zip((*paths, param), map(byml.dumps, (static, dynamic, params)), strict=True)))
            if variant in report['scenes']:
                before = dict(zip(paths, counts, strict=True))
                after = dict(zip(paths, (static, dynamic), strict=True))
                for info in report['scenes'][variant]:
                    path = info['path']
                    info['added'] += len(after[path]['Actors']) - before[path]
        report['pedestals'] = layout
    return forest_donor


def add_returns(village, lake, files, raw, resource, scene_path, api, entrance, temple, well_position):
    byml = api.byml
    start_positions = byml.loads(files[START_POSITIONS])
    templates, arrivals, placements = {}, {}, {}
    for site, edition in (('Kakariko', village), ('Lake', lake), (quest.LIGHT_RETURN, None)):
        name = quest.return_names(site)[0]
        if edition is None:
            scene = quest.RETURN_SITES[site][0]
            stock = byml.loads(raw(scene_path(scene, 'Static')))
            anchor, = [a for a in stock['Actors'] if a['Hash'] == temple['arrival_anchor']
                       and a.get('Name') == 'StandPosAfterSwordDiscovery']
            position, rotation = anchor['Translate'], anchor['Rotate']
            maps = files
        else:
            position, rotation = quest.RETURN_ARRIVALS[site]
            maps = edition['maps']
        donor_scene, model, donor_hash = quest.RETURN_MODELS[site]
        source = byml.loads(raw(scene_path(donor_scene, 'Dynamic')))
        marker, = [a for a in source['Actors'] if a['Gyaml'] == model and a['Hash'] == donor_hash]
        templates[site] = (*entrance[:5], marker, None, {'Rot': rotation, 'Trans': position})
        for variant in quest.RETURN_SITES[site]:
            static_path, dynamic_path = (scene_path(variant, layer) for layer in ('Static', 'Dynamic'))
            static, dynamic = (byml.loads(maps[path]) if path in maps else byml.loads(raw(path))
                               for path in (static_path, dynamic_path))
            landing, facing = position, rotation
            if site == quest.LIGHT_RETURN and variant != scene:
                # Use the stock song landing in the adult Temple of Time.
                prelude = start_positions[variant]['LightPrelude']
                landing, facing = prelude['Trans'], prelude['Rot']
            actor_id = place_start(start_positions[variant], name, f'{variant}/{name}', static, dynamic,
                                   landing, facing, api)
            maps[dynamic_path] = byml.dumps(dynamic)
            arrivals[variant] = {'start_pos': name, 'hash': actor_id, 'position': landing, 'rotation': facing}
            if site == quest.LIGHT_RETURN:
                if variant == scene:
                    arrivals[variant]['source_anchor'] = int(anchor['Hash'])
                else:
                    arrivals[variant]['source_start'] = 'LightPrelude'
            else:
                for info in edition['report']['scenes'].get(variant, []):
                    if info['path'] == dynamic_path:
                        info['added'] += 1

    config = village['report']['placement_adjustments']['forest_temple_warp']
    for key, (site, position) in quest.RETURN_PADS.items():
        scene, _, flag, _, _ = quest.SPELLS[key]
        name, depart, arrive = quest.return_names(site)
        child, adult, *_ = quest.RETURN_SITES[site]
        static_path, dynamic_path = (scene_path(scene, layer) for layer in ('Static', 'Dynamic'))
        static, dynamic = byml.loads(raw(static_path)), byml.loads(files[dynamic_path])
        used, srts = identity((static, dynamic))
        split = key in quest.LIGHT_RETURN_PADS
        adult_only = key in quest.ADULT_RETURN_PADS
        settings = dict(config, position=position)
        if key == 'Deku':
            settings.update(pad_scale=.22, trigger_scale=[.65, 1., .65])
        if key in quest.RETURN_PAD_ROOMS:
            settings['room_id'] = quest.RETURN_PAD_ROOMS[key]
        report = forest.place(settings, templates[site], scene, static, dynamic,
                              None, used, srts, api, flag=flag, route=(adult, name, depart, arrive),
                              child_destination=adult if adult_only else child, hidden_until_known=True,
                              age='adult' if adult_only else None)
        variants = quest.RETURN_SITES[site][1:] if adult_only else quest.RETURN_SITES[site]
        placements[key] = dict(report, scene=scene, site=site, destination_variants=variants,
                               donor_scene=quest.RETURN_MODELS[site][0])
        if 'room_id' in settings:
            placements[key]['room_id'] = settings['room_id']
        if split:
            site = quest.LIGHT_RETURN
            hall = quest.RETURN_SITES[site][0]
            name, depart, arrive = quest.return_names(site)
            child_pad = forest.place(settings, templates[site], scene, static, dynamic, None, used, srts, api,
                                     flag=flag, route=(hall, name, depart, arrive), age='child')
            placements[key]['child'] = dict(child_pad, site=site, destination_variants=(hall,),
                                            room_id=settings['room_id'], donor_scene=quest.RETURN_MODELS[site][0])
        files.update({static_path: byml.dumps(static), dynamic_path: byml.dumps(dynamic)})

    site = 'Kakariko'
    adult, _ = variants = quest.RETURN_SITES[site][1:]
    name, depart, arrive = quest.return_names(site)
    pads = {}
    maps = village['maps']
    for variant in variants:
        static_path, dynamic_path = (scene_path(variant, layer) for layer in ('Static', 'Dynamic'))
        static, dynamic = (byml.loads(maps[path]) for path in (static_path, dynamic_path))
        used, srts = identity((static, dynamic))
        settings = dict(config, position=well_position)
        report = forest.place(settings, templates[site], variant, static, dynamic, None, used, srts, api,
                              flag=flags.FARORE_WELL, route=(adult, name, depart, arrive),
                              age='adult', placement_name='WellReturn')
        pads[variant] = dict(report, scene=variant, site=site, destination_variants=variants,
                             donor_scene=quest.RETURN_MODELS[site][0])
        maps.update({static_path: byml.dumps(static), dynamic_path: byml.dumps(dynamic)})
        for info in village['report']['scenes'].get(variant, []):
            if info['path'] == static_path:
                info['added'] += len(report['static_actors']) + 1
    placements['Well'] = dict(pads[adult], variants=pads)

    files[START_POSITIONS] = byml.dumps(start_positions)
    prototype.reserve(files, resource, raw, START_POSITIONS, START_POSITIONS)
    return placements, arrivals


def add_camp_arrivals_and_reset_pedestals(village, lake, files, raw, resource, scene_path, entrance, layout, api):
    byml = api.byml
    maps, report = village['maps'], village['report']
    config = report['placement_adjustments']['forest_temple_warp']
    starts = byml.loads(files[START_POSITIONS])
    landing, rotation = layout['arrival'], layout['rotation']
    arrival = {'Trans': landing, 'Rot': rotation}
    donors = {}
    for key, (_, emblem) in quest.TEST_PADS.items():
        scene, model, actor_id = quest.RETURN_MODELS[emblem]
        actors = byml.loads(raw(scene_path(scene, 'Dynamic')))['Actors']
        marker, = [a for a in actors if a['Gyaml'] == model and a['Hash'] == actor_id]
        donors[key] = (*entrance[:5], marker, None, arrival)
    report['test_pedestals'] = layouts = {}
    for variant in quest.RETURN_SITES['Kakariko']:
        paths = [scene_path(variant, layer) for layer in ('Static', 'Dynamic')]
        static, dynamic = (byml.loads(maps[path]) for path in paths)
        original = [len(layer['Actors']) for layer in (static, dynamic)]
        start_id = place_start(starts[variant], quest.TEST_START, f'{variant}/{quest.TEST_START}',
                               static, dynamic, landing, rotation, api)
        display_id = place_start(starts[variant], quest.DISPLAY_START, f'{variant}/{quest.DISPLAY_START}',
                                 static, dynamic, layout['display_arrival'], layout['display_rotation'], api)
        used, srts = identity((static, dynamic))
        pads = {}
        for key, (event, _) in quest.TEST_PADS.items():
            pads[key] = forest.place(dict(config, position=layout[key]), donors[key], variant, static, dynamic,
                                     None, used, srts, api, flag=None,
                                     route=(variant, quest.TEST_START, event, quest.TEST_ARRIVE),
                                     placement_name=key + 'Pedestal')
        layouts[variant] = {'pads': pads, 'start_hash': start_id, 'display_start_hash': display_id}
        maps.update(dict(zip(paths, map(byml.dumps, (static, dynamic)), strict=True)))
        delta = {path: len(layer['Actors']) - before
                 for path, layer, before in zip(paths, (static, dynamic), original, strict=True)}
        for layer in report['scenes'].get(variant, []):
            layer['added'] += delta[layer['path']]

    field = mission.LAKE_BANC
    static_path, dynamic_path = (scene_path(field, layer) for layer in ('Static', 'Dynamic'))
    static, dynamic = (byml.loads(lake['maps'][path]) for path in (static_path, dynamic_path))
    camp = lake['report']['carpenter_prototype']['placements'][field]['carpenter']['position']
    x, y, z = mission.LAKE_LANDING
    facing = [0., math.atan2(camp[0] - x, camp[2] - z), 0.]
    lake_start = place_start(starts[field], mission.LAKE_START, f'{field}/{mission.LAKE_START}',
                             static, dynamic, [x, y, z], facing, api)
    lake['maps'][dynamic_path] = byml.dumps(dynamic)
    next(layer for layer in lake['report']['scenes'][field] if layer['path'] == dynamic_path)['added'] += 1
    def summary(site):
        journal = mission.MISSIONS[site]
        return {'name': journal.name, 'title': journal.title, 'build_price': mission.PRICE,
                'registry': mission.REGISTRY, 'objectives': list(dict.fromkeys(stage.objective for stage in journal.stages))}

    village['report']['carpenter_mission'] = dict(summary('kakariko'), build_start=quest.TEST_START)
    lake['report']['carpenter_mission'] = dict(summary('lake'), build_start=mission.LAKE_START, build_start_hash=lake_start)
    files[START_POSITIONS] = byml.dumps(starts)
    prototype.reserve(files, resource, raw, START_POSITIONS, START_POSITIONS)


def add_deku_fences(config, files, raw, resource, scene_path, tables, api):
    from lake_details import place

    static_path, dynamic_path = (scene_path(quest.DEKU, layer) for layer in ('Static', 'Dynamic'))
    static, dynamic = (api.byml.loads(files[path]) for path in (static_path, dynamic_path))
    source = config['source_actor']
    donor, = [a for a in dynamic['Actors'] if a['Hash'] == config['source_hash'] and a['Gyaml'] == source]
    actor = DEKU_FENCE
    pack, asset = api.static_props.make(actor, source, config['shape'], tables, resource, raw, api)
    files.update(pack)
    archive = api.zstool.Sarc(pack[f'Pack/Actor/{actor}.pack.zs'])
    shape = api.byml.loads(archive.read(api.paths(actor)['shape']))
    scale = config['scale']
    base_offset = -shape['AutoCalc']['Min']['Y'] * scale[1]
    used, srts = identity((static, dynamic))
    placements = {}
    for door, spec in config['doors'].items():
        anchor, = [a for a in static['Actors'] if a['Hash'] == spec['anchor']]
        x, _, z = anchor['Translate']
        position = [x, spec['floor'] + base_offset - .04 - spec.get('sink', 0.), z + spec['z_offset']]
        placement = place(dynamic, actor, f'{quest.DEKU}/AdultFence/{door}', position, [0.] * 3,
                          scale, used, srts, api)
        dynamic['Actors'][-1].update(Presence=quest.presence(quest.CHILD, negated=True),
                                     Dynamic={'DefaultDungeonRoomIndex': spec['room_id']})
        placements[door] = dict(placement, room_id=spec['room_id'], anchor=int(anchor['Hash']))
    files[dynamic_path] = api.byml.dumps(dynamic)
    return dict(asset, source_scene=dynamic_path, source_hash=int(donor['Hash']), placements=placements)


def move_blueprints(edition, layouts, files, model, scene_path, api):
    """Reuse the original chest placements and logic IDs at the quest destinations."""
    byml = api.byml
    maps, report = edition['maps'], edition['report']
    camp = report['carpenter_prototype']
    chests = camp['chests']
    if chests.keys() != layouts.keys():
        raise ValueError('Missing a dungeon location for a carpenter blueprint')
    originals = {}
    for variant in camp['placements']:
        path = scene_path(variant, 'Static')
        static = byml.loads(maps[path])
        for letter, chest in chests.items():
            actor, = [a for a in static['Actors'] if a['Hash'] == chest['hash']]
            group, = [g for g in static['AiGroups'] if g['Hash'] == chest['group_hash']]
            original = originals.setdefault(letter, (actor, group))
            if any(not byml.same(a, b) for a, b in zip(original, (actor, group), strict=True)):
                raise ValueError(f'Inconsistent Blueprint {letter} chest between camp variants')
            static['Actors'].remove(actor)
            static['AiGroups'].remove(group)
        maps[path] = byml.dumps(static)
        next(info for info in report['scenes'][variant] if info['path'] == path)['added'] -= len(chests)

    for letter, chest in chests.items():
        actor, group = originals[letter]
        layout = layouts[letter]
        room, age = layout.get('room_id'), layout['age']
        if age not in ('child', 'adult'):
            raise ValueError(f'Unexpected age for Blueprint {letter}: {age}')
        x, y, z, yaw = layout['transform']
        rotation = [0., math.radians(yaw), 0.]
        position = api.static_props.fit(model, [x, z], y, rotation, actor['Scale'], api)
        actor.update(Translate=position, Rotate=rotation, Presence=quest.presence(quest.CHILD, negated=age == 'adult'))
        if room is None:
            scenes, outputs = layout['scenes'], maps
            chest['variants'] = scenes
        else:
            scenes, outputs = (layout['scene'],), files
            actor['Dynamic']['DefaultDungeonRoomIndex'] = room
            chest.update(room_id=room, room_anchor_hash=layout['room_anchor_hash'])
        for scene in scenes:
            static_path, dynamic_path = (scene_path(scene, layer) for layer in ('Static', 'Dynamic'))
            static, dynamic = (byml.loads(outputs[path]) for path in (static_path, dynamic_path))
            if room is not None and not any(g.get('Dynamic', {}).get('DungeonRoomID', 0) == room
                                           and any(ref['Reference'] == layout['room_anchor_hash'] for ref in g['References'])
                                           for g in static['AiGroups']):
                raise ValueError(f'Unexpected dungeon room for Blueprint {letter}')
            used, srts = identity((static, dynamic))
            if actor['Hash'] in used or group['Hash'] in used or actor['SRTHash'] in srts:
                raise ValueError(f'Blueprint {letter} collides with an existing placement')
            static['Actors'].append(actor)
            static['AiGroups'].append(group)
            static['AiGroups'].sort(key=lambda g: g['Hash'])
            outputs[static_path] = byml.dumps(static)
            if room is None:
                next(info for info in report['scenes'][scene] if info['path'] == static_path)['added'] += 1
        chest.update(scene=scenes[0], age=age, position=position, rotation=rotation)

        # Both overlays carry these rooms, so either can resolve their rewards.
        reward = chest['reward']
        for path in (chest['logic'], f'Pack/Actor/{reward}.pack.zs', *(icon.format(reward) for icon in prototype.REWARD_ICONS)):
            files[path] = maps[path]


def add(village, lake, shared, resource, raw, scene_path, banc_path, api, *, blueprints, archery, gerudo_chests, forest_chests,
        guard_dialogue, captain_config, owl_config, courtyard, ferry, spirit_ladder, temple, well_position, deku_fences,
        fire_chest, test_pedestals, well_encounter, extra_speaker_pages, waystone_config, event_donors):
    """Put the quest into both compatible Longshot packages."""
    import community_hall
    import organ_room_explore
    import mansion_garden
    import pond_prize
    import pond_round
    import pond_tower
    import light_temple
    import sheik_blade

    k_maps, l_maps = village['maps'], lake['maps']
    files, landings = add_arrivals(raw, resource, scene_path, api, archery, ferry, courtyard, well_encounter)
    valley_paths = tuple(scene_path(quest.CHILD_VALLEY, layer) for layer in ('Static', 'Dynamic'))
    valley_paths += (banc_path(quest.CHILD_VALLEY),)
    valley_static, valley_dynamic, valley_params = [api.byml.loads(files[path] if path in files else raw(path))
                                                   for path in valley_paths]
    adult_valley = quest.ADULT_VALLEY
    donors = [api.byml.loads(raw(path)) for path in (
        scene_path(adult_valley, 'Static'), scene_path(adult_valley, 'Dynamic'), banc_path(adult_valley))]
    used, srts = identity((valley_static, valley_dynamic))
    valley_return = fortress_visit.valley_return(valley_static, valley_dynamic, valley_params,
                                                 *donors, used, srts, api)
    for path, data in zip(valley_paths, (valley_static, valley_dynamic, valley_params), strict=True):
        files[path] = api.byml.dumps(data)
    path = fortress_visit.RETURN_LOGIC
    files[path] = (talk.ASSETS / Path(path).name).read_bytes()
    prototype.reserve(files, resource, raw, path, forest.ENTRANCE_LOGIC)
    path = carpenter_tent.TENT_LOGIC
    files[path] = (talk.ASSETS / Path(path).name).read_bytes()
    prototype.reserve(files, resource, raw, path, path)
    path = talk.flow_path(carpenter_tent.INTRO)
    files[path] = (talk.ASSETS / Path(path).name).read_bytes()
    resource.need(path, len(files[path]) + 8192)
    path = kakariko_gate_greeting.PATH
    files[path] = kakariko_gate_greeting.build_flow()
    resource.need(path, len(files[path]) + 8192)
    entrance = add_pedestals(village, lake, raw, scene_path, banc_path, api, landings)
    returns, return_arrivals = add_returns(village, lake, files, raw, resource, scene_path, api, entrance, temple,
                                          well_position)
    add_camp_arrivals_and_reset_pedestals(village, lake, files, raw, resource, scene_path, entrance, test_pedestals, api)
    fairy_waystone.add_starts(lake, waystone_config, files, START_POSITIONS, raw, scene_path, api)
    prototype.reserve(files, resource, raw, START_POSITIONS, START_POSITIONS)
    for flag, age in (*quest.PEDESTAL_GATES, (None, None)):
        path = forest.gate_path(flag, age)
        files[path] = (talk.ASSETS / Path(path).name).read_bytes()
        prototype.reserve(files, resource, raw, path, forest.ENTRANCE_LOGIC)

    tables = {path: api.byml.loads(shared[path]) for path in (api.fmt.ACTORINFO, api.fmt.GAMEACTORINFO)}
    model = next(row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == prototype.CHEST)
    chests = {}
    chest_sites = {forest.DESTINATION: list(forest_chests.items()), quest.GERUDO: []}
    for key, layout in gerudo_chests.items():
        chest_sites.setdefault(layout['scene'], []).append((key, layout))
    for name, placements in chest_sites.items():
        static_path, dynamic_path = (scene_path(name, part) for part in ('Static', 'Dynamic'))
        static, dynamic = (api.byml.loads(files[path] if path in files else raw(path))
                           for path in (static_path, dynamic_path))
        used, srts = identity((static, dynamic))
        if name == quest.GERUDO:
            native_guards = {a['Gyaml'] for scene in (static, dynamic) for a in scene['Actors']
                             if a['Gyaml'].startswith('Npc_Gerudo_')}
            if native_guards != guard_dialogue.keys():
                raise ValueError(f'Fortress dialogue does not cover its guard types: {native_guards ^ guard_dialogue.keys()}')
            disabled, guard_logic, rescue_calls, exits = fortress_visit.gate(static, dynamic, used, srts, api)
            captain = fortress_visit.add_captain(captain_config, static, used, srts, files, tables,
                                                 resource, raw, api, source_scene=static_path)
            posts = {a['Hash']: a for a in static['Actors']}
            riding_staff = {}
            for guard, (actor_id, _) in fortress_visit.RIDING_STAFF.items():
                actor = posts[actor_id]
                if actor['Gyaml'] != guard or 'Presence' in actor:
                    raise ValueError(f'Unexpected riding-area post for {guard}')
                riding_staff[guard] = {'actor': guard, 'hash': actor_id, 'position': actor['Translate']}
            owl_files, owl = fortress_visit.add_owl(owl_config, static, dynamic, used, srts,
                                                   landings[name]['position'], tables, resource, raw, scene_path, api,
                                                   scene=name, actor=fortress_visit.OWL)
            files.update(owl_files)
            files[dynamic_path] = api.byml.dumps(dynamic)
            donors = guard_logic | rescue_calls | {exit['logic']: forest.ENTRANCE_LOGIC for exit in exits.values()}
            donors[fortress_visit.TRAINING_GATE] = fortress_visit.TRAINING_GATE
            for path, donor in donors.items():
                files[path] = (talk.ASSETS / Path(path).name).read_bytes()
                prototype.reserve(files, resource, raw, path, donor)
        if name == forest.DESTINATION:
            room_id = courtyard['room_id']
            baba, = [a for a in dynamic['Actors'] if a['Hash'] == courtyard['dekubaba_hash']
                     and a['Gyaml'] == 'Enemy_Dekubaba' and a['Dynamic']['DefaultDungeonRoomIndex'] == room_id]
            if 'Presence' in baba:
                raise ValueError('Unexpected Forest Temple courtyard Deku Baba presence')
            baba['Presence'] = quest.presence(quest.CHILD, negated=True)
            child = landings[name]['child']
            perch = dict(owl_config['perch'], **courtyard['perch'])
            # View-right is forward cross up. The arrival faces local +Z.
            perch['position'] = api.local_offset(perch['position'], child['rotation'],
                                                 [-perch['arrival_right_m'], 0., 0.])
            forest_owl_config = dict(owl_config, perch=perch)
            owl_files, forest_owl = fortress_visit.add_owl(
                forest_owl_config, static, dynamic, used, srts, child['position'],
                tables, resource, raw, scene_path, api, scene=name, actor=fortress_visit.FOREST_OWL, room_id=room_id)
            files.update(owl_files)
            files[dynamic_path] = api.byml.dumps(dynamic)
            for path in forest.CHILD_LOGIC:
                files[path] = (talk.ASSETS / Path(path).name).read_bytes()
                prototype.reserve(files, resource, raw, path, path)
        for key, layout in placements:
            chest_files, chest = place_chest(key, static, layout, raw, resource, model, used, srts, api)
            chests[key] = dict(chest, scene=name)
            files.update(chest_files)
        static['AiGroups'].sort(key=lambda group: group['Hash'])
        files[static_path] = api.byml.dumps(static)

    for edition, layouts in zip((village, lake), blueprints, strict=True):
        move_blueprints(edition, layouts, files, model, scene_path, api)
    shadow_route = shadow_ferry.add(ferry, files, raw, resource, scene_path, tables, identity, api)
    spirit_route = add_spirit_pit_ladder(spirit_ladder, shadow_route['ladder']['hash'], landings[quest.SPIRIT],
                                       files, raw, scene_path, api)
    deku_route = add_deku_fences(deku_fences, files, raw, resource, scene_path, tables, api)

    variants = tuple(village['report']['carpenter_prototype']['placements'])
    camp = village['report']['placement_adjustments']['refresh']
    village_chest, water = fire.place_village(k_maps, variants, scene_path, raw, model, identity, api,
                                            transform=camp['fire_waypoint_chest'])
    field_stream = fire.place_field_stream(l_maps, scene_path, raw, identity, api)
    next(scene for scene in lake['report']['scenes'][field_stream['scene']]
         if scene['path'] == field_stream['path'])['added'] += 1
    chests['Fire'] = village_chest
    path = village_chest['logic']
    files[path] = (talk.ASSETS / Path(path).name).read_bytes()
    prototype.reserve(files, resource, raw, path, fire.LOCK_DONOR)
    blueprint, trial = fire.place_trial(files, raw, resource, scene_path, model, tables, identity, api, fire_chest)
    for variant, additions in water.items():
        by_layer = {scene_path(variant, 'Static'): 1}
        for placement in additions:
            path = scene_path(variant, placement['layer'])
            by_layer[path] = by_layer.get(path, 0) + 1
        for scene in village['report']['scenes'][variant]:
            scene['added'] += by_layer.get(scene['path'], 0)

    for name in AGE_NEUTRAL_SCENES:
        path = banc_path(name)
        setting = api.byml.loads(raw(path))
        setting['IsForceSwitchChildOrAdult'] = False
        files[path] = api.byml.dumps(setting)

    reward_models = {key: (item['reward'], MODEL) for key, item in chests.items()}
    reward_models['E'] = (fire.REWARD, prototype.REWARD_MODEL)
    reward_models.update({reward: (reward, nayru.MODEL) for _, reward, _ in nayru.CHESTS.values()})
    reward, registry = prototype.add_chest_rewards(tables, resource, raw, api, reward_models=reward_models,
                                                  pouch_registry=k_maps[prototype.POUCH_ACTOR_INFO])
    for assets in reward.values():
        files.update(assets)
    for path, rows in tables.items():
        original_size = len(shared[path])
        shared[path] = api.byml.dumps(sorted(rows, key=lambda row: row['__RowId']))
        resource.need(path, resource.get(path) + len(shared[path]) - original_size)

    chest_ids = {key: item['hash'] for edition in (village, lake)
                 for key, item in edition['report']['carpenter_prototype']['chests'].items()}
    # Keep save records in spell order even when a chest moves to another scene.
    new_chests = [chests[key] for key in quest.SPELLS if key != 'Well'] + [blueprint]
    if set(flow.reset_chests()) != {*chest_ids.values(), chests['Well']['hash'], *(c['hash'] for c in new_chests)}:
        raise ValueError('The quest reset must clear every placed reward chest')
    for actor in prototype.CAMP_ACTORS.values():
        path = talk.flow_path(actor)
        files[path] = (talk.ASSETS / f'{actor}.secret.bfevfl').read_bytes()
        resource.need(path, len(files[path]) + 8192)
    fortress_pages = {fortress_visit.OWL: owl_config['speech_pages'],
                      fortress_visit.FOREST_OWL: courtyard['speech_pages']}
    wait = api.byml.loads(raw(fortress_visit.schedule_path('Npc_Gerudo_001')))['DefaultSchedule']['ActionSchedule']
    stock_game_data = raw(flags.PATH)
    import lake_epona

    stock_records = api.zstool.Byml(stock_game_data).root['Data']['BoolExp']
    stock_expressions = {entry['Hash'] for entry in stock_records}
    schedule_expressions = {lake_epona.PONY_AT_RANCH: lake_epona.ranch_expression(stock_records)}
    for guard, pages in guard_dialogue.items():
        guard_actor = fortress_visit.speaker(guard)
        fortress_pages[guard_actor] = pages
        path = fortress_visit.schedule_path(guard)
        stock_schedule = api.byml.loads(raw(path))
        parent = fortress_visit.inherited_schedule(stock_schedule, raw, api)
        actions = wait if guard in fortress_visit.RIDING_STAFF else None
        files[path] = api.byml.dumps(fortress_visit.child_schedule(
            stock_schedule, guard, parent, schedule_expressions, stock_expressions, actions=actions))
        prototype.reserve(files, resource, raw, path, path)
        path = talk.flow_path(guard_actor)
        files[path] = (talk.ASSETS / Path(path).name).read_bytes()
        resource.need(path, len(files[path]) + 8192)
    from community_hall import AREA as hall_area
    schedule_expressions[flags.HALL_PAIR] = [
        (0, flags.name_hash(flags.LOADED[project])) for project in flags.SITES['lake']
    ] + [(3,)]

    game_data = flags.add(stock_game_data, chest_ids, farore_chest_id=chests['Well']['hash'],
                          secrets=quest.SECRETS.values(),
                          upgrades=((item['hash'], item['unlock_flag']) for item in new_chests),
                          extra_flags=(flags.FIRE_CHEST_KEY, flags.DRAIN_PENDING, flags.DRAIN_FLOWING,
                                       flags.ALL_PROJECTS_BUILT, flags.GERUDO_DODONGO_DEFEATED),
                          journal=True, schedule_expressions=schedule_expressions,
                          transient_flags=(*((name, shadow_ferry.DEPARTURE_FLAG)
                                           for name in (pond_round.ACTIVE, ferry_witches.INTRO_FLAG, ferry_witches.LEAVE_FLAG,
                                                        *(wave['flag'] for wave in
                                                          shadow_route['witches']['bubble_waves']),
                                                        *pond_round.FENCE_FLAGS, pond_tower.ACTIVE,
                                                        *pond_round.OBJECTIVE_FLAGS.values(),
                                                        *light_temple.spell.FLAGS,
                                                        *pond_tower.PICKUP_FLAGS, flags.HALL_EVENING,
                                                        OPERATOR_HOME_FLAG)),
                                           *((name, light_temple.echo.FLAG_DONOR) for name in light_temple.echo.FLAGS),
                                           (mansion_garden.sages.LEGACY_FOUNTAIN_MOVING, shadow_ferry.DEPARTURE_FLAG),
                                           *((name, light_temple.echo.FLAG_DONOR) for name in light_temple.rauru.FLAGS),
                                           (light_temple.echo.CUBE_RESTORE, light_temple.echo.FLAG_DONOR),
                                           (light_temple.spell.SUMMON_REQUESTED, shadow_ferry.DEPARTURE_FLAG),
                                           (construction.AUTOSAVE_BLOCKED, light_temple.echo.FLAG_DONOR),
                                           (nayru.LOWER_GATE, light_temple.echo.FLAG_DONOR),
                                           *((name, light_temple.echo.FLAG_DONOR)
                                             for name in (*light_temple.realm.STORY_FLAGS,
                                                          light_temple.RETIRED_TORCH_FLAG))),
                          transient_floats=((ferry_witches.HULL_X, shadow_route['witches']['rail_start'][0]),),
                          transient_vectors=light_temple.echo.VECTORS,
                          mirror_ids=light_temple.mirror_ids(),
                          encounter_progress=(flags.RETIRED_CHEST_PROGRESS,
                                              (None, flags.WELL_DARK_LINK_DEFEATED),
                                              (None, pond_prize.CLAIMED),
                                              (None, light_temple.REACHED),
                                              (None, pond_prize.BAG_DUE),
                                              (None, pond_prize.RESET_USED)),
                          saved_ints=(*pond_prize.SAVED_INTS, *pond_tower.SAVED_BEST),
                          transient_ints=(light_temple.combat.phantom.WOUND_COUNT, light_temple.realm.FAIRY_BANISH_COUNT,
                                          light_temple.combat.phantom.HIT_STREAK,
                                          *mansion_garden.finale.AMMO_STOCK.values(),
                                          *mansion_garden.zelda.outfit_state.TRANSIENT_INTS),
                          defeat_counters=pond_round.DEFEAT_KEYS,
                          locations=(hall_area, mansion_garden.AREA, light_temple.LOCATION),
                          independent_flags=(flags.HALL_CLOCK_SHIFTED, *light_temple.SAVED_FLAGS,
                                             *mansion_garden.sages.FLAGS, light_temple.combat.PHANTOM.flag,
                                             *light_temple.realm.LEGACY_FLAGS, *light_temple.PROGRESS_FLAGS,
                                             f'IsVisitLocation.{mansion_garden.AREA}',
                                             *light_temple.combat.STALCHILD_REINFORCEMENTS,
                                             nayru.WELCOME_COMPLETE),
                          late_upgrades=nayru.save_records(),
                          trailing_transient_flags=tuple((name, light_temple.echo.FLAG_DONOR)
                                                         for name in mansion_garden.finale.FLAGS),
                          trailing_saved_flags=(*mansion_garden.zelda.SAVED_FLAGS, *light_temple.RETIRED_SHADOW_KEY_FLAGS,
                                                mansion_garden.zelda.RETIRED_LIGHT_ARROW_ACCESS),
                          final_saved_flags=(*flags.HIDE_PROJECT.values(), f'IsVisitLocation.{light_temple.LOCATION}'),
                          final_transient_flags=tuple((name, light_temple.echo.FLAG_DONOR) for name in (
                              light_temple.realm.KNOCKDOWN_POSE_VISIBLE, *mansion_garden.finale.EXTRA_TRANSIENT_FLAGS,
                              light_temple.realm.RECOVERY_POSE_VISIBLE)),
                          append_saved_flags=(light_temple.FINISHED_ONCE, *mansion_garden.epilogue.SAVE_FLAGS,
                                              *mansion_garden.zelda.outfit_state.SAVED_FLAGS),
                          append_transient_flags=tuple((name, light_temple.echo.FLAG_DONOR)
                                                       for name in (*mansion_garden.zelda.outfit_state.TRANSIENT_FLAGS,
                                                                    *mansion_garden.finale.WARDROBE_FLAGS,
                                                                    lake_epona.RETIRED_LAKE_FLAG,
                                                                    sheik_blade.HIDE_MASTER_SHEATH)))
    files.update({FLOW: (talk.ASSETS / flow.ASSET).read_bytes(), flags.PATH: game_data,
                  construction.ON_LOAD: (talk.ASSETS / flow.ARRIVAL_SEQUENCE).read_bytes(),
                  prototype.POUCH_ACTOR_INFO: registry})
    pond_prize.add_sequences(files, resource, raw, talk.ASSETS, api)
    resource.need(FLOW, len(files[FLOW]) + 8192)
    prototype.reserve(files, resource, raw, flags.PATH, flags.PATH)
    sequence = construction.ON_LOAD
    resource.need(sequence, resource.get(sequence) + len(files[sequence]) - len(k_maps[sequence]))
    speaker_pages = fortress_pages | extra_speaker_pages | {
        ferry_witches.SPEECH: ferry_witches.PAGES, ferry_witches.INTRO: ferry_witches.INTRO_PAGES}
    event_donors = event_donors | {
        ferry_witches.EVENT: ferry_witches.EVENT_DONOR, ferry_witches.INTRO_EVENT: ferry_witches.INTRO_EVENT_DONOR}
    outfits = mansion_garden.zelda.outfit_state
    outfit_arrivals = outfits.ARRIVALS
    arrivals = (*outfit_arrivals, *outfits.SONG_ARRIVALS)
    event_donors.update(dict.fromkeys(map(talk.event_name, arrivals), 'FaroreWindArrive'))
    for actor in (fairy_waystone.STONE, *outfit_arrivals):
        path = talk.flow_path(actor)
        files[path] = (talk.ASSETS / Path(path).name).read_bytes()
        resource.need(path, len(files[path]) + 65536)
    files.update(add_events(l_maps, resource, api, speaker_pages, event_donors,
                            additional_flows=(fortress_visit.CHILD_CAPTAIN,
                                              *arrivals, *light_temple.FLOWS,
                                              *community_hall.FLOWS, *mansion_garden.FLOWS,
                                              *organ_room_explore.FLOWS)))
    lake['report']['carpenter_prototype']['dialogue'] = prototype.ADULT_CAMP_PAGES['lake']
    lake_speakers = [lake['report'][name] for name in ('mask_hint_man', 'itchy_woman', 'wounded_soldier')]
    files.update(add_text(l_maps, resource, api, speaker_pages, lake_speakers))
    files.update(mission.package(resource, raw, api, bootup_updates=light_temple.temple_music_bootup(raw, api)))
    for maps in (k_maps, l_maps):
        maps.update(files)
    for edition in (village, lake):
        edition['report']['warp_arrivals'] = landings
        edition['report']['shadow_ferry'] = shadow_route
        edition['report']['spirit_pit_ladder'] = spirit_route
        edition['report']['deku_fences'] = deku_route
        edition['report']['farore_well'] = {'chest': chests['Well'], 'arrival': landings[DESTINATION], 'event_flow': FLOW}
        edition['report']['pedestal_quest'] = {'secrets': quest.SECRETS, 'ownership_flag': quest.FARORE,
                                              'upgrade_chests': chests, 'fortress_child_hidden': disabled,
                                              'fortress_guard_logic': guard_logic, 'fortress_exits': exits,
                                              'fortress_rescue_call_logic': rescue_calls,
                                              'fortress_child_dialogue': {g: talk.event_name(fortress_visit.speaker(g))
                                                                          for g in guard_dialogue},
                                              'fortress_child_captain': captain,
                                              'fortress_riding_staff': riding_staff,
                                              'fortress_owl': owl,
                                              'forest_courtyard': {'owl': forest_owl, 'adult_baba': courtyard['dekubaba_hash']},
                                              'forest_child_corridors': list(forest.CORRIDOR_LOGIC),
                                              'forest_child_shortcut_lift': forest.SHORTCUT_LIFT_LOGIC,
                                              'forest_adult_basement_lift': (forest.BASEMENT_LIFT_LOGIC,
                                                                             forest.BASEMENT_LIFT_INTRO),
                                              'forest_child_lit_torches': forest.MAIN_ROOM_TORCHES,
                                              'valley_child_return': valley_return,
                                              'return_pedestals': returns, 'return_arrivals': return_arrivals}
        edition['report']['blueprint_e'] = {'chest': blueprint, 'fire_trial': trial, 'water_actors': water,
                                            'await_reload': flags.DRAIN_PENDING, 'flowing': flags.DRAIN_FLOWING}
    lake['report']['blueprint_e']['field_stream'] = field_stream
