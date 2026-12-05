"""The six translucent sages and the courtyard Triforce reveal."""
from functools import partial
import math
from pathlib import Path

import character_idle
import character_talk as talk
from light_temple import AREAS, SAGES, set_flag, wait
from light_temple_realm import IDLE as RAURU_IDLE, RAURU_AS, RAURU_PROJECT, camera_params
import waystone_travel as travel


ACTORS = tuple('MansionGarden_' + sage[0].removeprefix('LightTemple_') for sage in SAGES)
STOCK_ACTORS = tuple((model, speaker, idle) for _, model, speaker, _, idle in SAGES)
OPACITY = .5
READY = tuple(actor + 'Ready' for actor in ACTORS)
PORTAL_OPEN = 'MansionGarden_TriforceRevealed'
FLAGS = (*READY, PORTAL_OPEN)
ROCK = 'MansionGarden_PortalRock'
ROCK_FADE_FRAMES = 36
# Keep this runtime flag's index so later records still match older saves.
LEGACY_FOUNTAIN_MOVING = 'MansionGarden_FountainMoving'
LINES = {
    'en': ("You have already given so much, Link;\nwhen the way opens, let us guide\nyou through what remains.",
           "I know Ganondorf, Link; a man like that\nonly needs us to grow careless once.",
           "I will not let my people suffer beneath\nthe ice again, Link, but I need your help\nto keep that promise.",
           "My people are rebuilding, brother;\nlet’s make sure they’re building\nsomething that will last.",
           "The forest has only just begun to sing\nagain, Link; please help us keep it\nthat way.",
           "The seal is weakening, Link; you must\nhelp us restore it from within, before\nthe peace you won is lost."),
    'de': ("Du hast schon so viel gegeben, Link.\nWenn der Weg frei ist, lass uns dich\ndurch das führen, was noch vor dir liegt.",
           "Ich kenne Ganondorf, Link. Ein Mann wie\ner braucht nur einen Moment, in dem\nwir unachtsam sind.",
           "Mein Volk soll nie wieder unter dem Eis\nleiden, Link. Um dieses Versprechen\nzu halten, brauche ich deine Hilfe.",
           "Mein Volk baut alles wieder auf, Bruder.\nSorgen wir dafür, dass das, was sie\naufbauen, auch Bestand hat.",
           "Der Wald hat gerade erst wieder\nangefangen zu singen, Link. Hilf uns\nbitte, dass es so bleibt.",
           "Das Siegel wird schwächer, Link. Hilf\nuns, es von innen zu erneuern, bevor der\nFrieden, den du errungen hast, vergeht."),
}


def messages(language):
    return {actor: {'Ready': line} for actor, line in zip(ACTORS, LINES.get(language, LINES['en']), strict=True)}


def configure_ready(chart, *, flag, speaker):
    from evfl.util import make_index

    card, = chart.events
    talk.name_dialogue(chart, speaker)
    event = travel.EventGraph(chart)
    event.actor(ROCK).params.data['IsBindNearestActor'] = True
    restore = event.action('RestoreCamera', 'EventCamera', 'EventMoveCameraToSavePoint',
                           {'IsWaitEnd': True, 'MoveFrame': 0, 'CollisionInterpolateSkip': True,
                            'ReviseMode': 0, 'IsRestoreDoF': True})
    chime = event.action('PlayRiddleSolved', 'SoundSystemActor', 'EventTriggerSoundReadRiddle',
                         {'BgmReadRiddleType': 0}, wait(event, 'ShowOpenedPortal', 60, restore))
    reveal = set_flag(event, 'RevealTriforce', PORTAL_OPEN, True, chime)
    vanish = event.action('FadePortalRock', ROCK, 'EventTriggerStartFadeOut', {'FadeFrame': ROCK_FADE_FRAMES},
                          wait(event, 'WaitForRockFade', ROCK_FADE_FRAMES + 2, reveal))
    # Use a fixed point above the open west path, with the rock as the event's
    # bound reference for both vectors. Keep the target after the rock unloads.
    camera = camera_params(ROCK, [-5.6, 5.4, 4.6], [0., .85, 0.], 0, 49.)
    camera.update(Actor2ActorName='', CameraCollisionMode=0, EnableCameraAlpha=False,
                  IsAtVectorReferenceActorPosOnce=True)
    view = event.action('FramePortalRock', 'EventCamera', 'EventMoveToTargetPosCamera', camera,
                        wait(event, 'ShowCoveredPortal', 24, vanish))
    save = event.action('SaveCamera', 'EventCamera', 'EventTriggerCameraSavePoint', {}, view)
    next_step = save
    for index, required in reversed(tuple(enumerate(READY, 1))):
        if required == flag:
            continue
        next_step = event.switch(f'Sage{index}Ready', 'GameDataActor', 'EventQueryIsGameDataBool', {0: next_step},
                                 {'GameDataName': required, 'Index': -1})
    check = event.switch('HasRevealedTriforce', 'GameDataActor', 'EventQueryIsGameDataBool', {1: next_step},
                         {'GameDataName': PORTAL_OPEN, 'Index': -1})
    card.data.nxt = make_index(set_flag(event, 'RecordConversation', flag, True, check))


def idle_command(actor, stock_idle):
    if actor == 'MansionGarden_Rauru':
        return RAURU_IDLE
    if actor == 'MansionGarden_Nabooru':
        return 'Act_FoldArm_Wait'
    return stock_idle


def spirit_graph(actor, command):
    path = f'AI/{actor}.root.ainb'
    graph = talk.graph(path, 'Root')
    idle = character_idle.graph(command)['Nodes'][0]['Parameters']['Inputs']
    once = {'Bool': [talk.prop('ExecuteEveryFrame', False)]}
    # The silver rupee uses these two commands to hold half opacity outside events.
    graph['Nodes'] = [
        talk.node(path, 0, 'Element_Simultaneous', children=(1,),
                  props={'Int': [talk.prop('EndPolicy', 0), talk.prop('ResultPolicy', 0)]}),
        talk.node(path, 1, 'Element_Sequential', children=(2, 3, 4), props=talk.sequence(False)),
        talk.node(path, 2, 'UserDefined', 'OneShotChangeModelAlphaDrawTiming', props=once, inputs={
            'Bool': [talk.input_value('IsPostEffet', True),
                     dict(talk.input_value('IsPreEffect', False), Flags=['Uses Default', 'Is Output'])],
        }),
        talk.node(path, 3, 'UserDefined', 'OneShotSetGameModelAlpha', props=once,
                  inputs={'Float': [talk.input_value('Alpha', OPACITY)]}),
        talk.node(path, 4, 'UserDefined', 'ExecuteASPlayByPlug', inputs=idle),
    ]
    return talk.add_interaction(graph, actor)


def compile_assets(destination):
    from ainb import AINB

    for actor, (_, speaker, stock_idle), flag in zip(ACTORS, STOCK_ACTORS, READY, strict=True):
        graph = spirit_graph(actor, idle_command(actor, stock_idle))
        data = AINB.from_dict(graph).to_binary()
        if AINB.from_binary(data).to_binary() != data:
            raise ValueError(f'{actor} spirit AI failed its round trip')
        (destination / f'{actor}.root.ainb').write_bytes(data)
        talk.compile_assets(actor, destination, talk.message_file(actor), ('Ready',),
                            configure=partial(configure_ready, flag=flag, speaker=speaker))


def add_assets(maps, tables, resource, raw, api):
    from lake_talk import make_speaker

    for actor, (model, _, stock_idle) in zip(ACTORS, STOCK_ACTORS, strict=True):
        command = idle_command(actor, stock_idle)
        root = f'AI/{actor}.root.ainb'
        compiled = {path: (talk.ASSETS / Path(path).name).read_bytes() for path in (root, talk.flow_path(actor))}
        animation = (RAURU_AS, RAURU_PROJECT) if command == RAURU_IDLE else None
        maps.update(make_speaker(actor, model, None, command, compiled, tables, resource, raw, api,
                                 close_talk=True, animation_override=animation, talk_radius_scale=.8))


def place_spirits(scene, temple, centers, floor, fountain, used, srts, scene_path, api):
    from lake_details import place

    placements = []
    for actor, (model, _, stock_idle), area in zip(ACTORS, STOCK_ACTORS, AREAS, strict=True):
        slot = actor.removeprefix('MansionGarden_')
        x, z = centers[slot]
        rotation = [0., math.atan2(fountain[0] - x, fountain[2] - z), 0.]
        entry = place(scene, actor, f'MansionGarden/{slot}', [x, floor + .035, z], rotation, [1.] * 3,
                      used, srts, api)
        source = temple['floors'][area]['transition']['puzzle']['witness']
        layer = 'Dynamic' if area == AREAS[0] else 'Static'
        placements.append(dict(entry, name=slot, actor=actor, source_actor=source['actor'], model_actor=model,
                               source_scene=scene_path(area, layer),
                               source_hash=source['hash'],
                               collision_shape=None, animation=idle_command(actor, stock_idle), opacity=OPACITY))
    return placements
