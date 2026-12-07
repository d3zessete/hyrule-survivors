#!/usr/bin/env python3
"""Build the HylianSurvivors mod."""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import tempfile
import zlib

import adult_changes
import bowling_schedule
import carpenter_construction as construction
import carpenter_flags as flags
import carpenter_prototype
import housing_residents
import farore_well
import fairy_waystone
import lake_epona
import character_patrol
import character_talk
import navi_balloon
import neighborhood
import pedestal_finish
import plant_inspection
import waystone_travel

PACKAGE_NAME = 'HylianSurvivors'
KAKARIKO = ('KakarikoVillage_Adult', 'KakarikoVillage_Adult_Alternative')
FIELD = 'HyruleField_Adult'
SCENE_PARSE_HEADROOM = 64 * 1024


def scene_path(name, layer):
    return f'Banc/{name.split("_")[0]}/{name}_{layer}.bcett.byml.zs'


def banc_path(name):
    return f'Banc/GameBancParam/{name}.game__banc__GameBancParam.bgyml'


def actor_delta(stock, modded, byml):
    before, after = [{a['Hash']: a for a in scene['Actors']} for scene in (stock, modded)]
    if not byml.same(
            *({k: v for k, v in scene.items() if k != 'Actors'} for scene in (stock, modded))):
        raise ValueError('The adult port expects changes confined to actor placements')
    added = [actor for key, actor in after.items() if key not in before]
    removed = [actor for key, actor in before.items() if key not in after]
    moved = [(actor, after[key]['Translate']) for key, actor in before.items()
             if key in after and not byml.same(actor, after[key])]
    if any(not byml.same(dict(actor, Translate=pos), after[actor['Hash']]) for actor, pos in moved):
        raise ValueError('The adult port only supports translation changes to existing actors')
    return added, moved, removed


def copy_placement(actor, label, used, srts, api):
    actor_id = api.windmill_elevator.fresh_id(label, used)
    srt = zlib.crc32(label.encode())
    if srt in srts:
        raise ValueError(f'Adult transform ID collision for {label}')
    srts.add(srt)
    return dict(actor, Hash=actor_id, SRTHash=api.byml.U32(srt), Phive={'Placement': {'ID': actor_id}})


def apply_actor_delta(scene, path, delta, used, srts, api):
    added, moved, removed = delta
    used.update(actor['Hash'] for actor in added)
    srts.update(actor['SRTHash'] for actor in added)

    def counterpart(actor):
        keys = ('Gyaml', 'Translate', 'Rotate', 'Scale')
        matches = [a for a in scene['Actors'] if all(a.get(k) == actor.get(k) for k in keys)]
        if len(matches) != 1:
            raise ValueError(f'Expected one matching adult placement for {actor["Gyaml"]} in {path}')
        return matches[0]

    moved_hashes = []
    for actor, position in moved:
        target = counterpart(actor)
        target['Translate'] = position
        moved_hashes.append(int(target['Hash']))
    removed_hashes = {counterpart(actor)['Hash'] for actor in removed}
    if removed_hashes:
        scene['Actors'] = [a for a in scene['Actors'] if a['Hash'] not in removed_hashes]
    for actor in added:
        if actor.keys() - {'Bakeable', 'Gyaml', 'Hash', 'Name', 'Phive', 'SRTHash', 'Translate', 'Rotate', 'Scale'}:
            raise ValueError(f'Adult placement {actor["Gyaml"]} has extra fields that need porting')
        if not api.byml.same(actor['Phive'], {'Placement': {'ID': actor['Hash']}}) or actor['Bakeable']:
            raise ValueError(f'Expected private runtime physics placement for {actor["Gyaml"]}')
        scene['Actors'].append(copy_placement(actor, f'{path}/{actor["Hash"]}', used, srts, api))
    return {'path': path, 'added': len(added), 'moved_stock_actor_hashes': moved_hashes,
            'removed_stock_actor_hashes': sorted(removed_hashes)}


def merge_lights(target, child, modded, byml):
    groups = target['GroupSetting']
    hashes = {p['RandomHash'] for group in groups.values() for p in group.get('PlacementSetting', {}).values()}
    count = 0
    for name, group in modded['GroupSetting'].items():
        stock = child['GroupSetting'].get(name, {}).get('PlacementSetting', {})
        placements = group['PlacementSetting']
        if any(k not in placements or not byml.same(p, placements[k]) for k, p in stock.items()):
            raise ValueError(f'Expected append-only light changes in {name}')
        added = {k: p for k, p in placements.items() if k not in stock}
        if not added:
            continue
        destination = groups[name]['PlacementSetting']
        for k, p in added.items():
            if k in destination or p['RandomHash'] in hashes:
                raise ValueError(f'Adult light placement collision for {k}')
            destination[k] = p
            hashes.add(p['RandomHash'])
        count += len(added)
    return count


def raise_dancing_couple(scene, variant, rise, used, srts, api):
    """Use the higher dance placement once the shared plaza is present."""
    actors = scene['Actors']
    couple, = [a for a in actors if a['Gyaml'] == 'Npc_Hylia_008_Adult']
    anchor_id, = [link['Dst'] for link in couple['Links'] if link['Name'] == 'Reference']
    anchor, = [a for a in actors if a['Hash'] == anchor_id and a['Gyaml'] == 'AnchorAction1']
    raised = []
    for actor in (couple, anchor):
        if 'Presence' in actor:
            raise ValueError(f'Unexpected stock presence for {actor["Gyaml"]}')
        label = f'{variant}/{actor["Hash"]}/RaisedDance'
        new = copy_placement(actor, label, used, srts, api)
        x, y, z = actor['Translate']
        new.update(Bakeable=False, Translate=[x, y + rise, z])
        actor['Presence'] = construction.presence('Shared', negated=True)
        raised.append(new)
    high_couple, high_anchor = raised
    high_couple['Links'] = [dict(link, Src=high_couple['Hash'],
                                Dst=high_anchor['Hash'] if link['Dst'] == anchor_id else link['Dst'])
                            for link in couple['Links']]
    actors.extend(raised)
    return (couple, anchor), raised


def fit_kakariko(scene, config, api):
    actors = scene['Actors']
    ladder, = [a for a in actors if a['Gyaml'] == api.PREFIX + 'BalconyLadder']
    x, y, z = ladder['Translate']
    ladder['Translate'] = [x, y + config['balcony_height_delta_m'], z]
    door, = [a for a in actors if a['Gyaml'] == api.PREFIX + 'MiddleDoor']
    # The door's origin is the hinge. Its leaf and collision pivot together.
    closing_turn = api.euler_matrix([0., math.radians(config['middle_door_close_degrees']), 0.])
    door['Rotate'] = api.matrix_euler(api.matmul(api.euler_matrix(door['Rotate']), closing_turn))
    operator, = [a for a in actors if a['Gyaml'] == api.PREFIX + 'BowlingOperator']
    operator['Gyaml'] = api.PREFIX + character_patrol.ADULT_OPERATOR


def prepare(raw, resource, api, windmill, lake, lake_report, tables, kakariko_fit, adult_experiment_output,
            lake_config, dialogue, construction_layout, wall_hash, steps_report, closure_report, experiment_report,
            *, trim_stone):
    """Port only the mod's map changes and reserve their union resource sizes."""
    import lake_adult
    import lake_details
    import lake_talk
    import pond_zora

    byml = api.byml

    def load(path):
        return byml.loads(raw(path))

    adult = {name: {layer: load(scene_path(name, layer)) for layer in ('Static', 'Dynamic')}
             for name in (*KAKARIKO, FIELD)}
    used, srts = set(), set()
    for levels in adult.values():
        for scene in levels.values():
            for actor in scene['Actors']:
                used.add(actor['Hash'])
                if 'SRTHash' in actor:
                    srts.add(actor['SRTHash'])
            for rail in scene.get('Rails', []):
                used.add(rail['Hash'])
                used.update(point['Hash'] for point in rail['Points'])

    projects_by_actor, projects_by_hash = construction_layout
    village_flags = (*flags.SITES['kakariko'], 'Shared')
    lake_flags = flags.SITES['lake']
    construction_ids = {variant: {project: [] for project in village_flags} for variant in KAKARIKO}
    construction_ids[FIELD] = {project: [] for project in lake_flags}

    def stage(variant, actor, project):
        actor['Presence'] = construction.presence(project)
        construction_ids[variant][project].append(int(actor['Hash']))

    def save_scene(outputs, path, scene):
        data = byml.dumps(scene)
        if path in outputs:
            extra = len(data) - len(outputs[path])
        else:
            extra = len(data) - len(raw(path)) + SCENE_PARSE_HEADROOM
        resource.need(path, max(resource.get(path), len(raw(path))) + extra)
        outputs[path] = data

    def port(outputs, variant, layer, delta, project_for):
        path = scene_path(variant, layer)
        scene = adult[variant][layer]
        info = apply_actor_delta(scene, path, delta, used, srts, api)
        additions = delta[0]
        added = scene['Actors'][len(scene['Actors']) - len(additions):]
        for source, actor in zip(additions, added, strict=True):
            stage(variant, actor, project_for(source))
        if variant in KAKARIKO and layer == 'Dynamic':
            fit_kakariko(scene, kakariko_fit, api)
        save_scene(outputs, path, scene)
        return info

    def village_project(actor):
        project = projects_by_hash.get(actor['Hash'], projects_by_actor.get(actor['Gyaml']))
        if project is None:
            raise ValueError(f'Construction placement {actor["Gyaml"]} does not have a blueprint')
        return project

    def light_reference(outputs, name, site):
        path = banc_path(name)
        params = load(path)
        params['LocationalLightScenePlacement'] = api.fmt.work(construction.UNBUILT_SCENES[site])
        data = byml.dumps(params)
        resource.need(path, len(data) + max(resource.get(path) - len(raw(path)), 0) + SCENE_PARSE_HEADROOM)
        outputs[path] = data

    stone = {}
    if trim_stone:
        stone = adult_changes.trim_village_stone(steps_report, closure_report, experiment_report,
                                                 kakariko_fit['stone_walls'], api)
    retired = set(stone.get('removed_child_hashes', ()))
    refits = {piece['child_hash']: piece for run in stone.get('wall_runs', ()) for piece in run['tiles']}
    k_outputs, k_scenes, wall_report, dance_report = dict(adult_experiment_output), {}, {}, {}
    for path, data in adult_experiment_output.items():
        resource.need(path, len(data) + 65536)
    for layer, child_path in [('Static', api.fmt.STATIC), ('Dynamic', api.TARGET)]:
        delta = actor_delta(load(child_path), byml.loads(windmill[child_path]), byml)
        delta = ([actor for actor in delta[0] if actor['Gyaml'] != 'MarketRowWindmill_Signboard'], *delta[1:])
        if layer == 'Dynamic':
            delta = ([dict(actor, Translate=refits[actor['Hash']]['position'], Scale=refits[actor['Hash']]['scale'])
                      if actor['Hash'] in refits else actor
                      for actor in delta[0] if actor['Hash'] not in retired], *delta[1:])
        if layer == 'Static':
            # Keep the original transform for the stock baked collision.
            # Blueprint B hides the wall when the house row is installed.
            wall, = [actor for actor, _ in delta[1] if actor['Hash'] == wall_hash]
            delta = (delta[0], [(actor, pos) for actor, pos in delta[1] if actor['Hash'] != wall_hash], delta[2])
        for variant in KAKARIKO:
            info = port(k_outputs, variant, layer, delta, village_project)
            k_scenes.setdefault(variant, []).append(info)
            if layer == 'Static':
                static = adult[variant][layer]
                original, = [actor for actor in static['Actors']
                             if actor['Gyaml'] == wall['Gyaml'] and actor['Translate'] == wall['Translate']]
                original['Presence'] = construction.presence('B', negated=True)
                wall_report[variant] = {'original_hash': int(original['Hash']), 'presence': original['Presence']}
                ground, raised = raise_dancing_couple(static, variant, kakariko_fit['dance_height_delta_m'], used, srts, api)
                for actor in raised:
                    stage(variant, actor, 'Shared')
                dance_report[variant] = {'ground': [int(a['Hash']) for a in ground],
                                         'raised': [int(a['Hash']) for a in raised]}
                info['added'] += len(raised)
    patrol = dict(experiment_report['adult_bowling_patrol'], placements={})
    for variant in KAKARIKO:
        static, dynamic = (adult[variant][layer] for layer in ('Static', 'Dynamic'))
        patrol['placements'][variant] = bowling_schedule.place(static, dynamic, variant, patrol, used, srts, api)
        stage(variant, static['Actors'][-1], 'B')
        k_scenes[variant][0]['added'] += 2
        k_scenes[variant][1]['added'] -= 1
        save_scene(k_outputs, scene_path(variant, 'Static'), static)
        save_scene(k_outputs, scene_path(variant, 'Dynamic'), dynamic)
    schedule_path = bowling_schedule.MODULE
    k_outputs[schedule_path] = (character_talk.ASSETS / Path(schedule_path).name).read_bytes()
    resource.need(schedule_path, len(k_outputs[schedule_path]) + 8192)
    stock_lights = load(construction.STOCK_LIGHTS)
    combined_lights = copy.deepcopy(stock_lights)
    k_count = merge_lights(combined_lights, load(api.LIGHTS), byml.loads(windmill[api.LIGHTS]), byml)
    new_lights, light_report = construction.light_sets(
        'kakariko', construction.STOCK_LIGHTS, combined_lights,
        lambda emitter: 'A' if emitter.startswith(api.PREFIX + 'Detail_') else 'B', resource, raw, api)
    k_outputs.update(new_lights)
    light_reference(k_outputs, KAKARIKO[0], 'kakariko')

    # Adult field inherits child field's stock lights. Give the adult field
    # its own copy so installing one edition only affects that age.
    lake_scene = lake_report['scene']
    lake_lights = lake_details.LIGHTS
    config = lake_config['adult_pond']
    decks = config['catch_deck']
    terrace = lake_report['details']['pond_terrace']
    lower_deck_top = terrace['origin'][1] + decks['rise_above_terrace_m']
    lake_target = adult[FIELD]['Dynamic']
    stock_actor_count = len(lake_target['Actors'])
    l_outputs, foundations, lab_screen = lake_adult.add_drawbridges(
        config['foundations'], lake_config['adult_lab_screen'], lower_deck_top, lake_report['radii_m'],
        lake_report['placements'][0], lake_target, tables, resource, raw, api, used, srts)
    side_wall, = [run for run in foundations['runs'] if run['id'] == decks['upper']['wall_run']]
    deck_output, catch_deck, upper_deck = lake_adult.add_catch_decks(
        decks, side_wall, lower_deck_top, lake_report['radii_m'], lake_report['placements'][0],
        lake_target, tables, resource, raw, api, used, srts)
    l_outputs.update(deck_output)
    stair_landing = lake_adult.add_stair_landing(
        config['stair_landing'], terrace, lake_report['placements'][0], lake_target, used, srts, api)
    crate_output, crates = lake_adult.add_lab_crates(
        lake_config['adult_lab_crates'], lake_target, tables, resource, raw, api, used, srts)
    l_outputs.update(crate_output)
    storage_config = lake_config['adult_lab_storage']
    storage_house, = [p for p in lake_report['placements'] if p['id'] == storage_config['house']]
    storage_output, storage = lake_adult.add_lab_storage(
        storage_config, storage_house, lake_target, tables, resource, raw, api, used, srts)
    l_outputs.update(storage_output)
    prototype_scenes = {variant: adult[variant] for variant in KAKARIKO}
    prototype_output, prototype = carpenter_prototype.prepare(
        'kakariko', kakariko_fit['carpenter_prototype'], prototype_scenes, tables, resource, raw, api, used, srts)
    k_outputs.update(prototype_output)
    pot_pack = carpenter_prototype.BONFIRE_POT_PACK
    k_outputs[pot_pack] = lake[pot_pack]
    for variant, layers in prototype_scenes.items():
        for (layer, scene), info in zip(layers.items(), k_scenes[variant], strict=True):
            path = scene_path(variant, layer)
            save_scene(k_outputs, path, scene)
            info['added'] += len(prototype['chests']) if layer == 'Static' else len(prototype['placements'][variant])
    wagon_output, wagon = lake_adult.add_lab_wagon(
        lake_config['adult_lab_wagon'], lake_scene, lake_target, tables, resource, raw, api, used, srts)
    l_outputs.update(wagon_output)
    npc_output, mask_hint_man = lake_talk.add(
        lake_config['adult_mask_hint_man'], lake_target, tables, resource, raw, api, used, srts)
    l_outputs.update(npc_output)
    itchy = lake_config['adult_itchy_woman']
    yaw = itchy['yaw_degrees'] + math.degrees(terrace['rotation'][1])
    x, y, z = api.local_offset(terrace['origin'], terrace['rotation'], itchy['terrace_offset'])
    model = next(row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == itchy['source_actor'])
    position = api.static_props.fit(model, [x, z], y, [0., math.radians(yaw), 0.], [1., 1., 1.], api)
    route = lake_config['pond_zora_route']
    pond = lake_report['placements'][0]
    lake_static = adult[FIELD]['Static']
    static_count = len(lake_static['Actors'])
    itchy_woman = pond_zora.add_lake_route(
        route, lake_static, FIELD, (position, [0., math.radians(yaw), 0.]), flags.LOADED['D'],
        (pond['position'], pond['rotation']), used, srts, api,
        actor=lake_talk.ITCHY, bridge=lake_report['details']['shed_walk'])
    l_outputs.update(pond_zora.add_terrace_walker(route, itchy_woman, tables, resource, raw, api))
    arrival_placements = lake_static['Actors'][static_count:]
    for actor in arrival_placements:
        stage(FIELD, actor, 'D')
    itchy_woman.update(source_actor=itchy['source_actor'], source_hash=itchy['source_hash'],
                       source_scene=api.MARKET.format('Static'), event=character_talk.event_name(lake_talk.ITCHY),
                       flowchart=character_talk.flow_path(lake_talk.ITCHY),
                       message_file=character_talk.message_file(lake_talk.ITCHY) + '.msbt',
                       label=character_talk.LABEL, speech_pages=itchy['adult_speech_pages'],
                       extra_speech={pond_zora.EVENING: route['woman_evening_line']},
                       animation_command='Act_Itchy')
    soldier = lake_config['adult_wounded_soldier']
    x, z = soldier['deck_xz']
    height = upper_deck['top_y'] - pond['position'][1] + .02
    position = api.local_offset(pond['position'], pond['rotation'], [x, height, z])
    yaw = soldier['yaw_degrees'] + math.degrees(pond['rotation'][1])
    npc_output, wounded_soldier = lake_talk.add(
        dict(soldier, position=position, yaw_degrees=yaw), lake_target, tables, resource, raw, api, used, srts,
        actor=lake_talk.SOLDIER, shape_name='Npc_Hylia_MS_cct_Down')
    l_outputs.update(npc_output)
    l_outputs.update(dialogue)
    l_outputs.update({path: windmill[path] for path in character_talk.REGISTRIES})
    facade = lake_config['lab_pair']['facade']
    rise = facade['adult_front_raise_m']
    prop_output, dressing = lake_adult.add_dressing(
        lake_config['adult_dressing'], lake_report, crates, rise, lake_target, tables, resource, raw, api, used, srts)
    l_outputs.update(prop_output)
    adult_additions = len(lake_target['Actors']) - stock_actor_count
    tree_hash = lake_config['adult_lab_tree_hash']
    tree, = [a for a in lake_target['Actors'] if a['Hash'] == tree_hash and a['Gyaml'] == 'Obj_Tree_A_01']
    tree['Presence'] = construction.presence('C', negated=True)
    lab_ids = {lab_screen['hash'], wagon['hash'], mask_hint_man['hash'], storage['hash']}
    for group in (crates, dressing['shed']):
        lab_ids.update(p['hash'] for p in group['placements'])
    lab_ids.update(p['hash'] for p in dressing['emblem']['placements'] if p['project'] == 'C')
    lab_lanterns = dressing['emblem']['lab_lanterns']
    lab_ids.add(lab_lanterns['left']['hash'])
    for actor in lake_target['Actors'][stock_actor_count:]:
        stage(FIELD, actor, 'C' if actor['Hash'] in lab_ids else 'D')
    lake_delta = actor_delta(load(lake_scene), byml.loads(lake[lake_scene]), byml)
    shed_side_stone = lake_adult.turn_shed_side_stone(terrace, lake_report['details']['shed_walk'], lake_delta[0], api)
    front, = [p for p in lake_report['placements'] if p['id'] == facade['id']]
    details = lake_report['details']
    attached = {p['hash'] for group in details['outdoor_dressing'] for p in group['placements']
                if p.get('house') == front['id']}
    attached.add(front['hash'])
    doors, = [group for group in details['outdoor_dressing']
              if group['actor'] == 'LakeHyliaHousing_LabDoorPreview']
    door_offsets = lake_config['adult_door_offsets']
    door_shifts = {p['hash']: door_offsets[p['id']] for p in doors['placements'] if p['id'] in door_offsets}
    lantern_shift = [lake_config['adult_pond_gable_lantern_shift_m'], 0., 0.]
    gable_lantern, = [p['hash'] for group in details['outdoor_dressing'] for p in group['placements']
                     if group['actor'] == 'LakeHyliaHousing_WallLantern' and p['id'] == 'PondGable']
    for actor in lake_delta[0]:
        if actor['Hash'] in door_shifts:
            actor['Translate'] = api.local_offset(actor['Translate'], actor['Rotate'], door_shifts[actor['Hash']])
        if actor['Hash'] == gable_lantern:
            actor['Translate'] = api.local_offset(actor['Translate'], pond['rotation'], lantern_shift)
        if actor['Hash'] == lab_lanterns['source_hash']:
            actor['Translate'] = lab_lanterns['right']
        elif actor['Hash'] in attached:
            x, y, z = actor['Translate']
            actor['Translate'] = [x, y + rise, z]
    child_lab_ids = {p['hash'] for p in lake_report['placements'] if p['id'].startswith('Lab')}
    child_lab_ids.update(p['hash'] for group in details['outdoor_dressing'] for p in group['placements']
                         if (p.get('house') or p['id']).startswith('Lab'))
    l_scene = port(l_outputs, FIELD, 'Dynamic', lake_delta,
                   lambda actor: 'C' if actor['Hash'] in child_lab_ids else 'D')
    lake_camp_output, lake_camp = carpenter_prototype.prepare(
        'lake', lake_config['adult_carpenter'], {FIELD: adult[FIELD]}, tables, resource, raw, api, used, srts)
    l_outputs.update(lake_camp_output)
    for layer, scene in adult[FIELD].items():
        save_scene(l_outputs, scene_path(FIELD, layer), scene)
    l_static = {'path': scene_path(FIELD, 'Static'), 'added': len(lake_camp['chests']) + len(arrival_placements),
                'moved_stock_actor_hashes': [], 'removed_stock_actor_hashes': []}
    l_scene['added'] += adult_additions + len(lake_camp['placements'][FIELD])

    rewards, registry = carpenter_prototype.add_chest_rewards(tables, resource, raw, api)
    shared_camp_files = carpenter_prototype.shared_files(prototype['chests'] | lake_camp['chests'],
                                                        registry, resource, raw)
    for outputs, letters in ((k_outputs, flags.SITES['kakariko']), (l_outputs, lake_flags)):
        outputs.update(shared_camp_files)
        for letter in letters:
            outputs.update(rewards[letter])

    light_stock = load(lake_lights)
    l_light_scene = copy.deepcopy(light_stock)
    l_count = merge_lights(l_light_scene, light_stock, byml.loads(lake[lake_lights]), byml)
    emitters = l_light_scene['GroupSetting']['DoorLight']['PlacementSetting']
    lighting = copy.deepcopy(details['lighting'])
    lab_lantern_name = 'LakeHyliaHousing_Lantern_' + lake_config['adult_dressing']['emblem']['lantern']
    for group in lighting.values():
        for light in group['lights']:
            if light.get('house') == front['id']:
                light['position'][1] += rise
                emitters[light['name']]['Position'] = api.fmt.f3(light['position'])
            if light['name'] == 'LakeHyliaHousing_Lantern_PondGable':
                light['position'] = api.local_offset(light['position'], pond['rotation'], lantern_shift)
                emitters[light['name']]['Position'] = api.fmt.f3(light['position'])
            if light['name'] == lab_lantern_name:
                light['position'][0] += lab_lanterns['right_shift']
                emitters[light['name']]['Position'] = api.fmt.f3(light['position'])
    lab_group = lighting['lantern']
    right_light, = [p for p in lab_group['lights'] if p['name'] == lab_lantern_name]
    left_x = right_light['position'][0] + lab_lanterns['left']['position'][0] - lab_lanterns['right'][0]
    left_light = dict(right_light, name=lab_lantern_name + 'Left', position=[left_x, *right_light['position'][1:]])
    lake_details.place_points(l_light_scene, [dict(lab_group, lights=[left_light])], lake_details.point_template(raw, api), raw, api)
    lab_group['lights'].append(left_light)
    l_count += 1
    deck_lights = lake_adult.deck_lights(lake_report['placements'][0], catch_deck, upper_deck, stair_landing,
                                       lake_config['lighting']['path']['height_m'], api)
    path_lights = lighting['path']
    lake_details.place_points(l_light_scene, [dict(path_lights, lights=deck_lights)],
                              lake_details.point_template(raw, api), raw, api)
    path_lights['lights'].extend(deck_lights)
    l_count += len(deck_lights)
    light_overhead = resource.get(lake_lights) - len(lake[lake_lights])
    light_projects = {light['name']: 'C' if kind in ('facade', 'lantern') else 'D'
                      for kind, group in lighting.items() for light in group['lights']}
    l_light_outputs, l_light_report = construction.light_sets(
        'lake', lake_lights, l_light_scene, light_projects.__getitem__, resource, raw, api,
        overhead_floor=max(light_overhead, 262144))
    l_outputs.update(l_light_outputs)
    light_reference(l_outputs, FIELD, 'lake')

    def progress(letters, light_states, variants):
        return {'await_reload': {letter: flags.AWAIT_RELOAD[letter] for letter in letters if letter != 'Shared'},
                'presence_flags': {letter: construction.PLACEMENT_FLAGS[letter] for letter in letters},
                'entry_sequence': construction.ON_LOAD, 'light_states': light_states,
                'placements': {variant: construction_ids[variant] for variant in variants}}

    editions = {
        'kakariko': {
            'maps': k_outputs, 'replace': {api.fmt.STATIC, api.TARGET, api.LIGHTS,
                                          f'Pack/Actor/{api.PREFIX}BowlingOperator.pack.zs',
                                          character_talk.flow_path(character_talk.OPERATOR)},
            'report': {'scenes': k_scenes, 'light_scene': construction.LIGHT_SCENES['AB'], 'added_lights': k_count,
                       'placement_adjustments': kakariko_fit, 'stone_layout': stone,
                       'bowling_patrol': patrol,
                       'carpenter_prototype': prototype,
                       'construction': dict(progress(village_flags, light_report, KAKARIKO),
                                            windmill_wall=wall_report, dancing_couple=dance_report),
                       'progression': 'Either adult Kakariko map activates pending projects before placement and lighting.'},
        },
        'lake': {
            'maps': l_outputs, 'replace': {lake_scene, lake_lights},
            'report': {'scenes': {FIELD: [l_scene, l_static]}, 'light_scene': construction.LAKE_LIGHT_SCENES['CD'],
                       'added_lights': l_count, 'carpenter_prototype': lake_camp,
                       'construction': dict(progress(lake_flags, l_light_report, (FIELD,)), lab_tree_hash=tree_hash),
                       'pond_foundations': foundations, 'catch_deck': catch_deck, 'upper_catch_deck': upper_deck,
                       'lab_screen': lab_screen, 'stair_landing': stair_landing, 'shed_side_stone': shed_side_stone,
                       'lab_crates': crates, 'lab_storage': storage, 'lab_wagon': wagon, 'lighting': lighting,
                       'dressing': dressing,
                       'mask_hint_man': mask_hint_man, 'itchy_woman': itchy_woman, 'wounded_soldier': wounded_soldier,
                       'lab_front_raise_m': rise,
                       'progression': 'Lake projects activate on adult field entry in either stock water state.'},
        },
    }
    adult_changes.update_village(editions['kakariko'],
                                 kakariko_fit, KAKARIKO, scene_path, banc_path, load,
                                 steps_report, experiment_report, used, srts, api)
    adult_changes.update_lake(editions['lake'], lake_config['adult_placements'], FIELD, scene_path, resource, raw, api,
                              waystone_tektites=lake_config['fairy_waystone']['epona']['waystone_tektite_hashes'])
    return editions


def add_square_slab(village, config, terrace, lake_outputs, raw, api):
    from lake_details import place

    byml = api.byml
    source_path = scene_path(config['source_scene'], 'Dynamic')
    source = config['source_actor']
    donor, = [a for a in byml.loads(raw(source_path))['Actors']
              if a['Hash'] == config['source_hash'] and a['Gyaml'] == source]
    if terrace['source_actor'] != source:
        raise ValueError('Unexpected model for the reusable square slab')
    actor = terrace['actor']
    model = next(row for row in byml.loads(raw(api.fmt.ACTORINFO)) if row['__RowId'] == source)
    x, y, z, yaw = config['transform']
    rotation, scale = [0., math.radians(yaw), 0.], [1.] * 3
    position = api.static_props.fit(model, [x, z], y, rotation, scale, api)
    maps, report = village['maps'], village['report']
    pack = f'Pack/Actor/{actor}.pack.zs'
    maps[pack] = lake_outputs[pack]
    for variant in KAKARIKO:
        static_path, dynamic_path = (scene_path(variant, layer) for layer in ('Static', 'Dynamic'))
        static, dynamic = (byml.loads(maps[path]) for path in (static_path, dynamic_path))
        used, srts = farore_well.identity((static, dynamic))
        placement = place(dynamic, actor, f'{variant}/SquareInspection/{source}', position, rotation, scale,
                          used, srts, api)
        report['square_inspection'][variant].append(dict(placement, actor=actor, source_actor=source,
                                                          source_scene=source_path, source_hash=int(donor['Hash'])))
        next(info for info in report['scenes'][variant] if info['path'] == dynamic_path)['added'] += 1
        maps[dynamic_path] = byml.dumps(dynamic)


def build(romfs, out, *, require_lakeside_song=False):
    import build_row as api
    import carpenter_prototype
    import community_hall
    import mansion_garden
    import organ_room_explore
    import encounters
    import hall_guests
    import lake_talk
    import pond_playarea
    import pond_round
    import pond_tower
    import pond_zora
    import light_temple
    import outfit_state
    import playable_sheik

    dest = out / PACKAGE_NAME
    if dest.exists() or dest.is_symlink():
        raise ValueError(f'Choose an output directory without an existing {PACKAGE_NAME} folder')
    ocarina = waystone_travel.song_file(romfs)
    if require_lakeside_song and ocarina is None:
        raise ValueError('The stock Dm_SY_Ocarina is missing. Use the complete, unmodified game romfs.')
    dictionaries = api.zsmod.dicts_by_id(romfs / 'Pack/ZsDic.pack.zs')
    paths = (api.fmt.ACTORINFO, api.fmt.GAMEACTORINFO, api.fmt.RESTBL)
    with tempfile.TemporaryDirectory() as staging:
        result = api.build(romfs, Path(staging), trim_adult_stone=True)
    source_outputs = {'kakariko': ('MarketRowBehindWindmill', result['windmill_output']),
                      'lake': ('LakeHyliaHousing', result['lake_output'])}
    shared = {p: result['windmill_output'][p] for p in paths}
    # The released adult maps add actors after porting the archived layouts.
    # Recompute their parsed allocations for the combined package.
    resource = api.fmt.ResourceTable(shared[api.fmt.RESTBL])

    def raw(path):
        return api.zsmod.unzs((romfs / path).read_bytes(), dictionaries)[0]

    stock_table = api.fmt.ResourceTable(raw(api.fmt.RESTBL))
    editions = result['adult_editions']
    village, lake = editions['kakariko'], editions['lake']
    lake_config = json.loads((api.MOD.parent / 'LakeHyliaHousing/housing.json').read_text())
    adult_changes.enable_lab_house_cameras(lake, lake_config['lab_pair']['houses'],
                                          result['lake_output'], resource, api)
    mask_hint = lake['report']['mask_hint_man']
    mask_hint['restored_speech_pages'] = lake_config['adult_mask_hint_man']['restored_speech_pages']
    mask_hint['water_medallion_flag'] = lake_talk.WATER_MEDALLION
    water_dialogue = (lake_talk.ASSETS / lake_talk.RESTORED_FLOW).read_bytes()
    lake['maps'][lake_talk.FLOW] = water_dialogue
    resource.need(lake_talk.FLOW, len(water_dialogue) + 8192)
    for edition in (village, lake):
        carpenter_prototype.gate_camp(edition, scene_path, api)
    adult_changes.trim_lake_dressing(lake, lake_config['retired_adult_outdoor_dressing'], result['lake_report'],
                                     FIELD, scene_path, api)
    adult_changes.replace_vase_flowers(lake, lake_config['adult_vase_wisteria'], result['lake_report'], FIELD,
                                      shared, resource, raw, scene_path, api)
    adult_changes.refit_lab_wagon(lake, lake_config['adult_lab_wagon'], FIELD, shared, scene_path, api)
    adult_changes.add_lake_carpenter_nook(lake, lake_config['carpenter_nook'], result['lake_report'],
                                         FIELD, shared, resource, scene_path, raw, api)
    row_config = json.loads((api.MOD / 'row.json').read_text())
    if row_config['square_slab'].get('enabled', True):
        add_square_slab(village, row_config['square_slab'], result['lake_report']['details']['pond_terrace'],
                        result['lake_output'], raw, api)
    blueprints = (row_config['dungeon_blueprints'], lake_config['dungeon_blueprints'])
    speaker_pages = housing_residents.pages(row_config['neighborhood'], lake_config['neighborhood'])
    speaker_pages[pond_zora.ACTOR] = {**character_talk.pages_table(speaker_pages[pond_zora.ACTOR]),
                                    pond_zora.EVENING: lake_config['pond_zora_route']['zora_evening_line']}
    speaker_pages.update(hall_guests.pages(lake_config['hall_guests']))
    speaker_pages.update(lake_config['pond_zora_route']['hall_dialogue'])
    speaker_pages.update({encounters.MEG_SPEECH: encounters.MEG_PAGES,
                          encounters.JOELLE_SPEECH: encounters.JOELLE_PAGES,
                          encounters.ARCHERY_HOST: encounters.ARCHERY_HOST_PAGES})
    speaker_pages[fairy_waystone.STONE] = fairy_waystone.messages('en')
    speaker_pages.update(pond_playarea.messages('en'))
    speaker_pages.update(pond_tower.messages('en'))
    speaker_pages.update(light_temple.messages('en'))
    speaker_pages.update(mansion_garden.messages('en'))
    speaker_pages.update(organ_room_explore.messages('en'))
    waystone_config = lake_config['fairy_waystone']
    fairy_waystone.add(lake, waystone_config, FIELD, shared, resource, raw, scene_path, api)
    if ocarina is not None:
        stock_ocarina = raw(ocarina)
        ocarina_flow = waystone_travel.patch_song(
            stock_ocarina, character_talk.message_file(fairy_waystone.STONE),
            child_arrival_event=character_talk.event_name(outfit_state.CHILD_SONG_ARRIVAL),
            adult_arrival_event=character_talk.event_name(outfit_state.ADULT_SONG_ARRIVAL))
        lake['maps'][ocarina] = ocarina_flow
        resource.need(ocarina, len(ocarina_flow) + max(resource.get(ocarina) - len(stock_ocarina), SCENE_PARSE_HEADROOM))
    farore_well.add(village, lake, shared, resource, raw, scene_path, banc_path, api,
                    blueprints=blueprints, archery=lake_config['archery_approach'],
                    gerudo_chests=lake_config['gerudo_waypoint_chests'], forest_chests=row_config['forest_waypoint_chests'],
                    guard_dialogue=row_config['fortress_child_dialogue'],
                    captain_config=row_config['fortress_child_captain'], owl_config=row_config['fortress_owl'],
                    courtyard=row_config['forest_courtyard'],
                    ferry=row_config['shadow_ferry'], spirit_ladder=row_config['spirit_pit_ladder'],
                    temple=row_config['temple_of_time_return'], well_position=row_config['well_return_pad'],
                    deku_fences=lake_config['deku_fences'], fire_chest=row_config['fire_blueprint_chest'],
                    test_pedestals=row_config['test_pedestals'],
                    well_encounter=row_config['encounters']['dark_link'],
                    extra_speaker_pages=speaker_pages, waystone_config=waystone_config,
                    event_donors={
                        encounters.MEG_EVENT: encounters.MEG_EVENT_DONOR,
                        encounters.JOELLE_EVENT: encounters.MEG_EVENT_DONOR,
                        character_talk.event_name(pond_playarea.PAYOUT): 'FaroreWindArrive',
                        character_talk.event_name(pond_round.START): 'FaroreWindArrive',
                        character_talk.event_name(pond_round.FINISH): 'MiniGame_BombchuBowling_BulletsNoneFinish',
                        **pond_tower.EVENT_DONORS,
                        **light_temple.EVENT_DONORS,
                        **community_hall.EVENT_DONORS,
                        **mansion_garden.EVENT_DONORS,
                        **organ_room_explore.EVENT_DONORS,
                    })
    neighborhood.add(village, lake, KAKARIKO, FIELD, result, shared, resource, raw, scene_path, api,
                     pond_route=lake_config['pond_zora_route'])
    if row_config['plant_inspection'].get('enabled', True):
        plant_inspection.add(village, KAKARIKO, row_config['plant_inspection'], shared, resource, raw, scene_path, api)
    pedestal_finish.add(village, lake, result['lake_report'], shared, resource, raw, scene_path, api)
    encounters.add(village, lake, shared, resource, raw, scene_path, api, row_config['encounters'])
    pond_playarea.add(lake, lake_config['pond_play_area'], shared, resource, raw, scene_path, banc_path, api,
                     outdoor_dressing=lake_config['outdoor_dressing'],
                     hall_door_scale=lake_config['community_hall']['lake_door_scale'])
    pond_tower.add(lake, lake_config['silver_tower'], shared, resource, raw, scene_path, banc_path, api)
    light_temple.add(lake, lake_config['light_temple'], lake_config['radii_m'], shared,
                     resource, raw, scene_path, banc_path, api)
    lake_epona.add(village, lake, waystone_config, shared, resource, raw, scene_path, banc_path, api)
    community_hall.add(lake, lake_config['community_hall'], lake_config['radii_m'], shared,
                       resource, raw, scene_path, banc_path, api, furnishings=lake_config['hall_furnishings'],
                       guests=lake_config['hall_guests'], pond_route=lake_config['pond_zora_route'])
    mansion_garden.add(village, lake, KAKARIKO, row_config['adult_kakariko']['mansion_garden'], shared,
                       resource, raw, scene_path, banc_path, api)
    organ_room_explore.add_visit(lake, row_config['adult_kakariko']['mansion_garden']['reset_pot'], shared,
                                resource, raw, scene_path, banc_path, api)
    community_hall.restore_market_music(lake, lake_config['community_hall']['music_zone'], resource, scene_path, api)
    neighborhood.add_lake_venue_lights(lake, lake_config['community_hall']['sign_light_offset'], resource, raw, api)
    neighborhood.add_lab_wall_torch(lake, FIELD, lake_config['neighborhood']['lab_wall_torch'],
                                    resource, raw, scene_path, api)
    community_hall.add_kakariko_camera(village, KAKARIKO, row_config['adult_kakariko']['house_row_camera'],
                                       shared, scene_path, api)
    navi_balloon.add_parameters(shared, resource, raw, api)
    navi_balloon.add_scenes(village, lake, resource, raw, scene_path, api)
    for edition in (village, lake):
        for path, data in edition['maps'].items():
            if path.startswith('Banc/'):
                overhead = max(stock_table.get(path) - len(raw(path)), 0) if (romfs / path).is_file() else 0
                resource.need(path, len(data) + overhead + SCENE_PARSE_HEADROOM)
    shared[api.fmt.RESTBL] = resource.dumps()
    outputs = {}
    sites = {}
    for site, edition in editions.items():
        source, original = source_outputs[site]
        files = {p: v for p, v in original.items() if p not in edition['replace']}
        files.update(edition['maps'])
        files.update(shared)
        for path, data in files.items():
            if outputs.setdefault(path, data) != data:
                raise ValueError(f'The Kakariko and Lake Hylia builds disagree on {path}')
        sites[site] = dict(edition['report'], source_mod=source, outputs=sorted(files))

    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.hylian-survivors-', dir=out) as staging:
        package = Path(staging) / PACKAGE_NAME
        api.write_romfs(package, outputs, dictionaries)
        report = dict(package=PACKAGE_NAME, sites=sites,
                      shared_registry_sha256={p: hashlib.sha256((package / 'romfs' / p).read_bytes()).hexdigest()
                                              for p in paths},
                      outputs={p: {'uncompressed_bytes': len(v)} for p, v in sorted(outputs.items())})
        (package / 'BUILD.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        count = playable_sheik.add(package, romfs)
        package.rename(dest)
    print(f'Built {PACKAGE_NAME} in {count} ROMFS files at {dest}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--romfs', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path, help=f'Parent directory for {PACKAGE_NAME}')
    parser.add_argument('--require-lakeside-song', action='store_true')
    args = parser.parse_args()
    build(args.romfs, args.out, require_lakeside_song=args.require_lakeside_song)
