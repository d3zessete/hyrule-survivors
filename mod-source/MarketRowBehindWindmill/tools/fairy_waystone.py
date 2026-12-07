"""Add the Lake Hylia fairy-message and time-travel waystone."""
from math import atan2, hypot, radians
from pathlib import Path

import character_talk as talk
import waystone_travel as travel

STONE = 'LakeHyliaHousing_FairyWaystone'
GLOW = 'LakeHyliaHousing_FairyWaystoneGlow'
NOTE_ACTOR = 'HrlField_Note_00'
AMBIENT_EMITTER = 'EftLoc_Animal_Fish_Migration_00'
EFFECT_KEY = 'Always'
EFFECT_PATH = f'Effect/{NOTE_ACTOR}.Nin_Ounce_NVN2.vsetb.byml.zs'
MESSAGE = talk.message_file(STONE) + '.msbt'

# The stock maps share four read flags between the eras. Note 12 is a
# different reading in each age and the game gives each version its own flag.
CHILD_NOTES = (0, 1, 2, 4, 6, 8, 9, 10, 12, 13, 14, 15, 16, 23, 25, 26)
ADULT_NOTES = (7, 11, 12, 15, 16, 19, 20, 21, 22, 24, 25, 26)
NOTE_FLAGS = {
    age: tuple('HaveReadHrlField_Note12_2' if age == 'Child' and number == 12 else
               f'HaveReadHrlField_Note{number:02d}' for number in notes)
    for age, notes in (('Child', CHILD_NOTES), ('Adult', ADULT_NOTES))
}
INSCRIPTION = 'Inscription'
INSCRIPTIONS = {
    'en': ('<c0>Scare</c> a <c0>crow</c> and travel back here at any time.\n'
           'Awaken the <c0>forest sage</c> to unlock a passage.'),
    'de': ('Tanze eine <c0>Polka</c>, dann findest du jederzeit\nhierher zurück.\n'
           'Weck die <c0>Weise des Waldes</c> und öffne den Weg.'),
    'es': ('<c0>Espanta</c> a un <c0>pájaro</c> y podrás volver aquí\nen cualquier momento. Despierta a la\n'
           '<c0>sabia del bosque</c> para abrir un paso.'),
    'it': ('<c0>Spaventa</c> un <c0>passero</c> e torna qui quando vuoi.\n'
           'Risveglia la <c0>saggia della foresta</c>\nper aprire un passaggio.'),
    'fr': ('<c0>Effraie</c> un <c0>corbeau</c> et tu pourras revenir ici\nquand tu voudras. Éveille la <c0>sage de la forêt</c>\npour ouvrir un passage.'),
}
TEXT = {
    'en': ('Childhood fairy messages read', 'Adult fairy messages read',
           'Return to your childhood\nwith your current sword and\nshield equipped?',
           'Travel forward to adulthood\nwith your current sword and\nshield equipped?',
           'The path through time opens\nafter the Forest Temple.', 'Travel to Lake Hylia?', 'Yes', 'No'),
    'de': ('Gelesene Feengedanken als Kind', 'Gelesene Feengedanken als Erwachsener',
           'Mit deinem aktuellen Schwert und\nSchild in deine Kindheit zurückkehren?',
           'Mit deinem aktuellen Schwert und\nSchild in die Zukunft reisen?',
           'Der Weg durch die Zeit öffnet sich,\nwenn du den Waldtempel gemeistert hast.',
           'Zum Hylia-See reisen?', 'Ja', 'Nein'),
    'es': ('Pensamientos de hada leídos de niño', 'Pensamientos de hada leídos de adulto',
           '¿Volver a tu infancia con la espada\ny el escudo que llevas equipados?',
           '¿Viajar al futuro con la espada\ny el escudo que llevas equipados?',
           'El camino del tiempo se abrirá\ncuando completes el Templo del Bosque.',
           '¿Quieres viajar al lago Hylia?', 'Sí', 'No'),
    'it': ('Pensieri delle fate letti da bambino', 'Pensieri delle fate letti da adulto',
           'Vuoi tornare bambino con la spada\ne lo scudo che hai equipaggiato?',
           'Vuoi viaggiare nel futuro con la spada\ne lo scudo che hai equipaggiato?',
           'La via del tempo si aprirà dopo\nche avrai completato il Tempio della Foresta.',
           'Vuoi raggiungere il lago Hylia?', 'Sì', 'No'),
    'fr': ('Pensées de fées lues dans ton enfance', 'Pensées de fées lues à l’âge adulte',
           'Retourner en enfance avec l’épée\net le bouclier que tu portes\u00a0?',
           'Voyager dans le futur avec l’épée\net le bouclier que tu portes\u00a0?',
           'La voie du temps s’ouvrira après\nle temple de la Forêt.',
           'Veux-tu rejoindre le lac Hylia\u00a0?', 'Oui', 'Non'),
}
PROMPTS = ('BecomeChild', 'BecomeAdult', 'TimeLocked', travel.SONG_CARD,
           f'{travel.YES:04d}', f'{travel.NO:04d}')
TRAVELER_PROMPT = {
    'en': 'Who should travel?',
    'de': 'Wer soll reisen?',
    'es': '¿Quién debe viajar?',
    'it': 'Chi deve viaggiare?',
    'fr': 'Qui doit voyager ?',
}


def messages(language):
    from housing_localization import encode

    childhood, adulthood, *prompts = TEXT.get(language, TEXT['en'])
    cards = {f'{age}{count:02d}': f'{text}\n{count} / {len(NOTE_FLAGS[age])}'
             for age, text in (('Child', childhood), ('Adult', adulthood))
             for count in range(len(NOTE_FLAGS[age]) + 1)}
    cards.update(zip(PROMPTS, prompts, strict=True))
    traveler = TRAVELER_PROMPT.get(language, TRAVELER_PROMPT['en'])
    cards.update(ChooseChildTraveler=traveler, ChooseAdultTraveler=traveler,
                 ChooseChildHere=traveler, ChooseAdultHere=traveler)
    cards.update({f'{label:04d}': name for label, name in travel.TRAVELERS.items()})
    cards[INSCRIPTION] = encode(INSCRIPTIONS.get(language, INSCRIPTIONS['en']))
    return cards


def configure_talk(chart):
    from evfl.util import make_index

    graph = travel.EventGraph(chart)
    cards = {event.name: event for event in chart.events}
    following = travel.offer_time_travel(graph, cards)
    # Each tally converges before the next card. Shared notes count in both
    # era totals, and the two readings of note 12 use their separate flags.
    for age, flags in reversed(tuple(NOTE_FLAGS.items())):
        counts = [cards[f'{age}{count:02d}'] for count in range(len(flags) + 1)]
        for card in counts:
            card.data.nxt = make_index(following)
        for note, flag in reversed(tuple(enumerate(flags))):
            counts = [graph.switch(f'{age}Note{note:02d}_Count{count:02d}', 'GameDataActor',
                                   'EventQueryIsGameDataBool', {0: counts[count + 1], 1: counts[count]},
                                   {'GameDataName': flag, 'Index': -1}) for count in range(note + 1)]
        following, = counts
    cards[INSCRIPTION].data.nxt = make_index(following)
    chart.entry_points[0].main_event = make_index(cards[INSCRIPTION])


def compile_assets():
    import outfit_state

    stone_path = f'AI/{STONE}.root.ainb'
    graph = talk.graph(stone_path, 'Root')
    graph['Nodes'] = [
        talk.node(stone_path, 0, 'Element_Simultaneous', children=(1,),
                  props={'Int': [talk.prop('EndPolicy', 0), talk.prop('ResultPolicy', 0)]}),
        talk.node(stone_path, 1, 'UserDefined', 'ExecuteGenericDummyAction'),
    ]
    talk.compile_assets(STONE, talk.ASSETS, talk.message_file(STONE), tuple(label for label in messages('en')
                              if label != travel.SONG_CARD and not label.isdecimal()),
                        interaction=talk.add_interaction(graph, STONE, action=talk.CHECK_ACTION), configure=configure_talk)
    outfit_state.compile_arrival(talk.ASSETS)


def near_check_root(binary, common, radius):
    """Set Check validity from player-to-pivot distance, independent of model size."""
    from ainb import AINB
    from light_temple_echo import Graph

    data = AINB.from_binary(binary).as_dict()
    data['Blackboard'] = data['Blackboard'] or {'F32': []}
    graph = Graph(data, common)
    dispatcher, = (n for n in graph.nodes if n['Name'] == talk.REQUEST_ACTION)
    reserved, = (n for n in graph.nodes if n['Name'] == 'QueryAttentionSenderIsReservedDoAction')
    check, = (n for n in graph.nodes if n['Node Type'] == 'Element_BoolSelector'
              and reserved['Node Index'] in n['Queries'])

    stone = graph.native('AISchedule.action.ReflectFlyMove.module', 'QueryActorGetPosition')
    distance = graph.native('AISchedule.brain.priorityVeryClose.module', 'QueryMathCalcVectorDistance',
                            FromVector=stone, ToVector=graph.player_position())
    near = graph.less_equal(distance, radius)
    set_valid = graph.native('DoorChainLock.root', 'OneShotAttentionSenderChangeClientValid',
                             DoActionType=talk.CHECK_ACTION, Bool=near)
    execute, = set_valid['Properties']['Bool']
    if execute['Name'] != 'ExecuteEveryFrame' or not execute['Default Value']:
        raise ValueError('Expected the stock per-frame Check validity control')
    root, = (n for n in graph.nodes if 'Is Root Node' in n['Flags'])
    # Keep the validity control independent of the reserved interaction.
    # Recheck the distance on use as well, in case the input was queued inside.
    root['Plugs']['Child'].insert(0, {'Name': '', 'Node Index': set_valid['Node Index']})
    fire = graph.select(near, dispatcher, graph.dummy())
    yes, = (plug for plug in check['Plugs']['Child'] if plug['Name'] == 'True')
    if yes['Node Index'] != dispatcher['Node Index']:
        raise ValueError('Unexpected waystone Check event dispatcher')
    yes['Node Index'] = fire['Node Index']
    return graph.binary()


def bind_root(actor, files, components, resource, api, *, binary=None):
    info = f'AI/AIInfo/{actor}.engine__actor__AIInfo.bgyml'
    root = f'AI/{actor}.root.ainb'
    components['AIInfoRef'] = '?' + info
    files[info] = api.byml.dumps({'RootAIRef': f'Work/AI/Root/{actor}.root.ain'})
    files[root] = (talk.ASSETS / Path(root).name).read_bytes() if binary is None else binary
    for path in (info, root):
        resource.need(path, len(files[path]) + 8192)


def add(lake, config, field, shared, resource, raw, scene_path, api):
    from farore_well import identity
    from lake_details import place

    byml, fmt = api.byml, api.fmt
    maps, report = lake['maps'], lake['report']
    tables = {path: byml.loads(shared[path]) for path in (fmt.ACTORINFO, fmt.GAMEACTORINFO)}
    models = {row['__RowId']: row for row in tables[fmt.ACTORINFO]}
    source_scene = scene_path('HyruleField_Child', 'Dynamic')
    donor, = [a for a in byml.loads(raw(source_scene))['Actors'] if a['Hash'] == config['source_hash']]
    source = donor['Gyaml']
    if source != config['source_actor']:
        raise ValueError(f'Unexpected drawbridge waystone donor {source}')

    output, asset = api.static_props.make(STONE, source, config['shape'], tables, resource, raw, api)
    # Unlike a generic scenery prop, this model expects the native light-rig
    # bone. Keep its lighting metadata while retaining our independent actor,
    # physical shape and interaction.
    for path, keys in ((fmt.ACTORINFO, ('UsePreActorRenderer', 'IsSinglePreActorRender', 'PreActorRenderInfoHeapSize')),
                       (fmt.GAMEACTORINFO, ('HasLightRigBone',))):
        native, = (row for row in tables[path] if row['__RowId'] == source)
        clone, = (row for row in tables[path] if row['__RowId'] == STONE)
        clone.update({key: native[key] for key in keys})
    pack_path, = output
    pack = api.zstool.Sarc(output[pack_path])
    files = {path: pack.read(path) for path in pack.names()}
    root_path = fmt.actor_path(STONE)
    root = byml.loads(files[root_path])
    talk.bind_actor(STONE, files, root, resource, raw, api, check=True)
    client_path = f'Attention/ClientParam/{STONE}_Check.game__attention__ClientParam.bgyml'
    client = byml.loads(files[client_path])
    for probe in client['CheckList']:
        fan = probe['CheckTypeAreaFan']
        fan['AttentionFanRadius'] = min(fan['AttentionFanRadius'], config['check_radius_m'])
    files[client_path] = byml.dumps(client)
    common = api.zstool.Sarc(raw('Pack/AI.Global.Product.111.pack.zs'))
    binary = near_check_root((talk.ASSETS / f'{STONE}.root.ainb').read_bytes(), common, config['check_radius_m'])
    bind_root(STONE, files, root['Components'], resource, api, binary=binary)
    files[root_path] = byml.dumps(root)
    resource.need(root_path, len(files[root_path]) + 8192)
    output[pack_path] = api.zsmod.sarc_pack(files)

    # Both stock ELink users have an Always effect and no world AI.
    # Use the ambient actor's passive setup and the note's effect user.
    effect_donor = api.zstool.Sarc(raw(f'Pack/Actor/{NOTE_ACTOR}.pack.zs'))
    note = byml.loads(effect_donor.read(fmt.actor_path(NOTE_ACTOR)))['Components']
    if resource.get(EFFECT_PATH) <= 0:
        raise ValueError(f'Missing stock fairy-message particle resource {EFFECT_PATH}')
    emitter = api.zstool.Sarc(raw(f'Pack/Actor/{AMBIENT_EMITTER}.pack.zs'))
    actor = byml.loads(emitter.read(fmt.actor_path(AMBIENT_EMITTER)))
    actor['Components']['ELinkRef'] = note['ELinkRef']
    elink = note['ELinkRef'].removeprefix('?')
    root_path = fmt.actor_path(GLOW)
    files = {elink: effect_donor.read(elink), root_path: byml.dumps(actor)}
    glow_pack = f'Pack/Actor/{GLOW}.pack.zs'
    output[glow_pack] = api.zsmod.sarc_pack(files)
    resource.need(root_path, len(files[root_path]) + 8192)
    resource.need(glow_pack, len(output[glow_pack]) + 65536)
    tables[fmt.ACTORINFO].append(dict(models[AMBIENT_EMITTER], __RowId=GLOW, ELinkUserName=NOTE_ACTOR,
                                     InstanceHeapSize=models[NOTE_ACTOR]['InstanceHeapSize']))
    tables[fmt.GAMEACTORINFO].append({'__RowId': GLOW})

    rotation = [0., radians(config['yaw_degrees']), 0.]
    factor = config['scale']
    scale = [value * factor for value in donor.get('Scale', [1., 1., 1.])]
    position = api.static_props.fit(models[source], config['center_xz'], config['ground_y'],
                                    rotation, scale, api)
    glow_offset = [value * factor for value in config['glow_offset']]
    glow_offset[2] += config['glow_standoff_m']
    glow_position = api.local_offset(position, rotation, glow_offset)
    locations = {}
    for variant in (field, travel.CHILD):
        static_path, dynamic_path = (scene_path(variant, layer) for layer in ('Static', 'Dynamic'))
        static, dynamic = (byml.loads(maps[path] if path in maps else raw(path)) for path in (static_path, dynamic_path))
        used, srts = identity((static, dynamic))
        stone = place(dynamic, STONE, f'{variant}/{STONE}', position, rotation, scale, used, srts, api)
        glow = place(dynamic, GLOW, f'{variant}/{GLOW}', glow_position, rotation, [factor] * 3, used, srts, api)
        locations[variant] = dict(stone, glow_hash=glow['hash'])
        maps[dynamic_path] = byml.dumps(dynamic)
        if variant == field:
            next(scene for scene in report['scenes'][field] if scene['path'] == dynamic_path)['added'] += 2
            adult_stone, adult_glow = stone, glow
    maps.update(output)
    for path, rows in tables.items():
        size = len(shared[path])
        shared[path] = byml.dumps(sorted(rows, key=lambda row: row['__RowId']))
        resource.need(path, resource.get(path) + len(shared[path]) - size)

    light = add_fill_light(lake, config['fill_light'], adult_stone, resource, raw, api)
    report['fairy_waystone'] = dict(asset, **adult_stone, scene=field, source_scene=source_scene,
                                  source_hash=config['source_hash'], event=talk.event_name(STONE),
                                  check_radius_m=config['check_radius_m'], note_flags=NOTE_FLAGS, placements=locations,
                                  fill_light=light,
                                  glow=dict(adult_glow, actor=GLOW, source_actor=NOTE_ACTOR,
                                            source_scene=scene_path('HyruleField_Child', 'Static'),
                                            source_hash=3691962739011943062,
                                            emitter_donor=AMBIENT_EMITTER, resource=EFFECT_PATH,
                                            effect_key=EFFECT_KEY))


def add_fill_light(lake, config, stone, resource, raw, api):
    from lake_details import place_points, point_template

    maps, report = lake['maps'], lake['report']
    name = STONE + 'SurfaceFill'
    setting = f'System/GameGraphics/LocationalLightPointSetting/{name}.game__gfx__LocationalLightPointSetting.bgyml'
    maps[setting] = api.byml.dumps(dict(Name=name, Intensity=config['intensity'], SourceRadius=config['radius'],
                                        IsEnableExposure=False, IsUseColorTemperature=True,
                                        ColorTemperature=config['temperature']))
    resource.need(setting, len(maps[setting]) + 8192)
    # Use the same light group and light type as the nearby house fills.
    # These are close sources outside both local faces, not a directional
    # spotlight that can miss the engraved profile.
    lights = [dict(name=f'{name}_{side.title()}', offset=offset,
                   position=api.local_offset(stone['position'], stone['rotation'], offset))
              for side, offset in config['offsets'].items()]
    states = report['construction']['light_states']
    child = api.LIGHT_SCENE.format(travel.CHILD)
    paths = [child, *(state['path'] for state in states.values())]
    template = dict(point_template(raw, api), IsSetPositionDirect=True)
    for path in paths:
        original = maps[path] if path in maps else raw(path)
        scene = api.byml.loads(original)
        place_points(scene, (dict(setting=setting, lights=lights),), template, raw, api)
        maps[path] = api.byml.dumps(scene)
        resource.need(path, max(resource.get(path), len(original) + 8192) + len(maps[path]) - len(original))
    for state in states.values():
        state['added'] += len(lights)
    report['added_lights'] += len(lights)
    return dict(group='DoorLight', setting=setting, lights=lights, scenes=paths)


def add_starts(lake, config, files, starts_path, raw, scene_path, api):
    from farore_well import place_start

    maps, report = lake['maps'], lake['report']
    stone = report['fairy_waystone']
    crossing = config['arrival_sign']
    starts = api.byml.loads(files[starts_path])
    for variant, site in stone['placements'].items():
        static_path, dynamic_path = (scene_path(variant, layer) for layer in ('Static', 'Dynamic'))
        static, dynamic = (api.byml.loads(maps[path] if path in maps else raw(path))
                           for path in (static_path, dynamic_path))
        sign, = [a for a in static['Actors'] if a['Gyaml'] == crossing['actor'] and a.get('Name') == crossing['name']]
        # Use the stock sign's ground height and horizontal facing. The sign
        # has a full Euler rotation, so keep the arriving player upright.
        dx, _, dz = api.local_offset([0., 0., 0.], sign['Rotate'], [0., 0., 1.])
        distance = crossing['stand_off_m'] / hypot(dx, dz)
        x, y, z = sign['Translate']
        position = [x + dx * distance, y + crossing['ground_clearance_m'], z + dz * distance]
        # Both routes use the same upright start facing away from the sign.
        away = [0., atan2(dx, dz), 0.]
        start_id = place_start(starts[variant], travel.START, f'{variant}/{travel.START}',
                               static, dynamic, position, away, api)
        site['arrival'] = dict(starts[variant][travel.START], hash=start_id)
        maps[dynamic_path] = api.byml.dumps(dynamic)
        for entry in report['scenes'].get(variant, ()):
            if entry['path'] == dynamic_path:
                entry['added'] += 1
        site['arrival_sign'] = dict(source_scene=static_path, source_hash=int(sign['Hash']),
                                    actor=sign['Gyaml'], name=sign['Name'], position=sign['Translate'])
    files[starts_path] = api.byml.dumps(starts)


if __name__ == '__main__':
    compile_assets()
