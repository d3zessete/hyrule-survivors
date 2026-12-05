"""Open the Kakariko middle door onto a rainy copy of the front castle garden."""
from functools import partial
import math
import json
from pathlib import Path

import carpenter_flags as flags
import character_talk as talk
import light_temple_finale as finale
import community_hall as hall
import kakariko_zelda as zelda
import mansion_garden_sages as sages
import mansion_garden_epilogue as epilogue
import pedestal_quest as quest
import pond_playarea as play_area
import pond_round
import waystone_travel as travel


ENTRY = play_area.KAKARIKO_DOOR_CHECK
EXIT = 'MarketRowWindmill_MansionGardenExit'
BATTLE_EXIT = 'MansionGarden_BattleExit'
PORTAL = 'MarketRowWindmill_MansionGardenTriforce'
RESET_POT = 'MansionGarden_ResetPot'
FIGHT_TORCH = 'MansionGarden_FightTorch'
AREA = 'MarketRowWindmill_MansionGarden'
WORK_PATH = f'Work/Banc/Scene/MarketRowWindmill/{AREA}.bcett.json'
ARRIVAL = 'MansionGardenEntrance'
RETURN = 'MansionGardenReturn'
RETURN_AREAS = quest.RETURN_SITES['Kakariko'][1:]
RETURN_EVENT = 'MarketRowWindmill_MansionGardenReturn'
WARP_RETURN = 'MarketRowWindmill_MansionGardenWarpReturn'
SAVE_RETURN = 'MarketRowWindmill_MansionGardenSaveReturn'
TAG = 'MansionGarden'
FLOWS = (ENTRY, EXIT, BATTLE_EXIT, PORTAL, RETURN_EVENT, WARP_RETURN, SAVE_RETURN, RESET_POT, FIGHT_TORCH, epilogue.MENU, zelda.SHEIK,
         *(flow for flow in finale.FLOWS if flow != finale.ESCAPE))
EVENT_DONORS = {talk.event_name(EXIT): 'ShadowTemple_Gimmick_Departure',
                talk.event_name(BATTLE_EXIT): 'ShadowTemple_Gimmick_Departure',
                talk.event_name(RETURN_EVENT): 'FaroreWindArrive',
                talk.event_name(WARP_RETURN): 'FaroreWindArrive',
                talk.event_name(SAVE_RETURN): 'FaroreWindArrive',
                talk.event_name(epilogue.MENU): 'FaroreWind',
                **{flow: donor for flow, donor in finale.EVENT_DONORS.items() if flow != talk.event_name(finale.ESCAPE)}}
ADULT_SCENE = dict(IsForceSwitchChildOrAdult=True, IsChildWhenChangeBanc=False,
                   IsChildWhenInitializingScene=False)
PLAYER_WALL = 'MansionGarden_PlayerBarrier'
PLAYER_WALL_SOURCE = 'FldObj_AirWall_Player'
PLAYER_WALL_SHAPE = 'FldObj_AirWall_Base_Body_0'
WINDMILL_WALL = talk.PREFIX + 'ShiftedWindmillWall'
CLIMB_WALL = 'FldObj_AirWall_ClimbPlayer'
HEDGE_SOURCE_PREFIX = 'Land_HrlCastle_Hedge_'
HEDGE_PREFIX = 'MansionGarden_Hedge_'
HEDGE_AI = 'MansionGarden_HedgeLod'
HEDGE_ROOT = f'AI/{HEDGE_AI}.root.ainb'
HEDGE_LIGHTS = (f'System/GameGraphics/LocationalLightPointSetting/{TAG}_HedgeLeaf.game__gfx__LocationalLightPointSetting.bgyml',)
ROCK_SOURCE = 'Land_Kokiri_Rock_A_11'
ROCK_SOURCE_HASH = 5596566358210859454
GRAVEYARD = 'Graveyard_Adult'
WORLD = f'WorldMgr/WorldParam/{AREA}.game__wm__WorldParam.bgyml'
TITLE = 'Mansion Garden'
PALETTE_PACK = 'Pack/EnvPalette.pack.zs'
PALETTE = f'WorldMgr/ResEnvPaletteTimeTable/{AREA}.game__wm__ResEnvPaletteTimeTable.bgyml'
DAYLIGHT = f'WorldMgr/ResEnvPalette/{AREA}.game__wm__ResEnvPalette.bgyml'
RAIN = 'WorldMgr/ResWeatherInfluenceParam/Rainy.game__wm__ResWeatherInfluenceParam.bgyml'
RELIEF = 'Obj_TimeTemple_TriforceRelief_A_01'
RELIEF_HASH = 6884261700324007292
PILLAR = 'EftLoc_SageRoom_LightPillar_00'
PILLAR_HASH = 3208174965134825053
PORTAL_SPOT = f'System/GameGraphics/LocationalLightSpotSetting/{PORTAL}.game__gfx__LocationalLightSpotSetting.bgyml'
# Stock spotlights measure latitude from straight down, as in the Deku Tree skylight.
SPOT_DOWN = 0.
SPOT_UP = -180.
SAGE_COLORS = {
    'Impa': (.65, .32, 1.),
    'Nabooru': (1., .52, .19),
    'Ruto': (.25, .60, 1.),
    'Darunia': (1., .26, .18),
    'Saria': (.32, 1., .46),
    'Rauru': (1., .83, .34),
}
SAGE_SPOTS = {name: PORTAL_SPOT.replace(PORTAL, f'{TAG}_{name}Downlight') for name in SAGE_COLORS}


def messages(language):
    prompt, yes, no = {
        'en': ('Travel to the Temple of Light?', 'Yes', 'No'),
        'de': ('Zum Tempel des Lichts reisen?', 'Ja', 'Nein'),
        'fr': ('Rejoindre le Temple de la Lumière ?', 'Oui', 'Non'),
        'es': ('¿Viajar al Templo de la Luz?', 'Sí', 'No'),
        'it': ('Vuoi raggiungere il Tempio della Luce?', 'Sì', 'No'),
    }.get(language, ('Travel to the Temple of Light?', 'Yes', 'No'))
    requirement = {
        'en': "Nayru's Love is required.",
        'de': 'Nayrus Umarmung wird benötigt.',
        'fr': 'L’amour de Nayru est requis.',
        'es': 'Se necesita el amor de Nayru.',
        'it': 'È necessario l’amore di Nayru.',
    }.get(language, "Nayru's Love is required.")
    reset_prompt, reset, cancel = {
        'en': ('Reset the gardens and the Temple?', 'Reset', 'Cancel'),
        'de': ('Garten und Tempel zurücksetzen?', 'Zurücksetzen', 'Abbrechen'),
        'fr': ('Réinitialiser le jardin et le Temple ?', 'Réinitialiser', 'Annuler'),
        'es': ('¿Reiniciar el jardín y el Templo?', 'Reiniciar', 'Cancelar'),
        'it': ('Ripristinare il giardino e il Tempio?', 'Ripristina', 'Annulla'),
    }.get(language, ('Reset the gardens and the Temple?', 'Reset', 'Cancel'))
    fight_prompt = {
        'de': 'Kampf starten?', 'fr': 'Commencer le combat ?', 'es': '¿Iniciar el combate?',
        'it': 'Cominciare lo scontro?',
    }.get(language, 'Start fight?')
    leave_text = {
        'en': ('Leaving will end this battle for now.\nTo fight again, check the torch by\nthe hedge when you return.',
               'Return to Kakariko', 'Keep fighting'),
        'de': ('Gehst du, endet der Kampf vorerst.\nUntersuche später die Fackel an\nder Hecke, um erneut zu kämpfen.',
               'Nach Kakariko', 'Weiterkämpfen'),
        'fr': ('Si tu pars, le combat prend fin.\nÀ ton retour, examine la torche près\nde la haie pour reprendre le combat.',
               'Retourner à Cocorico', 'Continuer le combat'),
        'es': ('Si te vas, el combate acaba por ahora.\nAl volver, examina la antorcha junto\nal seto para combatir de nuevo.',
               'Volver a Kakariko', 'Seguir luchando'),
        'it': ('Se esci, lo scontro finisce per ora.\nAl ritorno esamina la torcia accanto\nalla siepe per combattere di nuovo.',
               'Torna a Calbarico', 'Continua a combattere'),
    }
    leave, withdraw, stay = leave_text.get(language, leave_text['en'])
    return {PORTAL: {'Prompt': prompt, 'MissingNayru': requirement + '\n' + prompt, '0001': yes, '0002': no},
            RESET_POT: {'Prompt': reset_prompt, '0001': reset, '0002': cancel},
            FIGHT_TORCH: {'Prompt': fight_prompt, '0001': yes, '0002': no},
            BATTLE_EXIT: {'Prompt': leave, '0001': withdraw, '0002': stay},
            **sages.messages(language), **zelda.messages(language), **epilogue.messages(language)}


def choose_garden_state(event, normal, sealed):
    from light_temple import FINISHED_ONCE, set_flag

    def choose(name, flag, yes, no):
        branches = {case: action for case, action in enumerate((yes, no)) if action is not None}
        return event.switch(name, 'GameDataActor', 'EventQueryIsGameDataBool', branches,
                            {'GameDataName': flag, 'Index': -1})

    remember = set_flag(event, 'RecognizeCompletedFloorSeven', epilogue.COMPLETE, True, sealed)
    legacy = choose('FinishedFloorSeven', FINISHED_ONCE, remember, normal)
    complete = choose('ChooseGardenAfterSeal', epilogue.COMPLETE, sealed, legacy)
    return choose('GardenSealReplayPending', epilogue.REPLAY_PENDING, normal, complete)


def enter_garden(event, name, *, boot=None, fade_out=True):
    boot = boot or talk.event_name(hall.ARRIVE_EVENT)
    normal = pond_round.change_scene(event, name, AREA, ARRIVAL, boot=boot, fade_out=fade_out)
    sealed = pond_round.change_scene(event, name + 'Sealed', epilogue.AREA, ARRIVAL, boot=boot, fade_out=fade_out)
    return choose_garden_state(event, normal, sealed)


def configure_travel(chart, *, entering):
    from evfl.util import make_index

    event = travel.EventGraph(chart)
    if entering:
        departure = enter_garden(event, 'WalkIntoGarden')
        built = event.switch('HousesBuilt', 'GameDataActor', 'EventQueryIsGameDataBool', {0: departure},
                             {'GameDataName': flags.LOADED['B'], 'Index': -1})
        departure = zelda.check_garden_access(event, built)
    else:
        departure = return_to_kakariko(event)
    adult = event.switch('IsAdult', 'GameDataActor', 'EventQueryIsGameDataBool', {1: departure},
                         {'GameDataName': travel.ERA, 'Index': -1})
    chart.entry_points[0].main_event = make_index(adult)
    chart.actors.pop(0)


def return_to_kakariko(event, *, fade_out=True):
    intact, alternative = RETURN_AREAS
    boot = talk.event_name(RETURN_EVENT)
    normal = pond_round.change_scene(event, 'ReturnToKakariko', intact, RETURN, boot=boot, fade_out=fade_out)
    burned = pond_round.change_scene(event, 'ReturnToAlternativeKakariko', alternative, RETURN,
                                     boot=boot, fade_out=fade_out)
    return event.switch('ChooseKakarikoVariant', 'GameDataActor', 'EventQueryIsGameDataBool',
                        {0: burned, 1: normal}, {'GameDataName': quest.KAKARIKO_ALTERNATIVE, 'Index': -1})


def configure_battle_exit(chart):
    from light_temple import FINISHED_ONCE
    from light_temple_echo import set_flags

    pond_round.system_speaker(chart)
    event = travel.EventGraph(chart)
    leave = return_to_kakariko(event, fade_out=False)
    leave = event.action('HealLinkAfterLeavingBattle', 'Player_Event', 'EventTriggerHealLifeMax', {}, leave)
    leave = clear_visit(event, finale.clear_combat(event, leave))
    leave = set_flags(event, 'KeepTheGardenOpen',
                      ((flag, True) for flag in (FINISHED_ONCE, epilogue.REPLAY_PENDING, *sages.FLAGS)), leave)
    finale.story.bind_nearest(event, finale.ORGAN_ACTOR)
    finale.story.bind_nearest(event, finale.PRELUDE_ACTOR)
    leave = finale.stop_organ(event, 'StopOrganBeforeLeaving', leave)
    leave = finale.stop_sound(event, 'StopPreludeBeforeLeaving', finale.PRELUDE_ACTOR, finale.PRELUDE_CUE, leave)
    leave = finale.story.fade(event, 'FadeOutBeforeLeavingBattle', 'Out', leave, length=1)
    pond_round.choice(chart.events[0], event, {0: leave}, default=1, name='LeaveTheGardenBattle')


def reveal_garden(event):
    reveal = event.action('FadeIn', 'UISystemActor', 'EventEventFadeIn',
                          {'Color': 0, 'IsWaitEnd': True, 'IsNoPlayAnime': False, 'Length': 1})
    return event.action('ResetCameraBehindLink', 'EventCamera',
                        'EventTriggerSendReserveCameraResetMessageToPlayerCamera', {'CameraResetPolicy': 1}, reveal)


def configure_return_camera(chart, *, warp=False):
    from evfl.util import make_index

    chart.events.clear()
    event = travel.EventGraph(chart)
    reset = reveal_garden(event)
    if warp:
        from light_temple_realm_story import stop_battle_music

        sealed = pond_round.change_scene(event, 'FinishWarpInSealedGarden', epilogue.AREA, ARRIVAL,
                                         boot=talk.event_name(hall.ARRIVE_EVENT), fade_out=False)
        reset = choose_garden_state(event, reset, sealed)
        reset = event.action('RestoreLinkAfterWarp', 'Player_Event', 'EventPlayerWarpVanish',
                             {'IsFarore': True, 'IsReverse': True, 'IsWaitEnd': True, 'Frame': 1.0}, reset)
        reset = clear_visit(event, stop_battle_music(event, 'ClearRealmMusicAfterWarp', reset))
    chart.entry_points[0].main_event = make_index(reset)
    chart.actors.pop(0)


def configure_save_return(chart):
    from evfl.util import make_index

    chart.events.clear()
    event = travel.EventGraph(chart)
    sealed = pond_round.change_scene(event, 'LoadSealedGardenFromSave', epilogue.AREA, ARRIVAL,
                                     boot=talk.event_name(hall.ARRIVE_EVENT))
    # This boot event owns the fade even when the save stays in the same map.
    chart.entry_points[0].main_event = make_index(choose_garden_state(event, reveal_garden(event), sealed))
    chart.actors.pop(0)


def reset_progress_flags():
    from carpenter_flags import CHEST_OPEN
    import light_temple

    upgrades = light_temple.upgrades.save_records()
    return (*sages.FLAGS, light_temple.REACHED, light_temple.upgrades.WELCOME_COMPLETE,
            *light_temple.ROUND_FLAGS, *light_temple.rauru.FLAGS, *zelda.SAVED_FLAGS,
            *(flag for _, flag in upgrades), *(f'{CHEST_OPEN}.{chest}' for chest, _ in upgrades))


def clear_visit(event, following):
    import light_temple

    adult = light_temple.set_flag(event, 'RestoreAdultLink', travel.ERA, False, following)
    return light_temple.echo.clear(event, 'ClearEcho', finale.reset(event, adult))


def reset_progress(event, following):
    from carpenter_flags import MIRROR_DIRECTIONS
    import light_temple

    reset = clear_visit(event, following)
    reset = event.action('ResetRealmWounds', 'GameDataActor', 'EventTriggerSetGameDataInt',
                         {'GameDataName': light_temple.combat.phantom.WOUND_COUNT, 'Index': -1, 'Value': 0}, reset)
    for instance in reversed(light_temple.mirror_ids()):
        reset = event.action(f'ResetMirror{instance}', 'GameDataActor', 'EventTriggerSetGameDataInt',
                             {'GameDataName': f'{MIRROR_DIRECTIONS}.{instance}', 'Index': -1, 'Value': 0}, reset)
    for flag in reversed(dict.fromkeys(reset_progress_flags())):
        reset = light_temple.set_flag(event, f'Reset{flag}', flag, False, reset)
    return reset


def configure_reset(chart):
    from light_temple import echo, set_flag

    pond_round.system_speaker(chart)
    event = travel.EventGraph(chart)
    reload_garden = pond_round.change_scene(event, 'ReloadGarden', AREA, ARRIVAL,
                                           boot=talk.event_name(hall.ARRIVE_EVENT))
    reset = reset_progress(event, reload_garden)
    reset = echo.set_flags(event, 'ClearGardenRewards',
                           ((flag, False) for flag in (epilogue.COMPLETE, *epilogue.SUMMONED)), reset)
    reset = set_flag(event, 'RequireAnotherSeal', epilogue.REPLAY_PENDING, True, reset)
    pond_round.choice(chart.events[0], event, {0: reset}, default=1)


def configure_fight_torch(chart):
    pond_round.system_speaker(chart)
    event = travel.EventGraph(chart)
    start = pond_round.change_scene(event, 'EnterTheGardenFight', finale.AREA, finale.START,
                                    boot=talk.event_name(finale.ARRIVE))
    pond_round.choice(chart.events[0], event, {0: clear_visit(event, start)}, default=1)


def configure_portal(chart):
    from evfl.util import make_index
    import light_temple

    prompt, missing = chart.events
    light_temple.configure_warp(chart, area=light_temple.AREAS[0], start=light_temple.ARRIVAL,
                                boot=talk.event_name(light_temple.ARRIVALS[0]))
    missing.data.params.data = prompt.data.params.data | {'MessageId': missing.data.params.data['MessageId']}
    missing.data.nxt = make_index(prompt.data.nxt.v)
    event = travel.EventGraph(chart)
    owns_spell = event.switch('HasNayrusLoveInPouch', 'PouchSystemActor', 'EventQueryIsExistInPouch',
                              {0: prompt, 1: missing}, {'Actor': 'Item_NayruLove', 'Num': 1})
    chart.entry_points[0].main_event = make_index(owns_spell)


def compile_assets(destination, romfs):
    import build_row as api

    for actor, entering in ((ENTRY, True), (EXIT, False)):
        play_area.compile_door(actor, destination, (), partial(configure_travel, entering=entering),
                               action=talk.OPEN_ACTION)
    play_area.compile_door(PORTAL, destination, ('Prompt', 'MissingNayru'), configure_portal, check=True)
    talk.compile_assets(RETURN_EVENT, destination, talk.message_file(RETURN_EVENT), ('Unused',),
                        configure=configure_return_camera)
    talk.compile_assets(WARP_RETURN, destination, talk.message_file(WARP_RETURN), ('Unused',),
                        configure=partial(configure_return_camera, warp=True))
    talk.compile_assets(SAVE_RETURN, destination, talk.message_file(SAVE_RETURN), ('Unused',),
                        configure=configure_save_return)
    play_area.compile_door(RESET_POT, destination, ('Prompt',), configure_reset, check=True)
    play_area.compile_door(FIGHT_TORCH, destination, ('Prompt',), configure_fight_torch, check=True)
    play_area.compile_door(BATTLE_EXIT, destination, ('Prompt',), configure_battle_exit, check=True)
    sages.compile_assets(destination)
    epilogue.compile_assets(destination, romfs)
    zelda.compile_assets(romfs, destination)
    config = json.loads((talk.ASSETS.parent.parent / 'row.json').read_text())['adult_kakariko']['mansion_garden']
    dictionaries = api.zsmod.dicts_by_id(romfs / 'Pack/ZsDic.pack.zs')
    source = romfs / 'Banc/HyruleCastle/HyruleCastle_Static.bcett.byml.zs'
    garden = api.byml.loads(api.zsmod.unzs(source.read_bytes(), dictionaries)[0])
    floor, = [a['Translate'][1] for a in garden['Actors'] if a['Hash'] == config['floor_anchor_hash']]
    finale.compile_events(destination, finale_layout(config, floor))
    finale.compile_map(romfs, destination, len(config['hedge_hashes']))


def finale_layout(config, floor):
    return dict(config['finale'], portal_xz=config['portal_center_xz'], floor_y=floor,
                fountain_hash=config['fountain_hash'],
                garden_bounds=(config['wall_x_span'], config['wall_z']))


def add_climate(maps, settings, resource, raw, banc_path, api):
    byml, fmt = api.byml, api.fmt
    graveyard = byml.loads(raw(banc_path(GRAVEYARD)))
    child = byml.loads(raw(banc_path('Graveyard_Child')))
    parent = graveyard['WorldMgrName']

    def resource_path(ref):
        return ref.removeprefix('Work/').removesuffix('.gyml') + '.bgyml'

    graveyard_world = byml.loads(raw(resource_path(child['WorldMgrName'])))
    stock_table = resource_path(graveyard_world['BasePalette_Cloudy'])
    stock_pack = raw(PALETTE_PACK)
    pack = api.zstool.Sarc(stock_pack)
    members = {name: pack.read(name) for name in pack.names()}
    timetable = byml.loads(members[stock_table])
    noon, = [slot['EnvPalette'] for slot in timetable['TimeTableArray'] if slot['Name'] == 'Noon']
    if not byml.loads(members[RAIN])['IsRain']:
        raise ValueError('The garden needs the stock rainy weather profile')
    daylight = byml.loads(members[resource_path(noon)])
    fog = daylight['VolumeFogParams1']
    daylight['VolumeFogParams1'] = dict(fog, NearDensity=.45, FarDensity=.8)
    daylight['VolumeFogParams2']['MieDensity'] = .55
    members[DAYLIGHT] = byml.dumps(daylight)
    noon = fmt.work(DAYLIGHT)
    members[PALETTE] = byml.dumps(dict(timetable, Name='Mansion Garden',
                                     TimeTableArray=[dict(slot, EnvPalette=noon)
                                                     for slot in timetable['TimeTableArray']]))
    maps[PALETTE_PACK] = api.zsmod.sarc_pack(members, like=stock_pack)
    resource.need(PALETTE_PACK, resource.get(PALETTE_PACK) + len(maps[PALETTE_PACK]) - len(stock_pack) + 8192)
    resource.need(PALETTE, max(resource.get(stock_table), len(members[PALETTE]) + 8192))
    resource.need(DAYLIGHT, len(members[DAYLIGHT]) + 8192)
    maps[WORLD] = byml.dumps({
        '$parent': parent, 'Name': 'Mansion Garden', 'DefaultEnvPalette': noon,
        'BasePalette_Bluesky': fmt.work(PALETTE), 'BasePalette_Cloudy': fmt.work(PALETTE),
        'WeatherData': {'WeatherFileName': fmt.work(RAIN)},
    })
    resource.need(WORLD, max(resource.get(resource_path(parent)), len(maps[WORLD]) + 8192))
    settings.update(WorldMgrName=fmt.work(WORLD), EnvEffectType=graveyard['EnvEffectType'],
                    CloudEnvType=child['CloudEnvType'])
    return dict(source=GRAVEYARD, world=WORLD, palette=PALETTE, lighting=noon, weather=RAIN)


def add_portal_asset(maps, tables, radii, resource, raw, api):
    from light_temple_waypoints import bind_check

    output, _ = api.static_props.make(PORTAL, RELIEF, None, tables, resource, raw, api, radii=radii)
    path, = output
    pack = api.zstool.Sarc(output[path])
    files = {name: pack.read(name) for name in pack.names()}
    actor_path = api.fmt.actor_path(PORTAL)
    root = api.byml.loads(files[actor_path])
    bind_check(PORTAL, files, root, resource, raw, api, radius=3.2, over_hearth=True)
    files[actor_path] = api.byml.dumps(root)
    maps[path] = api.zsmod.sarc_pack(files)
    resource.need(path, len(maps[path]) + 65536)
    resource.need(actor_path, len(files[actor_path]) + 8192)


def place_portal(scene, fountain, floor, config, models, used, srts, raw, scene_path, api):
    from lake_details import place
    from light_temple import AREAS, ARRIVAL as TEMPLE_ARRIVAL

    donor_scene = scene_path('Market_Adult', 'Static')
    relief, = [actor for actor in api.byml.loads(raw(donor_scene))['Actors'] if actor['Hash'] == RELIEF_HASH]
    x, z = config['portal_center_xz']
    well_x, _, well_z = fountain['Translate']
    # At zero yaw the flattened model's base faces +Z.
    rotation = [-math.pi / 2, math.atan2(well_x - x, well_z - z), 0.]
    scale = [config['portal_scale']] * 3
    position = api.static_props.fit(models[relief['Gyaml']], [x, z], floor + .015, rotation, scale, api)
    emblem = place(scene, PORTAL, f'{TAG}/Triforce', position, rotation, scale, used, srts, api)
    scene['Actors'][-1]['Presence'] = quest.presence(sages.PORTAL_OPEN)
    return dict(emblem, center_xz=[x, z], actor=PORTAL,
                source_actor=relief['Gyaml'], source_scene=donor_scene, source_hash=RELIEF_HASH,
                fountain_hash=fountain['Hash'], light_scene=api.LIGHT_SCENE.format(AREA), spot=PORTAL_SPOT,
                event=talk.event_name(PORTAL), destination=AREAS[0], destination_start=TEMPLE_ARRIVAL)


def place_rock(scene, portal, floor, size, models, used, srts, maps, tables, radii, resource, raw, scene_path, api):
    from lake_details import place
    from light_temple import EVENT_NPC, SAGES

    source_scene = scene_path('KokiriForest_Child', 'Dynamic')
    source, = [a for a in api.byml.loads(raw(source_scene))['Actors']
               if a['Hash'] == ROCK_SOURCE_HASH and a['Gyaml'] == ROCK_SOURCE]
    shape = ROCK_SOURCE + '__Physical'
    output, asset = api.static_props.make(sages.ROCK, ROCK_SOURCE, shape, tables, resource, raw, api, radii=radii)
    path, = output
    pack = api.zstool.Sarc(output[path])
    files = {name: pack.read(name) for name in pack.names()}
    performer = api.zstool.Sarc(raw(f'Pack/Actor/{SAGES[0][1]}.pack.zs')).read(EVENT_NPC)
    files[EVENT_NPC] = performer
    actor = api.paths(sages.ROCK)['actor']
    root = api.byml.loads(files[actor])
    root['Components']['EventPerformerRef'] = '?' + EVENT_NPC
    files[actor] = api.byml.dumps(root)
    maps[path] = api.zsmod.sarc_pack(files)
    resource.need(EVENT_NPC, max(resource.get(EVENT_NPC), len(performer) + 8192))
    resource.need(actor, max(resource.get(actor), len(files[actor]) + 8192))
    resource.need(path, max(resource.get(path), len(maps[path]) + 65536))
    x, z = portal['center_xz']
    rotation, scale = [0.] * 3, [size] * 3
    model = models[ROCK_SOURCE]
    position = api.static_props.fit(model, [x, z], floor - .11, rotation, scale, api)
    placed = place(scene, sages.ROCK, f'{TAG}/PortalRock', position, rotation, scale, used, srts, api)
    scene['Actors'][-1]['Presence'] = quest.presence(sages.PORTAL_OPEN, negated=True)
    bounds = api.market_groups.bounds(model, rotation, scale, position, api)
    return dict(placed, **asset, source_scene=source_scene, source_hash=source['Hash'], bounds=bounds,
                flag=sages.PORTAL_OPEN, fade_frames=sages.ROCK_FADE_FRAMES, ready_flags=sages.READY)


def add_hedges(scene, config, models, maps, tables, radii, resource, raw, source_scene, used, srts, api):
    """Use fixed-detail courtyard copies with the castle's native bodies."""
    from light_temple_echo import Graph
    from lake_details import place

    original = {actor['Hash']: actor for actor in api.byml.loads(raw(source_scene))['Actors']}
    hashes = set(config['hedge_hashes'])
    scene['Actors'] = [actor for actor in scene['Actors'] if actor['Hash'] not in hashes]
    lod = config['hedge_lod_level']
    stock_ai = api.zstool.Sarc(raw('Pack/AI.Global.Product.111.pack.zs'))
    graph = Graph(talk.graph(HEDGE_ROOT, 'Root'), stock_ai)
    graph.nodes.clear()
    graph.native('Common.event.root', 'OneShotEventActorSetModelLodManual', LodLevel=lod)
    ai = graph.binary()
    info = f'AI/AIInfo/{HEDGE_AI}.engine__actor__AIInfo.bgyml'
    ai_info = api.byml.dumps({'RootAIRef': f'Work/AI/Root/{HEDGE_AI}.root.ain'})
    resource.need(HEDGE_ROOT, len(ai) + 8192)
    resource.need(info, len(ai_info) + 8192)

    assets = {}
    hedges = []
    for hash_ in config['hedge_hashes']:
        source = original[hash_]
        native = source['Gyaml']
        if not native.startswith(HEDGE_SOURCE_PREFIX):
            raise ValueError(f'Unexpected garden hedge donor {native}')
        collider = HEDGE_PREFIX + native.removeprefix(HEDGE_SOURCE_PREFIX)
        if native not in assets:
            output, asset = api.static_props.make(collider, native, native + '__Physical', tables,
                                                  resource, raw, api, radii=radii)
            path, = output
            pack = api.zstool.Sarc(output[path])
            files = {key: pack.read(key) for key in pack.names()}
            private = api.paths(collider)
            root = api.byml.loads(files[private['actor']])
            root['Components']['AIInfoRef'] = '?' + info
            files[private['actor']] = api.byml.dumps(root)
            files.update({HEDGE_ROOT: ai, info: ai_info})
            resource.need(private['actor'], len(files[private['actor']]) + 8192)
            maps[path] = api.zsmod.sarc_pack(files)
            resource.need(path, len(maps[path]) + 65536)
            assets[native] = asset

        position, rotation, scale = source['Translate'], source.get('Rotate', [0.] * 3), source.get('Scale', [1.] * 3)
        collision = place(scene, collider, f'{TAG}/HedgeCollision/{hash_}', position, rotation, scale, used, srts, api)
        bounds = api.market_groups.bounds(models[native], rotation, scale, position, api)
        hedges.append(dict(collision, **assets[native], source_scene=source_scene, source_hash=hash_,
                           bounds=bounds, lod_level=lod))
    return hedges


def outdoor_light_base(maps, api):
    """Keep the placement format, but no fixtures from the closed hall or castle rooms."""
    donor = api.LIGHT_SCENE.format(hall.AREA)
    scene = api.byml.loads(maps[donor])
    groups = scene['GroupSetting']
    scene['GroupSetting'] = {'DoorLight': dict(groups['DoorLight'], PlacementSetting={})}
    return scene


def remove_hall_interiors(scenes, castle):
    """Retain the castle shell placements, whose hashes survive the hall conversion."""
    original = {actor['Hash'] for scene in castle for actor in scene['Actors']}
    removed = {actor['Hash'] for scene in scenes for actor in scene['Actors'] if actor['Hash'] not in original}
    for scene in scenes:
        scene['Actors'] = [actor for actor in scene['Actors'] if actor['Hash'] not in removed]
        for actor in scene['Actors']:
            if 'Links' in actor:
                actor['Links'] = [link for link in actor['Links'] if link['Dst'] not in removed]
        if 'AiGroups' in scene:
            scene['AiGroups'] = [group for group in scene['AiGroups']
                                 if all(ref.get('Reference') not in removed for ref in group['References'])]
        for key in ('FarDeleteGroups', 'SimultaneousGroups'):
            if key in scene:
                scene[key] = [members for group in scene[key]
                              if len(members := [ref for ref in group if ref not in removed]) > 1]
    return len(removed)


def light_hedges(path, hedges, config, maps, resource, raw, api):
    from lake_details import place_points, point_template

    setting, = HEDGE_LIGHTS
    name = Path(setting).name.split('.')[0]
    maps[setting] = api.byml.dumps(dict(Name=name, Color=dict(R=.67, G=1., B=.57, A=1.),
                                       Intensity=30., SourceRadius=1.35, SourceAttenuationDistance=5.5,
                                       IsEnableExposure=False, IsUseColorTemperature=False))
    resource.need(setting, len(maps[setting]) + 8192)
    group = dict(setting=setting, lights=[])

    west, east = config['wall_x_span']
    north, south = config['wall_z']
    for hedge in hedges:
        lo, hi = hedge['bounds']['min'], hedge['bounds']['max']
        x, _, z = [(a + b) / 2 for a, b in zip(lo, hi, strict=True)]
        position = [max(west + .8, min(east - .8, x)), hi[1] + .3, max(north + .6, min(south - .6, z))]
        group['lights'].append(dict(name=f'{TAG}/{hedge["source_hash"]}/{name}', position=position))

    lighting = api.byml.loads(maps[path])
    place_points(lighting, [group], point_template(raw, api), raw, api)
    old = len(maps[path])
    maps[path] = api.byml.dumps(lighting)
    resource.need(path, resource.get(path) + len(maps[path]) - old)
    return [group]


def light_spirits_and_portal(scene, portal, spirits, floor, sage_light_height, used, srts, maps,
                             resource, raw, scene_path, api):
    from lake_details import place
    from pedestal_finish import DONOR_SCENE, add_spots

    byml, fmt = api.byml, api.fmt
    pillar_scene = scene_path('SageRoom', 'Dynamic')
    pillar, = [actor for actor in byml.loads(raw(pillar_scene))['Actors'] if actor['Hash'] == PILLAR_HASH]
    light_path = api.LIGHT_SCENE.format(AREA)
    maps[light_path] = byml.dumps(outdoor_light_base(maps, api))
    donor = byml.loads(raw(DONOR_SCENE))['GroupSetting']['GoronCityEntrance']['PlacementSetting']['GoronCityEntrance_AS_A_05']
    source = donor['SpotLightSetting'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
    setting = byml.loads(raw(source))
    setting.update(Name='Triforce portal white', Color=dict(R=1., G=1., B=1., A=1.),
                   IsUseColorTemperature=False, Intensity=1750., InnerAngle=21., OuterAngle=45.,
                   SourceRadius=.28, SourceAttenuationDistance=8., IsEnableExposure=False, IsEnableFlickering=False)
    maps[PORTAL_SPOT] = byml.dumps(setting)
    resource.need(PORTAL_SPOT, max(resource.get(source), len(maps[PORTAL_SPOT]) + 8192))
    x, z = portal['center_xz']
    for name, spot_y, effect_y, pitch, latitude in (
            ('Above', floor + 5.6, floor + 5.6, math.pi, SPOT_DOWN),
            ('Below', floor - .22, floor - .10, 0., SPOT_UP)):
        template = dict(donor, Latitude=latitude, Longitude=0., SpotLightSetting=fmt.work(PORTAL_SPOT),
                        IsSetPositionDirect=True)
        label = PORTAL + name
        emitter = [x, spot_y, z]
        add_spots(maps, {light_path: {label: emitter}}, template, resource, raw, api, group=label)
        effect = place(scene, pillar['Gyaml'], f'{TAG}/{name}Light', [x, effect_y, z], [pitch, 0., 0.],
                       [.24] * 3, used, srts, api)
        scene['Actors'][-1]['Presence'] = quest.presence(sages.PORTAL_OPEN)
        portal.setdefault('beams', {})[name] = dict(effect, actor=pillar['Gyaml'], source_scene=pillar_scene,
                                                    source_hash=PILLAR_HASH, emitter=emitter, latitude=latitude)
    for spirit in spirits:
        name = spirit['name']
        slot = spirit['actor'].removeprefix(f'{TAG}_')
        path = SAGE_SPOTS[slot]
        color = dict(zip('RGBA', (*SAGE_COLORS[slot], 1.), strict=True))
        maps[path] = byml.dumps(dict(setting, Name=f'{name} overhead light', Color=color, Intensity=1150.,
                                     InnerAngle=22., OuterAngle=46., SourceAttenuationDistance=8.))
        resource.need(path, max(resource.get(source), len(maps[path]) + 8192))
        template = dict(donor, Latitude=SPOT_DOWN, Longitude=0., SpotLightSetting=fmt.work(path),
                        IsSetPositionDirect=True, IsValidVolumeFog=True)
        x, y, z = spirit['position']
        emitter = [x, y + sage_light_height, z]
        label = spirit['actor'] + 'Above'
        add_spots(maps, {light_path: {label: emitter}}, template, resource, raw, api, group=label)
        spirit['overhead_light'] = dict(setting=path, position=emitter, color=color)


def add_returns(village, variants, config, starts, scene_path, api):
    from farore_well import identity, place_start

    maps, report = village['maps'], village['report']
    returns = {}
    for variant in variants:
        static_path, dynamic_path = (scene_path(variant, layer) for layer in ('Static', 'Dynamic'))
        static, dynamic = (api.byml.loads(maps[path]) for path in (static_path, dynamic_path))
        entry = report['middle_door_checks'][variant]
        door, = [actor for actor in dynamic['Actors'] if actor['Hash'] == entry['door']]
        sill = [entry['position'][0], door['Translate'][1], entry['position'][2]]
        position = api.local_offset(sill, entry['rotation'], [0., .035, config['village_return_distance_m']])
        tilt, yaw, roll = entry['rotation']
        rotation = [tilt, yaw + math.radians(config['village_return_left_degrees']), roll]
        marker = place_start(starts[variant], RETURN, f'{variant}/{RETURN}', static, dynamic, position,
                             rotation, api)
        used, srts = identity((static, dynamic))
        camera = hall.place_camera_walls(dynamic, {'BehindGardenDoor': config['village_door_camera_bounds']},
                                        used, srts, api, scene=variant, frame=(sill, entry['rotation']), project='B')
        returns[variant] = dict(name=RETURN, hash=marker, position=position, rotation=rotation, camera=camera)
        maps[dynamic_path] = api.byml.dumps(dynamic)
        next(layer for layer in report['scenes'][variant] if layer['path'] == dynamic_path)['added'] += 2
    return returns


def align_village_backdrop(village, variants, name, model, rotation, config, scene_path, api):
    placements = {}
    for variant in variants:
        path = scene_path(variant, 'Dynamic')
        scene = api.byml.loads(village['maps'][path])
        actor, = [a for a in scene['Actors'] if a['Gyaml'] == name]
        scale = actor.get('Scale', [1.] * 3)
        old = api.market_groups.bounds(model, actor['Rotate'], scale, actor['Translate'], api)
        facing = village['report']['middle_door_checks'][variant]['rotation']
        outward = api.local_offset([0.] * 3, facing, [0., 0., 1.])
        right = api.local_offset([0.] * 3, facing, [1., 0., 0.])
        rotated = api.market_groups.bounds(model, rotation, scale, [0.] * 3, api)
        depth = sum((old['max'][axis] - old['min'][axis]) * abs(outward[axis]) for axis in (0, 2))
        width = sum((rotated['max'][axis] - rotated['min'][axis]) * abs(right[axis]) for axis in (0, 2))
        current_depth = sum((rotated['max'][axis] - rotated['min'][axis]) * abs(outward[axis])
                            for axis in (0, 2))
        right_m = width * config['village_backdrop_right_fraction']
        back_m = current_depth * config['village_backdrop_back_fraction']
        center = [(old['min'][axis] + old['max'][axis]) / 2. - (depth + back_m) * outward[axis]
                  + right_m * right[axis] for axis in (0, 2)]
        position = api.static_props.fit(model, center, old['min'][1], rotation, scale, api)
        actor.update(Translate=position, Rotate=rotation)
        village['maps'][path] = api.byml.dumps(scene)
        placements[variant] = dict(hash=actor['Hash'], position=position, rotation=rotation,
                                   shift_m=depth + back_m, right_m=right_m, extra_back_m=back_m)
    return placements


def place_windmill_walls(scene, walls, config, floor, mansion, east, donor, source_scene,
                         model, used, srts, api):
    from lake_details import place

    model_lo, model_hi = model['ModelAabbMin'], model['ModelAabbMax']
    length = model_hi['Z'] - model_lo['Z']
    span, gap = config['wall_x_span'], config['windmill_wall_gap_m']
    depth = config['windmill_wall_depth_m']
    depth_scale = depth / (model_hi['X'] - model_lo['X'])
    width = span[1] - span[0]
    factor = width / length
    scale = [depth_scale, factor, factor]
    base = floor - config['windmill_wall_sink_m'] - .05
    placements = {}

    def put(name, xz, yaw):
        rotation = [0., yaw, 0.]
        position = api.static_props.fit(model, xz, base, rotation, scale, api)
        placed = place(scene, WINDMILL_WALL, f'{TAG}/WindmillWall/{name}', position, rotation, scale, used, srts, api)
        placements[name] = dict(placed, actor=WINDMILL_WALL, source_actor=donor['Gyaml'], source_scene=source_scene,
                                source_hash=donor['Hash'], collision_shape=None,
                                bounds=api.market_groups.bounds(model, rotation, scale, position, api))

    for name, side in (('NorthWall', -1), ('SouthWall', 1)):
        # This donor wall is one-sided. Face the textured side into the garden.
        if side < 0:
            tile_face = max(tile['bounds']['max'][2] for tile in walls[name])
        else:
            tile_face = min(tile['bounds']['min'][2] for tile in walls[name])
        center = [sum(span) / 2., tile_face - side * (gap + depth / 2.)]
        put(name, center, -side * math.pi / 2.)

    left = mansion['bounds']['max'][2] - config['windmill_wall_return_left_overlap_m']
    x = east['bounds']['min'][0] - config['windmill_wall_return_inset_m'] + depth / 2.
    put('MansionReturn', [x, left + width / 2.], 0.)
    return placements


def add(village, lake, variants, config, shared, resource, raw, scene_path, banc_path, api):
    from farore_well import START_POSITIONS, identity, place_start
    from hall_furnishings import tile_wall
    from lake_details import place
    from light_temple import FINISHED_ONCE
    import light_temple_waypoints as waypoints

    byml, fmt = api.byml, api.fmt
    tables = {path: byml.loads(shared[path]) for path in (fmt.ACTORINFO, fmt.GAMEACTORINFO)}
    zelda.add(village, config['zelda_guide'], tables, resource, raw, scene_path, api)
    starts = byml.loads(shared[START_POSITIONS])
    returns = add_returns(village, variants, config, starts, scene_path, api)
    models = {row['__RowId']: row for row in tables[fmt.ACTORINFO]}
    row_name, door_name, mansion_name = (api.PREFIX + name for name in ('Row', 'MiddleDoor', 'BackdropHouse'))
    door_model = models[door_name]

    maps = lake['maps']
    pot_config = config['reset_pot']
    torch_config = config['fight_torch']
    radii = {'calc': 30., 'display': 30., 'load': 45.}
    maps.update(hall.runtime_air_wall(PLAYER_WALL, PLAYER_WALL_SOURCE, PLAYER_WALL_SHAPE,
                                     tables, resource, raw, api, hit_mask='HitOnlyPlayer'))
    maps.update(play_area.door_pack(EXIT, tables, resource, raw, api, radii, open_box=True))
    maps.update(play_area.door_pack(BATTLE_EXIT, tables, resource, raw, api, radii, check=True, invisible=True))
    add_portal_asset(maps, tables, radii, resource, raw, api)
    sages.add_assets(maps, tables, resource, raw, api)
    waypoints.prepare((RESET_POT,), pot_config, maps, tables, resource, raw, api)
    maps.update(play_area.door_pack(FIGHT_TORCH, tables, resource, raw, api, radii, check=True, invisible=True))
    for actor in (EXIT, BATTLE_EXIT, PORTAL, RETURN_EVENT, WARP_RETURN, SAVE_RETURN, RESET_POT, FIGHT_TORCH):
        flow = talk.flow_path(actor)
        maps[flow] = (talk.ASSETS / Path(flow).name).read_bytes()
        resource.need(flow, len(maps[flow]) + 8192)
    source_path = scene_path(variants[0], 'Dynamic')
    source = {actor['Gyaml']: actor for actor in byml.loads(village['maps'][source_path])['Actors']
              if actor['Gyaml'] in (row_name, door_name, mansion_name)}
    hall_paths = [scene_path(hall.AREA, layer) for layer in ('Static', 'Dynamic')]
    static, dynamic = (byml.loads(maps[path]) for path in hall_paths)
    castle, castle_dynamic = (byml.loads(raw(scene_path(hall.CASTLE, layer))) for layer in ('Static', 'Dynamic'))
    removed_hall = remove_hall_interiors((static, dynamic), (castle, castle_dynamic))
    # Restore the castle's location markers from the copy used for the hall.
    native = {actor['Hash']: actor for actor in castle['Actors']}
    static['Actors'] = [native.get(actor['Hash'], actor) if actor['Gyaml'] == 'LocationArea' else actor
                        for actor in static['Actors']]
    used, srts = identity((static, dynamic))
    floor_scene = scene_path(hall.CASTLE, 'Static')
    anchor, = [actor for actor in byml.loads(raw(floor_scene))['Actors'] if actor['Hash'] == config['floor_anchor_hash']]
    if anchor['Gyaml'] != 'Area':
        raise ValueError('Unexpected front garden terrace anchor')
    floor = anchor['Translate'][1]
    west_x, west_z = config['west_door_xz']
    sill = [west_x, floor, west_z]
    half_turn = [0., math.pi, 0.]
    row = source[row_name]
    row_rotation = api.matrix_euler(api.matmul(api.euler_matrix(half_turn), api.euler_matrix(row['Rotate'])))
    relative = [a - b for a, b in zip(row['Translate'], source[door_name]['Translate'], strict=True)]
    row_position = api.local_offset(sill, half_turn, relative)

    def building(name, label, position, rotation):
        actor = source[name]
        scale = actor.get('Scale', [1.] * 3)
        placed = place(dynamic, name, f'{TAG}/{label}', position, rotation, scale, used, srts, api)
        return dict(placed, actor=name, source_scene=source_path, source_hash=actor['Hash'],
                    bounds=api.market_groups.bounds(models[name], rotation, scale, position, api))

    houses = building(row_name, 'HousingRow', row_position, row_rotation)
    leaf = building(door_name, 'ReturnDoor', sill, row_rotation)
    door = dynamic['Actors'][-1]
    handle = play_area.place_door_check(dynamic, EXIT, f'{TAG}/OpenGardenDoor', door, door_model, used, srts, api)
    mansion_source = source[mansion_name]
    turn = [0., math.radians(config['mansion_yaw_delta_degrees']), 0.]
    mansion_rotation = api.matrix_euler(api.matmul(api.euler_matrix(turn),
                                                  api.euler_matrix(mansion_source['Rotate'])))
    mansion_position = api.static_props.fit(models[mansion_name], config['mansion_center_xz'],
                                           floor - config['mansion_sink_m'],
                                           mansion_rotation, mansion_source.get('Scale', [1.] * 3), api)
    mansion = building(mansion_name, 'Mansion', mansion_position, mansion_rotation)
    village_houses = align_village_backdrop(village, variants, mansion_name, models[mansion_name],
                                           mansion_rotation, config, scene_path, api)

    walls = {name: tile_wall(dynamic, f'{TAG}/{name}', config['wall_x_span'], z, floor, config['wall_panels'],
                             models[play_area.FLOOR_SOURCE], (used, srts), api, pitch=pitch)
             for name, z, pitch in zip(('NorthWall', 'SouthWall'), config['wall_z'], (math.pi / 2, -math.pi / 2),
                                       strict=True)}
    wall_source_scene = scene_path(variants[0], 'Static')
    wall_hash = village['report']['construction']['windmill_wall'][variants[0]]['original_hash']
    donor, = [a for a in byml.loads(raw(wall_source_scene))['Actors'] if a['Hash'] == wall_hash]
    wall_asset, _ = api.static_props.make(WINDMILL_WALL, donor['Gyaml'], None, tables, resource, raw, api)
    maps.update(wall_asset)
    cameras = place_camera_blocks(dynamic, config, floor, sill, houses, mansion, walls, used, srts, api)
    ivy = native[config['entrance_ivy_hash']]
    castle_dynamic_path = scene_path(hall.CASTLE, 'Dynamic')
    castle_dynamic = castle_dynamic['Actors']
    climb_hashes = set(config['entrance_left_climb_wall_hashes'])
    climb_walls = [actor for actor in castle_dynamic if actor['Hash'] in climb_hashes]
    if len(climb_walls) != 2 or any(actor['Gyaml'] != CLIMB_WALL for actor in climb_walls):
        raise ValueError('Expected the two castle climb walls to the left of the courtyard entrance')
    limits = place_player_blocks(dynamic, config, floor, leaf, mansion, ivy, used, srts, api)
    limits.append(place_climb_block(dynamic, config, floor, climb_walls, castle_dynamic_path, used, srts, api))
    facade_names = {'HousingFrontNorth', 'HousingFrontSouth', 'MansionNorthWing', 'MansionSouthSide'}
    facade_bounds = {part['name']: (part['bounds']['min'], part['bounds']['max']) for part in limits
                     if part['name'] in facade_names}
    cameras.update(hall.place_camera_walls(dynamic, facade_bounds, used, srts, api, scene=TAG))
    east, = [edge for edge in limits if edge['name'] == 'East']
    windmill_walls = place_windmill_walls(dynamic, walls, config, floor,
                                        mansion, east, donor, wall_source_scene, models[donor['Gyaml']], used, srts, api)
    return_bounds = windmill_walls['MansionReturn']['bounds']
    lo, hi = return_bounds['min'], return_bounds['max']
    garden_edge = windmill_walls['SouthWall']['bounds']['max'][2]
    bounds = ([lo[0], floor - .4, lo[2]], [hi[0], hi[1], garden_edge])
    limits.append(place_player_block(dynamic, 'MansionReturn', bounds, used, srts, api))
    cameras.update(hall.place_camera_walls(dynamic, {'MansionReturn': bounds}, used, srts, api, scene=TAG))

    x_offset, _, face_depth = play_area.door_face_offset(door_model, door.get('Scale', [1.] * 3))
    distance = face_depth + config['arrival_distance_m']
    arrival = api.local_offset(sill, row_rotation, [x_offset, .035, distance])
    template, = [a for a in castle_dynamic if a['Gyaml'] == 'StartPos' and a.get('Name') == 'EntrancePos']
    starts[AREA] = {}
    arrival_id = place_start(starts[AREA], ARRIVAL, f'{AREA}/{ARRIVAL}', static, dynamic,
                             arrival, row_rotation, api, template=template)
    starts[AREA][''] = dict(starts[AREA][ARRIVAL])
    def place_prop(actor, label, prop, xz, rotation, scale):
        position = api.static_props.fit(models[prop['source_actor']], xz, floor, rotation, scale, api)
        placed = place(dynamic, actor, f'{TAG}/{label}', position, rotation, scale, used, srts, api)
        return dict(placed, actor=actor, event=talk.event_name(actor), source_actor=prop['source_actor'],
                    source_scene=prop['source_scene'], source_hash=prop['source_hash'], collision_shape=prop['shape'])

    reset_pot = place_prop(RESET_POT, 'ResetPot', pot_config, config['reset_pot_xz'],
                           [0., math.pi / 2, 0.], [pot_config['scale']] * 3)
    donor, = (a for a in byml.loads(raw(torch_config['source_scene']))['Actors']
              if a['Hash'] == torch_config['source_hash'])
    if donor['Gyaml'] != torch_config['source_actor']:
        raise ValueError(f'Unexpected rematch torch donor {donor["Gyaml"]}')
    torch_model = models[donor['Gyaml']]
    torch_rotation = [0., math.pi / 2., 0.]
    torch_scale = [1.] * 3
    torch_pos = api.static_props.fit(torch_model, torch_config['xz'], floor, torch_rotation, torch_scale, api)
    fight_torch = place(dynamic, donor['Gyaml'], f'{TAG}/FightTorch', torch_pos, torch_rotation, torch_scale,
                        used, srts, api)
    # The torch itself signals that the rematch is available.
    unlocked = quest.presence(FINISHED_ONCE)
    dynamic['Actors'][-1]['Presence'] = unlocked
    x, z = torch_config['xz']
    check = place(dynamic, FIGHT_TORCH, f'{TAG}/FightTorchCheck', [x - .36, floor + .9, z], torch_rotation,
                  [1.] * 3, used, srts, api)
    dynamic['Actors'][-1]['Presence'] = unlocked
    fight_torch.update(actor=donor['Gyaml'], source_scene=torch_config['source_scene'],
                       source_hash=torch_config['source_hash'], collision_shape=torch_config['shape'],
                       check=dict(check, actor=FIGHT_TORCH, event=talk.event_name(FIGHT_TORCH), unlock_flag=FINISHED_ONCE))
    courtyard_fountain, = [actor for actor in static['Actors'] if actor['Hash'] == config['fountain_hash']]
    portal = place_portal(dynamic, courtyard_fountain, floor, config, models, used, srts, raw, scene_path, api)
    rock = place_rock(dynamic, portal, floor, config['portal_rock_scale'], models, used, srts,
                      maps, tables, radii, resource, raw, scene_path, api)
    hedge_scene = scene_path(hall.CASTLE, 'Dynamic')
    hedges = add_hedges(dynamic, config, models, maps, tables, radii, resource, raw, hedge_scene, used, srts, api)
    spirits = sages.place_spirits(dynamic, lake['report']['light_temple'], config['sage_positions_xz'], floor,
                                  courtyard_fountain['Translate'], used, srts, scene_path, api)
    light_spirits_and_portal(dynamic, portal, spirits, floor, config['sage_light_height_m'], used, srts, maps,
                             resource, raw, scene_path, api)
    hedge_lights = light_hedges(portal['light_scene'], hedges, config, maps, resource, raw, api)
    settings = byml.loads(maps[banc_path(hall.AREA)])
    castle_settings = byml.loads(raw(banc_path(hall.CASTLE)))
    location = hall.set_location(settings, castle_settings['BaseLocation'], static, maps, resource, raw, api,
                                 scene=AREA, title=TITLE)
    for layer, scene, original in zip(('Static', 'Dynamic'), (static, dynamic), hall_paths, strict=True):
        scene['FilePath'] = WORK_PATH
        path = scene_path(AREA, layer)
        maps[path] = byml.dumps(scene)
        resource.need(path, len(maps[path]) + max(resource.get(original) - len(maps[original]), 0))
    registry_path = play_area.BANC_INFO
    registry = byml.loads(shared[registry_path])
    audio, = [row['SoundSceneryName'] for row in registry if row['__RowId'] == GRAVEYARD]
    settings.update(Banc={'Main': WORK_PATH}, IsEnableBakeTextureLOD=False, **ADULT_SCENE,
                    LocationalLightScenePlacement=fmt.work(portal['light_scene']), SoundSceneryName=audio)
    # Keep the regular castle shadows around the playable courtyard while
    # dropping the extra screen-space contact-shadow pass in this visit.
    settings['SceneShadowSetting']['IsEnableScreenSpaceShadow'] = False
    climate = add_climate(maps, settings, resource, raw, banc_path, api)
    maps[banc_path(AREA)] = byml.dumps(settings)
    donor, = [row for row in registry if row['__RowId'] == hall.CASTLE]
    registry.append(dict(donor, __RowId=AREA, BancMain=WORK_PATH, SoundSceneryName=audio, IsEnabledTimeSound=False))
    removed = (portal['hash'], rock['hash'], fight_torch['hash'], check['hash'],
               *(beam['hash'] for beam in portal['beams'].values()),
               *(spirit['hash'] for spirit in spirits))
    final_report = finale.add_scene(finale_layout(config, floor), static, dynamic, settings=settings,
                                   registry=registry, starts=starts, start_template=template, portal=portal,
                                   reset_medallion=reset_pot, exit_prompt=handle,
                                   removed=removed, hedges=hedges, maps=maps, tables=tables, resource=resource,
                                   raw=raw, api=api, scene_path=scene_path, banc_path=banc_path)
    sealed_garden = epilogue.add(static, dynamic, garden_area=AREA, layout=finale_layout(config, floor),
                                settings=settings, portal=portal, rock=rock, spirits=spirits, registry=registry,
                                starts=starts, maps=maps, tables=tables, resource=resource, raw=raw, api=api,
                                scene_path=scene_path, banc_path=banc_path)
    for path, rows in tables.items():
        binary = byml.dumps(sorted(rows, key=lambda row: row['__RowId']))
        resource.need(path, resource.get(path) + len(binary) - len(shared[path]))
        shared[path] = binary
    registry_data = byml.dumps(sorted(registry, key=lambda row: row['__RowId']))
    resource.need(registry_path, resource.get(registry_path) + len(registry_data) - len(shared[registry_path]))
    shared[registry_path] = registry_data
    binary = byml.dumps(starts)
    resource.need(START_POSITIONS, resource.get(START_POSITIONS) + len(binary) - len(shared[START_POSITIONS]))
    shared[START_POSITIONS] = binary
    village['report']['mansion_garden'] = dict(
        scene=AREA, source_scene=hall.CASTLE, floor_y=floor, floor_source=dict(path=floor_scene, hash=anchor['Hash']),
        climate=climate, location=location, music_soundscape=audio, portal=portal, sages=spirits,
        rock_reveal=rock, reset_pot=reset_pot, fight_torch=fight_torch,
        entry_event=talk.event_name(ENTRY), exit_event=talk.event_name(EXIT), returns=returns,
        arrival=dict(name=ARRIVAL, hash=arrival_id, position=arrival, rotation=row_rotation),
        houses=houses, mansion=mansion, village_backdrop=village_houses, return_door=leaf, return_prompt=handle,
        walls=walls, windmill_walls=windmill_walls, camera_walls=cameras, player_limits=limits,
        hedges=hedges, hedge_lights=hedge_lights, removed_hall_placements=removed_hall,
        finale=final_report, epilogue=sealed_garden,
        wall_source=dict(actor=play_area.FLOOR_SOURCE, placed_actor=play_area.FLOOR,
                         collision_shape=api.paths(play_area.FLOOR)['shape'],
                         scene=scene_path('ShadowTemple', 'Dynamic'), hash=play_area.FLOOR_HASH))


def place_camera_blocks(scene, config, floor, sill, houses, mansion, walls, used, srts, api):
    depth = config['camera_wall_depth_m']
    bottom, top = floor - .35, floor + config['camera_wall_height_m']
    house_lo, house_hi = (houses['bounds'][edge] for edge in ('min', 'max'))
    mansion_lo, mansion_hi = (mansion['bounds'][edge] for edge in ('min', 'max'))
    bounds = {
        'HousingRow': ([house_lo[0] + .25, bottom, house_lo[2] + .35],
                       [sill[0] - .4, house_hi[1] + .15, house_hi[2] - .35]),
        'Mansion': ([mansion_lo[0] + config['mansion_front_inset_m'], bottom, mansion_lo[2] + .4],
                    [mansion_hi[0] - .4, mansion_hi[1] + .15, mansion_hi[2] - .4]),
    }
    left, right = config['wall_x_span']
    inset = config['side_camera_inset_m']
    north = min(tile['bounds']['min'][2] for tile in walls['NorthWall']) + inset
    south = max(tile['bounds']['max'][2] for tile in walls['SouthWall']) - inset
    bounds['NorthWall'] = ([left - .02, bottom, north - depth], [right + .02, top, north + .03])
    bounds['SouthWall'] = ([left - .02, bottom, south - .03], [right + .02, top, south + depth])
    return hall.place_camera_walls(scene, bounds, used, srts, api, scene=TAG)


def place_player_block(scene, name, bounds, used, srts, api):
    from lake_details import place

    lower, upper = bounds
    position = [(lower[0] + upper[0]) / 2, lower[1], (lower[2] + upper[2]) / 2]
    scale = [(b - a) / 4 for a, b in zip(lower, upper, strict=True)]
    if min(scale) <= 0.:
        raise ValueError(f'Invalid courtyard collider {name}')
    entry = place(scene, PLAYER_WALL, f'{TAG}/GardenBoundary{name}', position, [0.] * 3, scale, used, srts, api)
    return dict(entry, name=name, actor=PLAYER_WALL, collision_shape=PLAYER_WALL_SHAPE,
                bounds={'min': lower, 'max': upper})


def place_climb_block(scene, config, floor, walls, source_scene, used, srts, api):
    # The native climb walls flank the opening. Cover the full span between
    # their four-metre boxes and overlap the north courtyard boundary.
    left = min(wall['Translate'][0] - 2. * wall['Scale'][0] for wall in walls)
    right = max(wall['Translate'][0] + 2. * wall['Scale'][0] for wall in walls)
    near = max(wall['Translate'][2] + 2. * wall['Scale'][2] for wall in walls)
    north = config['wall_z'][0]
    shift = config['entrance_left_climb_shift_m']
    bounds = ([left - .6, floor - 3., north - .35 - shift],
              [right + .7, floor + config['camera_wall_height_m'], near + .6 - shift])
    block = place_player_block(scene, 'IvyClimbBoundary', bounds, used, srts, api)
    return dict(block, source_scene=source_scene, source_actor=CLIMB_WALL,
                source_hashes=sorted(wall['Hash'] for wall in walls))


def place_player_blocks(scene, config, floor, door, mansion, ivy, used, srts, api):

    if ivy['Gyaml'] != 'Land_HrlCastle_ProceduralIvy_D':
        raise ValueError('Expected the castle ivy beside the courtyard entrance')
    west = config['west_door_xz'][0]
    east = config['wall_x_span'][1] - .25
    north, south = config['wall_z']
    bottom = floor - .4
    top = floor + config['camera_wall_height_m']
    door_lo, door_hi = (door['bounds'][edge][2] for edge in ('min', 'max'))
    lo, hi = (mansion['bounds'][edge] for edge in ('min', 'max'))
    front = lo[0] + config['mansion_front_inset_m']
    side_north, side_south = lo[2] + 1.1, hi[2] - 1.1
    ivy_z = ivy['Translate'][2]
    ivy_start = max(door_hi + .48, ivy_z - 4.3)
    ivy_bottom = floor - 3.
    wing_front = lo[0] - .22

    # Keep the right-side box behind the front face so the approach stays walkable.
    boxes = {
        'West': ([-23., bottom, north - .3], [west - 1., top, south + .3]),
        'East': ([east - .24, bottom, north - .3], [east + .24, top, south + .3]),
        'HousingFrontNorth': ([west - .12, bottom, north], [west + .36, top, door_lo - .42]),
        'HousingFrontSouth': ([west - .12, bottom, door_hi + .42], [west + .36, top, south]),
        'HousingNorthReturn': ([west - 1.25, bottom, north - .20], [west + .55, top, north + .28]),
        'HousingSouthReturn': ([west - 1.25, bottom, south - .28], [west + .55, top, south + .20]),
        'MansionFront': ([front - .24, bottom, side_north], [front + .24, top, side_south]),
        'MansionNorthSide': ([wing_front, bottom, north - .22], [east + .12, top, side_north + .50]),
        'MansionSouthSide': ([front - .24, bottom, side_south - .25], [east + .12, top, hi[2]]),
        'MansionNorthWing': ([wing_front, bottom, north + .20], [front + .06, top, side_north + .95]),
        'IvyBacking': ([west - 3., ivy_bottom, ivy_start], [west + .78, top, ivy_z + 5.]),
        'IvyFront': ([west + .54, ivy_bottom, ivy_start], [west + 1.95, top, south + .35]),
        'IvyCornerReturn': ([west - 3., ivy_bottom, south - 1.20], [west + 2.15, top, south + .35]),
    }
    return [place_player_block(scene, name, bounds, used, srts, api) for name, bounds in boxes.items()]
