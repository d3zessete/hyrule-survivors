"""Story events for the Sacred Realm reveal, combat, and ending."""
from functools import partial
import math

import character_talk as talk
import pond_round
import waystone_travel as travel


CLASH = 'LightTemple_RealmClash'
WOUND = 'LightTemple_RealmWound'
KNOCKDOWN = 'LightTemple_RealmKnockdown'
FINAL_WARNING = 'LightTemple_RealmFinalWarning'
FALL = 'LightTemple_RealmFall'
MILESTONES = (CLASH, WOUND, KNOCKDOWN, FINAL_WARNING, FALL)
REVIVE = 'LightTemple_RealmFairyRevive'
NAVI_HINT = 'LightTemple_RealmNaviHint'
GANONDORF = 'Enemy_DungeonBoss_Ganondorf'
BATTLE_SCORE = 'BGM_DungeonBoss_Ganondorf'
GAME_OVER_SCORE = 'BGM_GameOver'
CHAMBER_CROSSFADE_FRAMES = 50
FAIRY_HEAL = 40
OPENING_PAUSE_FRAMES = 120
HOLD_AFTER_DEATH_FRAMES = 300
FALLEN_LINK_CLOSEUP_FRAMES = 240
FATAL_FALL_FRAMES = 144
TRIFORCE_LEG_FRAMES = (180, 100, 160)
TRIFORCE_STEP_FRAMES = 2
LAUGH = 'Ganondorf_Laungh'
REVEAL_VOICE = 'Ganondorf_ProvokeLaungh'
LAUGH_FRAMES = 150
LINK_HURT = 'Damage_M_01'
LINK_BATTLE_STANCE = 'LockOnWait'
# Stock focused-enemy dialogue prefix, including Navi's attention cue.
NAVI_ATTENTION_STYLE = bytes.fromhex('0e0300000003001301000e040000000f000c00417474656e74696f6e5f303000')
NAVI_HINT_TEXT = {
    'en': "Ganondorf... he tricked us.\nLet's finish him once and for all!",
    'de': 'Ganondorf... Er hat uns getäuscht.\nMachen wir ihm ein für alle Mal den Garaus!',
    'es': 'Ganondorf... Nos ha engañado.\n¡Acabemos con él de una vez por todas!',
    'fr': 'Ganondorf... Il nous a piégés.\nFinissons-en avec lui une bonne fois pour toutes !',
    'it': 'Ganondorf... Ci ha ingannati.\nFacciamola finita con lui una volta per tutte!',
}
FAIRY_PROMISE = 'FairyPromise'
FAIRY_NOTE = 'LightTemple_RealmFairyNote'
# The message prefix on the game's HrlField_Note_00 fairy scribbles.
FAIRY_SCRIBBLE_STYLE = bytes.fromhex('0e0300000003000f0100')
FAIRY_PROMISE_TEXT = {
    'en': "Don't worry, Link,\nwe will all help you!",
    'de': 'Keine Sorge, Link,\nwir helfen dir alle!',
    'es': 'No te preocupes, Link.\n¡Todas te ayudaremos!',
    'fr': 'Ne t’en fais pas, Link.\nOn va toutes t’aider !',
    'it': 'Non preoccuparti, Link.\nTi aiuteremo tutte!',
}
FAIRY_WAVE_STEP_FRAMES = 5
FAIRY_EXTINCTION_FRAMES = 12
MAGIC_SOUND_ACTOR = 'LightTemple_MagicSound'
MAGIC_SOUND_PENDING = 'LightTemple_MagicSoundPending'
ARROW_IGNITION = 'Chemical_FireStart_00'
# Use the stock Ganondorf SLink spelling for the garden shockwave impact.
MAGIC_BLAST = 'SpeticalAttackStrong_Hit'
OPENING = {
    'Welcome': 'Welcome, "Hero", to my prison.',
    'Invitation': 'You would never have come if I had asked.',
    'Refusal': 'But you never could refuse them.',
    'FamiliarFaces': 'Every voice you followed. Every promise.',
    'Mine': 'Mine.',
    'DoorOfTime': 'I watched you open the Door of Time\nagain and again, "Hero of Time".\nA million worlds, or so it seemed.',
    'UnseenHands': 'The same mistake in every world.\nAs if unseen hands knew just how\nto lead you back to ruin.',
    'SacredRealm': 'That was how I found my way in.\nThe people you loved would lead\nyou straight to the Sacred Realm.',
    'Trust': 'All I had to do was borrow their\nvoices. Your trust was the key.',
    'DrawSword': 'The seal never weakened, hero.\nI only needed you to believe it had.',
}
RETURN_TEXT = {
    'en': ('Return to the game?', 'Return in time.'),
    'de': ('Zum Spiel zurückkehren?', 'In der Zeit zurückreisen.'),
    'es': ('¿Volver al juego?', 'Volver en el tiempo.'),
    'fr': ('Revenir au jeu ?', 'Remonter le temps.'),
    'it': ('Tornare al gioco?', 'Torna indietro nel tempo.'),
}
NO_MORE_CHANCES = {
    'en': 'No more second chances.',
    'de': 'Keine zweite Chance mehr.',
    'es': 'Se acabaron las segundas oportunidades.',
    'fr': 'Plus de seconde chance.',
    'it': 'Niente più seconde possibilità.',
}
CARDS = {
    CLASH: {'LastTime': 'Last time, the sages stood\nbeside you. Where are your\nfriends now?'},
    WOUND: {'Wounded': 'No! You will not make me kneel again!'},
    KNOCKDOWN: {'StillFighting': 'Still fighting for them...',
                'Promises': 'How faithfully you keep promises\nthey never made.',
                'GetUp': 'Get up, then.',
                'Waiting': 'They’re all waiting for you.'},
    FINAL_WARNING: {'EndWarning': 'This is your end, "Hero".'},
    FALL: {'Enough': "THAT'S ENOUGH!",
           'NoMoreSecondChances': NO_MORE_CHANCES['en'],
           'SavedThem': 'You saved them once.',
           'LetThemCall': 'Now let them call for you.',
           'ZeldasTriforce': "With two pieces of the Triforce in\nmy possession, only Zelda's is\nmissing. She will be an easy target.",
           'DarkWorld': 'Then I will turn the Sacred Realm\ninto a dark world of my own making.',
           'HeroHasFallen': 'The Hero has fallen.',
           'ThankYou': 'This is the conclusion of this journey.\nEven though the Hero did not, you made\nit until the end. Thank you for playing.'},
}


def messages(language):
    from light_temple_realm import ARRIVAL
    import light_temple_finale as finale

    promise = FAIRY_PROMISE_TEXT.get(language, FAIRY_PROMISE_TEXT['en'])
    hint = NAVI_HINT_TEXT.get(language, NAVI_HINT_TEXT['en'])
    extra = finale.messages(language)
    fall = CARDS[FALL] | extra[FALL]
    fall['NoMoreSecondChances'] = NO_MORE_CHANCES.get(language, NO_MORE_CHANCES['en'])
    return {ARRIVAL: OPENING | {FAIRY_PROMISE: FAIRY_SCRIBBLE_STYLE + promise.encode('utf-8')},
            NAVI_HINT: {'Hint': NAVI_ATTENTION_STYLE + hint.encode('utf-8')}, **CARDS,
            **extra, FALL: fall}


def request_actor(flow):
    return flow + 'Request'


def finish(chart, entry):
    from evfl.util import make_index

    chart.entry_points[0].main_event = make_index(entry)
    starter = chart.actors[0]
    if all(a.data.actor.v is not starter for a in chart.events if hasattr(a.data, 'actor')):
        chart.actors.remove(starter)


def after(card, following):
    from evfl.util import make_index

    card.data.nxt = make_index(following)
    return card


def bind_nearest(event, actor):
    event.actor(actor).params.data['IsBindNearestActor'] = True


def fade(event, name, direction, following=None, *, length=1):
    return event.action(name, 'UISystemActor', 'EventEventFade' + direction,
                        {'Color': 0, 'IsWaitEnd': True, 'IsNoPlayAnime': False, 'Length': length}, following)


def magic_sound(event, name, following):
    bind_nearest(event, MAGIC_SOUND_ACTOR)
    return event.action(name, MAGIC_SOUND_ACTOR, 'EventTriggerEmitXLink',
                        {'ELinkKey': '', 'SLinkKey': ARROW_IGNITION}, following)


def return_to_player(event, following):
    follow = event.action('FollowLink', 'EventCamera', 'EventChangeTemporarilyToPlayerCamera',
                          {'IsWaitEnd': False, 'EnableControle': False}, following)
    return event.action('ResetBehindLink', 'EventCamera', 'EventTriggerSendReserveCameraResetMessageToPlayerCamera',
                        {'CameraResetPolicy': 1, 'CameraResetInterpolateCountScale': 0.}, follow)


def frame_battle_camera(event, following):
    from light_temple_realm import camera_params

    keep = event.action('KeepTheCenteredBattleCamera', 'EventCamera',
                        'EventTriggerSendKeepStateMessageToPlayerCamera',
                        {'ChangeToManualModeAfterEvent': True, 'IsKeepWithRelativePos': True,
                         'AfterKeepEndInterpolateCountScale': 1., 'KeepManualModeFrame': 30.}, following)
    camera = camera_params('Player_Event', [0., 2.15, -4.2], [0., 1.3, 1.8], 30, 55.)
    camera['EnableCameraAlpha'] = False
    return event.action('MoveBehindThePlayerBeforeCombat', 'EventCamera', 'EventMoveToTargetPosCamera', camera, keep)


def shot(event, name, position, target, frames, fovy, following, *, actor='', wait_end=True):
    from light_temple_realm import camera_params

    params = camera_params(actor, position, target, frames, fovy)
    params.update(CameraCollisionMode=0, EnableCameraAlpha=False, IsWaitEnd=wait_end,
                  IsIgnorePosVectorReferenceActorRot=True, IsIgnoreAtVectorReferenceActorRot=True)
    if not actor:
        params.update(PosVectorSetType=0, AtVectorSetType=0)
    return event.action(name, 'EventCamera', 'EventMoveToTargetPosCamera', params, following)


def boss_animation(event, name, command, following):
    from light_temple_phantom import ACTOR

    bind_nearest(event, ACTOR)
    return event.action(name, ACTOR, 'EventTriggerPlayAS',
                        {'ASName': command, 'SlotIdx': 0, 'IsIgnoreSame': False}, following)


def knockdown_pose(event, shown, following):
    from light_temple import set_flag
    from light_temple_phantom import ACTOR
    from light_temple_realm import KNOCKDOWN_POSE_VISIBLE

    if shown:
        hide = event.action('HideCombatRigForStanding', ACTOR, 'EventTriggerSetModelAlpha',
                            {'Alpha': 0.}, following)
        return set_flag(event, 'ShowKnockdownStandingPose', KNOCKDOWN_POSE_VISIBLE, True, hide)
    restore = event.action('RestoreCombatRigAfterBlow', ACTOR, 'EventTriggerSetModelAlpha', {'Alpha': 1.}, following)
    return set_flag(event, 'HideKnockdownStandingPose', KNOCKDOWN_POSE_VISIBLE, False, restore)


def player_animation(event, name, command, following, *, hold=False):
    return event.action(name, 'Player_Event', 'EventPlayerPlayASForFlowchart',
                        {'ASCommand': command, 'IsAllSlot': True, 'KeepOneTimeAnm': hold,
                         'UseAnmDriven': False, 'ClothWarpMode': 0, 'ForceFadeFrame': 0.,
                         'IsWaitEnd': False}, following)


def ensure_one_heart(event, name, following):
    from light_temple_phantom import ONE_HEART

    heal = event.action(name + 'Heal', 'Player_Event', 'EventTriggerHealLife', {'Value': ONE_HEART}, following)
    return event.switch(name, 'Player_Event', 'EventQueryCurrentLife', {0: heal, 1: following, 2: following},
                        {'Value': ONE_HEART})


def start_battle_music(event, name, following):
    from light_temple import wait
    from light_temple_realm import SCORE

    boss_music = event.action(name + 'BossMusic', 'SoundSystemActor', 'EventTriggerSoundStartBossBgm',
                              {'BgmName': BATTLE_SCORE}, following)
    return event.action(name + 'StopChamber', 'SoundSystemActor', 'EventTriggerSoundStopBgmWithFade',
                        {'BGMName': SCORE, 'FadeTime': .8},
                        wait(event, name + 'WaitForChamberFade', CHAMBER_CROSSFADE_FRAMES, boss_music))


def stop_battle_music(event, name, following):
    fade_out = event.action(name + 'Fade', 'SoundSystemActor', 'EventTriggerSoundStopBgmWithFade',
                            {'BGMName': BATTLE_SCORE, 'FadeTime': .45}, following)
    # The boss command writes the global BattleBgmName property. An empty
    # cue clears it before the next scene resolves its own music.
    return event.action(name + 'Clear', 'SoundSystemActor', 'EventTriggerSoundStartBossBgm',
                        {'BgmName': ''}, fade_out)


def configure_opening(chart, *, config, link, center):
    from light_temple import keep_screen_black, set_flag, wait
    from light_temple_phantom import OPENING_VOICE, WOUND_COUNT
    from light_temple_realm import (BATTLE_STARTED, BOSS_REVEALED, FACES_VISIBLE, FLAGS, FLOOR_Y, MIRAGES,
                                   OPENING_EYE_HEIGHT, OPENING_GAZE, SCORE, fairy_positions, opening_ganondorf)
    import pond_prize

    fairy = chart.events.pop()
    dialogue = tuple(chart.events)
    welcome, invitation, refusal, faces, mine, door, _, _, trust, sword = dialogue
    talk.name_dialogue(chart, GANONDORF)
    fairy.data.actor.v.identifier.name = FAIRY_NOTE
    fairy.data.actor.v.params.data.pop('ExceptionalBindType', None)
    chart.events.append(fairy)
    event = travel.EventGraph(chart)
    bind_nearest(event, FAIRY_NOTE)
    for mirage in MIRAGES:
        bind_nearest(event, mirage)
    bind_nearest(event, OPENING_VOICE)

    root = (config['phantom_xz'][0], FLOOR_Y, config['phantom_xz'][1])

    ganondorf = opening_ganondorf(config, link)
    head = [ganondorf[0], ganondorf[1] + OPENING_EYE_HEIGHT, ganondorf[2]]
    pair = [(a + b) / 2. for a, b in zip(link, ganondorf, strict=True)]

    def arena_shot(name, eye, aim, frames, fovy, following, *, anchor=root, wait_end=True):
        position = [origin + offset for origin, offset in zip(anchor, eye, strict=True)]
        target = [origin + offset for origin, offset in zip(anchor, aim, strict=True)]
        return shot(event, name, position, target, frames, fovy, following, wait_end=wait_end)

    look_target = {'Target': 3, 'ActorName': 'DestinationAnchor', 'InstanceName': OPENING_GAZE,
                   'WorldPos': head, 'PosOffset': [0.] * 3, 'Direction': 0.}

    def look_at_ganondorf(name, following):
        return event.action(name, 'Player_Event', 'EventTriggerPlayerLookAtObject',
                            dict(look_target, TurnFaceControlType=1), following)

    ready = set_flag(event, 'ReleaseCombat', BATTLE_STARTED, True)
    healthy = ensure_one_heart(event, 'EnsureOneHeart', ready)
    settle = wait(event, 'SettleBeforeCombat', 18, healthy)
    gameplay = frame_battle_camera(event, start_battle_music(event, 'StartBattle', settle))
    after(fairy, player_animation(event, 'LinkTakesBattleStance', LINK_BATTLE_STANCE, gameplay))
    fx, fy, fz = next(fairy_positions(center))
    dx, dz = fx - center[0], fz - center[2]
    radius = math.hypot(dx, dz)
    ux, uz = dx / radius, dz / radius
    # Look inward from just beyond the fairy's home so the arena fills the background.
    eye = [fx + 3.7 * ux - .9 * uz, fy + .8, fz + 3.7 * uz + .9 * ux]
    aim = [fx - 1.7 * ux, fy - .15, fz - 1.7 * uz]
    fairy_shot = shot(event, 'FrameSpeakingFairy', eye, aim, 0, 55., fairy)
    after(sword, event.action('ReleaseOpeningGaze', 'Player_Event', 'EventTriggerPlayerRequestLookAtTheFront',
                              {}, fairy_shot))
    drawn = event.action('LinkDrawsSword', 'Player_Event', 'EventPlayerDrawn',
                         {'EquipmentSlot': 0, 'IsDrawnImmediate': False}, look_at_ganondorf('LookUpAfterDrawing', sword))
    draw = shot(event, 'FrameLinkPreparingToFight', [1.6, 1.65, -2.6], [0., 1., 0.], 32, 51., drawn,
                actor='Player_Event')
    after(trust, draw)
    after(mine, arena_shot('FrameGanondorfsExplanation', [-2.65, 1.47, 1.6], [0., 1.62, 0.], 32, 48.,
                           look_at_ganondorf('LookUpDuringExplanation', door), anchor=ganondorf))
    laugh = event.action('GanondorfLaughsOnMine', OPENING_VOICE, 'EventTriggerEmitXLink',
                         {'ELinkKey': '', 'SLinkKey': LAUGH}, mine)
    hide_faces = set_flag(event, 'RemoveFaces', FACES_VISIBLE, False, laugh)
    dissolve = wait(event, 'HoldFaceDissolve', 48, hide_faces)
    for i, mirage in reversed(tuple(enumerate(MIRAGES[1:], 1))):
        dissolve = event.action(f'DissolveFace{i}', mirage, 'EventTriggerStartFadeOut', {'FadeFrame': 42}, dissolve)
    after(faces, dissolve)
    wide = arena_shot('FrameFamiliarFaces', [-5.2, 1.85, .2], [1.7, 1.2, -.35], 46, 58., refusal,
                      anchor=ganondorf)
    materialize = set_flag(event, 'MaterializeFaces', FACES_VISIBLE, True,
                           wait(event, 'LetFacesAppear', 12, wide))
    after(invitation, materialize)
    after(refusal, faces)
    gaze = look_at_ganondorf('LookUpAtGanondorf', welcome)
    turn = event.action('FaceGanondorfAsHeAppears', 'Player_Event', 'EventPlayerTurnAndLook',
                        dict(look_target, OffsetBase=0, TurnFaceControlType=0, IgnoreTargetPosMove=True,
                             IsDoNavi=False, KeepTalkWait=False, SlowTurn=False, UseNormalTurn=True,
                             UpperASCommand='', IsWaitEnd=False),
                        wait(event, 'SettleRevealShot', 42, gaze))
    boss = arena_shot('RevealGanondorf', [-2.55, 1.65, 3.5], [.28, 1.28, 0.], 42, 54., turn,
                      anchor=pair, wait_end=False)
    voice = event.action('GanondorfTauntsOnReveal', OPENING_VOICE, 'EventTriggerEmitXLink',
                         {'ELinkKey': '', 'SLinkKey': REVEAL_VOICE},
                         wait(event, 'LetGanondorfAppear', 12, boss))
    reveal = set_flag(event, 'ReplaceSheikWithGanondorf', BOSS_REVEALED, True, voice)
    sheik_fade = event.action('DissolveSheik', MIRAGES[0], 'EventTriggerStartFadeOut',
                              {'FadeFrame': 48}, wait(event, 'HoldSheikDissolve', 54, reveal))
    opening = arena_shot('ApproachSheik', [-3.8, 1.72, -1.65], [0., 1.45, 0.], 96, 44., sheik_fade)
    initial = arena_shot('FrameSheik', [-4.2, 1.8, 1.9], [0., 1.25, 0.], 0, 50.,
                         fade(event, 'RevealSacredRealm', 'In', opening))
    score = event.action('StartChamberMusic', 'SoundSystemActor', 'EventTriggerStartBgmSimple',
                         {'BGMName': SCORE, 'CommandLife': 2, 'IsReleaseDucking': True})
    start = pond_prize.set_int(event, 'ClearBattleHits', WOUND_COUNT, 0, initial)
    for index, flag in reversed(tuple(enumerate(FLAGS))):
        start = set_flag(event, f'ClearOpeningFlag{index}', flag, False, start)
    resumed = start_battle_music(
        event, 'ResumeBattle', ensure_one_heart(event, 'RestoreHeartFloor', fade(event, 'RevealArena', 'In')))
    revealed = event.switch('GanondorfPresent', 'GameDataActor', 'EventQueryIsGameDataBool',
                            {0: resumed, 1: start}, {'GameDataName': BOSS_REVEALED, 'Index': -1})
    after(score, event.switch('OpeningSeenBefore', 'GameDataActor', 'EventQueryIsGameDataBool',
                              {0: revealed, 1: start}, {'GameDataName': BATTLE_STARTED, 'Index': -1}))
    loaded = event.action('WaitForLoadingFadeToClose', 'UISystemActor', 'EventWaitCloseLoadingFade',
                          {'IsWaitEnd': True}, score)
    for card in dialogue:
        after(card, wait(event, 'PauseAfter' + card.name, OPENING_PAUSE_FRAMES, card.data.nxt.v))
    finish(chart, keep_screen_black(event, loaded))


def dialogue_standby():
    from light_temple_realm import FLOOR_Y

    return [0., FLOOR_Y - 13., 0.]


def stage_dialogue_pose(event, card, following, config):
    from light_temple_phantom import ACTOR, DIALOGUE_ACTOR

    bind_nearest(event, ACTOR)
    bind_nearest(event, DIALOGUE_ACTOR)
    park = event.action('ParkDialoguePose', DIALOGUE_ACTOR, 'EventTriggerWarpToTargetPosAndRot',
                        {'Position': dialogue_standby(), 'YAngle': 0., 'ClothWarpMode': 0}, following)
    after(card, event.action('RestoreCombatModel', ACTOR, 'EventTriggerSetModelAlpha', {'Alpha': 1.}, park))
    hide = event.action('HideCombatModelForDialogue', ACTOR, 'EventTriggerSetModelAlpha', {'Alpha': 0.}, card)
    show = event.action('RevealAlignedDialoguePose', DIALOGUE_ACTOR, 'EventTriggerSetModelAlpha', {'Alpha': 1.}, hide)
    turn = config['standing_pose_right_turn_degrees']
    side = config['standing_pose_left_m']
    # Translate with the combat actor's rotation, then turn at the new pivot.
    # Applying the rotation during the first warp can rotate its offset too.
    offset = [-1. - side * math.cos(math.radians(turn)), 0., -1. - side * math.sin(math.radians(turn))]
    rotate = event.action('TurnDialoguePoseInPlace', DIALOGUE_ACTOR, 'EventWarpToTargetActor',
                          {'ActorName': DIALOGUE_ACTOR, 'InstanceName': '', 'PositionOffset': [0., 0., 0.],
                           'OffsetBase': 1, 'TargetActorKind': 1, 'YAngle': -turn, 'ClothWarpMode': -1,
                           'IsWaitEnd': True}, show)
    align = event.action('AlignDialoguePose', DIALOGUE_ACTOR, 'EventWarpToTargetActor',
                         {'ActorName': ACTOR, 'InstanceName': '', 'PositionOffset': offset,
                          'OffsetBase': 1, 'TargetActorKind': 1, 'YAngle': 0., 'ClothWarpMode': -1,
                          'IsWaitEnd': True}, rotate)
    return event.action('HideDialoguePoseWhileItMoves', DIALOGUE_ACTOR, 'EventTriggerSetModelAlpha',
                        {'Alpha': 0.}, align)


def configure_milestone(chart, *, flag, config):
    from light_temple import set_flag

    first = chart.events[0]
    pond_round.system_speaker(chart)
    event = travel.EventGraph(chart)
    following = set_flag(event, 'FinishCombatDialogue', flag, True)
    finish(chart, stage_dialogue_pose(event, first, following, config))


def configure_revival(chart):
    from light_temple import set_flag, wait
    from light_temple_realm import FAIRY_RESCUE, PHASE_TWO_DONE

    chart.events.clear()
    event = travel.EventGraph(chart)
    resume = set_flag(event, 'ResumeFightAfterFairy', FAIRY_RESCUE, False)
    protected = event.action('ProtectLinkAfterRevival', 'Player_Event',
                             'EventTriggerPlayerSetInvincibleAfterRevivalFairy', {}, resume)
    healthy = event.action('RestoreFairyHearts', 'Player_Event', 'EventTriggerHealLife', {'Value': FAIRY_HEAL},
                           wait(event, 'LetHeartsRefill', 30, protected))
    healing = event.action('FairyHealing', 'Player_Event', 'EventTriggerEmitXLink',
                           {'ELinkKey': 'Healing_HP_Full', 'SLinkKey': 'Healing_HP_Full'}, healthy)
    recovery = wait(event, 'HoldAfterFairySavesLink', 18, healing)
    first = event.switch('KeepTheFinalBlowFatal', 'GameDataActor', 'EventQueryIsGameDataBool',
                         {0: resume, 1: recovery}, {'GameDataName': PHASE_TWO_DONE, 'Index': -1})
    finish(chart, first)


def collapse(event, following, *, final, config):
    from light_temple import set_flag, wait
    from light_temple_phantom import (ACTOR, CHARGE_EFFECT, DARK_ENERGY_EFFECT, DARK_ENERGY_FRAMES,
                                     IMPACT_EFFECT, KNOCKDOWN_GUARD, MAGIC_VOICE, RELEASE_EFFECT, STRIKE, STRIKE_VOICE)
    from light_temple_realm import FINALE_STANDING, FLOOR_Y, KNOCKDOWN_POSE_VISIBLE
    x, z = config['phantom_xz']

    def fade_dark_after(frames, next_event):
        fade_dark = event.action('FadeDarkMagic', ACTOR, 'EventTriggerXLinkFadeByKey',
                                 {'ELinkKey': DARK_ENERGY_EFFECT, 'SLinkKey': '', 'IsKill': True}, next_event)
        return wait(event, 'LetDarkMagicLinger', frames, fade_dark)

    follow_through, recovery_frames = 18, 30
    recovery_duration = follow_through + recovery_frames

    def recover_from_strike(next_event):
        recover = boss_animation(event, 'GanondorfRecoversFromStrike', 'SpearAttack_End',
                                 wait(event, 'FinishStrikeRecovery', recovery_frames, next_event))
        return wait(event, 'FinishSpearFollowThrough', follow_through, recover)

    if final:
        closeup = shot(event, 'FrameLinkAloneBeforeTheTriforce', [x - 3.45, FLOOR_Y + 3.2, z + 1.6],
                       [x - 2.5, FLOOR_Y + .23, z], 0, 35.,
                       wait(event, 'HoldOnFallenLinkBeforeTheTriforce', FALLEN_LINK_CLOSEUP_FRAMES, following))
        hold = wait(event, 'HoldLinkStill', HOLD_AFTER_DEATH_FRAMES, closeup)
        retire = set_flag(event, 'RetireKnockdownStandingPose', KNOCKDOWN_POSE_VISIBLE, False, hold)
        stand = set_flag(event, 'ShowGanondorfsFinalStandingPose', FINALE_STANDING, True, retire)
        body = shot(event, 'FrameFallenLinkAfterBlow', [x - 3.4, FLOOR_Y + 1.4, z + 2.0],
                    [x - 2.5, FLOOR_Y + .4, z], 0, 45., stand)
        pause = event.action('HoldLinkOnFloor', 'Player_Event', 'EventTriggerPlayerRagdollPause', {}, body)
        settle = wait(event, 'LetLinkFinishFalling', FATAL_FALL_FRAMES - DARK_ENERGY_FRAMES, pause)
        recover = fade_dark_after(DARK_ENERGY_FRAMES - recovery_duration, knockdown_pose(event, True, settle))
        guard = boss_animation(event, 'GanondorfStandsOverLink', 'Wait', recover)
        # Let physics settle the body before holding the pose. The native
        # Dead animation can hold a frame before Link reaches the floor.
        dead = event.action('LinkDies', 'Player_Event', 'EventPlayerImmediateRagdollDown',
                            {'IsWaitEnd': False}, recover_from_strike(guard))
        voice = event.action('LinkDeathCry', 'Player_Event', 'EventTriggerEmitXLink',
                             {'ELinkKey': '', 'SLinkKey': 'FallingScream_01'}, dead)
        cue = event.action('PlayGameOverMusic', 'SoundSystemActor', 'EventTriggerStartBgmSimple',
                           {'BGMName': GAME_OVER_SCORE, 'CommandLife': 2, 'IsReleaseDucking': True}, voice)
        down = stop_battle_music(event, 'StopArenaMusic', cue)
    else:
        falling_frames = 58
        frame = shot(event, 'FrameGanondorfAndFallenLink', [x - 1.7, FLOOR_Y + 2.55, z + 5.75],
                     [x - 1.35, FLOOR_Y + 1.58, z], 24, 52., following)
        pause = event.action('HoldLinkDown', 'Player_Event', 'EventTriggerPlayerRagdollPause', {},
                             fade_dark_after(DARK_ENERGY_FRAMES - falling_frames,
                                             knockdown_pose(event, True, frame)))
        settle = wait(event, 'LetLinkFall', falling_frames - recovery_duration, pause)
        guard = boss_animation(event, 'HoldGuardOverLink', 'Wait', settle)
        down = event.action('KnockLinkDown', 'Player_Event', 'EventPlayerImmediateRagdollDown',
                            {'IsWaitEnd': False}, recover_from_strike(guard))
    shake = event.action('DarkImpactShake', 'EventCamera', 'EventTriggerRequestCameraShake',
                         {'ApplyType': 0, 'LoopEndCount': 1, 'Pattern': 0, 'IsRumbleController': True,
                          'Power': 1.65 if final else 1.35}, down)
    impact = event.action('DarkEnergyHitsLink', 'Player_Event', 'EventTriggerEmitXLink',
                          {'ELinkKey': 'Dm_HrlField_0060_AtackHit_01', 'SLinkKey': '' if final else LINK_HURT}, shake)
    burst = event.action('GanondorfReleasesDarkEnergy', ACTOR, 'EventTriggerEmitXLink',
                         {'ELinkKey': IMPACT_EFFECT, 'SLinkKey': STRIKE_VOICE}, impact)
    orb = event.action('DarkMagicSurges', ACTOR, 'EventTriggerEmitXLink',
                       {'ELinkKey': DARK_ENERGY_EFFECT, 'SLinkKey': ''}, burst)
    flash = event.action('CastDarkMagic', ACTOR, 'EventTriggerEmitXLink',
                         {'ELinkKey': RELEASE_EFFECT, 'SLinkKey': ''},
                         magic_sound(event, 'PlayStrikeDownMagicSound', wait(event, 'SpearReachesLink', 13, orb)))
    strike = boss_animation(event, 'GanondorfStrikesLink', STRIKE, flash)
    charge = event.action('GanondorfChargesSpear', ACTOR, 'EventTriggerEmitXLink',
                          {'ELinkKey': CHARGE_EFFECT, 'SLinkKey': MAGIC_VOICE},
                          wait(event, 'HoldSpearWindup', 24, strike))
    ready = boss_animation(event, 'GanondorfRaisesSpear', KNOCKDOWN_GUARD, charge)
    camera = shot(event, 'FrameSpearBlow', [x - 1.25, FLOOR_Y + 1.65, z + 4.3],
                  [x - 1.25, FLOOR_Y + 1.05, z], 0, 53., fade(event, 'ShowSpearBlow', 'In', ready, length=0))
    center = event.action('CenterGanondorfForBlow', ACTOR, 'EventWarpToHomeMatrix', {'IsWaitEnd': True}, camera)
    sword = event.action('KeepSwordInHandForBlow', 'Player_Event', 'EventPlayerDrawn',
                         {'EquipmentSlot': 0, 'IsDrawnImmediate': True}, center)
    stage = event.action('FaceLinkTowardGanondorf', 'Player_Event', 'EventPlayerWarpToTargetPosAndRot',
                         {'Position': [x - 2.5, FLOOR_Y, z], 'YAngle': 90., 'EnableInAir': False,
                          'UseDemoWait': True, 'ASCommand': 'EvtWait', 'ClothWarpMode': 0,
                          'IsWaitEnd': True}, sword)
    return fade(event, 'CutToSpearBlow', 'Out', stage, length=0)


def keep_combat_stance(event, following):
    return event.action('KeepLinkDrawnAtEventStart', 'Player_Event', 'EventTriggerPlayerEventStartWithDrawn',
                        {}, following)


def configure_knockdown(chart, *, config):
    from light_temple import set_flag, wait
    from light_temple_realm import FIRST_FALL_SHOWN, PHASE_TWO_READY

    first, _, get_up, waiting = chart.events
    pond_round.system_speaker(chart)
    event = travel.EventGraph(chart)
    ready = set_flag(event, 'ReleaseSecondRound', PHASE_TWO_READY, True)
    restore = knockdown_pose(event, False, ready)
    stand = event.action('LinkGetsUp', 'Player_Event', 'EventPlayerStandUp',
                         {'IsWaitEnd': True}, return_to_player(event, wait(event, 'SettleAfterKnockdown', 12, restore)))
    unpause = event.action('ReleaseKnockdown', 'Player_Event', 'EventTriggerPlayerRagdollUnpause', {}, stand)
    after(waiting, wait(event, 'GiveLinkAMoment', 36, unpause))
    after(chart.events[1], wait(event, 'BeatBeforeGetUp', 24, get_up))
    down = collapse(event, first, final=False, config=config)
    finish(chart, keep_combat_stance(event, set_flag(event, 'StartFirstKnockdown', FIRST_FALL_SHOWN, True, down)))


def fairy_wave_positions(center, apothem):
    yield [center[0], center[1] + .4, center[2]]
    for side in range(6):
        angle = side * math.tau / 6.
        yield [center[0] + apothem * .8 * math.cos(angle), center[1] + .4,
               center[2] + apothem * .8 * math.sin(angle)]


def banish_fairies(event, config, center, voice_home, warning, following):
    from light_temple import DARK_MAGIC_BURST, DARK_WITNESS_MAGIC, set_flag, wait
    from light_temple_phantom import (ACTOR, CHARGE_EFFECT, KNOCKDOWN_GUARD,
                                     OPENING_VOICE, RELEASE_EFFECT, STRIKE_VOICE)
    from light_temple_realm import (FAIRIES_BANISHED, FAIRY_BANISH_COUNT, FAIRY_BANISH_ORDER,
                                   FAIRY_INSTANCES, fairy_positions)
    from pond_prize import set_int

    bind_nearest(event, DARK_WITNESS_MAGIC)

    def move_voice(name, position, next_event):
        return event.action(name, OPENING_VOICE, 'EventTriggerWarpToTargetPosAndRot',
                            {'Position': position, 'YAngle': 0., 'ClothWarpMode': 0}, next_event)

    def move_ignition(name, position, next_event):
        return event.action(name, MAGIC_SOUND_ACTOR, 'EventTriggerWarpToTargetPosAndRot',
                            {'Position': position, 'YAngle': 0., 'ClothWarpMode': 0}, next_event)

    def pulse(label, point, next_event):
        burst = event.action('PulseBanishment' + label, DARK_WITNESS_MAGIC, 'EventTriggerEmitXLink',
                             {'ELinkKey': DARK_MAGIC_BURST, 'SLinkKey': ''}, next_event)
        return event.action('MoveBanishment' + label, DARK_WITNESS_MAGIC, 'EventTriggerWarpToTargetPosAndRot',
                            {'Position': point, 'YAngle': 0., 'ClothWarpMode': 0}, burst)

    reset = move_ignition('ReturnIgnitionSoundToArena', [center[0], center[1] + 1., center[2]], following)
    wave = wait(event, 'HoldOnEmptyArena', 40, move_voice('ReturnGanondorfVoice', voice_home, reset))
    positions = dict(zip(FAIRY_INSTANCES, fairy_positions(center), strict=True))
    for count, fairy in reversed(tuple(enumerate(FAIRY_BANISH_ORDER, 1))):
        hold = wait(event, 'HoldBanishment' + fairy, FAIRY_EXTINCTION_FRAMES, wave)
        extinguish = set_int(event, 'Extinguish' + fairy, FAIRY_BANISH_COUNT, count, hold)
        if count % 5 == 0:
            extinguish = event.action('PlayBanishment' + fairy, OPENING_VOICE, 'EventTriggerEmitXLink',
                                     {'ELinkKey': '', 'SLinkKey': MAGIC_BLAST}, extinguish)
        wave = pulse(fairy, positions[fairy], extinguish)
    wave = set_flag(event, 'BeginFairyBanishment', FAIRIES_BANISHED, True, wave)
    wave = set_int(event, 'ResetFairyBanishCount', FAIRY_BANISH_COUNT, 0, wave)
    points = tuple(fairy_wave_positions(center, config['platform_apothem_m']))
    for index, point in reversed(tuple(enumerate(points, 1))):
        label = f'Arena{index:02d}'
        beat = wait(event, 'HoldBanishment' + label, FAIRY_WAVE_STEP_FRAMES, wave)
        if index % 3 == 1:
            beat = magic_sound(event, 'PlayBanishment' + label, beat)
        wave = pulse(label, point, beat)
    release = event.action('GanondorfReleasesFairyBanishment', ACTOR, 'EventTriggerEmitXLink',
                           {'ELinkKey': RELEASE_EFFECT, 'SLinkKey': ''},
                           magic_sound(event, 'PlayFairyBanishmentCast', wave))
    charge = event.action('GanondorfChargesFairyBanishment', ACTOR, 'EventTriggerEmitXLink',
                          {'ELinkKey': CHARGE_EFFECT, 'SLinkKey': ''},
                          magic_sound(event, 'PlayFairyBanishmentCharge',
                                      wait(event, 'HoldFairyBanishmentCharge', 20, release)))
    prepare = boss_animation(event, 'GanondorfGathersBanishmentMagic', KNOCKDOWN_GUARD, charge)
    warning_pose = stage_dialogue_pose(event, warning, prepare, config)
    shout = event.action('GanondorfShoutsBeforeBanishment', ACTOR, 'EventTriggerEmitXLink',
                         {'ELinkKey': '', 'SLinkKey': STRIKE_VOICE}, warning_pose)
    eye = [center[0] + 17.25, center[1] + 15.65, center[2] + 16.5]
    aim = [center[0], center[1] + 1.35, center[2]]
    source = [a + .12 * (b - a) for a, b in zip(eye, aim, strict=True)]
    blast = event.action('OpenFairyBanishmentWithBlast', OPENING_VOICE, 'EventTriggerEmitXLink',
                         {'ELinkKey': '', 'SLinkKey': MAGIC_BLAST}, shout)
    return shot(event, 'FrameArenaAndFairyRing', eye, aim, 0, 51.4,
                move_voice('BringBanishmentSoundToCamera', source,
                           move_ignition('BringIgnitionSoundToCamera', source, blast)))


def transfer_triforce(event, config, following):
    from light_temple import set_flag, wait
    from light_temple_phantom import OPENING_VOICE
    from light_temple_realm import FLOOR_Y, TRIFORCE, TRIFORCE_VISIBLE, triforce_path

    bind_nearest(event, TRIFORCE)
    laugh = event.action('GanondorfLaughs', OPENING_VOICE, 'EventTriggerEmitXLink',
                         {'ELinkKey': '', 'SLinkKey': LAUGH},
                         wait(event, 'LetTheLaughFinish', LAUGH_FRAMES, following))
    hidden = set_flag(event, 'HideAbsorbedTriforce', TRIFORCE_VISIBLE, False, laugh)
    path = triforce_path(config)
    x, z = config['phantom_xz']
    positions = []
    for start, end, frames in zip(path[:-1], path[1:], TRIFORCE_LEG_FRAMES, strict=True):
        for elapsed in range(TRIFORCE_STEP_FRAMES, frames + 1, TRIFORCE_STEP_FRAMES):
            linear = elapsed / frames
            eased = linear * linear * (3. - 2. * linear)
            positions.append([a + (b - a) * eased for a, b in zip(start, end, strict=True)])
    transfer = event.action('TriforceDisappearsIntoGanondorf', TRIFORCE, 'EventTriggerStartFadeOut',
                            {'FadeFrame': 8}, wait(event, 'FinishTriforceAbsorption', 10, hidden))
    # Keep Link in view as the camera follows the relic toward Ganondorf.
    tracking_step = 3 * TRIFORCE_LEG_FRAMES[0] // (5 * TRIFORCE_STEP_FRAMES)
    approach_step = sum(TRIFORCE_LEG_FRAMES[:2]) // TRIFORCE_STEP_FRAMES
    for index, position in reversed(tuple(enumerate(positions, 1))):
        heading = 22. * math.sin(math.pi * index / len(positions))
        if index == approach_step:
            transfer = wait(event, 'HoldTriforceBeforeAbsorption', 12, transfer)
        transfer = event.action(f'MoveTriforce{index:02d}', TRIFORCE, 'EventTriggerWarpToTargetPosAndRot',
                                {'Position': position, 'YAngle': heading, 'ClothWarpMode': 0},
                                wait(event, f'HoldTriforce{index:02d}', TRIFORCE_STEP_FRAMES, transfer))
        if index == tracking_step:
            transfer = shot(event, 'FollowTriforceTowardGanondorf', [x - 1.25, FLOOR_Y + 2.55, z + 4.65],
                            [x - 1.1, FLOOR_Y + 1.65, z - .3], 40, 52., transfer, wait_end=False)
    reveal = set_flag(event, 'RevealLinksTriforce', TRIFORCE_VISIBLE, True,
                      wait(event, 'LetTriforceAppear', 8, transfer))
    return shot(event, 'FrameTriforceTransfer', [x - 1.45, FLOOR_Y + 2.30, z + 3.65],
                [x - 1.25, FLOOR_Y + 1.2, z - .3], 20, 53., reveal)


def configure_fall(chart, *, config, center, link):
    from light_temple import FINISHED_ONCE, set_flag, wait
    from light_temple_realm import FINALE_SHOWN, OPENING_EYE_HEIGHT, ending_ganondorf, opening_ganondorf
    from light_temple_phantom import OPENING_VOICE
    import light_temple_finale as finale

    enough, no_more_chances, first, last, zelda, dark_world, fallen, thank_you, fate, what_if, wake, jump = chart.events
    after(dark_world, None)
    chart.events = [no_more_chances, first, last, zelda, dark_world]
    talk.name_dialogue(chart, GANONDORF)
    original = fallen.data.actor.v
    original.identifier.name = 'SystemTextNPC'
    original.params.data.pop('ExceptionalBindType', None)
    chart.events.extend((enough, fallen, thank_you, fate, what_if, wake, jump))
    event = travel.EventGraph(chart)
    bind_nearest(event, OPENING_VOICE)
    after(fallen, wait(event, 'LetFallenHeroCardLinger', 180, thank_you))
    choose = finale.escape_choice(event, fate, what_if, wake, jump)
    after(thank_you, set_flag(event, 'UnlockTempleReplays', FINISHED_ONCE, True,
                             wait(event, 'WaitBeforeTheFateChoice', 300, choose)))
    dark = fade(event, 'FadeToBlack', 'Out', wait(event, 'HoldOnBlack', 75, fallen), length=3)
    lingering = wait(event, 'HoldOnFallenLink', 210, dark)
    body = shot(event, 'PullBackFromFallenLink', [-3.3, 2., 2.6], [0., .42, 0.],
                140, 46., lingering, actor='Player_Event')
    laugh_again = event.action('GanondorfLaughsAgain', OPENING_VOICE, 'EventTriggerEmitXLink',
                               {'ELinkKey': '', 'SLinkKey': LAUGH},
                               wait(event, 'LetTheSecondLaughFinish', LAUGH_FRAMES, body))
    after(dark_world, wait(event, 'PauseAfterDarkWorld', OPENING_PAUSE_FRAMES, laugh_again))
    after(zelda, wait(event, 'PauseAfterZeldasTriforce', OPENING_PAUSE_FRAMES, dark_world))
    x, boss_y, z = ending_ganondorf(config)
    final_words = shot(event, 'FrameGanondorfsFinalWords', [x - 3.1, boss_y + 1.83, z + 1.15],
                       [x, boss_y + 1.55, z], 85, 62.,
                       wait(event, 'PauseAfterSavedThem', OPENING_PAUSE_FRAMES, last), wait_end=False)
    after(first, final_words)
    after(last, wait(event, 'PauseAfterLetThemCall', OPENING_PAUSE_FRAMES, zelda))
    speech = shot(event, 'FrameGanondorfOverLink', [x - 3.1, boss_y + 1.48, z + 1.15],
                  [x, boss_y + 1.08, z], 40, 62., first)
    draw_power = transfer_triforce(event, config, speech)
    down = collapse(event, draw_power, final=True, config=config)
    after(no_more_chances, down)
    voice_x, voice_y, voice_z = opening_ganondorf(config, link)
    wave = banish_fairies(event, config, center, [voice_x, voice_y + OPENING_EYE_HEIGHT, voice_z],
                         enough, no_more_chances)
    finish(chart, keep_combat_stance(event, set_flag(event, 'StartFallenHeroEnding', FINALE_SHOWN, True, wave)))


def configure_navi_hint(chart):
    speaker, = chart.actors
    speaker.identifier.name = 'Npc_Navi'
    speaker.params.data.pop('ExceptionalBindType', None)
    speaker.params.data['IsBindNearestActor'] = True


def compile_assets(destination, config, link, center):
    from light_temple_realm import ARRIVAL, CLASH_SHOWN, FINAL_WARNING_SHOWN, WOUND_SHOWN

    for flow, cards, configure in (
            (ARRIVAL, (*OPENING, FAIRY_PROMISE), partial(configure_opening, config=config, link=link, center=center)),
            (CLASH, CARDS[CLASH], partial(configure_milestone, flag=CLASH_SHOWN, config=config)),
            (WOUND, CARDS[WOUND], partial(configure_milestone, flag=WOUND_SHOWN, config=config)),
            (KNOCKDOWN, CARDS[KNOCKDOWN], partial(configure_knockdown, config=config)),
            (FINAL_WARNING, CARDS[FINAL_WARNING], partial(configure_milestone, flag=FINAL_WARNING_SHOWN, config=config)),
            (FALL, (*CARDS[FALL], 'Fate', 'WhatIf', 'Wake', 'Jump'),
             partial(configure_fall, config=config, center=center, link=link)),
            (REVIVE, ('Unused',), configure_revival),
            (NAVI_HINT, ('Hint',), configure_navi_hint)):
        talk.compile_assets(flow, destination, talk.message_file(flow), tuple(cards), configure=configure)


def build_fairy_note(maps, tables, resource, raw, api):
    from encounters import clone_pack

    def hide_note(_source, components, _param, _private):
        # Keep the model-free note's board style and Book_Base dialogue performer.
        components.update(AttentionSenderRef='', AIScheduleRef='', ELinkRef='', BeforehandLoadEventRef='')

    path, data = clone_pack('HrlField_Note_00', resource, tables, raw, api, hide_note, name=FAIRY_NOTE)
    maps[path] = data


def build_mirages(maps, tables, resource, raw, api):
    from ainb import AINB

    import character_idle
    from lake_talk import make_speaker
    from light_temple import EVENT_NPC, SAGES, SHEIK_SOURCE, SHEIK_IDLE
    from light_temple_realm import MIRAGES

    impa, *middle_sages, _rauru = SAGES
    disguises = ((SHEIK_SOURCE, SHEIK_IDLE), *((sage[1], sage[-1]) for sage in (*middle_sages, impa)))
    sources = {}
    for actor, (native, idle) in zip(MIRAGES, disguises, strict=True):
        compiled = {f'AI/{actor}.root.ainb': AINB.from_dict(character_idle.graph(idle)).to_binary()}
        maps.update(make_speaker(actor, native, None, idle, compiled, tables, resource, raw, api, passive=True,
                                 event_performer=(impa[1], EVENT_NPC)))
        sources[actor] = native
    return sources
