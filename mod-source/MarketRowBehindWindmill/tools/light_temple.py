"""Build the six Temple of Light floors from the same basement layout."""
from functools import partial
import json
import math
from pathlib import Path
import zlib

import carpenter_flags as flags
import carpenter_mission as mission
import character_idle
import carpenter_prototype as prototype
import character_talk as talk
import light_temple_comic as comic
import light_temple_decor as decor
import light_temple_echo as echo
import light_temple_encounters as combat
import light_temple_memories as memories
import light_temple_puzzle as puzzle
import light_temple_rauru as rauru
import light_temple_realm as realm
import light_temple_sheik as sheik_intro
import light_temple_spell as spell
import light_temple_upgrades as upgrades
import light_temple_waypoints as waypoints
import light_temple_zelda as zelda
import pond_playarea as hall
import pond_round
import pond_tower
import waystone_travel as travel


AREAS = tuple(f'LightTemple_{floor:02d}' for floor in range(1, 7))
LOCATION = 'LightTemple'
LOCATION_TITLES = {'en': 'Temple of Light', 'de': 'Tempel des Lichts', 'es': 'Templo de la Luz',
                   'fr': 'Temple de la Lumière', 'it': 'Tempio della Luce'}
ARRIVAL = 'LightTempleBossRoom'
AGE_ARRIVAL = 'LightTempleLowerDoor'
FOREST = 'ForestTemple'
FLOOR_SOUND_DONORS = (None, 'SpiritTemple', 'WaterTemple', 'FireTemple', 'InsideTheDekuTree', None)
TEMPLE_OF_TIME_MUSIC = 'BGM_ShrineOfTime_Adult'
TEMPLE_OF_TIME_SCENERY = 'Sound/Scenery/Area_TempleOfTime.game__sound__SceneryParam.bgyml'
BGM_GENERAL = 'Sound/Bgm/Game/BGMGeneralParam/BGMGeneralParam_Default.game__sound__BGMGeneralParam.bgyml'
TEMPLE_MUSIC_MIX = 'Sound/Bgm/Game/BgmBaseParam/BGM_ShrineOfTime.game__sound__BgmProcParam.bgyml'
TEMPLE_MUSIC_ACTOR = 'LightTemple_ShrineMusic'
TEMPLE_MUSIC_SOURCE = 'Banc/Market/Market_Adult_Static.bcett.byml.zs'
TEMPLE_MUSIC_HASH = 14332122982462220402
FLOOR = 'LightTemple_RoundFloor'
FLOOR_SOURCE = 'Land_SpiritTemple_RoomFloor_A_17'
FLOOR_SHAPE = FLOOR_SOURCE + '__Physical'
FLOOR_SCENE = 'Banc/SpiritTemple/SpiritTemple_Dynamic.bcett.byml.zs'
FLOOR_HASH = 7799229662477227362
HATCH_BOTTOM = 'LightTemple_HatchBottom'
HATCH_BOTTOM_SOURCE = 'Obj_Abyss_A_01'
HATCH_BOTTOM_SCENE = 'Banc/ShadowTemple/ShadowTemple_Static.bcett.byml.zs'
HATCH_BOTTOM_HASH = 14533367982149660993
POT = 'LightTemple_Cauldron'
ADVANCE = 'LightTemple_Advance'
TAPESTRY = 'LightTemple_Tapestry'
TAPESTRY_SOURCE = decor.TAPESTRY_MODEL
PAINTING = 'Obj_ForestTemple_PhantomGanonPainting_A_01'
ARRIVALS = tuple(area + '_Arrival' for area in AREAS)
ADVANCES = (ADVANCE, *(f'{area}_Advance' for area in AREAS[1:]))
SPELL_FLOWS = spell.flow_names(AREAS)
SHEIK = 'LightTemple_Sheik'
SHEIK_SOURCE = 'Npc_Hylia_Sheik_Adult'
SHEIK_SHAPE = 'Npc_Hylia_WN_cct_Standing'
SHEIK_IDLE = 'Act_Normal_Wait'
SAGES = (
    ('LightTemple_Impa', 'Dm_Npc_Hylia_Impa_Adult', 'Npc_Hylia_Impa_Child', 'Act_Think_Wait', 'Act_Normal_Wait'),
    ('LightTemple_Nabooru', 'Dm_Npc_Gerudo_Nabooru_Adult', 'Npc_Gerudo_Nabooru_Child',
     'Act_FoldArm_Wait', 'Act_Normal_Wait'),
    ('LightTemple_Ruto', 'Dm_Npc_Zora_Ruto_Adult_001', 'Npc_Zora_Ruto_Adult_001', 'Act_Think_Wait', 'Act_Normal_Wait'),
    ('LightTemple_Darunia', 'Dm_Npc_Goron_Darunia_Adult', 'Npc_Goron_Darunia_Child', 'Act_Think_Wait', 'Act_Normal_Wait'),
    ('LightTemple_Saria', 'Npc_Kokiri_Saria_Adult', 'Npc_Kokiri_Saria_Child', 'Act_Think_Wait', 'Act_Normal_Wait'),
    ('LightTemple_Rauru', 'Dm_Npc_Hylia_Rauru', 'Dm_Npc_Hylia_Rauru', realm.IDLE, realm.IDLE),
)
SAGE_SPIRITS = tuple(echo.spirit_actor(sage[0]) for sage in SAGES)
DARK_WITNESS = 'LightTemple_DarkLinkWitness'
DARK_WITNESS_SOURCE = 'Enemy_MiddleBoss_DarkLink'
DARK_WITNESS_SCENE = 'Banc/DreamWorld/DarkLinkStage_Static.bcett.byml.zs'
DARK_WITNESS_HASH = 5325108145413909025
DARK_WITNESS_IDLE = 'DarkWait'
DARK_WITNESS_CLIP = {'node': 20082, 'name': 'Dark_Wait'}
DARK_WITNESS_FLINCH = 'DarkChanceDamage'
DARK_WITNESS_HIT_CLIP = {'node': 20088, 'name': 'Dark_Chance_Damage_F'}
DARK_WITNESS_AS = f'AS/{DARK_WITNESS}.root.asb'
DARK_WITNESS_ELINK = f'Component/ELink/{DARK_WITNESS_SOURCE}.engine__component__ELinkParam.bgyml'
DARK_WITNESS_IMPACT = 'Death_Omen'
DARK_WITNESS_SMOKE = 'Death_Disappear'
DARK_WITNESS_MAGIC = 'LightTemple_DarkLinkMagic'
DARK_MAGIC_LOCATOR_SOURCE = 'EftLoc_SageRoom_BlueLight_00'
DARK_MAGIC_LOCATOR_SCENE = 'Banc/SageRoom/SageRoom_Dynamic.bcett.byml.zs'
DARK_MAGIC_LOCATOR_HASH = 558693995331165843
DARK_MAGIC_EFFECT_SOURCE = 'Enemy_MiddleBoss_DarkLink_EffectLocater'
DARK_MAGIC_EFFECT_PARAM = f'Component/ELink/{DARK_MAGIC_EFFECT_SOURCE}.engine__component__ELinkParam.bgyml'
DARK_MAGIC_BURST = 'Disappear_Land'
DARK_MAGIC_TRAIL = 'Disappear'
ECHO_FLOWS = (echo.ARRIVE, *(echo.return_flow(area) for area in AREAS))
TRAVEL_POTS = tuple(area + '_TravelPot' for area in AREAS)
FINISHED_ONCE = 'LightTemple_FinishedOnce'
SAVE_CHECKS = (*(waypoints.save_check(area) for area in AREAS), waypoints.SAVE_VERIFY)
FLOWS = (POT, *ARRIVALS, *ADVANCES, SHEIK, *decor.HINT_ACTORS, *rauru.LINKS, *memories.ACTORS, *comic.ACTORS,
         *zelda.ACTORS,
         *SPELL_FLOWS, *ECHO_FLOWS, *realm.FLOWS, *TRAVEL_POTS, waypoints.ARRIVE, *SAVE_CHECKS)
# Reserve the former music flag's saved slot for existing saves.
SAVED_FLAGS = (*puzzle.ROUND_FLAGS, *memories.KOKIRI_TALK_FLAGS, rauru.SOLVED, *rauru.EXPOSED,
               'LightTemple_SheikMusicReady')
# Keep the old shadow key's save slots reserved for existing saves.
RETIRED_SHADOW_KEY_FLAGS = (
    'LightTemple_ShadowKeyLit',
    *(f'LightTemple_TurnKey{part}_{state}' for part in ('Ring', 'Shaft')
      for state in ('Turned', 'One', 'Two', 'Three')),
)
PROGRESS_FLAGS = (*puzzle.CIRCUIT_FLAGS, *combat.STALCHILD_FLAGS[:combat.ORIGINAL_STALCHILD_COUNT])
ROUND_FLAGS = (*puzzle.ROUND_FLAGS, *spell.FLAGS, spell.SUMMON_REQUESTED,
               *memories.KOKIRI_TALK_FLAGS, rauru.SOLVED, *rauru.EXPOSED,
               combat.PHANTOM.flag, *realm.FLAGS, *PROGRESS_FLAGS, *combat.STALCHILD_REINFORCEMENTS,
               upgrades.LOWER_GATE)
SAGE_LINES = (
    "You have carried our hopes this far, Link;\ncome through, and let us stand\nbeside you again.",
    "Good work, kid; just a little further,\nand you can leave the rest to us.",
    "You have kept me waiting quite long enough,\nLink, so finish what you came to do\nand receive my thanks in person.",
    "That’s my brother—keep that up, and I’ll\nhave to teach the whole mountain\na dance in your honor!",
    "Keep going, Link; when you reach us,\nI want to hear you play something\njust because it makes you happy.",
    "You have done well, Link. Now meet us\nin our chamber. Enter the Sacred Realm\nand we can strengthen the seal together.",
)
SHEIK_LINES = (
    "This temple takes a different\nshape for everyone who enters.\nThis journey is yours alone, Link.",
    "On the road to the Sacred Realm,\nyou'll see familiar faces and\nmoments you thought you'd forgotten.",
    "The temple tests your awareness.\nThink on what you remember, and\nwhat you only wish had happened.",
    "The Sages can lend you their strength.\nCall upon your friends\nwhen you need them.",
)
EVENT_NPC = 'Component/EventPerformerParam/EventNPC.engine__component__EventPerformerParam.bgyml'
REACHED = 'LightTemple_02'
SHELL = {
    'LightTemple_Basement': ('Land_ForestTemple_Room_A_17', 6083364067952791184),
    'LightTemple_BossWing': ('Land_ForestTemple_Room_A_22', 9383544286208643318),
}
STAIR_LAYERS = {'StairSlope': 'GroundHighResSmooth', 'StairStep': 'GroundHighResRough'}
START_HASH = 7330387629530333392
FAR_ROOM_HASH = 13666689672387394216
PIVOT_HASH = 1285941600815034363
DROP_DIALOGUE_PAUSE_FRAMES = 8
HATCH_SHOT_FRAMES = 42
HATCH_OPEN_FRAMES = 12
DROP_RISE_M = 4.75
DROP_ANIMATION = 'Fall'
ARRIVAL_FALL_HEIGHT = 14.
ARRIVAL_FALL_FRAMES = 66
ARRIVAL_LAND_FRAMES = 23
LAND_ANIMATION = 'Land'
# Reserve the old save slot after removing the test torch.
RETIRED_TORCH_FLAG = 'LightTemple_DirectionalTorchLit'
PACK_ACTORS = (POT, *SHELL, FLOOR, HATCH_BOTTOM, *puzzle.PACK_ACTORS, TAPESTRY, *decor.ACTORS.values(), combat.GATE,
               *combat.PACK_ACTORS, SHEIK, *memories.ACTORS, *comic.ACTORS, *zelda.ACTORS,
               *(sage[0] for sage in SAGES), *SAGE_SPIRITS, DARK_WITNESS, DARK_WITNESS_MAGIC,
               realm.story.MAGIC_SOUND_ACTOR,
               *realm.PACK_ACTORS, *TRAVEL_POTS,
               upgrades.GATE, TEMPLE_MUSIC_ACTOR,
               *(reward for _, reward, _ in upgrades.CHESTS.values()))
POINTS = tuple(f'System/GameGraphics/LocationalLightPointSetting/{area}.game__gfx__LocationalLightPointSetting.bgyml'
               for area in AREAS)
EVENT_DONORS = {talk.event_name(actor): 'FaroreWindArrive' for actor in ARRIVALS}
EVENT_DONORS.update({talk.event_name(actor): 'ShadowTemple_Gimmick_Departure'
                     for actor in ADVANCES})
EVENT_DONORS.update({talk.event_name(actor): 'FaroreWind' for actor in SPELL_FLOWS})
EVENT_DONORS.update({talk.event_name(actor): 'FaroreWindArrive' for actor in ECHO_FLOWS})
EVENT_DONORS[talk.event_name(realm.ARRIVAL)] = 'FaroreWindArrive'
EVENT_DONORS[talk.event_name(realm.story.NAVI_HINT)] = 'Navi_EnemyHint_Stalchild'
EVENT_DONORS.update({talk.event_name(name): 'ShadowTemple_Gimmick_Departure'
                     for name in (*realm.story.MILESTONES, realm.story.REVIVE)})
EVENT_DONORS[talk.event_name(realm.finale.ESCAPE)] = realm.finale.EVENT_DONORS[talk.event_name(realm.finale.ESCAPE)]
EVENT_DONORS.update({talk.event_name(name): 'FaroreWindArrive' for name in (waypoints.ARRIVE, *SAVE_CHECKS)})
TEXT = {
    'en': ('Enter the Temple of Light?', 'Yes', 'No'),
    'de': ('Den Tempel des Lichts betreten?', 'Ja', 'Nein'),
    'fr': ('Entrer dans le temple de la Lumière ?', 'Oui', 'Non'),
    'es': ('¿Entrar en el Templo de la Luz?', 'Sí', 'No'),
    'it': ('Entrare nel Tempio della Luce?', 'Sì', 'No'),
}


def messages(language, *, locale=None):
    enter, yes, no = TEXT.get(language, TEXT['en'])
    return {
        POT: {'Prompt': enter, '0001': yes, '0002': no},
        **{actor: {'Rescued': line} for actor, line in zip(ADVANCES, SAGE_LINES, strict=True)},
        SHEIK: talk.pages_table(SHEIK_LINES) | sheik_intro.CARDS | sheik_intro.outfit_cards(language),
        **rauru.messages(language),
        **memories.messages(language),
        **comic.messages(language),
        **zelda.messages(language),
        **decor.messages(language, locale=locale),
        **spell.messages(SPELL_FLOWS, language),
        **realm.messages(language),
        **waypoints.messages(TRAVEL_POTS, language),
    }


def mirror_ids():
    from windmill_elevator import fresh_id

    return tuple(int(fresh_id(f'{area}/{binding}', set()))
                 for area in AREAS[:puzzle.MIRROR_FLOORS]
                 for binding in (*[side + 'Globe' for side in puzzle.SIDES], puzzle.ACTIVE_MIRROR))


def configure_warp(chart, *, area, start, boot):
    pond_round.system_speaker(chart)
    event = travel.EventGraph(chart)
    go = pond_round.change_scene(event, 'Travel', area, start, boot=boot)
    go = puzzle.reset_floor_entry(event, 'ResetFloor', AREAS.index(area), go)
    pond_round.choice(chart.events[0], event, {0: go})


def set_flag(event, name, flag, value, following=None):
    return event.action(name, 'GameDataActor', 'EventTriggerSetGameDataBool',
                        {'GameDataName': flag, 'Index': -1, 'Value': value}, following)


def temple_music_bootup(raw, api):
    archive = api.zstool.Sarc(raw(mission.BOOTUP))
    mix = api.byml.loads(archive.read(TEMPLE_MUSIC_MIX))
    # Keep the registered cue and flatten its stock distance curve.
    curve = mix['VolumeControlParam']['CurveValue']
    curve['Data'] = [0., 1., 0., curve['MaxX'], 1., 0.]
    return {TEMPLE_MUSIC_MIX: api.byml.dumps(mix)}


def prepare_temple_music(tables, resource, raw, api):
    from encounters import clone_pack

    def edit(_, components, param, private):
        def table(data):
            def mix(data):
                data['IsIgnoreEffectiveDistance'] = True

            params = data['Components']
            params['AreaBgmParam'] = '?' + param(params['AreaBgmParam'][1:], mix)

        components['GameParameterTableRef'] = '?' + param(components['GameParameterTableRef'][1:], table)

    return clone_pack(TEMPLE_OF_TIME_MUSIC, resource, tables, raw, api, edit, name=TEMPLE_MUSIC_ACTOR)


def place_temple_music(scene, area, donor, center, used, srts, api):
    from lake_details import place

    # A single linked area spans the gallery, stairs, round room, and alcoves.
    x, _, z = center
    zone = place(scene, 'Area', area + '/ShrineMusicArea', [x, 50., z],
                 [0.] * 3, [80., 100., 144.], used, srts, api)
    track = place(scene, TEMPLE_MUSIC_ACTOR, area + '/ShrineMusic', center,
                  donor['Rotate'], [1.] * 3, used, srts, api)
    actor = scene['Actors'][-1]
    link, = donor['Links']
    actor['Links'] = [dict(link, Src=actor['Hash'], Dst=api.byml.U64(zone['hash']))]
    return dict(track=TEMPLE_OF_TIME_MUSIC, cue=TEMPLE_OF_TIME_MUSIC, actor=track, area=zone,
                source_scene=TEMPLE_MUSIC_SOURCE, source_hash=TEMPLE_MUSIC_HASH)


def keep_screen_black(event, following):
    return event.action('KeepScreenBlack', 'UISystemActor', 'EventEventFadeOut',
                        {'Color': 0, 'IsWaitEnd': True, 'IsNoPlayAnime': True, 'Length': 0}, following)


def configure_arrival(chart, *, floor, descent=None, sheik_position=None):
    from evfl.util import make_index

    chart.events.clear()
    event = travel.EventGraph(chart)
    if floor is None:
        fade = realm.story.fade(event, 'FadeIn', 'In')
        reset = event.action('ResetCameraBehindLink', 'EventCamera',
                             'EventTriggerSendReserveCameraResetMessageToPlayerCamera',
                             {'CameraResetPolicy': 1}, fade)
        chart.entry_points[0].main_event = make_index(echo.clear(event, 'Arrive', reset))
        del chart.actors[0]
        return
    after_camera = None
    if descent is None:
        fade = event.action('FadeIn', 'UISystemActor', 'EventEventFadeIn',
                            {'Color': 0, 'IsWaitEnd': True, 'IsNoPlayAnime': False, 'Length': 1})
        if floor == 0:
            fade = sheik_intro.ensure_loaded(event, sheik_position, fade)
        after_camera = wait_for_loading(event, fade)
    follow = event.action('FollowLandedLink', 'EventCamera', 'EventChangeTemporarilyToPlayerCamera',
                          {'IsWaitEnd': False, 'EnableControle': False},
                          wait(event, 'SettleLandingCamera', 6, after_camera))
    first = event.action('ResetCameraBehindLink', 'EventCamera',
                         'EventTriggerSendReserveCameraResetMessageToPlayerCamera',
                         {'CameraResetPolicy': 1, 'CameraResetInterpolateCountScale': 0.}, follow)
    if descent is not None:
        first = arrival_descent(event, *descent, first)
    if floor == 1:
        first = event.action('MarkFloor02', 'GameDataActor', 'EventTriggerSetGameDataBool',
                             {'GameDataName': REACHED, 'Index': -1, 'Value': True}, first)
    elif floor == 0:
        first = upgrades.restore_opened_chests(event, first)
        first = event.action('ResetSacredRealmHits', 'GameDataActor', 'EventTriggerSetGameDataInt',
                             {'GameDataName': combat.phantom.WOUND_COUNT, 'Index': -1, 'Value': 0}, first)
        for flag in reversed(ROUND_FLAGS):
            first = set_flag(event, 'Reset' + flag, flag, False, first)
    chart.entry_points[0].main_event = make_index(keep_screen_black(event, echo.clear(event, 'Arrive', first)))
    del chart.actors[0]


def wait_for_loading(event, following):
    return event.action('WaitForLoadingFadeToClose', 'UISystemActor', 'EventWaitCloseLoadingFade',
                        {'IsWaitEnd': True}, following)


def falling_camera(event, name, eye, following):
    camera = realm.camera_params('Player_Event', eye, [0., .65, 0.], 0, 55.)
    camera.update(PosVectorSetType=0, IsIgnoreAtVectorReferenceActorRot=True,
                  CameraCollisionMode=0, EnableCameraAlpha=False)
    return event.action(name, 'EventCamera', 'EventMoveToTargetPosCamera', camera, following)


def arrival_descent(event, landing, camera_eye, following, *, height=ARRIVAL_FALL_HEIGHT,
                    fall_frames=ARRIVAL_FALL_FRAMES, fade_length=0):
    x, y, z = landing[0]
    heading = math.degrees(landing[1][1])
    land = realm.story.player_animation(event, 'PlayLanding', LAND_ANIMATION,
                                        wait(event, 'HoldLanding', ARRIVAL_LAND_FRAMES, following))
    ground = event.action('GroundLinkAtArrival', 'Player_Event', 'EventPlayerWarpToTargetPosAndRot',
                          {'IsWaitEnd': True, 'Position': [x, y + .07, z], 'YAngle': heading,
                           'EnableInAir': False, 'UseDemoWait': True, 'ASCommand': 'EvtWait',
                           'ClothWarpMode': 0}, land)
    # Keep the loading fade closed until the descent can be drawn. Ground Link
    # at the measured entry point before releasing the cutscene camera.
    reveal = event.action('RevealArrivalFall', 'UISystemActor', 'EventEventFadeIn',
                          {'Color': 0, 'IsWaitEnd': not fade_length,
                           'IsNoPlayAnime': not fade_length, 'Length': fade_length},
                          wait(event, 'ShowArrivalFall', fall_frames, ground))
    pose = realm.story.player_animation(event, 'PlayArrivalFall', DROP_ANIMATION, reveal, hold=True)
    move = event.action('PlaceLinkInArrivalShaft', 'Player_Event', 'EventPlayerWarpToTargetPosAndRot',
                        {'IsWaitEnd': True, 'Position': [x, y + height, z], 'YAngle': heading,
                         'EnableInAir': True, 'UseDemoWait': False, 'ASCommand': '', 'ClothWarpMode': 0}, pose)
    return wait_for_loading(event, falling_camera(event, 'FollowArrivalFall', camera_eye, move))


def drop_transfer(event, floor, departure):
    last = floor == len(AREAS) - 1
    area, start, boot = ((realm.AREA, realm.START, realm.ARRIVAL) if last else
                         (AREAS[floor + 1], ARRIVAL, ARRIVALS[floor + 1]))
    go = pond_round.change_scene(event, 'Travel', area, start, boot=talk.event_name(boot), fade_out=False)
    x, y, z = departure[0]
    ground = event.action('SettleLinkBeforeTravel', 'Player_Event', 'EventPlayerWarpToTargetPosAndRot',
                          {'IsWaitEnd': True, 'Position': [x, y + .07, z],
                           'YAngle': math.degrees(departure[1][1]), 'EnableInAir': False,
                           'UseDemoWait': True, 'ASCommand': 'EvtWait', 'ClothWarpMode': 0},
                          wait(event, 'SettleBeforeTravel', 4, go))
    if last:
        adult = set_flag(event, 'RestoreAdultLink', travel.ERA, False, ground)
        return echo.clear(event, 'FinishTemple', adult)
    return puzzle.reset_floor_entry(event, 'ResetFloor', floor + 1, ground)


def configure_reveal(chart, *, floor, sage, drop_position, departure):
    from evfl.util import make_index

    card, = chart.events
    actor, _, speaker, _, standing = sage
    talk.name_dialogue(chart, speaker)
    chart.actors = [card.data.actor.v]
    event = travel.EventGraph(chart)
    event.actor(actor).params.data['IsBindNearestActor'] = True
    event.actor(DARK_WITNESS).params.data['IsBindNearestActor'] = True
    event.actor(DARK_WITNESS_MAGIC).params.data['IsBindNearestActor'] = True
    # Keep the fall, blackout, and room change in one event. Ending the
    # reveal before the old request timer fired let gameplay resume between them.
    black = keep_screen_black(event, wait(event, 'DrawBlackFrameBeforeWarp', 2,
                                         drop_transfer(event, floor, departure)))
    x, y, z = drop_position
    frame_drop = falling_camera(event, 'FollowLinkFalling', [x - 5.4, y + .55, z + 3.2],
                                wait(event, 'HoldHatchShot', HATCH_SHOT_FRAMES, black))
    pose = realm.story.player_animation(event, 'PlayHatchFall', DROP_ANIMATION, frame_drop, hold=True)
    move = event.action('PlaceLinkAboveRotator', 'Player_Event', 'EventPlayerWarpToTargetPosAndRot',
                        {'IsWaitEnd': True, 'Position': drop_position, 'YAngle': 180.,
                         'EnableInAir': True, 'UseDemoWait': False, 'ASCommand': '',
                         'ClothWarpMode': 0}, pose)
    release = set_flag(event, 'ReleasePedestal', puzzle.DROP_FLAGS[floor], True,
                       wait(event, 'LetHatchOpen', HATCH_OPEN_FRAMES, move))
    card.data.nxt = make_index(wait(event, 'PauseAfterDialogue', DROP_DIALOGUE_PAUSE_FRAMES, release))
    settle = wait(event, 'AllowSageToFadeIn', 24, card)
    appear = event.action('FadeSageIn', actor, 'EventTriggerStartFadeIn', {'FadeFrame': 24}, settle)
    camera = witness_camera(actor, [-2.75, 1.41, 0.], [0., 1.05, 0.], 26, 49.)
    standing_camera = event.action('FrameStandingSage', 'EventCamera', 'EventMoveToTargetPosCamera', camera, appear)
    pose = event.action('StandNormally', actor, 'EventTriggerPlayAS',
                        {'ASName': standing, 'SlotIdx': 0, 'IsIgnoreSame': False}, standing_camera)
    chime = event.action('PlayDarkLinkSuccess', 'SoundSystemActor', 'EventTriggerSoundReadRiddle',
                         {'BgmReadRiddleType': memories.PROGRESS_CUE}, pose)
    dissipate = event.action('ClearDarkLinkMagic', DARK_WITNESS_MAGIC, 'EventTriggerXLinkFadeByKey',
                             {'ELinkKey': DARK_MAGIC_TRAIL, 'SLinkKey': '', 'IsKill': True}, chime)
    vanish = event.action('FadeDarkLinkOut', DARK_WITNESS, 'EventTriggerStartFadeOut', {'FadeFrame': 18},
                          wait(event, 'LetTheSmokeClear', 38, dissipate))
    aura = event.action('ReleaseDarkLinkMagic', DARK_WITNESS_MAGIC, 'EventTriggerEmitXLink',
                        {'ELinkKey': DARK_MAGIC_TRAIL, 'SLinkKey': ''}, wait(event, 'HoldDarkSmoke', 8, vanish))
    flash = event.action('FlashDarkLinkMagic', DARK_WITNESS_MAGIC, 'EventTriggerEmitXLink',
                         {'ELinkKey': DARK_MAGIC_BURST, 'SLinkKey': realm.story.MAGIC_BLAST}, aura)
    smoke = event.action('ReleaseDarkLinkSmoke', DARK_WITNESS, 'EventTriggerEmitXLink',
                         {'ELinkKey': DARK_WITNESS_SMOKE, 'SLinkKey': ''}, flash)
    impact = event.action('BurstAtLightImpact', DARK_WITNESS, 'EventTriggerEmitXLink',
                          {'ELinkKey': DARK_WITNESS_IMPACT, 'SLinkKey': ''},
                          wait(event, 'ShowDarkLinkRecoil', 22, smoke))
    recoil = event.action('FlinchAtLightImpact', DARK_WITNESS, 'EventTriggerPlayAS',
                          {'ASName': DARK_WITNESS_FLINCH, 'SlotIdx': 0, 'IsIgnoreSame': False}, impact)
    lit = wait(event, 'HoldLightOnDarkLink', 20, recoil)
    dark_camera = witness_camera(DARK_WITNESS, [-4.5, 1.85, 2.35], [-.85, 1.1, 0.], 26, 48.)
    focus = event.action('ShowDarkLink', 'EventCamera', 'EventMoveToTargetPosCamera', dark_camera, lit)
    hidden = event.action('HideSageBeforeReveal', actor, 'EventTriggerStartFadeOut', {'FadeFrame': 1}, focus)
    chart.entry_points[0].main_event = make_index(hidden)


def witness_camera(actor, eye, aim, frames, fovy):
    camera = realm.camera_params(actor, eye, aim, frames, fovy)
    camera.update(CameraCollisionMode=0, IsIgnorePosVectorReferenceActorRot=True,
                  IsIgnoreAtVectorReferenceActorRot=True, EnableCameraAlpha=False)
    return camera


def wait(event, name, frames, following):
    return event.action(name, 'EventSystemActor', 'EventWait', {'IsWaitEnd': True, 'Frames': frames}, following)


def gallery_landing(stock, forest_dynamic, config, api):
    x, _, z = stock[combat.GALLERY_CENTER]['Translate']
    y = stock[START_HASH]['Translate'][1]
    stairs_x, _, stairs_z = forest_dynamic[config['decoration']['rails']['stairs_edge']]['Translate']
    rotation = [0., math.atan2(stairs_x - x, stairs_z - z), 0.]
    position = api.local_offset([x, y, z], rotation, [0., 0., -config['arrival_setback_m']])
    return position, rotation


def compile_assets(destination, romfs):
    from ainb import AINB
    import build_row as api
    import light_temple_exit

    config = json.loads((Path(__file__).resolve().parents[2] / 'LakeHyliaHousing' / 'housing.json')
                        .read_text(encoding='utf-8'))['light_temple']
    dictionaries = api.zsmod.dicts_by_id(romfs / 'Pack/ZsDic.pack.zs')
    def actors(path):
        forest = api.byml.loads(api.zsmod.unzs((romfs / path).read_bytes(), dictionaries)[0])
        return {actor['Hash']: actor for actor in forest['Actors']}

    forest = actors(combat.FOREST)
    departure = gallery_landing(forest, actors(combat.FOREST_DYNAMIC), config, api)
    camera_eye = api.local_offset(*departure, [4.4, 3.2, -5.8])
    pivot = forest[PIVOT_HASH]['Translate']
    floor_center = [pivot[0], pivot[1] + config['floor_surface_offset_m'], pivot[2]]
    drop_position = list(floor_center)
    drop_position[1] += config['mirrors']['pedestal']['rise_m'] + puzzle.NATIVE_GLOBE_TOP + 1. + DROP_RISE_M

    def freeze(actor, command):
        idle = character_idle.graph(command)
        idle['Filename'] = f'{actor}.root'
        rate, = [pin for pin in idle['Nodes'][0]['Parameters']['Inputs']['Float'] if pin['Name'] == 'PlayRate']
        rate['Default Value'] = 0.0
        restore, = [pin for pin in idle['Nodes'][0]['Parameters']['Inputs']['Bool']
                    if pin['Name'] == 'RestorePlayRateOnLeave']
        restore['Default Value'] = True
        binary = AINB.from_dict(idle).to_binary()
        if AINB.from_binary(binary).to_binary() != binary:
            raise ValueError(f'{actor} idle failed its round trip')
        (destination / (idle['Filename'] + '.ainb')).write_bytes(binary)

    hall.compile_door(POT, destination, ('Prompt',), partial(configure_warp, area=AREAS[0], start=ARRIVAL,
                      boot=talk.event_name(ARRIVALS[0])), check=True)
    waypoints.compile_assets(TRAVEL_POTS, AREAS, ARRIVAL, destination, config['sheik_position'])
    puzzle.compile_logic(romfs, destination)
    for floor, (arrival, advance, sage) in enumerate(zip(ARRIVALS, ADVANCES, SAGES, strict=True)):
        talk.compile_assets(arrival, destination, talk.message_file(arrival), ('Unused',),
                            configure=partial(configure_arrival, floor=floor,
                                              sheik_position=config['sheik_position'],
                                              descent=(departure, camera_eye) if floor else None))
        talk.compile_assets(advance, destination, talk.message_file(advance), ('Rescued',),
                            configure=partial(configure_reveal, floor=floor, sage=sage, drop_position=drop_position,
                                              departure=departure))
        actor, _, _, frozen, _ = sage
        freeze(actor, frozen)
    freeze(DARK_WITNESS, DARK_WITNESS_IDLE)
    compile_sheik(destination, romfs)
    memories.compile_assets(destination, config['mirrors']['plate_run_m'], floor_center)
    comic.compile_assets(destination)
    zelda.compile_assets(destination)
    decor.compile_assets(destination)
    spell.compile_assets(AREAS, destination)
    spell.compile_player(romfs, destination)
    upgrades.compile_chests(romfs, destination)
    echo.compile_events(AREAS, destination)
    rauru.compile_links(destination)
    realm.compile_assets(destination, romfs, config['sacred_realm'])
    light_temple_exit.compile_assets(romfs, destination)


def compile_sheik(destination, romfs):
    import build_row as api

    housing = Path(__file__).resolve().parents[2] / 'LakeHyliaHousing' / 'housing.json'
    config = json.loads(housing.read_text(encoding='utf-8'))['light_temple']
    dictionaries = api.zsmod.dicts_by_id(romfs / 'Pack/ZsDic.pack.zs')
    def load(path):
        return api.byml.loads(api.zsmod.unzs((romfs / path).read_bytes(), dictionaries)[0])

    stock = {actor['Hash']: actor for actor in load('Banc/ForestTemple/ForestTemple_Static.bcett.byml.zs')['Actors']}
    models = {row['__RowId']: row for row in load(api.fmt.ACTORINFO)}
    roof = arrival_ceiling(config['decoration'], stock, models, api)
    mounts = fit_tapestries(config['tapestry'], stock, models, roof, api)
    shots = sheik_intro.gallery_views(config, mounts, models[TAPESTRY_SOURCE], api)
    sheik_intro.compile_assets(SHEIK, SHEIK_SOURCE, SHEIK_IDLE, tuple(messages('en')[SHEIK]),
                               destination, config, shots)


def prepare_speakers(maps, tables, resource, raw, api):
    from lake_talk import make_speaker

    def root(actor):
        path = f'AI/{actor}.root.ainb'
        return {path: (talk.ASSETS / Path(path).name).read_bytes()}

    performer = (SAGES[0][1], EVENT_NPC)
    for actor, native, _, frozen, idle in SAGES:
        animation = (realm.RAURU_AS, realm.RAURU_PROJECT) if idle == realm.IDLE else None
        maps.update(make_speaker(actor, native, None, frozen, root(actor), tables, resource, raw, api,
                                 passive=True, event_performer=performer, animation_override=animation))
        spirit = echo.spirit_actor(actor)
        maps.update(make_speaker(spirit, native, None, idle, root(spirit), tables, resource, raw, api,
                                 passive=True, event_performer=performer, animation_override=animation,
                                 slink_user=realm.finale.PRELUDE_SLINK_USER))
    # The display actor has no Player animation machine. Use the idle clip
    # directly instead of running the stock branching EvtWait command.
    dark = make_speaker(DARK_WITNESS, DARK_WITNESS_SOURCE, None, DARK_WITNESS_IDLE, root(DARK_WITNESS),
                        tables, resource, raw, api, passive=True, event_performer=performer,
                        ambient_clip=DARK_WITNESS_CLIP)
    animation = DARK_WITNESS_AS + '.zs'
    dark[animation] = character_idle.direct_clip(dark[animation], DARK_WITNESS_FLINCH, **DARK_WITNESS_HIT_CLIP)
    path = f'Pack/Actor/{DARK_WITNESS}.pack.zs'
    pack = api.zstool.Sarc(dark[path])
    files = {member: pack.read(member) for member in pack.names()}
    native = api.zstool.Sarc(raw(f'Pack/Actor/{DARK_WITNESS_SOURCE}.pack.zs'))
    files[DARK_WITNESS_ELINK] = native.read(DARK_WITNESS_ELINK)
    actor_path = api.fmt.actor_path(DARK_WITNESS)
    actor = api.byml.loads(files[actor_path])
    actor['Components']['ELinkRef'] = '?' + DARK_WITNESS_ELINK
    files[actor_path] = api.byml.dumps(actor)
    dark[path] = api.zsmod.sarc_pack(files)
    resource.need(path, len(dark[path]) + 65536)
    resource.need(actor_path, len(files[actor_path]) + 8192)
    next(row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == DARK_WITNESS)['ELinkUserName'] = DARK_WITNESS_SOURCE
    maps.update(dark)
    compiled = root(SHEIK)
    flow = talk.flow_path(SHEIK)
    compiled[flow] = (talk.ASSETS / Path(flow).name).read_bytes()
    maps.update(make_speaker(SHEIK, SHEIK_SOURCE, SHEIK_SHAPE, SHEIK_IDLE, compiled, tables, resource, raw, api,
                             front_talk=True, talk_radius_scale=.8))


def prepare_dark_link_magic(maps, tables, resource, raw, api):
    from encounters import clone_pack
    from light_temple_phantom import VOICE_PARAM, VOICE_SOURCE

    locator, = [actor for actor in api.byml.loads(raw(DARK_MAGIC_LOCATOR_SCENE))['Actors']
                if actor['Hash'] == DARK_MAGIC_LOCATOR_HASH]
    if locator['Gyaml'] != DARK_MAGIC_LOCATOR_SOURCE:
        raise ValueError('Unexpected Sacred Realm effect locator')
    native = api.zstool.Sarc(raw(f'Pack/Actor/{DARK_MAGIC_EFFECT_SOURCE}.pack.zs'))
    speaker = api.zstool.Sarc(raw(f'Pack/Actor/{SAGES[0][1]}.pack.zs'))
    ganondorf = api.zstool.Sarc(raw(f'Pack/Actor/{VOICE_SOURCE}.pack.zs'))

    def configure(_, components, param, private):
        # These are direct world-space particle keys in the native locator.
        # The stock effect actor's projectile physics and AI stay out of the cutscene.
        components.update(ELinkRef='?' + DARK_MAGIC_EFFECT_PARAM, EventPerformerRef='?' + EVENT_NPC,
                          SLinkRef='?' + VOICE_PARAM)

    path, data = clone_pack(DARK_MAGIC_LOCATOR_SOURCE, resource, tables, raw, api, configure,
                            name=DARK_WITNESS_MAGIC)
    pack = api.zstool.Sarc(data)
    files = {member: pack.read(member) for member in pack.names()}
    for archive, name in ((native, DARK_MAGIC_EFFECT_PARAM), (speaker, EVENT_NPC), (ganondorf, VOICE_PARAM)):
        files[name] = archive.read(name)
        resource.need(name, max(resource.get(name), len(files[name]) + 8192))
    maps[path] = api.zsmod.sarc_pack(files, like=data)
    resource.need(path, len(maps[path]) + 65536)
    info = next(row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == DARK_WITNESS_MAGIC)
    info.update(ELinkUserName=DARK_MAGIC_EFFECT_SOURCE, SLinkUserName=VOICE_SOURCE,
                CalcRadius=60., IsNotTurnToActor=False)


def prepare_magic_sound(maps, tables, resource, raw, api):
    story = realm.story
    name = story.MAGIC_SOUND_ACTOR
    packs, _ = api.static_props.make(name, combat.phantom.APPEARANCE, None, tables, resource, raw, api)
    path, data = next(iter(packs.items()))
    pack = api.zstool.Sarc(data)
    files = {member: pack.read(member) for member in pack.names()}
    actor_path = api.fmt.actor_path(name)
    actor = api.byml.loads(files[actor_path])
    components = actor['Components']
    files.pop(components.pop('ModelInfoRef')[1:])
    arrow = api.zstool.Sarc(raw('Pack/Actor/NormalArrow.pack.zs'))
    arrow_components = api.byml.loads(arrow.read(api.fmt.actor_path('NormalArrow')))['Components']
    components.update(EventPerformerRef='?' + EVENT_NPC, SLinkRef=arrow_components['SLinkRef'],
                      XLinkRef=arrow_components['XLinkRef'])
    sound = components['SLinkRef'][1:]
    ai_info = f'AI/AIInfo/{name}.engine__actor__AIInfo.bgyml'
    ai_root = f'AI/{name}.root.ainb'
    components['AIInfoRef'] = '?' + ai_info
    performer = api.zstool.Sarc(raw(f'Pack/Actor/{SAGES[0][1]}.pack.zs'))

    common = api.zstool.Sarc(raw('Pack/AI.Global.Product.111.pack.zs'))
    graph = echo.actor_graph(name, common)
    idle = graph.dummy()
    play = graph.native('Common.event.root', 'OneShotXLinkSearchAndEmit',
                        ELinkCall=False, SLinkCall=True, XLinkKeyName=story.ARROW_IGNITION)
    cue = graph.sequence(graph.write(story.MAGIC_SOUND_PENDING, False), play)
    sound_check = graph.select(graph.read(story.MAGIC_SOUND_PENDING), cue, idle)
    graph.root(graph.sequence(sound_check, graph.wait_frames(2), loop=True))
    members = {actor_path: api.byml.dumps(actor), EVENT_NPC: performer.read(EVENT_NPC),
               sound: arrow.read(sound), ai_root: graph.binary(),
               ai_info: api.byml.dumps({'RootAIRef': f'Work/AI/Root/{name}.root.ain'})}
    for member, content in members.items():
        resource.need(member, max(resource.get(member), len(content) + 8192))
    row = next(row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == name)
    row['SLinkUserName'] = 'NormalArrow'
    maps[path] = api.zsmod.sarc_pack(files | members, like=data)
    resource.need(path, len(maps[path]) + 65536)


def add_cauldron(lake, tables, resource, raw, scene_path, api, *, travel_enabled):
    byml, fmt = api.byml, api.fmt
    maps = lake['maps']
    path = scene_path(hall.FIELD, 'Dynamic')
    field = byml.loads(maps[path])
    placement = lake['report']['carpenter_prototype']['placements'][hall.FIELD]['bonfire_pot']
    pot, = [actor for actor in field['Actors']
            if actor['Hash'] == placement['hash'] and actor['Gyaml'] == prototype.BONFIRE_POT]
    if pot['Presence']['FlagName'] != flags.LOADED['D']:
        raise ValueError('The cauldron must follow the pond house build')

    sarc = api.zstool.Sarc(maps[prototype.BONFIRE_POT_PACK])
    files = {name: sarc.read(name) for name in sarc.names()}
    actor_path = fmt.actor_path(POT)
    root = byml.loads(files.pop(fmt.actor_path(prototype.BONFIRE_POT)))
    waypoints.bind_check(POT, files, root, resource, raw, api, radius=3.2, over_hearth=True)
    files[actor_path] = byml.dumps(root)
    pack_path = f'Pack/Actor/{POT}.pack.zs'
    maps[pack_path] = api.zsmod.sarc_pack(files)
    resource.need(pack_path, len(maps[pack_path]) + 65536)
    resource.need(actor_path, len(files[actor_path]) + 8192)
    for rows in tables.values():
        donor, = [row for row in rows if row['__RowId'] == prototype.BONFIRE_POT]
        rows.append(dict(donor, __RowId=POT))

    if travel_enabled:
        pot['Gyaml'] = POT
        placement['actor'] = POT
        maps[path] = byml.dumps(field)
    return dict(actor=pot['Gyaml'], source_actor=prototype.BONFIRE_POT, travel_enabled=travel_enabled,
                scene=path, hash=placement['hash'],
                position=pot['Translate'], return_start=hall.RETURN)


def add_shell(name, source, tables, resource, raw, api, radii):
    from lake_details import make_runtime_actor

    byml, fmt = api.byml, api.fmt
    path = f'Pack/Actor/{name}.pack.zs'
    native = api.zstool.Sarc(raw(f'Pack/Actor/{source}.pack.zs'))
    output, _, meshes = make_runtime_actor(name, source, source + '__Physical', tables, resource, raw, api, radii)
    sarc = api.zstool.Sarc(output[path])
    files = {key: sarc.read(key) for key in sarc.names()}
    private = api.paths(name)
    controller = byml.loads(files[private['controller']])
    units = byml.loads(files[private['body_controller']])
    body = byml.loads(files[private['body']])
    unit, = units['RigidBodyControllerUnitAry']
    shapes = [source + '__Physical']
    # The model and the main collision mesh omit stairs. The two native
    # stair shapes use separate layers for smooth player movement and steps.
    for kind, layer in STAIR_LAYERS.items():
        shape_name = source + '__' + kind
        native_shape = f'Phive/ShapeParam/{shape_name}.phive__ShapeParam.bgyml'
        shape_path = private['shape'].replace('__Physical.', f'__{kind}.')
        body_path = private['body'].replace('_Physical.', f'_{kind}.')
        files[shape_path] = native.read(native_shape)
        stair_body = dict(body, LayerEntity=layer, ShapeName=kind)
        stair_body.pop('EnableLayerHitMask', None)
        files[body_path] = byml.dumps(stair_body)
        controller['ShapeNamePathAry'].append(dict(Name=kind, FilePath=fmt.work(shape_path)))
        controller['RigidBodyEntityNamePathAry'].append(dict(Name=kind, FilePath=fmt.work(body_path)))
        units['RigidBodyControllerUnitAry'].append(dict(unit, Name=kind))
        resource.need(shape_path, max(resource.get(native_shape), len(files[shape_path])) + 8192)
        resource.need(body_path, max(resource.get(private['body']), len(files[body_path])) + 8192)
        shapes.append(shape_name)
        for mesh in byml.loads(files[shape_path])['PhshMesh']:
            mesh_path = mesh['PhshMeshPath'].removeprefix('Work/').removesuffix('.phsh') + '.Nin_Ounce_NVN2.bphsh'
            if resource.get(mesh_path) <= 0:
                raise ValueError(f'Missing stair mesh {mesh_path}')
            meshes.append(mesh_path)
    for role, data in (('controller', controller), ('body_controller', units)):
        key = private[role]
        binary = byml.dumps(data)
        resource.need(key, resource.get(key) + len(binary) - len(files[key]))
        files[key] = binary
    output[path] = api.zsmod.sarc_pack(files)
    resource.need(path, len(output[path]) + 65536)
    return output, dict(shapes=shapes, meshes=meshes)


def prepare_tapestries(config, maps, tables, resource, raw, api, radii):
    source, = [a for a in api.byml.loads(raw(config['source_scene']))['Actors']
               if a['Hash'] == config['source_hash']]
    if source['Gyaml'] != TAPESTRY_SOURCE:
        raise ValueError('Unexpected Zelda courtyard tapestry donor')
    output, asset = api.static_props.make(TAPESTRY, TAPESTRY_SOURCE, None, tables, resource, raw, api, radii=radii)
    maps.update(output)
    name = api.paths(TAPESTRY)['model']
    pack = api.zstool.Sarc(output[f'Pack/Actor/{TAPESTRY}.pack.zs'])
    model = api.byml.loads(pack.read(name))
    model_file = f'Model/{model["ModelProjectName"]}.{model["FmdbName"]}.bfres.zs'
    if resource.get(model_file) <= 0:
        raise ValueError(f'Missing courtyard tapestry model {model_file}')
    asset.update(source_scene=config['source_scene'], source_hash=config['source_hash'], model_file=model_file)
    return asset


def arrival_ceiling(config, stock, models, api):
    wing_model, wing_hash = SHELL['LightTemple_BossWing']
    center = stock[combat.GALLERY_CENTER]['Translate'][::2]
    ceiling = dict(config['entrance_ceiling'], opening_center_xz=center)
    return decor.ceiling_layout(ceiling, stock[wing_hash], models[wing_model],
                                config['rails']['floor_y'], api)


def fit_tapestries(config, stock, models, ceiling, api):
    art, cloth = (models[key] for key in (PAINTING, TAPESTRY_SOURCE))
    art_lo, art_hi = (art['ModelAabb' + bound] for bound in ('Min', 'Max'))
    cloth_lo, cloth_hi = (cloth['ModelAabb' + bound] for bound in ('Min', 'Max'))
    pictures = sorted((a for a in stock.values() if a['Gyaml'] == PAINTING), key=lambda a: a['Name'])
    mounts = []
    max_top = ceiling['underside_y'] - ceiling['tapestry_clearance_m']
    for original in pictures:
        sx, sy, sz = original.get('Scale', [1.] * 3)
        width_fit = (art_hi['X'] - art_lo['X']) * sx / (cloth_hi['X'] - cloth_lo['X'])
        height_fit = (art_hi['Y'] - art_lo['Y']) * sy / (cloth_hi['Y'] - cloth_lo['Y'])
        scale = min(width_fit, height_fit) * config['frame_fill']
        offset = [((art_lo[axis] + art_hi[axis]) * factor - (cloth_lo[axis] + cloth_hi[axis]) * scale) / 2
                  for axis, factor in zip('XY', (sx, sy), strict=True)]
        offset.append(art_lo['Z'] * sz - cloth_lo['Z'] * scale + config['wall_clearance_m'])
        rotation = original.get('Rotate', [0.] * 3)
        position = api.local_offset(original['Translate'], rotation, offset)
        position[1] += config['rise_m']
        bounds = api.market_groups.bounds(cloth, rotation, [scale] * 3, position, api)
        position[1] -= max(bounds['max'][1] - max_top, 0.)
        mounts.append(dict(name=original['Name'], painting_hash=int(original['Hash']), position=position,
                           rotation=rotation, scale=[scale] * 3))
    return mounts


def place_infill(static, area, pivot, model, config, used, srts, api):
    from lake_details import place

    x, y, z = pivot['Translate']
    top = y + config['floor_surface_offset_m']
    radius = config['floor_radius_m']
    width = model['ModelAabbMax']['X'] - model['ModelAabbMin']['X']
    scale = [2 * radius / width] * 3
    rotation = [0.] * 3
    position = api.static_props.fit(model, [x, z], top, rotation, scale, api)
    tile = place(static, FLOOR, f'{area}/Infill/SpiritTempleFloor', position, rotation, scale, used, srts, api)
    return dict(tile, actor=FLOOR, source_actor=FLOOR_SOURCE, source_hash=FLOOR_HASH, source_scene=FLOOR_SCENE,
                collision_shape=FLOOR_SHAPE, center=[x, top, z], radius_m=radius)


def place_drop_backing(static, area, infill, models, config, used, srts, api):
    from lake_details import place

    x, floor, z = infill['center']
    radius = infill['radius_m'] - config['edge_inset_m']
    reach = radius - config['edge_inset_m']
    count = config['bands']
    edges = [-reach * math.cos(math.pi * index / count) for index in range(count + 1)]
    height = floor - config['depth_m']
    model = models[pond_tower.STOCK_DARK_TILE]
    width, depth = (model['ModelAabbMax'][axis] - model['ModelAabbMin'][axis] for axis in 'XZ')
    rotation = [0.] * 3
    panels = []
    # Fit the flat Shadow Temple panel in rows within the circular hatch.
    # These placements sit outside the hatch's delete logic and have no body.
    for band, (near, far) in enumerate(zip(edges, edges[1:])):
        half_width = math.sqrt(radius ** 2 - max(abs(near), abs(far)) ** 2)
        scale = [2. * half_width / width, 1., (far - near) / depth]
        center = [x, z + (near + far) / 2.]
        position = api.static_props.fit(model, center, height, rotation, scale, api)
        panels.append(place(static, pond_tower.DARK_TILE, f'{area}/DropBacking/{band}', position,
                            rotation, scale, used, srts, api))
    source = pond_tower.STOCK_DARK_TILE
    scene, layer, instance = pond_tower.DONORS[source]
    # The black-fade bands cover the rim. Use the stock pit-bottom mesh for
    # the center, which still has baked stone visible after removing the hatch.
    bottom = models[HATCH_BOTTOM_SOURCE]
    dimensions = [bottom['ModelAabbMax'][axis] - bottom['ModelAabbMin'][axis] for axis in 'XYZ']
    width = config['mask_width_m']
    scale = [width / dimensions[0], config['mask_thickness_m'] / dimensions[1], width / dimensions[2]]
    position = api.static_props.fit(bottom, [x, z], floor + config['mask_lift_m'], rotation, scale, api)
    mask = place(static, HATCH_BOTTOM, f'{area}/DropMask', position, rotation, scale, used, srts, api)
    mask.update(actor=HATCH_BOTTOM, source_actor=HATCH_BOTTOM_SOURCE, source_scene=HATCH_BOTTOM_SCENE,
                source_hash=HATCH_BOTTOM_HASH)
    return dict(actor=pond_tower.DARK_TILE, source_actor=source, mask=mask,
                source_scene=f'Banc/{scene}/{scene}_{layer}.bcett.byml.zs', source_hash=instance,
                collision_shape=None, panels=panels)


def add_lighting(area, point, temperature, positions, maps, resource, raw, api, mirrors=None, accents=(),
                 *, intensity=4., radius=1.1):
    from lake_details import place_points, point_template

    path = api.LIGHT_SCENE.format(area)
    checksum = api.byml.U32(zlib.crc32(area.encode()))
    lighting = {'Hash': checksum, 'GroupSetting': {'DoorLight': {
        'Hash': checksum, 'EnableGroupOffset': False, 'PlacementSetting': {}}}}
    lights = [dict(name=f'{area}_{index}', position=position) for index, position in enumerate(positions)]
    place_points(lighting, ({'setting': point, 'lights': lights}, *accents), point_template(raw, api), raw, api)
    if mirrors:
        puzzle.add_globe_lights(lighting, mirrors, maps, resource, raw, api)
    maps[point] = api.byml.dumps(dict(Name=area, Intensity=intensity, SourceRadius=radius, IsEnableExposure=False,
                                    IsUseColorTemperature=True, ColorTemperature=temperature))
    maps[path] = api.byml.dumps(lighting)
    resource.need(point, len(maps[point]) + 8192)
    resource.need(path, len(maps[path]) + 32768)
    return path


def add(lake, config, radii, shared, resource, raw, scene_path, banc_path, api):
    import community_hall
    from farore_well import START_POSITIONS, identity, place_start
    from lake_details import place
    import light_temple_exit

    byml, fmt = api.byml, api.fmt
    maps = lake['maps']
    light_temple_exit.add_sequences(maps, resource, raw)
    for actor in FLOWS:
        path = talk.flow_path(actor)
        maps[path] = (talk.ASSETS / Path(path).name).read_bytes()
        resource.need(path, len(maps[path]) + 8192)
    spell.add_player_packs(maps, resource, raw, api)
    stock_path = scene_path(FOREST, 'Static')
    stock = {actor['Hash']: actor for actor in byml.loads(raw(stock_path))['Actors']}
    location_donor, = [actor for actor in stock.values() if actor['Gyaml'] == 'LocationArea'
                       and actor['Dynamic']['Location'] == FOREST]
    native_location = byml.loads(raw(banc_path(FOREST)))['BaseLocation']
    location = native_location.replace(f'/{FOREST}.', f'/{LOCATION}.')
    location_path, areas_path = community_hall.LOCATION_INFO, community_hall.LOCATION_AREAS
    original_locations = maps[location_path] if location_path in maps else raw(location_path)
    original_areas = maps[areas_path] if areas_path in maps else raw(areas_path)
    locations, location_areas = byml.loads(original_locations), byml.loads(original_areas)
    location_row, = [row for row in locations if row['__RowId'] == native_location]
    locations.append(dict(location_row, __RowId=location))
    start, far_room, pivot = (stock[key] for key in (START_HASH, FAR_ROOM_HASH, PIVOT_HASH))
    if (start['Gyaml'], start.get('Name'), far_room['Gyaml'], pivot['Gyaml']) != (
            'StartPos', 'StartPos_SageOfForest', 'Area', 'Obj_ForestTemple_PivotedFloor_A_01'):
        raise ValueError('Unexpected Forest Temple basement reference')

    tables = {path: byml.loads(shared[path]) for path in (fmt.ACTORINFO, fmt.GAMEACTORINFO)}
    cauldron = add_cauldron(lake, tables, resource, raw, scene_path, api,
                           travel_enabled=config['cauldron_travel_enabled'])
    pot_config = config['travel_pot']
    waypoints.prepare(TRAVEL_POTS, pot_config, maps, tables, resource, raw, api)
    shell = {}
    for name, (source, hash_) in SHELL.items():
        if stock[hash_]['Gyaml'] != source:
            raise ValueError(f'Unexpected Forest Temple shell reference: {source}')
        output, shapes = add_shell(name, source, tables, resource, raw, api, radii)
        maps.update(output)
        shell[name] = dict(shapes, actor=source, hash=hash_, scene=stock_path)
    puzzle_assets = puzzle.prepare(config['mirrors'], maps, tables, resource, raw, api)
    combat.prepare(maps, tables, resource, raw, api)
    upgrades.prepare_gate(maps, tables, resource, raw, api, combat.GATE_SOURCE, combat.GATE_SHAPE,
                          stock[combat.GATE_HASH]['Translate'][1])
    rauru.prepare_links(maps, tables, resource, raw, api)
    prepare_speakers(maps, tables, resource, raw, api)
    prepare_dark_link_magic(maps, tables, resource, raw, api)
    prepare_magic_sound(maps, tables, resource, raw, api)
    comic.prepare(config['comic_guests'], maps, tables, resource, raw, api)
    zelda.prepare(maps, tables, resource, raw, api)
    tapestry = prepare_tapestries(config['tapestry'], maps, tables, resource, raw, api, radii)
    floor_donor, = [a for a in byml.loads(raw(FLOOR_SCENE))['Actors']
                    if a['Hash'] == FLOOR_HASH and a['Gyaml'] == FLOOR_SOURCE]
    infill_pack, _ = api.static_props.make(FLOOR, floor_donor['Gyaml'], FLOOR_SHAPE, tables, resource, raw, api,
                                           radii=radii, body_layer='GroundHighResSmooth')
    maps.update(infill_pack)
    abyss, = [actor for actor in byml.loads(raw(HATCH_BOTTOM_SCENE))['Actors']
              if actor['Hash'] == HATCH_BOTTOM_HASH]
    if abyss['Gyaml'] != HATCH_BOTTOM_SOURCE:
        raise ValueError('Unexpected Shadow Temple pit-bottom reference')
    bottom_pack, _ = api.static_props.make(HATCH_BOTTOM, HATCH_BOTTOM_SOURCE, None, tables, resource, raw, api,
                                            radii=radii)
    maps.update(bottom_pack)
    decoration = config['decoration']
    combat_config = dict(config['combat'], arena_fences=decoration['rails']['source_hashes'],
                         arena_center_xz=decoration['rails']['center_xz'])
    decor_assets = decor.prepare(decoration, maps, tables, resource, raw, api, radii)
    models = {row['__RowId']: row for row in tables[fmt.ACTORINFO]}
    floor_model = models[hall.FLOOR_SOURCE]
    pot_model = models[pot_config['source_actor']]
    ceiling = arrival_ceiling(decoration, stock, models, api)
    tapestry_mounts = fit_tapestries(config['tapestry'], stock, models, ceiling, api)
    forest_dynamic = {a['Hash']: a for a in byml.loads(raw(scene_path(FOREST, 'Dynamic')))['Actors']}
    rails = decoration['rails']
    *supply_spots, medallion_spot = combat.arena_supply_spots(rails, forest_dynamic, config['arena_pot_inset_m'])

    old_starts, old_registry = shared[START_POSITIONS], shared[hall.BANC_INFO]
    starts, registry = byml.loads(old_starts), byml.loads(old_registry)
    donor, = [row for row in registry if row['__RowId'] == hall.BANC_DONOR]
    sound_scenes = {row['__RowId']: row.get('SoundSceneryName') for row in registry}
    bootup = api.zstool.Sarc(raw(mission.BOOTUP))
    shrine_scenery = byml.loads(bootup.read(TEMPLE_OF_TIME_SCENERY))['Label']
    music_donor, = [actor for actor in byml.loads(raw(TEMPLE_MUSIC_SOURCE))['Actors']
                    if actor['Hash'] == TEMPLE_MUSIC_HASH and actor['Gyaml'] == TEMPLE_OF_TIME_MUSIC]
    music_pack, music_data = prepare_temple_music(tables, resource, raw, api)
    maps[music_pack] = music_data
    floors = {}
    saved_mirrors = set(mirror_ids())
    x, _, z = stock[combat.GALLERY_CENTER]['Translate']
    y = start['Translate'][1]
    landing, rotation = gallery_landing(stock, forest_dynamic, config, api)
    combat_config.update(landing=landing, heading=rotation[1])
    guest_placements = config['comic_guests']
    guests = {area: [] for area in AREAS}
    for guest in comic.GUESTS:
        guests[guest_placements[guest.name]['area']].append(guest)
    if not all(guests.values()):
        raise ValueError('Each Temple of Light floor needs a guest')
    floor_definitions = zip(AREAS, ADVANCES, POINTS, SAGES, strict=True)
    for floor_index, (area, request, point, sage) in enumerate(floor_definitions):
        first_floor = floor_index == 0
        sound_donor = FLOOR_SOUND_DONORS[floor_index]
        sound_scene = shrine_scenery if sound_donor is None else sound_scenes[sound_donor]
        temperature = 4000.
        work = f'Work/Banc/Scene/LightTemple/{area}.bcett.json'
        static = {'Actors': [], 'FilePath': work, 'PhiveHeader': {'PlacementGroups': []}}
        dynamic = {'Actors': [], 'FilePath': work}
        used, srts = identity((static, dynamic))
        marker = place(static, 'LocationArea', f'{area}/Location', location_donor['Translate'],
                       location_donor.get('Rotate', [0.] * 3), location_donor['Scale'], used, srts, api)
        static['Actors'][-1]['Dynamic'] = {'Location': LOCATION}
        native_zone, = location_areas[FOREST]['Dungeon']
        point_data, = native_zone['PointDataList']
        zone = dict(native_zone, LocationName=location,
                    PointDataList=[dict(point_data, InstanceID=byml.U64(marker['hash']))])
        location_areas[area] = dict(location_areas[FOREST], Dungeon=[zone])
        # Load the floor-six route with its furnishings when resuming a save.
        route_scene = dynamic if floor_index == puzzle.RAURU_FLOOR else static
        for name, (_, hash_) in SHELL.items():
            source = stock[hash_]
            place(route_scene, name, f'{area}/{name}', source['Translate'], source.get('Rotate', [0.] * 3),
                  source.get('Scale', [1.] * 3), used, srts, api)
        travel_pot = waypoints.place_medallion(route_scene, area, TRAVEL_POTS[floor_index], pot_config,
                                              medallion_spot, rails['center_xz'], pot_model, used, srts, api)
        tapestries = []
        for mount in tapestry_mounts:
            placement = place(dynamic, TAPESTRY, f'{area}/{TAPESTRY}/{mount["name"]}', mount['position'],
                              mount['rotation'], mount['scale'], used, srts, api)
            tapestries.append(dict(mount, **placement))
        furnishings, accent_lights = decor.place(dynamic, area, decoration, decor_assets, models, forest_dynamic,
                                                used, srts, api, ceiling=ceiling)
        furnishings['ceiling'] = decor.place_ceiling(dynamic, area, ceiling, floor_model, used, srts, api)
        supplies = combat.place_supplies(static, area, supply_spots, used, srts, resource, raw, api)
        infill = place_infill(static, area, pivot, models[FLOOR_SOURCE], config, used, srts, api)
        infill['drop_backing'] = place_drop_backing(static, area, infill, models,
                                                   config['drop_backing'], used, srts, api)
        furnishings['ring_backing'] = decor.place_ring_backing(
            static, area, decoration['camera_blockers']['ring'], infill, floor_model, forest_dynamic, used, srts, api)
        music = None
        if sound_donor is None:
            music_center = [(a + b) / 2 for a, b in zip((x, y, z), infill['center'], strict=True)]
            music = place_temple_music(static, area, music_donor, music_center, used, srts, api)
        furnishings['camera_blockers'] = decor.place_camera_blockers(
            dynamic, area, decoration['camera_blockers'], forest_dynamic, infill, decoration['rails']['floor_y'],
            used, srts, api)
        puzzle_scene = dynamic if first_floor else static
        if first_floor:
            # Load the reveal group and all its actor references together
            # on re-entry, including the two pieces of the drop mechanism.
            hatch = {infill['hash'], infill['drop_backing']['mask']['hash']}
            dynamic['Actors'].extend(actor for actor in static['Actors'] if actor['Hash'] in hatch)
            static['Actors'] = [actor for actor in static['Actors'] if actor['Hash'] not in hatch]
        transition = puzzle.build(puzzle_scene, area, floor_index, config['mirrors'], combat_config, infill, stock, stock_path,
                                  request, SPELL_FLOWS[floor_index], sage, used, srts, maps, puzzle_assets, resource, raw, api)
        puzzle_group = next(group for group in puzzle_scene['AiGroups'] if group['Hash'] == transition['group'])
        magic_settings = config['zelda_magic']
        inward_spots = decoration['spotlights']['tapestry_inward']['anchors']
        spotlit_tapestries = [cloth for cloth in tapestries if cloth['name'] not in inward_spots]
        # The tapestry fit leaves this clearance in front of the wall plane.
        behind_cloth = config['tapestry']['wall_clearance_m'] + magic_settings['tapestry_wall_depth_m']
        zelda_magic = zelda.place_tapestry_magic(dynamic, area, spotlit_tapestries, models[TAPESTRY_SOURCE],
                                                behind_cloth, used, srts, api)
        zelda_magic['hallway_ceiling'] = zelda.place_magic(
            dynamic, area, 'hallway_ceiling', magic_settings['hallway_ceiling_position'],
            [math.pi, 0., 0.], used, srts, api)
        gx, gy, gz = infill['center']
        offset = zelda.finale.ZELDA_MAGIC_Y_OFFSET + magic_settings['rotator_height_adjustment_m']
        rotator_glow = zelda.place_magic(puzzle_scene, area, 'downstairs', [gx, gy + offset, gz],
                                         [0.] * 3, used, srts, api)
        zelda_magic['downstairs'] = dict(rotator_glow, floor_offset_m=offset, binding=puzzle.ROTATOR_MAGIC)
        puzzle_group['References'].append({'Id': puzzle.ROTATOR_MAGIC, 'Path': puzzle.ROTATOR_MAGIC,
                                          'Reference': byml.U64(rotator_glow['hash'])})
        if floor_index < puzzle.MIRROR_FLOORS:
            layout = transition['puzzle']
            expected = [side['globe']['hash'] for side in layout['sides'].values()] + [layout['center']['hash']]
            if not saved_mirrors.issuperset(expected):
                raise ValueError(f'Mirror instance IDs changed for {area}')
        speakers = []
        upgrade_chests = {}
        if first_floor:
            sx, _, sz = config['sheik_position']
            sheik_yaw = math.atan2(landing[0] - sx, landing[2] - sz)
            sheik = place(dynamic, SHEIK, f'{area}/{SHEIK}', config['sheik_position'], [0., sheik_yaw, 0.], [1.] * 3,
                          used, srts, api)
            dynamic['Actors'][-1]['Name'] = sheik_intro.INSTANCE
            puzzle_group['References'].append({'Id': SHEIK, 'Path': SHEIK, 'Reference': byml.U64(sheik['hash'])})
            camera = sheik_intro.gallery_views(config, tapestries, models[TAPESTRY_SOURCE], api)
            speakers.append(dict(sheik, actor=SHEIK, source_actor=SHEIK_SOURCE,
                                 source_pack=f'Pack/Actor/{SHEIK_SOURCE}.pack.zs', source_event='Dm_MelodyGet_Shadow',
                                 cutscene=camera))
            upgrade_chests = upgrades.place_chests(dynamic, config['nayru_chests'], models[prototype.CHEST],
                                                   used, srts, maps, resource, raw, api)
            settings = config['floor_one_zelda']
            portrait, = furnishings['placements']['SagePainting']
            shadow = transition['puzzle']['witness']['shadow']['position']
            speakers.extend(zelda.place_guides(static, area, settings['guides'], portrait['position'], shadow,
                                               used, srts, api))
        if floor_index in memories.FLOORS:
            arrival_center = stock[combat.GALLERY_CENTER]['Translate']
            if floor_index == 4:
                cx, cy, cz = arrival_center
                gx, _, gz = stock[combat.GATE_HASH]['Translate']
                gate_heading = math.atan2(gx - cx, gz - cz)
                radius = config['kokiri_ring_radius_m']
                headings = [gate_heading + step * math.tau / (len(memories.KOKIRI) + 1)
                            for step in range(1, len(memories.KOKIRI) + 1)]
                positions = [(cx + radius * math.sin(angle), cy, cz + radius * math.cos(angle), 1.)
                             for angle in headings] + config['kokiri_side_room_placements']
            else:
                key = ('gerudo_memory_placements', 'zora_memory_placements', 'goron_memory_placements')[floor_index - 1]
                positions = config[key]
            speakers.extend(memories.add(static, area, memories.FLOORS[floor_index], positions,
                                         used, srts, transition, maps, tables, resource, raw, api,
                                         arrival_center=arrival_center))
            if floor_index == 3:
                shopkeeper, = (speaker for speaker in speakers if speaker['actor'] == memories.GORON_SHOPKEEPER)
                furnishings['goron_shop_counter'] = memories.place_shop_counter(
                    static, area, shopkeeper, config['goron_shop_counter'], models, used, srts, api)
        comic_npcs = [comic.place_guest(static, area, guest, guest_placements, models, used, srts, api)
                      for guest in guests[area]]
        starts[area] = {}
        start_id = place_start(starts[area], ARRIVAL, area + ARRIVAL, static, dynamic,
                               landing, rotation, api, template=start)
        starts[area][''] = dict(starts[area][ARRIVAL])
        age_position = [x, y + .07, z]
        age_id = place_start(starts[area], AGE_ARRIVAL, area + AGE_ARRIVAL, static, dynamic,
                             age_position, rotation, api, template=start)
        maps.update({scene_path(area, 'Static'): byml.dumps(static), scene_path(area, 'Dynamic'): byml.dumps(dynamic)})

        underfloor = dict(name=f'{area}/UnderfloorFill', position=[
            coord + offset for coord, offset in zip(landing, decoration['underfloor_fill']['offset_xyz'], strict=True)
        ])
        furnishings['lights'] = (*accent_lights, dict(setting=decor.UNDERFLOOR_POINT, lights=[underfloor]))
        lighting = add_lighting(area, point, temperature, config['light_positions'], maps, resource, raw, api,
                                mirrors=transition.get('puzzle'), accents=furnishings['lights'])
        furnishings['spotlights'] = decor.add_spots(lighting, area, floor_index, decoration['spotlights'], tapestries,
                                                   models[TAPESTRY_SOURCE], maps, resource, raw, api,
                                                   ceiling=furnishings['ceiling'])
        banc = byml.loads(raw(banc_path(hall.BANC_DONOR)))
        # The combat arena and stairs retain their Forest Temple coordinates.
        banc.update(Banc={'Main': work}, BaseLocation=location, NavMeshSceneName=FOREST,
                    IsEnableBakeAO=False, IsEnableBakeLight=False,
                    IsEnableBakeLightResource=False, IsEnableBakeTextureLOD=False,
                    SoundSceneryName=sound_scene,
                    IsGenerateAutogenGameData=floor_index < puzzle.MIRROR_FLOORS,
                    LocationalLightScenePlacement=fmt.work(lighting))
        maps[banc_path(area)] = byml.dumps(banc)
        registry.append(dict(donor, __RowId=area, BancMain=work, SoundSceneryName=sound_scene))
        floors[area] = dict(infill=infill, tapestries=tapestries, decoration=furnishings,
                            travel_pot=travel_pot, supply_pots=supplies,
                            transition=dict(transition, event=talk.event_name(request)),
                            arrival=dict(hash=start_id, name=ARRIVAL, position=landing, rotation=rotation),
                            age_arrival=dict(hash=age_id, name=AGE_ARRIVAL, position=age_position),
                            **({'upgrade_chests': upgrade_chests} if upgrade_chests else {}),
                            zelda_magic=zelda_magic,
                            speakers=speakers, comic_npc=comic_npcs[0], comic_npcs=comic_npcs,
                            location=dict(marker, label=LOCATION, location=location,
                                          source_scene=stock_path, source_hash=location_donor['Hash']),
                            sound_scene=sound_scene, music=music,
                            color_temperature=temperature)

    for path, original, data in ((location_path, original_locations, sorted(locations, key=lambda row: row['__RowId'])),
                                 (areas_path, original_areas, location_areas)):
        maps[path] = byml.dumps(data)
        resource.need(path, resource.get(path) + len(maps[path]) - len(original) + 8192)
    sacred_realm = realm.build(config['sacred_realm'], maps, tables, starts, registry, resource, raw,
                               scene_path, banc_path, api)
    for path, data in ((START_POSITIONS, starts),
                       (hall.BANC_INFO, sorted(registry, key=lambda row: row['__RowId'])),
                       *((path, sorted(rows, key=lambda row: row['__RowId'])) for path, rows in tables.items())):
        binary = byml.dumps(data)
        resource.need(path, resource.get(path) + len(binary) - len(shared[path]))
        shared[path] = binary
    lake['report']['light_temple'] = dict(
        cauldron=cauldron, floors=floors, floor_02_flag=REACHED, shell=shell, tapestry=tapestry,
        sacred_realm=sacred_realm,
        decoration_assets={role: {key: value for key, value in asset.items() if key != 'native'}
                           for role, asset in decor_assets.items()},
        entrance_source=dict(scene=stock_path, hash=START_HASH, name=start['Name']),
        transition_source=dict(scene=stock_path, hash=FAR_ROOM_HASH))
