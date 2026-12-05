"""The escape from the Sacred Realm and the second stand in the garden."""
from functools import partial
from pathlib import Path
import copy
import math
from textwrap import fill

import character_talk as talk
import light_temple_realm_story as story
import outfit_state
import pond_round
from waystone_travel import EventGraph


AREA = 'LightTemple_GardenFinale'
START = 'LightTempleGardenLanding'
ESCAPE = 'LightTemple_RealmEscape'
ARRIVE = 'LightTemple_GardenFinaleArrival'
BREACH = 'LightTemple_GardenFinaleBreach'
BANISH = 'LightTemple_GardenFinaleBanish'
RESOLVE = 'LightTemple_GardenFinaleResolve'
RETRY = 'LightTemple_GardenFinaleRetry'
RECOVER = 'LightTemple_GardenFinaleSaveRecovery'
ZELDA = 'LightTemple_GardenZelda'
ZELDA_HINT = 'LightTemple_GardenZeldaHint'
FLOWS = (ESCAPE, ARRIVE, BREACH, BANISH, RESOLVE, RETRY, RECOVER, ZELDA_HINT)
EVENT_DONORS = {talk.event_name(flow): ('FaroreWindArrive' if flow in (ARRIVE, RECOVER) else 'ShadowTemple_Gimmick_Departure')
                for flow in FLOWS if flow != ZELDA_HINT}
EVENT_DONORS[talk.event_name(ESCAPE)] = 'Dm_SY_BancChangeGo'
EVENT_DONORS[talk.event_name(RETRY)] = 'DreamWorld_GameOver'
GAME_OVER_LIST = 'GameParameter/GameOverEventList/Default.game__player__GameOverEventList.bgyml'

# Reuse the existing Failed slot for this visit's first sealing attempt.
ESCAPING, AIM_FIRST, BREACHED, BOSS_PRESENT, BATTLING, WOUNDED, FIRST_SEAL_FAILED, AIM_SEAL, PORTAL_HIT, SEALED = FLAGS = tuple(
    'LightTemple_Finale' + name for name in ('Escaping', 'AimFirst', 'Breached', 'BossPresent', 'Battling',
                                            'Wounded', 'Failed', 'AimSeal', 'PortalHit', 'Sealed'))
BOSS = 'LightTemple_GardenGanondorf'
ZELDA_SOURCE = 'Npc_Hylia_Zelda_Adult'
ZELDA_FOOT_CLEARANCE = .035
ZELDA_GASP = 'SurpriseM'
STANDING_LINK = 'LightTemple_GardenStandingLink'
SHEIK_SPEAKER = 'Npc_Hylia_Sheik_Adult'
HANDOFF_EFFECT = 'ZeldaHandoffLight'
HANDOFF_EFFECT_HEIGHT = .09
HANDOFF_FLASH = 'LightTemple_FinaleHandoffFlash'
HANDOFF_FLASH_FRAMES = 90
SHEIK_SPELL_SHOWN = 'LightTemple_FinaleSheikSpellShown'
WARDROBE_FLAGS = (outfit_state.GARDEN_OUTFIT_LOCK, HANDOFF_FLASH, SHEIK_SPELL_SHOWN)
PORTAL = 'LightTemple_FinalePortal'
SEALED_PORTAL = 'LightTemple_FinaleSealedTriforce'
HAND_MARK = 'LightTemple_FinaleHandMark'
HAND_CAMERA_OFFSET = (1.01, .98, .51)
HAND_AIM_OFFSET = (.48, .72, .18)
HAND_MARK_SCREEN_RIGHT_M = .06
HAND_MARK_SCREEN_UP_M = .04
HAND_MARK_ROLL_DEGREES = 60.
SEAL_BACKLIGHT = ('System/GameGraphics/LocationalLightPointSetting/'
                  'LightTemple_FinaleSealRim.game__gfx__LocationalLightPointSetting.bgyml')
HAND_BACKLIGHT = SEAL_BACKLIGHT.replace('SealRim', 'HandRim')
MARK_BACKLIGHT = SEAL_BACKLIGHT.replace('SealRim', 'HandMarkRim')
ORGAN_ACTOR = 'LightTemple_FinaleOrgan'
ORGAN_SLINK_SOURCE = 'BGM_GanonTower'
ORGAN_SLINK_USER = ORGAN_ACTOR
# The tower's procedural BGM has no SLink call matching its controller name.
ORGAN_CUE = 'BGM_GanonTower_Organ_03'
RETURN_ORGAN_CUE = 'BGM_GanonTower_Organ_04'
ORGAN_GAIN = 1.08
RETURN_ORGAN_GAIN = ORGAN_GAIN * 1.05
PRELUDE_ACTOR = 'LightTemple_FinalePrelude'
PRELUDE_SLINK_USER = 'Ocarina'
PRELUDE_CUE = 'ExampleMelody_LightPrelude'
BEAMS = ('AbovePortal', 'BelowPortal')
TARGET = 'LightTemple_FinaleArrowTarget'
SECOND_TARGET = TARGET + 'Closing'
# Core 1252859229918294827 in InsideGanonCastle_Static, with a flat Tgt receipt shape.
TARGET_SOURCE = 'Obj_InsideGanonCastle_Core_A_01'
SEAL_LOGIC = 'Logic/Gimmick_ArrowLight_BarrierRemove_01_ed01.logic.module.ainb'
TARGET_HALF_EXTENTS = (1.65, .13, 1.5)
TARGET_LIFE = 1000  # Keep the target alive so it can report and consume a hit.
DROP_SOURCE = 'Enemy_DungeonBoss_BongoBongo_LeftHand'
DROP_ACTION = 'Enemy_DungeonBoss_BongoBongoHand.action.smallDamage.module'
DROP_OVERRIDE_AI = 'Enemy_LikeLike.utility.root'
DROP_TABLES = {'GardenMagic': 'Obj_MagicJar_Small', 'GardenArrows': 'Obj_ArrowBundle_Medium'}
SUPPLY_DONOR_SCENE = 'InsideTheDekuTree'
# Both donor placements are connected to Gohma's room respawn logic.
# Keep enough room between the live bush colliders and the courtyard wall
# for Ganondorf's one-metre-wide controller to pass either bush.
SUPPLY_BUSHES = {'MagicBush': ('Obj_MagicJar_Small', (6.2, 2.1), 13412951694392781478),
                 'ArrowBush': ('Obj_ArrowBundle_Medium', (7.6, 3.8), 2794401671936016215)}
SUPPLY_REGROWTH_FRAMES = 480
GARDEN_TREE = 1779045507264709660
ZELDA_MAGIC = 'EftLoc_FinalBattleField_ZeldaMagic_00'
ZELDA_MAGIC_Y_OFFSET = -1.1
ESCAPE_FALLING = 'LightTemple_FinaleEscapeFalling'
FAIRY_SLOTS = {f'PlayerStatus.AssignableItem.BottleInfo.Bottle{slot}.BottleItem':
               f'LightTemple_FinaleRetryFairy{slot}' for slot in 'ABCDE'}
AMMO_NAMES = ('DekuStick', 'DekuNut', 'DekuSeed', 'Arrow_Normal', 'Bomb', 'Bombchu')
AMMO_STOCK = {f'PouchData.Item_{item}.StockNum': f'LightTemple_FinaleRetry{item}' for item in AMMO_NAMES}
EXTRA_TRANSIENT_FLAGS = (ESCAPE_FALLING, story.MAGIC_SOUND_PENDING, *FAIRY_SLOTS.values())
HEDGE_WAVE = 'LightTemple_FinaleHedgeWave'
OPENING_SHOUT = 'Ganondorf_AttackL'
MODULE = f'Logic/{AREA}.logic.module.ainb'
SUPPLY_MODULE = f'Logic/{AREA}_Supplies.logic.module.ainb'
ESCAPE_CAST_DELAY = 120
JUMP_DELAY = 120
GARDEN_FALL_HEIGHT = 40.
GARDEN_FALL_FRAMES = 120
GARDEN_FADE_LENGTH = 3
SEAL_WINDOW = 7 * 60
REQUIRED_HITS = 20
SHEIK_REQUIRED_HITS = 30
SHEIK_TELEPORT_HITS = 4
RETRY_LIFE = 40
BOTTLED_FAIRY_LIFE = 32

TEXT = {
    'en': (
        "Does it have to end here?", "What if...?",
        "Link! Get up! You have to get out of the Sacred Realm!", "Jump down! JUMP!",
        "Link... what happened?", "Your Triforce... I feared this would happen. The Demon King's schemes are ruthless.",
        "We have to close the gate for good. Use the Light Arrow, Link!",
        "I'll push him into the portal. Get ready!",
        "We... did it.",
        "How much time do you think we have left, Link?",
        "I hope you enjoyed the journey.",
        "Please feel free to share your experience with me and other players. - Hyraald",
        "Re-start the battle?", "Try again", "Accept Link's fate", "The Hero has fallen.",
    ),
    'de': (
        "Muss es hier enden?", "Was wäre, wenn...?",
        "Link! Steh auf! Du musst das Heilige Reich verlassen!", "Spring runter! SPRING!",
        "Link... Was ist passiert?", "Dein Triforce... Das habe ich befürchtet. Der Dämonenkönig kennt keine Gnade.",
        "Wir müssen das Tor für immer schließen. Benutze den Lichtpfeil, Link!",
        "Ich stoße ihn ins Portal. Mach dich bereit!",
        "Wir... haben es geschafft.",
        "Wie viel Zeit bleibt uns wohl noch, Link?",
        "Ich hoffe, dir hat die Reise gefallen.",
        "Teile deine Erlebnisse gern mit mir und anderen Spielern. - Hyraald",
        "Den Kampf neu starten?", "Erneut versuchen", "Links Schicksal akzeptieren", "Der Held ist gefallen.",
    ),
    'es': (
        "¿Tiene que acabar aquí?", "¿Y si...?",
        "¡Link! ¡Levántate! ¡Tienes que huir del Reino Sagrado!", "¡Salta abajo! ¡SALTA!",
        "Link... ¿qué ha pasado?", "Tu Trifuerza... Temía que esto ocurriera. El rey demonio no tiene piedad.",
        "Tenemos que cerrar la puerta para siempre. ¡Usa la flecha de luz, Link!",
        "Lo empujaré al portal. ¡Prepárate!",
        "Lo... hemos conseguido.",
        "¿Cuánto tiempo crees que nos queda, Link?",
        "Espero que hayas disfrutado del viaje.",
        "No dudes en compartir tu experiencia conmigo y con otros jugadores. - Hyraald",
        "¿Reiniciar el combate?", "Volver a intentarlo", "Aceptar el destino de Link", "El héroe ha caído.",
    ),
    'fr': (
        "Est-ce que ça doit se terminer ici ?", "Et si... ?",
        "Link ! Lève-toi ! Tu dois fuir le Saint Royaume !", "Saute en bas ! SAUTE !",
        "Link... que s’est-il passé ?", "Ta Triforce... Je le redoutais. Le roi démon est sans pitié.",
        "Nous devons fermer la porte pour de bon. Utilise la Flèche de Lumière, Link !",
        "Je vais le repousser dans le portail. Prépare-toi !",
        "On... a réussi.",
        "À ton avis, combien de temps nous reste-t-il, Link ?",
        "J’espère que le voyage t’a plu.",
        "N’hésite pas à partager ton expérience avec moi et les autres joueurs. - Hyraald",
        "Recommencer le combat ?", "Réessayer", "Accepter le destin de Link", "Le héros est tombé.",
    ),
    'it': (
        "Deve finire qui?", "E se...?",
        "Link! Alzati! Devi fuggire dal Reame Sacro!", "Buttati giù! SALTA!",
        "Link... cos’è successo?", "La tua Triforza... Temevo che sarebbe successo. Il re dei demoni è spietato.",
        "Dobbiamo chiudere il varco per sempre. Usa la freccia di luce, Link!",
        "Lo spingerò nel portale. Preparati!",
        "Ce l’abbiamo... fatta.",
        "Quanto tempo pensi che ci resti, Link?",
        "Spero che il viaggio ti sia piaciuto.",
        "Se vuoi, condividi la tua esperienza con me e con gli altri giocatori. - Hyraald",
        "Ricominciare lo scontro?", "Riprova", "Accetta il destino di Link", "L’eroe è caduto.",
    ),
}
SEAL_REACTION = {
    'en': 'It worked.',
    'de': 'Es hat funktioniert.',
    'es': 'Ha funcionado.',
    'fr': 'Ça a marché.',
    'it': 'Ha funzionato.',
}
CONTINUE = {
    'en': ("The portal is inactive now. Use Sage's Help\n"
           'to reveal some secrets in the garden.\nAnd someone is waiting in Kakariko.', 'Continue.'),
    'de': ('Das Portal ist inaktiv. Ruf der Weisen\n'
           'enthüllt Geheimnisse im Garten.\nUnd in Kakariko wartet jemand.', 'Weiter.'),
    'fr': ('Le portail est inactif. Appelle le sage\n'
           'pour découvrir les secrets du jardin.\nEt quelqu’un t’attend à Cocorico.', 'Continuer.'),
    'es': ('El portal está inactivo. Llama al sabio\n'
           'para descubrir secretos del jardín.\nY alguien te espera en Kakariko.', 'Continuar.'),
    'it': ('Il portale è inattivo. Chiama il saggio\n'
           'per scoprire segreti in giardino.\nE qualcuno ti aspetta a Kakariko.', 'Continua.'),
}
ESCAPE_REPLY = {
    'en': 'Okay, here we go.',
    'de': 'Na gut. Los geht’s.',
    'es': 'De acuerdo, allá vamos.',
    'fr': 'D’accord, on y va.',
    'it': 'Va bene, andiamo.',
}
SEAL_DIALOGUE = {
    'en': ('The two of you in one place. How convenient.', 'Shoot the portal, Link!'),
    'de': ('Ihr beide am selben Ort. Wie praktisch.', 'Schieß auf das Portal, Link!'),
    'es': ('Los dos en el mismo sitio. Qué oportuno.', '¡Dispara al portal, Link!'),
    'fr': ('Vous deux au même endroit. Comme c’est pratique.', 'Tire sur le portail, Link !'),
    'it': ('Voi due nello stesso posto. Che comodità.', 'Colpisci il portale, Link!'),
}
GANONDORF_RETURNS = {
    'en': ('Stop your pathetic games.', 'You fools.'),
    'de': ('Schluss mit euren erbärmlichen Spielchen.', 'Ihr Narren.'),
    'es': ('Basta de juegos patéticos.', 'Insensatos.'),
    'fr': ('Assez de vos jeux pitoyables.', 'Pauvres fous.'),
    'it': ('Basta con questi patetici giochetti.', 'Stolti.'),
}
HANDOFF_DIALOGUE = {
    'en': ("He just doesn't give up.", 'Let me handle it from here.',
           'Ganondorf, your evil scheming ends here!'),
    'de': ('Er gibt einfach nicht auf.', 'Von hier an übernehme ich.',
           'Ganondorf, hier endet dein finsteres Treiben!'),
    'es': ('No se rinde nunca.', 'Deja que me encargue a partir de ahora.',
           '¡Ganondorf, aquí acaban tus malvados planes!'),
    'fr': ('Il n’abandonne jamais.', 'Laisse-moi prendre le relais.',
           'Ganondorf, tes sombres machinations s’arrêtent ici !'),
    'it': ('Non si arrende mai.', 'Da qui in poi me ne occupo io.',
           'Ganondorf, le tue macchinazioni finiscono qui!'),
}
SHEIK_SEAL_DIALOGUE = {
    'en': ('I will reverse the magic of the arrows...', 'That will annihilate this path for good.'),
    'de': ('Ich werde die Magie der Pfeile umkehren ...', 'So wird dieser Weg für immer vernichtet.'),
    'es': ('Invertiré la magia de las flechas...', 'Así destruiremos este paso para siempre.'),
    'fr': ('Je vais inverser la magie des flèches...', 'Cela anéantira ce passage pour de bon.'),
    'it': ('Invertirò la magia delle frecce...', 'Così annienteremo questo passaggio per sempre.'),
}
ZELDA_SEAL_HINT = {
    'en': 'Fire a Light Arrow directly at the portal.',
    'de': 'Schieß einen Lichtpfeil direkt auf das Portal.',
    'es': 'Dispara una flecha de luz directamente al portal.',
    'fr': 'Tire une Flèche de Lumière directement sur le portail.',
    'it': 'Scocca una freccia di luce direttamente sul portale.',
}


def messages(language):
    text = tuple(fill(line, width=44, break_long_words=False, break_on_hyphens=False)
                 for line in TEXT.get(language, TEXT['en']))
    rewind, time = story.RETURN_TEXT.get(language, story.RETURN_TEXT['en'])
    closed, proceed = CONTINUE.get(language, CONTINUE['en'])
    entrance, first_shot = SEAL_DIALOGUE.get(language, SEAL_DIALOGUE['en'])
    stop_games, fools = GANONDORF_RETURNS.get(language, GANONDORF_RETURNS['en'])
    persistence, takeover, challenge = HANDOFF_DIALOGUE.get(language, HANDOFF_DIALOGUE['en'])
    spell, annihilate = SHEIK_SEAL_DIALOGUE.get(language, SHEIK_SEAL_DIALOGUE['en'])
    return {
        story.FALL: dict(Fate=text[0], **{'0001': text[1]},
                         WhatIf=ESCAPE_REPLY.get(language, ESCAPE_REPLY['en']),
                         Wake=story.NAVI_ATTENTION_STYLE + text[2].encode(),
                         Jump=story.NAVI_ATTENTION_STYLE + text[3].encode()),
        ARRIVE: dict(WhatHappened=text[4], Ruthless=text[5], LightArrow=text[6]),
        ZELDA_HINT: dict(SealHint=ZELDA_SEAL_HINT.get(language, ZELDA_SEAL_HINT['en'])),
        BREACH: dict(YouTwo=entrance),
        BANISH: dict(Push=text[7], ShootFirst=first_shot, SheikSpell=spell,
                     Annihilate=fill(annihilate, width=44, break_long_words=False, break_on_hyphens=False)),
        RESOLVE: dict(StopGames=stop_games, Fools=fools, HeWontGiveUp=persistence, TakeOver=takeover,
                      EndsHere=fill(challenge, width=44, break_long_words=False, break_on_hyphens=False),
                      ItWorked=SEAL_REACTION.get(language, SEAL_REACTION['en']),
                      WeDidIt=text[8], HowLong=text[9], ThankYou=text[10],
                      ShareExperience=text[11], Continue=closed, **{'0001': proceed}),
        RETRY: dict(Retry=text[12], **{'0001': text[13], '0002': text[14]}, HeroHasFallen=text[15],
                    ThankYou=text[10], ShareExperience=text[11], Rewind=rewind, **{'0003': time}),
    }


def reset(event, following):
    from light_temple import set_flag

    # The departure event still owns the player until the next scene loads.
    # Leave the chosen outfit to the normal player scheduler on arrival.
    for flag in reversed((*FLAGS, *EXTRA_TRANSIENT_FLAGS, *WARDROBE_FLAGS)):
        following = set_flag(event, 'Clear' + flag, flag, False, following)
    leave = outfit_state.write_flag(event, 'RefreshOutfitAfterGarden', outfit_state.TRACKING, False, following)
    return check_flag(event, 'WasUsingGardenWardrobe', outfit_state.GARDEN_OUTFIT_LOCK, leave, following)


def check_flag(event, name, flag, yes, no):
    return event.switch(name, 'GameDataActor', 'EventQueryIsGameDataBool',
                        {0: yes, 1: no}, {'GameDataName': flag, 'Index': -1})


def show_zelda(event, name, position, yaw, following):
    show = event.action(name + 'ShowZelda', ZELDA, 'EventTriggerSetModelAlpha', {'Alpha': 1.}, following)
    return event.action(name + 'PlaceZelda', ZELDA, 'EventTriggerWarpToTargetPosAndRot',
                        {'Position': position, 'YAngle': yaw, 'ClothWarpMode': 0}, show)


def resume(event, name, following):
    follow = event.action(name + 'PlayerCamera', 'EventCamera', 'EventChangeTemporarilyToPlayerCamera',
                          {'IsWaitEnd': False, 'EnableControle': False}, following)
    return event.action(name + 'ResetCamera', 'EventCamera', 'EventTriggerSendReserveCameraResetMessageToPlayerCamera',
                        {'CameraResetPolicy': 1, 'CameraResetInterpolateCountScale': 0.}, follow)


def resume_fight(event, layout, following, *, face='FaceTheReturningGanondorf'):
    centered = story.frame_battle_camera(event, following)
    return event.action(face, 'Player_Event', 'EventPlayerTurnAndLook',
                        {'Target': 3, 'ActorName': BOSS, 'InstanceName': '', 'WorldPos': world_point(layout, 'boss'),
                         'OffsetBase': 0, 'PosOffset': [0.] * 3, 'Direction': 0., 'TurnFaceControlType': 0,
                         'IgnoreTargetPosMove': True, 'IsDoNavi': False, 'KeepTalkWait': False, 'SlowTurn': False,
                         'UseNormalTurn': True, 'UpperASCommand': '', 'IsWaitEnd': True}, centered)


def escape_choice(event, fate, what_if, wake, jump):
    from light_temple import set_flag, wait

    navi = 'Npc_Navi'
    story.bind_nearest(event, navi)
    for card in (wake, jump):
        card.data.actor, card.data.actor_action = event.command(navi, 'EventTalk', 'actions')
    go = set_flag(event, 'LetLinkEscape', ESCAPING, True, None)
    go = resume(event, 'Escape', go)
    go = story.ensure_one_heart(event, 'EscapeOneHeart', go)
    go = event.action('RiseFromThePlatform', 'Player_Event', 'EventPlayerStandUp', {'IsWaitEnd': True}, go)
    go = event.action('ReleaseFallenLink', 'Player_Event', 'EventTriggerPlayerRagdollUnpause', {}, go)
    story.after(jump, go)
    story.after(wake, wait(event, 'NaviLooksToTheEdge', 38, jump))
    camera = story.shot(event, 'NaviInTheDark', [-.72, .24, .92], [0., .02, 0.], 0, 42.,
                        story.fade(event, 'ReturnToTheSacredRealm', 'In', wait(event, 'NaviHovers', 40, wake),
                                   length=2), actor=navi)
    camera.data.params.data.update(IsAtVectorReferenceActorPosOnce=False, IsPosVectorReferenceActorPosOnce=False)
    stop = event.action('EndGameOverCueForEscape', 'SoundSystemActor', 'EventTriggerSoundStopBgmWithFade',
                        {'BGMName': story.GAME_OVER_SCORE, 'FadeTime': 1.3}, camera)
    story.after(what_if, stop)
    pond_round.choice(fate, event, {0: what_if}, labels=(1,), name='ChooseLinksFate')
    return fate


def configure_escape(chart):
    from light_temple import set_flag, wait

    chart.events.clear()
    event = EventGraph(chart)
    go = pond_round.change_scene(event, 'FallIntoTheGarden', AREA, START, boot=talk.event_name(ARRIVE), fade_out=False)
    go = story.fade(event, 'LoseSightOfTheRealm', 'Out', go, length=1)
    go = wait(event, 'LetLinkFallFromTheRealm', JUMP_DELAY, go)
    go = set_flag(event, 'FinishEscapingTheRealm', ESCAPING, False, go)
    # The falling action and the scene trigger can request this event together.
    story.finish(chart, event.switch('EscapeStillPending', 'GameDataActor', 'EventQueryIsGameDataBool',
                                    {0: go}, {'GameDataName': ESCAPING, 'Index': -1}))


def world_point(layout, name, up=0.):
    x, z = layout[name + '_xz']
    return [x, layout['floor_y'] + up, z]


def facing(source, target):
    return math.atan2(target[0] - source[0], target[2] - source[2])


def hand_shot(layout):
    from build_row import euler_matrix, local_offset, matmul, matrix_euler

    pos = world_point(layout, 'link')
    yaw = facing(pos, world_point(layout, 'zelda'))
    rotation = [0., yaw, 0.]
    eye = local_offset(pos, rotation, HAND_CAMERA_OFFSET)
    focus = local_offset(pos, rotation, HAND_AIM_OFFSET)
    # Camera-local -X projects to screen right. Use the tilted camera's up axis.
    pitch = math.atan2(eye[1] - focus[1], math.dist(eye[::2], focus[::2]))
    camera = [pitch, facing(eye, focus), 0.]
    mark = local_offset(focus, camera, [-HAND_MARK_SCREEN_RIGHT_M, HAND_MARK_SCREEN_UP_M, 0.])
    face = euler_matrix([0., facing(mark, eye), 0.])
    roll = euler_matrix([0., 0., math.radians(HAND_MARK_ROLL_DEGREES)])
    return eye, focus, mark, matrix_euler(matmul(face, roll))


def facing_shot(event, layout, name, subject, partner, eye, aim, frames, fov, following):
    from build_row import local_offset

    origin = world_point(layout, subject)
    yaw = facing(origin, world_point(layout, partner))
    rotation = [0., yaw, 0.]
    return story.shot(event, name, local_offset(origin, rotation, eye), local_offset(origin, rotation, aim),
                      frames, fov, following)


def group_shot(event, layout, name, subjects, eye_offset, height, frames, fov, following, *, wait_end=True):
    points = [world_point(layout, actor) for actor in subjects]
    center = [sum(values) / len(points) for values in zip(*points, strict=True)]
    eye = [value + offset for value, offset in zip(center, eye_offset, strict=True)]
    aim = [center[0], center[1] + height, center[2]]
    return story.shot(event, name, eye, aim, frames, fov, following, wait_end=wait_end)


def view(event, layout, name, eye, aim, frames, fov, following):
    origin = world_point(layout, 'portal')
    points = [[anchor + offset for anchor, offset in zip(origin, position, strict=True)] for position in (eye, aim)]
    return story.shot(event, name, *points, frames, fov, following)


def named_cards(event, cards):
    story.bind_nearest(event, ZELDA)
    # EVFL reads the displayed name from the stock actor's ActorName table.
    for card in cards:
        card.data.actor, card.data.actor_action = event.command(ZELDA, 'EventTalk', 'actions')


def cast(event, name, actor, key, sound, following):
    return event.action(name, actor, 'EventTriggerEmitXLink', {'ELinkKey': key, 'SLinkKey': sound}, following)


def start_organ(event, name, following, *, cue=ORGAN_CUE):
    story.bind_nearest(event, ORGAN_ACTOR)
    return cast(event, name, ORGAN_ACTOR, '', cue, following)


def stop_sound(event, name, actor, cue, following):
    story.bind_nearest(event, actor)
    return event.action(name, actor, 'EventTriggerXLinkFadeByKey',
                        {'ELinkKey': '', 'SLinkKey': cue, 'IsKill': True}, following)


def stop_organ(event, name, following):
    following = stop_sound(event, name + 'ReturnTrack', ORGAN_ACTOR, RETURN_ORGAN_CUE, following)
    return stop_sound(event, name, ORGAN_ACTOR, ORGAN_CUE, following)


def warp_player(event, name, position, yaw, following):
    return event.action(name, 'Player_Event', 'EventPlayerWarpToTargetPosAndRot',
                        {'Position': position, 'YAngle': yaw, 'EnableInAir': False, 'UseDemoWait': True,
                         'ASCommand': 'EvtWait', 'ClothWarpMode': 0, 'IsWaitEnd': True}, following)


def battle_inventory(event, following, *, restore):
    from light_temple import set_flag

    mode = 'Restore' if restore else 'Record'
    for index, (stock, snapshot) in reversed(tuple(enumerate(AMMO_STOCK.items()))):
        source, destination = (snapshot, stock) if restore else (stock, snapshot)
        following = event.action(f'{mode}Ammo{index}', 'GameDataActor', 'EventTriggerCopyGameDataInt',
                                 {'SrcGameDataName': source, 'DstGameDataName': destination,
                                  'SrcGameDataIndex': -1, 'DstGameDataIndex': -1}, following)
    for slot, (bottle, snapshot) in reversed(tuple(zip('ABCDE', FAIRY_SLOTS.items(), strict=True))):
        if restore:
            fairy = event.action(f'RestoreBottledFairy{slot}', 'GameDataActor', 'EventTriggerSetGameDataEnum',
                                 {'GameDataName': bottle, 'Index': -1, 'Value': 'Fairy'}, following)
            following = event.switch(f'HadFairyInBottle{slot}', 'GameDataActor', 'EventQueryIsGameDataBool',
                                     {0: fairy, 1: following}, {'GameDataName': snapshot, 'Index': -1})
        else:
            yes = set_flag(event, f'RecordFairy{slot}', snapshot, True, following)
            no = set_flag(event, f'RecordNoFairy{slot}', snapshot, False, following)
            following = event.switch(f'CheckBottle{slot}', 'GameDataActor', 'EventQueryIsGameDataEnum',
                                     {0: yes, 1: no}, {'GameDataName': bottle, 'Index': -1, 'Value': 'Fairy'})
    return following


def rewind(event, prompt, *, label=1, fallen=False):
    import mansion_garden

    travel = mansion_garden.enter_garden(event, 'RewindToTheGarden', fade_out=False)
    travel = mansion_garden.reset_progress(event, travel)
    heal = event.action('RestoreHealthForNewJourney', 'Player_Event', 'EventTriggerHealLifeMax', {}, travel)
    if fallen:
        stand = event.action('StandBehindClosingBlack', 'Player_Event', 'EventPlayerStandUp', {'IsWaitEnd': True}, heal)
        heal = event.action('ReleaseRagdollBeforeRewind', 'Player_Event', 'EventTriggerPlayerRagdollUnpause',
                            {}, stand)
        heal = event.action('EndGameOverCueBeforeRewind', 'SoundSystemActor', 'EventTriggerSoundStopBgmWithFade',
                            {'BGMName': story.GAME_OVER_SCORE, 'FadeTime': 1.}, heal)
    else:
        heal = stop_sound(event, 'EndPreludeBeforeRewind', PRELUDE_ACTOR, PRELUDE_CUE, heal)
    end = story.fade(event, 'FadeOutBeforeRewind', 'Out', heal, length=2)
    pond_round.choice(prompt, event, {0: end}, labels=(label,), name='ReturnInTime')


def arm_first_arrow(event):
    from light_temple import set_flag
    import navi_balloon

    aim = set_flag(event, 'AwaitTheFirstLightArrow', AIM_FIRST, True)
    clear = set_flag(event, 'ClearPreviousSealHit', PORTAL_HIT, False, aim)
    return set_flag(event, 'ResetFirstSealHint', navi_balloon.read_flag(navi_balloon.FIX_SEAL), False, clear)


def configure_arrive(chart, layout):
    from light_temple import arrival_descent, keep_screen_black, set_flag, wait

    pond_round.system_speaker(chart)
    question, ruthless, shoot = chart.events
    event = EventGraph(chart)
    named_cards(event, chart.events)
    story.bind_nearest(event, HAND_MARK)
    aim = battle_inventory(event, arm_first_arrow(event), restore=False)
    story.after(shoot, resume(event, 'FirstLightArrow', aim))
    gate = group_shot(event, layout, 'RevealTheStillOpenGate', ('zelda', 'link', 'portal'),
                      [.5, 5.5, 4.4], .75, 75, 64., shoot)
    triforce = view(event, layout, 'GlideDownToTheTriforce', [-2.4, 1.8, 1.65], [0., .14, 0.],
                    60, 43., wait(event, 'HoldOnTheOpenTriforce', 55, gate))
    story.after(ruthless, wait(event, 'RealizeTheGateIsOpen', 110, triforce))
    gasp = cast(event, 'ZeldaGaspsAtLinksHand', ZELDA, '', ZELDA_GASP,
                wait(event, 'LetZeldasReactionLand', 54, ruthless))
    reflect = wait(event, 'ZeldaLooksAtTheMark', 42, gasp)
    hide = event.action('HideTheTriforceMark', HAND_MARK, 'EventTriggerSetModelAlpha', {'Alpha': 0.}, reflect)
    reaction = facing_shot(event, layout, 'ZeldaUnderstands', 'zelda', 'link',
                           [-.7, 1.68, 2.5], [0., 1.43, 0.], 90, 36., hide)
    eye, focus, _, _ = hand_shot(layout)
    hand = story.shot(event, 'ShowTheBackOfLinksHand', eye, focus, 40, 38.,
                      wait(event, 'HoldOnTheBlackTriforceMark', 246, reaction))
    show = event.action('ShowTheDarkTriforceMark', HAND_MARK, 'EventTriggerSetModelAlpha', {'Alpha': 1.}, hand)
    story.after(question, wait(event, 'LinkAnswersWithoutWords', 52, show))
    pos = world_point(layout, 'link')
    yaw = facing(pos, world_point(layout, 'zelda'))
    arrive = group_shot(event, layout, 'ZeldaFindsLink', ('zelda', 'link'), [.35, 3.65, 3.15],
                        1.04, 80, 63., wait(event, 'DustSettlesNearZelda', 58, question))
    arrive = arrival_descent(event, (pos, [0., yaw, 0.]),
                             [pos[0] - 2.3, pos[1] + 3.6, pos[2] + 3.2], arrive, height=GARDEN_FALL_HEIGHT,
                             fall_frames=GARDEN_FALL_FRAMES, fade_length=GARDEN_FADE_LENGTH)
    arrive = event.action('HideTheHandMarkDuringArrival', HAND_MARK, 'EventTriggerSetModelAlpha',
                          {'Alpha': 0.}, arrive)
    # Keep the old arena's barriers and extra deck gone until the map has changed.
    arrive = set_flag(event, 'ClearEscapeFall', ESCAPE_FALLING, False, arrive)
    original = outfit_state.adult_torso(event, 'LinkAtTheStartOfTheFight', outfit_state.OUTFITS, arrive)
    outfit = check_flag(event, 'WasAlreadyPlayingAsSheik', outfit_state.ACTIVE, original, arrive)
    wardrobe = set_flag(event, 'LetTheGardenDirectOutfits', outfit_state.GARDEN_OUTFIT_LOCK, True, outfit)
    story.finish(chart, keep_screen_black(event, wardrobe))


def configure_recovery(chart):
    import mansion_garden

    chart.events.clear()
    event = EventGraph(chart)
    fallback = mansion_garden.enter_garden(event, 'RecoverAnInterruptedFinaleSave')
    story.finish(chart, stop_organ(event, 'StopOrganBeforeGardenRecovery',
                                   mansion_garden.clear_visit(event, fallback)))


def clear_combat(event, following):
    from light_temple import set_flag
    from light_temple_phantom import WOUND_COUNT, HIT_STREAK
    from light_temple_realm import TELEPORT_DUE, PURSUING

    for flag in (WOUNDED, PORTAL_HIT, TELEPORT_DUE, PURSUING):
        following = set_flag(event, 'ResetCombat' + flag, flag, False, following)
    for name, counter in (('Wounds', WOUND_COUNT), ('HitStreak', HIT_STREAK)):
        following = event.action('ResetGarden' + name, 'GameDataActor', 'EventTriggerSetGameDataInt',
                                 {'GameDataName': counter, 'Index': -1, 'Value': 0}, following)
    return following


def drop_low_supplies(graph, boss_position):
    def stock(key):
        return graph.native('NpcCommon.event.root', 'QueryGetNonStructGameDataInt',
                            GameDataFullName=key, GameDataIndex=-1)

    def less(value, limit):
        return graph.native('AmosMoveToTarget.actionseq.root', 'QueryMathLessS32', S32=value, S32Base=limit)

    position = graph.look_at(boss_position, (0., .75, 0.))
    drops = []
    for table in DROP_TABLES:
        select = graph.native(DROP_OVERRIDE_AI, 'ExecuteBlackboardSetString', String=table)
        drop = graph.native(DROP_ACTION, 'OneShotDropDropUseAI', IsSetDropPos=True, DropPos=position)
        drops.append(graph.sequence(select, drop))
    magic = stock('PlayerStatus.MP')
    maximum = stock('PlayerStatus.MPMax')
    twice = graph.native('Skulltula_InterruptGuardAttack.module', 'QueryMathAddS32', InputA=magic, InputB=magic)
    four_times = graph.native('Skulltula_InterruptGuardAttack.module', 'QueryMathAddS32', InputA=twice, InputB=twice)
    arrows = stock('PouchData.Item_Arrow_Normal.StockNum')
    restock_arrows = graph.select(less(arrows, 5), drops[1], graph.dummy(), hold=True)
    return graph.select(less(four_times, maximum), drops[0], restock_arrows, hold=True)


def configure_breach(chart, layout):
    from light_temple import DARK_MAGIC_BURST, DARK_WITNESS_MAGIC, set_flag, wait
    import light_temple_phantom as phantom

    entrance, = chart.events
    talk.name_dialogue(chart, story.GANONDORF)
    event = EventGraph(chart)
    story.bind_nearest(event, HEDGE_WAVE)
    story.bind_nearest(event, DARK_WITNESS_MAGIC)
    fight = resume_fight(event, layout, set_flag(event, 'BeginGardenBattle', BATTLING, True),
                         face='FaceGanondorfAtTheStart')
    return_camera = view(event, layout, 'DarknessRevealsTheGardenArena', [-6.2, 2.8, 2.8], [-1., .8, .55],
                         65, 60., fight)
    shake = event.action('HedgeShockwaveShake', 'EventCamera', 'EventTriggerRequestCameraShake',
                         {'ApplyType': 0, 'LoopEndCount': 1, 'Pattern': 0, 'IsRumbleController': True,
                          'Power': 1.45}, wait(event, 'AfterTheShockwave', 75, return_camera))
    erase = set_flag(event, 'RemoveTheHedgesAndTheirCollision', BREACHED, True, shake)
    wave = cast(event, 'BlastThroughTheGardenHedges', HEDGE_WAVE, phantom.IMPACT_EFFECT, story.MAGIC_BLAST, erase)
    origin = world_point(layout, 'portal', .6)
    for index, (dx, dz) in reversed(tuple(enumerate(((-2., 0.), (-5., -4.), (-5., 4.), (-9., 0.))))):
        pulse = cast(event, f'ShockwaveFront{index}', DARK_WITNESS_MAGIC, DARK_MAGIC_BURST, '',
                     wait(event, f'ShockwaveCrossesGarden{index}', 4, wave))
        wave = event.action(f'MoveShockwaveFront{index}', DARK_WITNESS_MAGIC, 'EventTriggerWarpToTargetPosAndRot',
                            {'Position': [origin[0] + dx, origin[1], origin[2] + dz],
                             'YAngle': 0., 'ClothWarpMode': 0}, pulse)
    charge = cast(event, 'GanondorfBreaksTheGate', HEDGE_WAVE, phantom.CHARGE_EFFECT, '',
                  wait(event, 'HoldBeforeTheGardenShockwave', 38, wave))
    story.after(entrance, charge)
    charge = wait(event, 'SeeGanondorfStepThrough', 28, entrance)
    charge = start_organ(event, 'StartOrganAtGanondorfsEntrance', charge)
    charge = cast(event, 'HearGanondorfsEntranceBlast', HEDGE_WAVE, '', story.MAGIC_BLAST, charge)
    charge = set_flag(event, 'GanondorfEmergesFromThePortal', BOSS_PRESENT, True, charge)
    camera = group_shot(event, layout, 'TheArrowTearsOpenTheGate', ('boss', 'portal'),
                        [-2.6, 4.4, 4.45], .92, 0, 53., charge)
    story.finish(chart, set_flag(event, 'FirstLightArrowSpent', AIM_FIRST, False,
                                 clear_combat(event, story.stop_battle_music(event, 'ClearSacredRealmBattleMusic', camera))))


def configure_banish(chart, layout):
    from light_temple import set_flag, wait
    import light_temple_phantom as phantom

    pond_round.system_speaker(chart)
    push, shoot_first, sheik_spell, annihilate = chart.events
    talk.name_dialogue(chart, SHEIK_SPEAKER, cards=(sheik_spell, annihilate))
    event = EventGraph(chart)
    named_cards(event, (push, shoot_first))
    story.bind_nearest(event, BOSS)
    story.bind_nearest(event, HEDGE_WAVE)
    aim = set_flag(event, 'OpenSealWindow', AIM_SEAL, True, None)
    aim = set_flag(event, 'ClearPreviousSealHit', PORTAL_HIT, False, aim)
    aim = resume(event, 'AimAtTheOpenGate', aim)
    story.after(shoot_first, aim)
    ready = story.player_animation(event, 'SheikLowersHerHands', 'EvtWait', aim)
    story.after(sheik_spell, annihilate)
    story.after(annihilate, set_flag(event, 'RememberSheiksSpell', SHEIK_SPELL_SHOWN, True, ready))
    spell = check_flag(event, 'HasSheikSpokenTheSpell', SHEIK_SPELL_SHOWN, ready, sheik_spell)
    reveal = check_flag(event, 'IsSheikClosingTheSeal', FIRST_SEAL_FAILED, spell, shoot_first)
    portal = world_point(layout, 'portal', .35)
    link = world_point(layout, 'link')
    turn = math.degrees(facing(link, portal))
    aim_shot = view(event, layout, 'FrameZeldasMagicAtTheSeal', [-2.4, 1.7, 1.8], [0., .14, 0.], 53, 51., reveal)
    remove = set_flag(event, 'GanondorfDisappearsIntoTheGate', BOSS_PRESENT, False,
                      set_flag(event, 'CompleteZeldasPush', WOUNDED, False, aim_shot))
    vanish = wait(event, 'LetTheSealPullHimIn', 38, remove)
    move = cast(event, 'DarkMagicCollapsesAroundGanondorf', BOSS, phantom.IMPACT_EFFECT, '',
                story.magic_sound(event, 'PlayGanondorfBanishmentSound', vanish))
    origin = world_point(layout, 'boss', .03)
    for step in range(12, -1, -1):
        t = step / 12.
        eased = t * t * (3. - 2. * t)
        position = [a + (b - a) * eased for a, b in zip(origin, portal, strict=True)]
        position[1] += .62 * math.sin(math.pi * t)
        move = event.action(f'PushGanondorfThroughTheGate{step:02}', BOSS, 'EventTriggerWarpToTargetPosAndRot',
                            {'Position': position, 'YAngle': -90., 'ClothWarpMode': 0},
                            wait(event, f'HoldPortalPushFrame{step:02}', 3, move))
    move = cast(event, 'MagicGathersAroundGanondorf', BOSS, phantom.DARK_ENERGY_EFFECT, '', move)
    sheik = group_shot(event, layout, 'SheiksMagicDrawsGanondorfIntoTheSeal', ('link', 'boss', 'portal'),
                       [-4., 2.8, 6.5], .95, 0, 60., wait(event, 'SheiksMagicTakesHold', 44, move))
    sheik = story.player_animation(event, 'SheikRaisesBothHands', 'DemoGetLoop', sheik, hold=True)
    sheik = warp_player(event, 'SheikFacesTheSeal', link, turn, sheik)
    drag = group_shot(event, layout, 'ZeldasPushAcrossTheGarden', ('zelda', 'boss', 'portal'),
                      [-1., 2.8, 8.], .95, 54, 58., wait(event, 'GiveTheSpellTimeToTakeHold', 45, move),
                      wait_end=False)
    drag = event.action('ZeldaCastsFromTheGarden', ZELDA, 'EventTriggerPlayAS',
                        {'ASName': 'Act_Magic_St', 'SlotIdx': 0, 'IsIgnoreSame': False}, drag)
    zelda = world_point(layout, 'zelda', ZELDA_FOOT_CLEARANCE)
    drag = event.action('TurnZeldaTowardTheGate', ZELDA, 'EventTriggerWarpToTargetPosAndRot',
                        {'Position': zelda, 'YAngle': math.degrees(facing(zelda, portal)), 'ClothWarpMode': 0}, drag)
    story.after(push, warp_player(event, 'SetLinkAtThePortalShootingLine', link, turn, drag))
    first = facing_shot(event, layout, 'CutToZeldaMakingHerChoice', 'zelda', 'link',
                        [-.85, 1.72, 2.45], [0., 1.43, 0.], 0, 38.,
                        wait(event, 'ZeldaDrawsBreath', 43, push))
    caster = check_flag(event, 'WhoIsCastingAtTheSeal', FIRST_SEAL_FAILED, sheik, first)
    story.finish(chart, set_flag(event, 'PauseBattleForTheSeal', BATTLING, False, caster))


def configure_resolve(chart, layout):
    import community_hall
    from light_temple import set_flag, wait
    import light_temple_phantom as phantom
    import mansion_garden as garden

    pond_round.system_speaker(chart)
    stop_games, fools, persistence, takeover, challenge, worked, relief, doubt, thanks, share, prompt = chart.events
    talk.name_dialogue(chart, story.GANONDORF, cards=(stop_games, fools))
    talk.name_dialogue(chart, SHEIK_SPEAKER, cards=(challenge,))
    event = EventGraph(chart)
    named_cards(event, (persistence, takeover, worked, relief, doubt))
    story.bind_nearest(event, HEDGE_WAVE)
    travel = pond_round.change_scene(event, 'ContinueInTheGarden', garden.epilogue.AREA, garden.ARRIVAL,
                                     boot=talk.event_name(community_hall.ARRIVE_EVENT), fade_out=False)
    finished = set_flag(event, 'ClearSealReplay', garden.epilogue.REPLAY_PENDING, False,
                        garden.clear_visit(event, travel))
    remember = set_flag(event, 'KeepTheGardenSealed', garden.epilogue.COMPLETE, True, finished)
    finish = stop_sound(event, 'EndPreludeBeforeContinuing', PRELUDE_ACTOR, PRELUDE_CUE, remember)
    finish = story.fade(event, 'FadeOutBeforeContinuing', 'Out', finish, length=2)
    pond_round.choice(prompt, event, {0: finish}, labels=(1,), name='ContinueAfterTheSeal')
    story.after(thanks, share)
    story.after(share, wait(event, 'RestOnTheDarkTriforceAfterThanks', 150, prompt))
    prelude = cast(event, 'PlaySheiksPreludeOfLight', PRELUDE_ACTOR, '', PRELUDE_CUE, thanks)
    look = view(event, layout, 'DriftDownToTheBlackTriforce', [-1.52, 2.6, 1.5], [.03, .06, -.07],
                170, 44., wait(event, 'HoldTheSealedGateInSilence', 250, prelude))
    walk = walk_away(event, layout, look)
    quiet = facing_shot(event, layout, 'NoAnswerFromLink', 'link', 'zelda',
                        [.48, 1.64, 2.0], [0., 1.46, 0.], 45, 35.,
                        wait(event, 'LetLinksSilenceAnswer', 90, walk))
    story.after(doubt, quiet)
    question = facing_shot(event, layout, 'EaseCloserAsZeldaLooksBack', 'zelda', 'link',
                           [-.66, 1.67, 2.45], [0., 1.46, 0.], 80, 38., doubt)
    story.after(relief, wait(event, 'SilenceBeforeZeldasQuestion', 225, question))
    story.after(worked, wait(event, 'LetZeldaTakeItIn', 75, relief))
    survivors = group_shot(event, layout, 'HoldOnBothSurvivors', ('zelda', 'link'),
                           [.35, 2.0, 5.45], 1.1, 85, 54.,
                           wait(event, 'ZeldaCatchesHerBreath', 105, worked))
    survivors = event.action('ZeldaRelaxesHerCastingStance', ZELDA, 'EventTriggerPlayAS',
                             {'ASName': 'Act_Magic_Ed', 'SlotIdx': 0, 'IsIgnoreSame': False}, survivors)
    link, zelda = world_point(layout, 'link'), world_point(layout, 'zelda', ZELDA_FOOT_CLEARANCE)
    settle = wait(event, 'LetTheBlackSealSettle', 280, survivors)
    settle = show_zelda(event, 'Ending', zelda, math.degrees(facing(zelda, link)), settle)
    settle = warp_player(event, 'FrameLinkAfterTheSealCloses', link, math.degrees(facing(link, zelda)), settle)
    settle = set_flag(event, 'FinishTheBattleAsLink', outfit_state.ACTIVE, False, settle)
    settle = outfit_state.adult_torso(event, 'RestoreLinkForTheEnding', outfit_state.OUTFITS, settle)
    extinguish = view(event, layout, 'TheLightFoldsIntoTheGate', [-2.5, 1.7, 2.4], [0., .12, 0.],
                      0, 48., settle)
    sealed = set_flag(event, 'TurnTheTriforceBlack', SEALED, True,
                      stop_organ(event, 'StopOrganAsTheSealTurnsBlack', extinguish))
    sealed = cast(event, 'InvertTheLightArrow', HEDGE_WAVE, phantom.RELEASE_EFFECT, '',
                  story.magic_sound(event, 'PlaySealClosingSound', sealed))
    fight = clear_combat(event, resume_fight(event, layout,
                         set_flag(event, 'GanondorfReturnsToBattle', BATTLING, True)))
    story.after(challenge, fight)
    reveal = wait(event, 'HoldOnSheikAfterTheFlash', 48, challenge)
    reveal = set_flag(event, 'RememberTheFirstSealFailed', FIRST_SEAL_FAILED, True, reveal)
    lead_in = 24
    end_flash = set_flag(event, 'EndTheHandoffFlash', HANDOFF_FLASH, False, reveal)
    lit = wait(event, 'HoldTheLightAfterTheSwap', HANDOFF_FLASH_FRAMES - lead_in, end_flash)
    portal_turn = math.degrees(facing(zelda, world_point(layout, 'portal')))
    handoff = warp_player(event, 'SheikStepsIntoZeldasPlace', zelda, portal_turn, lit)
    parked = world_point(layout, 'zelda', -4.)
    handoff = event.action('MoveHiddenZeldaOutOfPlay', ZELDA, 'EventTriggerWarpToTargetPosAndRot',
                           {'Position': parked, 'YAngle': portal_turn, 'ClothWarpMode': 0}, handoff)
    handoff = event.action('HideZeldaDuringTheFlash', ZELDA, 'EventTriggerSetModelAlpha', {'Alpha': 0.}, handoff)
    handoff = set_flag(event, 'FlashAtZeldasFeet', HANDOFF_FLASH, True,
                       wait(event, 'LetTheFlashFillTheShot', lead_in, handoff))
    outfit = outfit_state.adult_torso(event, 'DressSheikBehindTheCamera', outfit_state.OUTFITS.values(), handoff)
    story.after(takeover, outfit_state.remember_adult_tunic(event, 'RememberLinksBattleTunic', outfit))
    story.after(persistence, takeover)
    gasp = cast(event, 'ZeldaGaspsAsGanondorfEscapes', ZELDA, '', ZELDA_GASP,
                wait(event, 'HoldOnZeldaBeforeSheSpeaks', 24, persistence))
    shot = facing_shot(event, layout, 'CutToZeldaBeforeTheHandoff', 'zelda', 'portal',
                       [-.85, 1.68, 2.35], [0., 1.33, 0.], 0, 40., gasp)
    story.after(stop_games, wait(event, 'HoldOnGanondorfAfterHisTaunt', 24, shot))
    story.after(fools, fight)
    first_return = wait(event, 'FirstSilhouetteInTheGate', 54, stop_games)
    later_return = wait(event, 'AnotherSilhouetteInTheGate', 38, fools)
    organ_change = start_organ(event, 'StartFourthOrganTrack', first_return, cue=RETURN_ORGAN_CUE)
    organ_change = stop_sound(event, 'StopThirdOrganTrack', ORGAN_ACTOR, ORGAN_CUE, organ_change)
    taunt = event.switch('ChooseGanondorfsReturnTaunt', 'GameDataActor', 'EventQueryIsGameDataBool',
                         {0: later_return, 1: organ_change}, {'GameDataName': FIRST_SEAL_FAILED, 'Index': -1})
    fail = view(event, layout, 'TheOpenGateStirsAgain', [-3.0, 1.45, 2.85], [0., .6, 0.], 0, 51.,
                cast(event, 'HearGanondorfReturn', HEDGE_WAVE, phantom.CHARGE_EFFECT, phantom.MAGIC_VOICE,
                     set_flag(event, 'GanondorfEmergesAgain', BOSS_PRESENT, True, taunt)))
    choose = event.switch('DidTheLightArrowReachThePortal', 'GameDataActor', 'EventQueryIsGameDataBool',
                          {0: sealed, 1: fail}, {'GameDataName': PORTAL_HIT, 'Index': -1})
    choose = event.switch('CanSheikInvertTheLightArrow', 'GameDataActor', 'EventQueryIsGameDataBool',
                          {0: choose, 1: fail}, {'GameDataName': FIRST_SEAL_FAILED, 'Index': -1})
    story.finish(chart, set_flag(event, 'CloseTheSealWindow', AIM_SEAL, False, choose))


def configure_retry(chart, layout):
    from light_temple import set_flag, wait
    from light_temple_echo import set_flags

    pond_round.system_speaker(chart)
    prompt, fallen, thanks, share, travel = chart.events
    event = EventGraph(chart)
    rewind(event, travel, label=3, fallen=True)
    story.after(fallen, wait(event, 'HoldFallenHeroCard', 180, thanks))
    story.after(thanks, share)
    story.after(share, wait(event, 'HoldBeforeReturningInTime', 180, travel))
    accept = story.fade(event, 'LetTheGardenFallIntoDarkness', 'Out', wait(event, 'QuietAfterTheFall', 75, fallen),
                        length=3)
    again = story.fade(event, 'ReturnForAnotherStand', 'In', resume(event, 'Retry', arm_first_arrow(event)), length=1)
    link, portal = world_point(layout, 'link'), world_point(layout, 'portal')
    zelda = world_point(layout, 'zelda', ZELDA_FOOT_CLEARANCE)
    story.bind_nearest(event, ZELDA)
    again = event.action('ZeldaWaitsForTheFirstShotAgain', ZELDA, 'EventTriggerPlayAS',
                         {'ASName': 'Wait', 'SlotIdx': 0, 'IsIgnoreSame': False}, again)
    again = show_zelda(event, 'Restart', zelda, math.degrees(facing(zelda, link)), again)
    again = warp_player(event, 'RestartAtTheGardenDuelLine', link, math.degrees(facing(link, portal)), again)
    again = event.action('RestoreFullMagicForTheRetry', 'GameDataActor', 'EventTriggerCopyGameDataInt',
                         {'SrcGameDataName': 'PlayerStatus.MPMax', 'DstGameDataName': 'PlayerStatus.MP',
                          'SrcGameDataIndex': -1, 'DstGameDataIndex': -1}, again)
    again = battle_inventory(event, again, restore=True)
    again = event.action('StandForTheRematch', 'Player_Event', 'EventPlayerStandUp', {'IsWaitEnd': True}, again)
    again = event.action('ReleaseRetryRagdoll', 'Player_Event', 'EventTriggerPlayerRagdollUnpause', {}, again)
    again = event.action('SetRetryHealthToTenHearts', 'Player_Event', 'EventTriggerHealLife',
                         {'Value': RETRY_LIFE}, again)
    again = set_flags(event, 'ResetGardenOpening', ((flag, False) for flag in
                      (AIM_FIRST, AIM_SEAL, BREACHED, FIRST_SEAL_FAILED, SEALED,
                       HANDOFF_FLASH, SHEIK_SPELL_SHOWN)), clear_combat(event, again))
    original = outfit_state.adult_torso(event, 'RestoreLinkForTheRetry', outfit_state.OUTFITS, again)
    again = check_flag(event, 'DidSheikTakeOverBeforeDefeat', FIRST_SEAL_FAILED, original, again)
    again = event.action('EndGameOverCueBeforeRestart', 'SoundSystemActor', 'EventTriggerSoundStopBgmWithFade',
                         {'BGMName': story.GAME_OVER_SCORE, 'FadeTime': .7}, again)
    again = story.fade(event, 'CutToARestart', 'Out', again, length=1)
    pond_round.choice(prompt, event, {0: again, 1: accept}, name='ChooseWhetherToTryAgain')
    prompt.data.params.data['ChoiceCancelNo'] = -1
    cue = event.action('PlayGameOverCueForRetry', 'SoundSystemActor', 'EventTriggerStartBgmSimple',
                       {'BGMName': story.GAME_OVER_SCORE, 'CommandLife': 2, 'IsReleaseDucking': True}, prompt)
    body = story.shot(event, 'GardenDefeatFromLowBesideLink', [-2.2, 1.03, 1.5], [0., .24, 0.],
                      0, 43., wait(event, 'LetLinkReachTheGround', 84, cue), actor='Player_Event')
    fall = event.action('LinkFallsInTheGarden', 'Player_Event', 'EventPlayerImmediateRagdollDown',
                        {'IsWaitEnd': False}, body)
    end = set_flag(event, 'ClearGanondorfForTheRetry', BOSS_PRESENT, False,
                   stop_organ(event, 'StopOrganForGardenDefeat', fall))
    end = set_flag(event, 'EndTheFailedGardenRound', BATTLING, False, end)
    # This map has a custom game-over event. If it is reached with a
    # fairy still bottled, spend just that bottle and resume the same round.
    revive = event.action('StandAfterBottledFairy', 'Player_Event', 'EventPlayerStandUp',
                          {'IsWaitEnd': True}, resume(event, 'BottledFairy', None))
    revive = event.action('ReleaseBottledFairyRagdoll', 'Player_Event', 'EventTriggerPlayerRagdollUnpause',
                          {}, revive)
    revive = event.action('HealFromBottledFairy', 'Player_Event', 'EventTriggerHealLife',
                          {'Value': BOTTLED_FAIRY_LIFE}, revive)
    revive = cast(event, 'PlayBottledFairyHealing', 'Player_Event', 'Healing_HP_Full', 'Healing_HP_Full', revive)
    revive = event.action('ProtectLinkAfterBottledFairy', 'Player_Event',
                          'EventTriggerPlayerSetInvincibleAfterRevivalFairy', {}, revive)
    for slot, bottle in reversed(tuple(zip('ABCDE', FAIRY_SLOTS, strict=True))):
        consume = event.action('UseBottledFairy' + slot, 'GameDataActor', 'EventTriggerSetGameDataEnum',
                               {'GameDataName': bottle, 'Index': -1, 'Value': 'Empty'}, revive)
        end = event.switch('CanReviveFromBottle' + slot, 'GameDataActor', 'EventQueryIsGameDataEnum',
                           {0: consume, 1: end}, {'GameDataName': bottle, 'Index': -1, 'Value': 'Fairy'})
    story.finish(chart, set_flag(event, 'ClearNativeGameOverTrigger', 'IsGameOverTrig', False, end))


def configure_zelda_hint(chart):
    hint, = chart.events
    # Use the same named dialogue action as the Temple of Light Zelda guides.
    talk.name_dialogue(chart, ZELDA_SOURCE)
    event = EventGraph(chart)
    ready = event.switch('IsTheFirstLightArrowPending', 'GameDataActor', 'EventQueryIsGameDataBool',
                         {0: hint}, {'GameDataName': AIM_FIRST, 'Index': -1})
    story.finish(chart, ready)


def compile_events(destination, layout):
    import pond_playarea

    definitions = {
        ESCAPE: (('Unused',), configure_escape),
        ARRIVE: (('WhatHappened', 'Ruthless', 'LightArrow'), partial(configure_arrive, layout=layout)),
        BREACH: (('YouTwo',), partial(configure_breach, layout=layout)),
        BANISH: (('Push', 'ShootFirst', 'SheikSpell', 'Annihilate'), partial(configure_banish, layout=layout)),
        RESOLVE: (('StopGames', 'Fools', 'HeWontGiveUp', 'TakeOver', 'EndsHere',
                   'ItWorked', 'WeDidIt', 'HowLong', 'ThankYou', 'ShareExperience', 'Continue'),
                  partial(configure_resolve, layout=layout)),
        RETRY: (('Retry', 'HeroHasFallen', 'ThankYou', 'ShareExperience', 'Rewind'),
                partial(configure_retry, layout=layout)),
        RECOVER: (('Unused',), configure_recovery),
    }
    for flow, (labels, configure) in definitions.items():
        talk.compile_assets(flow, destination, talk.message_file(flow), labels, configure=configure)
    pond_playarea.compile_door(ZELDA_HINT, destination, ('SealHint',), configure_zelda_hint)


def walk_away(event, layout, following):
    from light_temple import wait

    zelda = world_point(layout, 'zelda')
    link = world_point(layout, 'link')
    walk = {'MoveSpeed': 1.2, 'DecSpeedDistance': .35, 'IsSheathed': True, 'ApplySlowMove': True,
            'IsContinueMoveAnimeAfterFinish': False, 'IsWaitEnd': True}
    leave = event.action('LinkWalksBesideZelda', 'Player_Event', 'EventPlayerMove',
                         dict(walk, WorldPos=[-13.5, link[1], -83.55]), following)
    leave = event.action('ZeldaWalksBesideLink', ZELDA, 'EventAIScheduleMoveToPos',
                         {'Pos': [-14., zelda[1], -82.09], 'Rot': [0., -90., 0.],
                          'DesiredGear': 1, 'ASName': '', 'IsAlignPos': False, 'IsTurnToRot': False,
                          'IsWaitEnd': False}, leave)
    join = event.action('LinkRunsOverToZelda', 'Player_Event', 'EventPlayerMove',
                        dict(walk, MoveSpeed=3.5, ApplySlowMove=False,
                             WorldPos=[zelda[0] + .8, link[1], -83.55]),
                        wait(event, 'TheyCollectThemselves', 44, leave))
    return group_shot(event, layout, 'LinkCrossesToZelda', ('zelda', 'link'),
                      [-2.55, 2.0, 6.], 1.1, 62, 58., join)


class MapLogic:
    """Private placement controllers, event requests and elapsed-frame gates."""

    def __init__(self, romfs, path):
        from ainb import AINB
        from forest_temple_warp import ENTRANCE_LOGIC
        from light_temple_puzzle import FOREST_SWITCH, SPIRIT_RELAY, SPIRIT_WALL

        def read(source):
            return AINB.from_binary((romfs / source).read_bytes()).as_dict()

        self.graph = read(SPIRIT_RELAY)
        donors = self.graph['Nodes'] + read(SPIRIT_WALL)['Nodes'] + read(FOREST_SWITCH)['Nodes']
        for source in (ENTRANCE_LOGIC, SEAL_LOGIC, 'Logic/Common_FrameTimer.module.ainb'):
            donors += read(source)['Nodes']
        self.templates = {node['Name']: node for node in reversed(donors)}
        self.graph.update(Filename=Path(path).stem, Nodes=[], Modules=[], Blackboard={'F32': []})

    def node(self, template, binding=None):
        from fortress_visit import add_node

        node = add_node(self.graph, self.templates[template])
        node.update(Queries=[], Plugs={})
        for slot in node['Parameters']['Inputs'].get('Bool', ()):
            if 'Node Index' in slot:
                slot.update({'Node Index': -1, 'Output Index': 0, 'Flags': ['Uses Default']})
        if binding:
            next(field for field in node['Properties']['String']
                 if field['Name'] == 'InstanceName')['Default Value'] = binding
        return node

    @staticmethod
    def output(node, name):
        i, field = next((i, p) for i, p in enumerate(node['Parameters']['Outputs']['Bool']) if p['Name'] == name)
        field['Is Output'] = True
        return node['Node Index'], i

    def flag(self, name):
        node = self.node('HoldGameDataGetBoolSimple')
        node['Parameters']['Inputs']['Int'][0]['Default Value'] = -1
        node['Parameters']['Inputs']['String'][0]['Default Value'] = name
        return self.output(node, 'Bool')

    def gate(self, *conditions, either=False):
        node = self.node('OperateOR' if either else 'OperateAND')
        pin = node['Parameters']['Inputs']['Bool'][0]
        pin['Sources'] = [{'Node Index': index, 'Output Index': port, 'Flags': []} for index, port in conditions]
        for key in ('Node Index', 'Output Index', 'Flags'):
            pin.pop(key, None)
        node['Queries'] = list(dict.fromkeys(index for index, _ in conditions))
        node['Plugs']['Generic'] = [{'Node Index': conditions[0][0], 'Name': 'BoolMulti'}]
        return self.output(node, 'True'), self.output(node, 'False')

    def delay(self, condition, frames):
        from fortress_visit import bind_bool

        node = self.node('HoldGeneralDelayBool')
        node['Parameters']['Inputs']['Float'][0]['Default Value'] = float(frames)
        bind_bool(node, 'Bool', condition)
        return self.output(node, 'Bool')

    def controller(self, name, create, delete, *, template='ActorLogicSimpleActor', respawn=False):
        from fortress_visit import bind_bool

        node = self.node(template, name)
        bind_bool(node, 'Logic_Create', create)
        bind_bool(node, 'Logic_Delete', delete)
        if respawn:
            pulse = self.node('OperateANDPulse')
            bind_bool(pulse, 'BoolMulti', create)
            bind_bool(node, 'RespawnTrigger', self.output(pulse, 'True'))
        return node

    def request(self, flow, condition):
        from fortress_visit import bind_bool

        node = self.node('ActorLogicEventRequestActor', story.request_actor(flow))
        bind_bool(node, 'EventRequestTrigger', condition)

    def write(self, path):
        from ainb import AINB

        binary = AINB.from_dict(self.graph).to_binary()
        if AINB.from_binary(binary).to_binary() != binary:
            raise ValueError(f'Logic failed round trip: {path.name}')
        path.write_bytes(binary)


def compile_map(romfs, destination, hedge_count):
    import navi_balloon

    logic = MapLogic(romfs, MODULE)
    first, battle, breach, wounded, sealing, hit, sealed, inversion = map(
        logic.flag, (AIM_FIRST, BATTLING, BREACHED, WOUNDED, AIM_SEAL, PORTAL_HIT, SEALED, FIRST_SEAL_FAILED))
    aim, closed = logic.gate(first, sealing, either=True)
    for binding, enabled in ((TARGET, first), (SECOND_TARGET, sealing)):
        _, inactive = logic.gate(enabled, enabled)
        logic.controller(binding, enabled, inactive, template='ActorLogicInsideGanonCastleCore', respawn=True)
    _, first_shot_inactive = logic.gate(first, first)
    logic.controller(ZELDA_HINT, first, first_shot_inactive, respawn=True)
    boss = logic.flag(BOSS_PRESENT)
    _, peace = logic.gate(boss, boss)
    logic.controller(BOSS, boss, peace)
    _, hedges = logic.gate(breach, breach)
    for i in range(hedge_count):
        logic.controller(f'Hedge{i}', hedges, breach, respawn=True)
    _, open_ = logic.gate(sealed, sealed)
    logic.controller(PORTAL, open_, sealed)
    for beam in BEAMS:
        logic.controller(beam, open_, sealed)
    logic.controller(SEALED_PORTAL, sealed, open_)
    link_visible, link_hidden = logic.gate(inversion, open_)
    logic.controller(STANDING_LINK, link_visible, link_hidden)
    flash = logic.flag(HANDOFF_FLASH)
    _, no_flash = logic.gate(flash, flash)
    logic.controller(HANDOFF_EFFECT, flash, no_flash)
    logic.controller(ZELDA_MAGIC, aim, closed)
    logic.request(BREACH, logic.gate(first, hit)[0])
    logic.request(BANISH, logic.gate(battle, wounded)[0])
    # The scripted first escape requires a shot. Only Sheik's attempts run against the clock.
    timed = logic.gate(sealing, inversion)[0]
    finish, _ = logic.gate(hit, logic.delay(timed, SEAL_WINDOW), either=True)
    logic.request(RESOLVE, logic.gate(sealing, finish)[0])
    played = logic.flag(navi_balloon.read_flag(navi_balloon.FIX_SEAL))
    unread = logic.gate(played, played)[1]
    prompt, _ = logic.gate(logic.delay(first, 8), first, unread)
    navi_balloon.logic_request(logic.graph, romfs, navi_balloon.FIX_SEAL, prompt)
    logic.write(destination / Path(MODULE).name)
    compile_supplies(romfs, destination)


def compile_supplies(romfs, destination):
    from fortress_visit import bind_bool

    logic = MapLogic(romfs, SUPPLY_MODULE)
    sealed = logic.flag(SEALED)
    _, open_ = logic.gate(sealed, sealed)
    for name in SUPPLY_BUSHES:
        bush = logic.controller(name, open_, sealed)
        alive = logic.output(bush, 'Logic_Alive')
        # The Deku Tree starts the timer while the actor is absent. Dead
        # signals the cut itself and does not hold through the wait.
        _, absent = logic.gate(alive, alive)
        elapsed = logic.delay(absent, SUPPLY_REGROWTH_FRAMES)
        ready, _ = logic.gate(open_, elapsed)
        bind_bool(bush, 'RespawnTrigger', ready)
    logic.write(destination / Path(SUPPLY_MODULE).name)


def write_actor(name, source, files, actor, binary, maps, tables, resource, api, *, stock_path=None):
    """Give a private actor its own root without altering the donor pack."""
    path = f'Pack/Actor/{name}.pack.zs'
    actor_path = api.fmt.actor_path(name)
    ai_info = f'AI/AIInfo/{name}.engine__actor__AIInfo.bgyml'
    root = f'AI/{name}.root.ainb'
    if binary is not None:
        actor['Components']['AIInfoRef'] = '?' + ai_info
        files = files | {ai_info: api.byml.dumps({'RootAIRef': f'Work/AI/Root/{name}.root.ain'}), root: binary}
    files = files | {actor_path: api.byml.dumps(actor)}
    for entry in (actor_path, ai_info, root):
        if entry in files:
            resource.need(entry, len(files[entry]) + 8192)
    maps[path] = api.zsmod.sarc_pack(files)
    resource.need(path, max(len(maps[path]), resource.get(stock_path or f'Pack/Actor/{source}.pack.zs')) + 65536)
    for table in tables.values():
        donor, = [row for row in table if row['__RowId'] == source]
        table.append(dict(donor, __RowId=name))
    return path


def prepare_arrow_target(maps, tables, resource, raw, api, common):
    from encounters import clone_pack
    from light_temple_echo import actor_graph

    # A defeated native core leaves a life-zero output on its map binding.
    # Read and consume new damage on the live target instead.
    graph = actor_graph(TARGET, common)
    life = graph.native('DungeonBossCommon.action.interruptchancetime.module', 'QueryActorLife')
    struck = graph.native('AmosMoveToTarget.actionseq.root', 'QueryMathLessS32', S32=(life, 1), S32Base=(life, 0))
    heal = graph.native('Player.event.root', 'OneShotLifeSetOwnLife', SetType=1)  # Stock heal-to-max.
    register = graph.sequence(heal, graph.write(PORTAL_HIT, True))
    watch = graph.select(struck, register, graph.dummy(), hold=True)
    monitor = graph.sequence(watch, graph.wait_frames(1), loop=True)
    graph.root(graph.sequence(graph.native('Player.event.root', 'OneShotLifeSetOwnLife', SetType=1), monitor))
    receiver = graph.binary()

    def box(shape, half, y):
        def vector(values):
            return dict(zip('XYZ', values, strict=True))

        center = (0., y, 0.)
        zero = vector((0., 0., 0.))
        w, h, d = half
        shape.clear()
        shape.update(AutoCalc={
            'Axis': zero, 'Center': vector(center),
            'Min': vector(a - b for a, b in zip(center, half, strict=True)),
            'Max': vector(a + b for a, b in zip(center, half, strict=True)),
            'Tensor': vector(((h * h + d * d) / 3., (w * w + d * d) / 3., (w * w + h * h) / 3.)),
            'Volume': 8. * w * h * d,
        }, Box=[{
            'Center': zero, 'HalfExtents': vector(half), 'MassDistributionFactor': 1.,
            'MaterialPresets': ['Material_Stone'], 'NameHash': api.byml.U32(0),
            'OffsetRotation': zero, 'OffsetTranslation': vector(center),
        }])

    def edit(source, components, param, private):
        # Fork the health and AI; the stock Light Arrow damage filter stays in place.
        private(f'AI/{source}.root.ainb', lambda _: receiver, donor='AI/Obj_InsideGanonCastle_Core.root.ainb')
        ai_info = param(f'AI/AIInfo/{source}.engine__actor__AIInfo.bgyml',
                        lambda data: data.update(RootAIRef=f'Work/AI/Root/{TARGET}.root.ain'),
                        donor=components['AIInfoRef'][1:])
        components['AIInfoRef'] = '?' + ai_info

        def receiver_life(data):
            life_path = data['LifeParameters'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
            data['LifeParameters'] = api.fmt.work(param(life_path, lambda values: values.update(MaxLife=TARGET_LIFE)))

        components['LifeRef'] = '?' + param(components['LifeRef'][1:], receiver_life)
        model = components['ModelInfoRef'][1:]
        flat_model = param(model, lambda data: data.update(ModelProjectName='', FmdbName=''))
        components.update(ModelInfoRef='?' + flat_model, ASRef='', ASInfoRef='', ELinkRef='', SLinkRef='')

        def controller(data):
            for entry in data['ShapeNamePathAry']:
                shape_path = entry['FilePath'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
                width, height, depth = TARGET_HALF_EXTENTS
                if entry['Name'] == 'Tgt':
                    shape = param(shape_path, lambda data: box(data, (width, height, depth), 0.))
                else:
                    shape = param(shape_path, lambda data: box(data, (width, .035, depth), -.08))
                entry['FilePath'] = api.fmt.work(shape)

        def physics(data):
            ctrl = f'Phive/ControllerSetParam/{source}.phive__ControllerSetParam.bgyml'
            updated = param(ctrl, controller)
            key, = [key for key, value in data.items() if isinstance(value, str) and 'ControllerSetParam' in value]
            data[key] = api.fmt.work(updated)

        components['PhysicsRef'] = '?' + param(components['PhysicsRef'][1:], physics)

    path, pack = clone_pack(TARGET_SOURCE, resource, tables, raw, api, edit, name=TARGET)
    maps[path] = pack
    target_row = next(row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == TARGET)
    target_row.update(ModelProjectName='', FmdbName='', AnimationResources=[])


def add_combat_drops(actor, files, bongo, resource, api):
    # Bongo Bongo's hands already use this drop reason when struck.
    stock_name = 'Enemy_DungeonBoss_BongoBongo_RightHand'
    drop_param = 'Component/DropParam/{}.game__component__DropParam.bgyml'
    table_path = 'Drop/DropTable/{}.game__drop__DropTable.bgyml'
    subtable_path = 'Drop/DropSubTable/{}.game__drop__DropSubTable.bgyml'
    native = api.byml.loads(bongo.read(table_path.format(stock_name)))
    params = api.byml.loads(bongo.read(drop_param.format(stock_name)))
    params['DropTableResourceList'] = []
    data = {
        drop_param.format('Default'): bongo.read(drop_param.format('Default')),
        'Component/Blackboard/BlackboardParamTable/Drop.engine__component__BlackboardParamTable.bgyml':
            bongo.read('Component/Blackboard/BlackboardParamTable/Drop.engine__component__BlackboardParamTable.bgyml'),
    }
    for name, pickup in DROP_TABLES.items():
        table, subtable = table_path.format(name), subtable_path.format(name)
        params['DropTableResourceList'].append(api.fmt.work(table))
        data[table] = api.byml.dumps(dict(native, DropTableName=name, SubTableList=[api.fmt.work(subtable)]))
        item = dict(DropActorName=api.fmt.work(api.fmt.actor_path(pickup)), DropCreateCount=1,
                    DropProbability=100, BadLuckValueRate=1., IsReplace=True, MostDepletedResource=[],
                    Type=api.byml.U32(126134492))  # Native fixed-actor drop type.
        data[subtable] = api.byml.dumps({'Items': [item]})
    actor['Components']['DropRef'] = '?' + drop_param.format(BOSS)
    data[drop_param.format(BOSS)] = api.byml.dumps(params)
    files.update(data)
    for path, binary in data.items():
        resource.need(path, len(binary) + 8192)


def prepare_actors(layout, maps, tables, resource, raw, api):
    import character_idle
    import garden_combat_watch
    import kakariko_zelda
    from encounters import clone_pack
    from lake_talk import make_speaker
    from light_temple_echo import actor_graph, Graph, IDLES, MODELS
    import light_temple_phantom as phantom
    from mansion_garden import RELIEF
    import pond_playarea

    def unpack(data):
        sarc = api.zstool.Sarc(data)
        return {item: sarc.read(item) for item in sarc.names()}

    common = api.zstool.Sarc(raw('Pack/AI.Global.Product.111.pack.zs'))
    native_path = f'Pack/Actor/{phantom.ACTOR}.pack.zs'
    files = unpack(maps[native_path])
    original = api.byml.loads(files[api.fmt.actor_path(phantom.ACTOR)])
    bongo = api.zstool.Sarc(raw(f'Pack/Actor/{DROP_SOURCE}.pack.zs'))
    overrides = {f'AI/{name}.event.root.ainb': api.zstool.Sarc(raw(f'Pack/Actor/{name}.pack.zs'))
                 for name in ('GameSystemActor', 'GameDataActor', 'SoundSystemActor')}
    overrides.update({f'AI/{DROP_ACTION}.ainb': bongo,
                      f'AI/{DROP_OVERRIDE_AI}.ainb': api.zstool.Sarc(raw('Pack/Actor/Enemy_LikeLike.pack.zs'))})

    class Templates:
        def read(self, path):
            if path in overrides:
                return overrides[path].read(path)
            return files[path] if path in files else common.read(path)

    template = Templates()
    rematch = phantom.battle_graph(template, world_point(layout, 'arena'), garden_bounds=layout['garden_bounds'],
                                   garden_spawn=world_point(layout, 'boss', phantom.FOOT_CLEARANCE),
                                   garden_fallback=world_point(layout, 'link', phantom.FOOT_CLEARANCE))
    add_combat_drops(original, files, bongo, resource, api)
    write_actor(BOSS, phantom.ACTOR, files, original, rematch, maps, tables, resource, api)
    prepare_arrow_target(maps, tables, resource, raw, api, common)

    # Use the same model-free event performer as the garden's spell effects.
    emitter = story.MAGIC_SOUND_ACTOR
    emitter_files = unpack(maps[f'Pack/Actor/{emitter}.pack.zs'])
    emitter_actor = api.byml.loads(emitter_files.pop(api.fmt.actor_path(emitter)))
    for reference in ('SLinkRef', 'AIInfoRef'):
        emitter_files.pop(emitter_actor['Components'][reference][1:])
    emitter_files.pop(f'AI/{emitter}.root.ainb')
    for name, user in ((ORGAN_ACTOR, ORGAN_SLINK_USER), (PRELUDE_ACTOR, PRELUDE_SLINK_USER)):
        sound = f'Component/SLink/{name}.engine__component__SLinkParam.bgyml'
        param = api.byml.dumps({'UserName': user})
        resource.need(sound, len(param) + 8192)
        actor = copy.deepcopy(emitter_actor)
        actor['Components']['SLinkRef'] = '?' + sound
        ai = actor_graph(name, template)
        if name == ORGAN_ACTOR:
            binary = garden_combat_watch.build(ai)
        else:
            ai.root(ai.dummy())
            binary = ai.binary()
        write_actor(name, emitter, emitter_files | {sound: param}, actor, binary, maps, tables, resource, api)
        info, = [row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == name]
        info['SLinkUserName'] = user
        if name == ORGAN_ACTOR:
            info['CalcRadius'] = max(info['CalcRadius'], 90.)
            info['LoadRadius'] = max(info['LoadRadius'], 190.)

    voice_path = f'Pack/Actor/{phantom.OPENING_VOICE}.pack.zs'
    voice_files = unpack(maps[voice_path])
    voice = api.byml.loads(voice_files[api.fmt.actor_path(phantom.OPENING_VOICE)])
    voice['Components']['ELinkRef'] = '?' + phantom.EFFECT_PARAM
    voice_files[phantom.EFFECT_PARAM] = files[phantom.EFFECT_PARAM]
    write_actor(HEDGE_WAVE, phantom.OPENING_VOICE, voice_files, voice, None, maps, tables, resource, api)

    maps.update(api.static_props.make(PORTAL, RELIEF, None, tables, resource, raw, api,
                                     radii={'calc': 45., 'display': 45., 'load': 60.})[0])
    from ainb import AINB

    zelda_files = unpack(raw(f'Pack/Actor/{ZELDA_SOURCE}.pack.zs'))
    zelda_actor = api.byml.loads(zelda_files[api.fmt.actor_path(ZELDA_SOURCE)])
    zelda_actor['Components'].update(AttentionSenderRef='', BeforehandLoadEventRef='')
    stand = character_idle.graph('Wait')
    stand['Filename'] = ZELDA + '.root'
    write_actor(ZELDA, ZELDA_SOURCE, zelda_files, zelda_actor, AINB.from_dict(stand).to_binary(),
                maps, tables, resource, api)
    # Zelda's cutscene-specific event performer and scheduler stay on her model.
    # A standard interaction actor owns the Talk reservation and event request.
    maps.update(pond_playarea.door_pack(ZELDA_HINT, tables, resource, raw, api,
                                      {'calc': 30., 'display': 30., 'load': 45.}, invisible=True))

    idle = character_idle.graph(IDLES[0])
    idle['Filename'] = STANDING_LINK + '.root'
    link_pack = make_speaker(STANDING_LINK, MODELS[0], kakariko_zelda.LINK_SHAPE, IDLES[0],
                             {f"AI/{idle['Filename']}.ainb": AINB.from_dict(idle).to_binary()},
                             tables, resource, raw, api, passive=True)
    path, = link_pack
    members = unpack(link_pack[path])
    kakariko_zelda.standing_link_cloth(STANDING_LINK, members, tables, resource, raw, api)
    maps[path] = api.zsmod.sarc_pack(members)
    resource.need(path, len(maps[path]) + 65536)

    relief = api.zstool.Sarc(raw(f'Pack/Actor/{RELIEF}.pack.zs'))
    material_as = api.byml.loads(relief.read(api.fmt.actor_path(RELIEF)))['Components']['ASRef']
    for name in (SEALED_PORTAL, HAND_MARK):
        packs, _ = api.static_props.make(name, RELIEF, None, tables, resource, raw, api,
                                         radii={'calc': 45., 'display': 45., 'load': 60.})
        path, data = next(iter(packs.items()))
        members = unpack(data)
        actor_path = api.fmt.actor_path(name)
        actor = api.byml.loads(members[actor_path])
        idle = character_idle.graph('Unlit')
        idle['Filename'] = name + '.root'
        ai_info = f'AI/AIInfo/{name}.engine__actor__AIInfo.bgyml'
        ai_path = f'AI/{name}.root.ainb'
        actor['Components'].update(AIInfoRef='?' + ai_info, ASRef=material_as)
        if name == HAND_MARK:
            actor['Components']['EventPerformerRef'] = voice['Components']['EventPerformerRef']
            event_performer = actor['Components']['EventPerformerRef'].removeprefix('?')
            members[event_performer] = voice_files[event_performer]
        members[actor_path] = api.byml.dumps(actor)
        members[ai_info] = api.byml.dumps({'RootAIRef': f'Work/AI/Root/{name}.root.ain'})
        members[ai_path] = AINB.from_dict(idle).to_binary()
        maps[path] = api.zsmod.sarc_pack(members)
        for new in (path, actor_path, ai_info, ai_path):
            resource.need(new, len(maps[path] if new == path else members[new]) + 65536)


def seal_lighting(layout, maps, resource, raw, api):
    from build_row import local_offset
    from lake_details import place_points, point_template
    import mansion_garden as garden

    light_path = api.LIGHT_SCENE.format(AREA)
    scene = garden.outdoor_light_base(maps, api)
    point = dict(Name='Sealed Triforce backlight', Color=dict(R=.72, G=.82, B=1., A=1.),
                 Intensity=32., SourceRadius=.64, SourceAttenuationDistance=4.,
                 IsEnableExposure=False, IsUseColorTemperature=False)
    x, y, z = world_point(layout, 'portal')
    group = dict(setting=SEAL_BACKLIGHT, lights=[dict(name=SEALED_PORTAL, position=[x + 1.9, y + .58, z - 1.85])])
    link = world_point(layout, 'link')
    yaw = facing(link, world_point(layout, 'zelda'))
    rim = local_offset(link, [0., yaw, 0.], [.34, 1.02, -.18])
    hand = dict(setting=HAND_BACKLIGHT, lights=[dict(name=HAND_MARK, position=rim)])
    eye, _, mark, _ = hand_shot(layout)
    depth = .05 / math.dist(eye, mark)
    behind = [point + (point - camera) * depth for point, camera in zip(mark, eye, strict=True)]
    mark_rim = dict(setting=MARK_BACKLIGHT, lights=[dict(name=HAND_MARK + 'Rim', position=behind)])
    place_points(scene, [group, hand, mark_rim], point_template(raw, api), raw, api)
    maps[light_path] = api.byml.dumps(scene)
    maps[SEAL_BACKLIGHT] = api.byml.dumps(point)
    maps[HAND_BACKLIGHT] = api.byml.dumps(dict(point, Name="Link's hand rim light", Intensity=4.5,
                                               SourceRadius=.12, SourceAttenuationDistance=1.25))
    maps[MARK_BACKLIGHT] = api.byml.dumps(dict(point, Name='Dark Triforce outline light', Intensity=.35,
                                               SourceRadius=.045, SourceAttenuationDistance=.26))
    # Scene streaming allocates parsed placements from this resource's heap.
    resource.need(light_path, len(maps[light_path]) + 65536)
    for setting in (SEAL_BACKLIGHT, HAND_BACKLIGHT, MARK_BACKLIGHT):
        resource.need(setting, len(maps[setting]) + 8192)
    return light_path


def place_supplies(static, layout, used, srts, raw, api, scene_path, *, area=AREA):
    from adult_world import copy_placement
    from fortress_visit import work_path

    tree, = [actor for actor in static['Actors'] if actor['Hash'] == GARDEN_TREE]
    x, _, z = tree['Translate']
    source_path = scene_path(SUPPLY_DONOR_SCENE, 'Static')
    source = {actor['Hash']: actor for actor in api.byml.loads(raw(source_path))['Actors']}
    references = []
    report = []
    for name, (drop, (dx, dz), source_hash) in SUPPLY_BUSHES.items():
        donor = source[source_hash]
        link, = donor['Links']
        stump = source[link['Dst']]
        position = [x + dx, layout['floor_y'] + .02, z + dz]
        bush = copy_placement(donor, f'{area}/{name}', used, srts, api)
        helper = copy_placement(stump, f'{area}/{name}Stump', used, srts, api)
        # Both stock actors share the same transform. Only the cuttable actor
        # belongs to the AI group, as in the Deku Tree.
        bush.update(Translate=position, Rotate=[0.] * 3, Dynamic={'Drop__DropActor': drop},
                    Links=[dict(link, Src=bush['Hash'], Dst=helper['Hash'])])
        helper.update(Translate=position, Rotate=[0.] * 3, SRTHash=bush['SRTHash'])
        helper.pop('Dynamic', None)
        static['Actors'].extend((bush, helper))
        references.append({'Id': name, 'Path': name, 'Reference': api.byml.U64(bush['Hash'])})
        report.append(dict(name=name, hash=int(bush['Hash']), stump=int(helper['Hash']), drop=drop,
                           position=position, source_scene=source_path, source_hash=source_hash))
    static['AiGroups'].append({'Hash': api.windmill_elevator.fresh_id(f'{area}/Supplies', used),
                               'Logic': work_path(SUPPLY_MODULE), 'References': references})
    return report


def add_scene(layout, static, dynamic, *, settings, registry, starts, start_template, portal, reset_medallion, exit_prompt, removed, hedges,
              maps, tables, resource, raw, api, scene_path, banc_path):
    import garden_organ
    from light_temple import DARK_WITNESS_MAGIC
    from farore_well import identity, place_start
    from fortress_visit import work_path
    from lake_details import place
    from kakariko_zelda import LINK_MODEL, LINK_SHAPE
    from light_temple_zelda import place_magic
    import mansion_garden as garden

    prepare_actors(layout, maps, tables, resource, raw, api)
    bank = raw(garden_organ.BANK)
    maps[garden_organ.BANK] = garden_organ.with_organ_gains(
        bank, ORGAN_SLINK_SOURCE, ORGAN_SLINK_USER, {ORGAN_CUE: ORGAN_GAIN, RETURN_ORGAN_CUE: RETURN_ORGAN_GAIN})
    resource.need(garden_organ.BANK, len(maps[garden_organ.BANK])
                  + max(resource.get(garden_organ.BANK) - len(bank), 65536))
    static, dynamic = copy.deepcopy((static, dynamic))
    marker, = [a for a in dynamic['Actors'] if a['Hash'] == reset_medallion['hash']]
    marker['Gyaml'] = reset_medallion['source_actor']
    door, = [a for a in dynamic['Actors'] if a['Hash'] == exit_prompt['hash']]
    door['Gyaml'] = garden.BATTLE_EXIT
    removed = set(removed)
    for scene in (static, dynamic):
        removed.update(a['Hash'] for a in scene['Actors']
                       if a['Gyaml'].startswith(('BGM_', 'Npc_', 'NPC_', 'Enemy_', 'Animal_', 'SoundLocator_MarketCrowd'))
                       or a['Gyaml'] in ('EventRequestActor', 'EventProxyRequestActor', 'Obj_FairySpirit', 'StartPos'))
    kept_hedges = [hedge['hash'] for hedge in hedges]
    for scene in (static, dynamic):
        scene['Actors'] = [a for a in scene['Actors'] if a['Hash'] not in removed]
        scene['AiGroups'] = [group for group in scene.get('AiGroups', [])
                             if all(r.get('Reference') not in removed and r.get('Reference') not in kept_hedges
                                    for r in group.get('References', ()))]
        for key in ('FarDeleteGroups', 'SimultaneousGroups'):
            if key in scene:
                scene[key] = [group for group in scene[key] if removed.isdisjoint(group)]
    used, srts = identity((static, dynamic))
    references = []

    def spawn(actor, name, position, rotation=None, scale=None, *, controlled=False, params=None):
        info = place(dynamic, actor, f'{AREA}/{name}', position, rotation or [0.] * 3,
                     scale or [1.] * 3, used, srts, api)
        if params:
            dynamic['Actors'][-1]['Dynamic'] = params
        if controlled:
            references.append({'Id': name, 'Path': name, 'Reference': api.byml.U64(info['hash'])})
        return info

    starts[AREA] = {}
    landing = world_point(layout, 'link', GARDEN_FALL_HEIGHT)
    zelda = world_point(layout, 'zelda', ZELDA_FOOT_CLEARANCE)
    arrival = place_start(starts[AREA], START, f'{AREA}/{START}', static, dynamic, landing,
                          [0., facing(landing, zelda), 0.], api, template=start_template)
    starts[AREA][''] = dict(starts[AREA][START])
    zelda_yaw = [0., facing(zelda, landing), 0.]
    spawn(ZELDA, ZELDA, zelda, zelda_yaw)
    spawn(ZELDA_HINT, ZELDA_HINT, world_point(layout, 'zelda', .9), zelda_yaw, controlled=True)
    fountain, = [actor['Translate'] for actor in static['Actors'] if actor['Hash'] == layout['fountain_hash']]
    link_spot = world_point(layout, 'standing_link', .02)
    standing_link = spawn(STANDING_LINK, STANDING_LINK, link_spot,
                          [0., facing(link_spot, fountain), 0.], controlled=True)
    flash = place_magic(dynamic, AREA, HANDOFF_EFFECT, world_point(layout, 'zelda', HANDOFF_EFFECT_HEIGHT),
                        [0., facing(zelda, world_point(layout, 'portal')), 0.], used, srts, api)
    references.append({'Id': HANDOFF_EFFECT, 'Path': HANDOFF_EFFECT, 'Reference': api.byml.U64(flash['hash'])})
    seal = world_point(layout, 'portal')
    boss = spawn(BOSS, BOSS, world_point(layout, 'boss', .03), [0., -math.pi / 2, 0.], controlled=True)
    for binding in (TARGET, SECOND_TARGET):
        spawn(TARGET, binding, world_point(layout, 'portal', .19),
              [0., portal['rotation'][1], 0.], controlled=True)
    spawn(PORTAL, PORTAL, portal['position'], portal['rotation'], portal['scale'], controlled=True)
    for name, beam in zip(BEAMS, portal['beams'].values(), strict=True):
        spawn(beam['actor'], name, beam['position'], beam['rotation'], beam['scale'], controlled=True)
    spawn(ZELDA_MAGIC, ZELDA_MAGIC, world_point(layout, 'portal', ZELDA_MAGIC_Y_OFFSET), controlled=True)
    spawn(HEDGE_WAVE, HEDGE_WAVE, world_point(layout, 'portal', .26), scale=[2.6] * 3)
    spawn(DARK_WITNESS_MAGIC, DARK_WITNESS_MAGIC, world_point(layout, 'portal', .26), scale=[2.6] * 3)
    spawn(story.MAGIC_SOUND_ACTOR, story.MAGIC_SOUND_ACTOR, world_point(layout, 'portal', 1.))
    organ = spawn(ORGAN_ACTOR, ORGAN_ACTOR, world_point(layout, 'arena', 1.))
    prelude = spawn(PRELUDE_ACTOR, PRELUDE_ACTOR, world_point(layout, 'portal', 1.))
    black = list(portal['position'])
    black[1] += .12
    spawn(SEALED_PORTAL, SEALED_PORTAL, black, portal['rotation'], portal['scale'], controlled=True)
    _, _, hand_mark, hand_rotation = hand_shot(layout)
    spawn(HAND_MARK, HAND_MARK, hand_mark, hand_rotation, scale=[.0375] * 3)
    for i, hash_ in enumerate(kept_hedges):
        name = f'Hedge{i}'
        references.append({'Id': name, 'Path': name, 'Reference': api.byml.U64(hash_)})
    supplies = place_supplies(static, layout, used, srts, raw, api, scene_path)
    for flow in (BREACH, BANISH, RESOLVE):
        spawn('EventRequestActor', story.request_actor(flow), seal, controlled=True,
              params={'RequestEventName': talk.event_name(flow)})

    work = f'Work/Banc/Scene/LightTemple/{AREA}.bcett.json'
    dynamic['AiGroups'].append({'Hash': api.windmill_elevator.fresh_id(f'{AREA}/Flow', used),
                               'Logic': work_path(MODULE), 'References': references})
    settings = copy.deepcopy(settings)
    settings.update(Banc={'Main': work}, IsEnableBakeTextureLOD=False,
                    LocationalLightScenePlacement=api.fmt.work(seal_lighting(layout, maps, resource, raw, api)))
    # Keep the garden's weather and environmental sound alongside the organ.
    for layer, data in zip(('Static', 'Dynamic'), (static, dynamic), strict=True):
        data['FilePath'] = work
        path = scene_path(AREA, layer)
        maps[path] = api.byml.dumps(data)
        resource.need(path, len(maps[path]) + 65536)
    path = banc_path(AREA)
    maps[path] = api.byml.dumps(settings)
    resource.need(path, len(maps[path]) + 8192)
    donor, = [r for r in registry if r['__RowId'] == garden.AREA]
    registry.append(dict(donor, __RowId=AREA, BancMain=work))
    paths = (MODULE, SUPPLY_MODULE, *(talk.flow_path(flow) for flow in FLOWS if flow != ESCAPE))
    for path in paths:
        maps[path] = (talk.ASSETS / Path(path).name).read_bytes()
        resource.need(path, len(maps[path]) + 65536)
    game_over = api.byml.loads(raw(GAME_OVER_LIST))
    game_over['GameOverEvents'].append({
        'BeforehandLoadGameData': BATTLING, 'PlayGameData': BATTLING,
        'EventName': f'Work/Event/EventSetting/{talk.event_name(RETRY)}.engine__event__EventSettingParam.gyml',
    })
    maps[GAME_OVER_LIST] = api.byml.dumps(game_over)
    resource.need(GAME_OVER_LIST, len(maps[GAME_OVER_LIST]) + 8192)
    return {'scene': AREA, 'arrival': int(arrival), 'portal': seal, 'boss': boss, 'hedges': kept_hedges,
            'standing_link': dict(standing_link, actor=STANDING_LINK, model=LINK_MODEL, collision_shape=LINK_SHAPE),
            'handoff_flash': dict(flash, visibility_flag=HANDOFF_FLASH, frames=HANDOFF_FLASH_FRAMES),
            'supplies': supplies, 'exit_prompt': dict(exit_prompt, actor=garden.BATTLE_EXIT),
            'organ': dict(organ, actor=ORGAN_ACTOR, slink_user=ORGAN_SLINK_USER, cue=ORGAN_CUE,
                          return_cue=RETURN_ORGAN_CUE, gain=ORGAN_GAIN, return_gain=RETURN_ORGAN_GAIN,
                          start_event=BREACH, stop_event=RESOLVE),
            'prelude': dict(prelude, actor=PRELUDE_ACTOR, slink_user=PRELUDE_SLINK_USER, cue=PRELUDE_CUE),
            'escape_grace_frames': ESCAPE_CAST_DELAY, 'escape_fall_frames': JUMP_DELAY,
            'required_hits': REQUIRED_HITS, 'sheik_required_hits': SHEIK_REQUIRED_HITS,
            'sheik_hits_per_teleport': SHEIK_TELEPORT_HITS, 'seal_frames': SEAL_WINDOW,
            'retry_hearts': RETRY_LIFE // 4, 'flows': {flow: talk.event_name(flow) for flow in FLOWS}}
