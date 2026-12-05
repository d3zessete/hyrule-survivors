"""Ganondorf's appearance on a grounded Phantom Ganon combat actor."""
import math
from pathlib import Path

import carpenter_flags as flags
import character_idle
import character_talk as talk
from encounters import clone_pack
import light_temple_echo as echo
from light_temple_motion import build_motion


ACTOR = 'LightTemple_GroundedPhantomGanon'
STANDING_ACTOR = 'LightTemple_RealmGanondorfStanding'
DIALOGUE_ACTOR = 'LightTemple_GanondorfDialogue'
OPENING_VOICE = 'LightTemple_RealmGanondorfVoice'
SOURCE = 'Enemy_DungeonBoss_PhantomGanon'
APPEARANCE = 'Dm_Npc_Gerudo_Ganondorf'
VOICE_SOURCE = 'Enemy_DungeonBoss_Ganondorf'
VOICE_PARAM = f'Component/SLink/{VOICE_SOURCE}.engine__component__SLinkParam.bgyml'
VOICE_TYPE = f'Component/VoiceParam/{VOICE_SOURCE}.game__component__VoiceParam.bgyml'
XLINK_PARAM = 'Component/XLink/Ganondorf.engine__component__XLinkParam.bgyml'
EFFECT_PARAM = f'Component/ELink/{VOICE_SOURCE}.engine__component__ELinkParam.bgyml'
IMPACT_EFFECT = 'SpecialAttackStrong_Impact'
CHARGE_EFFECT = 'SpecialAttackStrong_Charge'
RELEASE_EFFECT = 'SpecialAttackStrong_Start'
# The runtime ELink call table uses this spelling for the attack burst.
ATTACK_RELEASE_EFFECT = 'SpecialAtatckStrong_Start'
DARK_ENERGY_EFFECT = 'SpecialAttackStrong_Loop'
DARK_ENERGY_FRAMES = 120
# Use the original final-battle SLink keys, including the stock spelling.
CHARGE_VOICE = 'Ganondorf_AttackSCarge'
STRIKE_VOICE = 'Ganondorf_AttackS'
MAGIC_VOICE = 'Ganondorf_ChargeMagicBall'
WOUNDED_VOICE = 'Ganondorf_SwordDamage'
SOURCE_SCENE = 'Banc/ForestTemple/ForestTemple_Static.bcett.byml.zs'
SOURCE_HASH = 576026214364883467
SHAPE = SOURCE + '_Standing'
AS_PATH = f'AS/{ACTOR}.root.asb'
ROOT = f'AI/{ACTOR}.root.ainb'
CCT = f'Phive/CharacterControllerParam/{SOURCE}_Cct.phive__CharacterControllerParam.bgyml'
GROUND_CCT = 'Phive/CharacterControllerParam/EnemyBase.phive__CharacterControllerParam.bgyml'
GROUND_SHAPE = f'Phive/ShapeParam/{VOICE_SOURCE}_Standing.phive__ShapeParam.bgyml'
FOOT_IK_SOURCE = 'Enemy_MiddleBoss_GerudoThief'
FOOT_IK = f'Phive/FootIKParam/{FOOT_IK_SOURCE}.phive__FootIKParam.bgyml'
GROUNDED_FOOT_IK = f'Phive/FootIKParam/{ACTOR}.phive__FootIKParam.bgyml'
FOOT_IK_BASE = 'Phive/FootIKParam/EnemyDefault.phive__FootIKParam.bgyml'
LOCOMOTION_CLIP = 'Run_F'
HELPER_BONES = 'Phive/HelperBoneParam/Npc_Gerudo_GEU_Ganondorf_Child.phive__HelperBoneParam.bgyml'
LIFE = f'Life/LifeParameters/{SOURCE}.game__life__LifeParameters.bgyml'
ATTACK = f'GameBalance/AttackParam/{SOURCE}.game__gamebalance__AttackParam.bgyml'
DAMAGE = 'Life/DamageParameters/Enemy_Lizalfos.game__life__DamageParameters.bgyml'
MELEE_REACTION = 'GameBalance/AttackParam/Enemy_Lizalfos.game__gamebalance__AttackParam.bgyml'
DEATH = 'Component/DeathParam/EnemyCommonAIDie.game__component__DeathParam.bgyml'
WOUND_COUNT = 'LightTemple_RealmWoundCount'
# Keep this Boolean's existing GameData slot reserved.
WOUND_LATCH = 'LightTemple_RealmDamageLatched'
HIT_STREAK = 'LightTemple_RealmHitStreak'
HITS_PER_PHASE = 15
MAX_LIFE = 64
ONE_HEART = 4
MELEE_DAMAGE = 3 * ONE_HEART
STRIKE = 'SpearAttack_Hit'
STAGGER = 'SmallDamage'
KNOCKDOWN_GUARD = 'SpearAttack_Return'
STANDING_PROJECT = 'Dm_TimeTemple_0040_Npc_Gerudo_GEU_Ganondorf_Child'
STANDING_CLIP = 'C10_00-Npc_Gerudo_GEU_Ganondorf_Child-A-0'
STANDING_SOURCE_AS = 'AS/Dm_TimeTemple_0040_Ganondorf.root.asb.zs'
STANDING_AS = f'AS/{STANDING_ACTOR}.root.asb'
MOTION_PROJECT = 'LightTemple_Ganondorf_Animation'
RECOVERY_CLIP = 'LightTemple_RecoveryWait'
RUN_CLIP = 'LightTemple_GanondorfRun'
MOTION_ANIMATION = f'Model/{MOTION_PROJECT}.anim.bfres'
CLIPS = (('Wait', 11, 'Wait'), (STAGGER, 23, 'Parry_Back_St'),
         (KNOCKDOWN_GUARD, 17, 'Attack_Spear_Ready_Lp'),
         ('SpearAttack_Ready', 16, 'Attack_Spear_Ready_St'),
         (STRIKE, 18, 'Attack_Spear_St'), ('SpearAttack_End', 68, 'Attack_Spear_Ed_R'))
ATTACK_RANGE = 3.1
STRIKE_RADIUS = .58
STRIKE_HEIGHT = .90
STRIKE_START = .45
STRIKE_END = 2.72
LEASH = 8.4
FOOT_CLEARANCE = .03
DECK_CLEARANCE = .02
HEIGHT_TOLERANCE = .20
TURN_FRAMES = 8
TEMPLE_RUN_MPS = 4.0
GARDEN_RUN_MPS = 4.5
PURSUIT_HOP_FRAMES = 60
PURSUIT_HOP_DISTANCE = 1.
GARDEN_MIN_CHASE_PROGRESS = .30
GARDEN_CHASE_SAMPLE = 'GardenChaseStartXZ'
GARDEN_TURN_LIMIT = 600
GARDEN_TURN_TIMED_OUT = 'GardenTurnTimedOut'
GARDEN_REFILL_RETRY_FRAMES = 12
STAGGER_FRAMES = 18
WINDUP_FRAMES, THRUST_FRAMES, RECOVERY_FRAMES, COOLDOWN_FRAMES = 32, 26, 32, 108
CONTACT_START, CONTACT_FRAMES = 8, 9
GUARD_BLEND_FRAMES = 2.0
TELEPORT_INTERVAL = 360
TELEPORT_HITS = 3
TELEPORT_DISTANCE = 2.35
TELEPORT_EDGE_MARGIN = .75
TELEPORT_SETTLE_FRAMES = 3
TELEPORT_LOCKOUT_FRAMES = 60
TELEPORT_STRIKE_SCALE = 1.25
BOSS_MUSIC_SYNC_FRAMES = 30
SOUND_AI = 'SoundSystemActor.event.root'

WAIT_AI = '_LocalModule_a8365e20ba42.module'


def battle_graph(templates, center, apothem=None, *, garden_bounds=None, garden_spawn=None, garden_fallback=None):
    import light_temple_finale as finale
    import light_temple_realm as realm

    rematch = garden_bounds is not None
    graph = echo.actor_graph(finale.BOSS if rematch else ACTOR, templates)
    self_pos = graph.native('AISchedule.action.ReflectFlyMove.module', 'QueryActorGetPosition')
    player = graph.native('GameSystemActor.event.root', 'QueryActorSearchByName', ActorName='Player')
    target_pos = graph.player_position()
    delta = graph.native('AISchedule.decideRoamTarget.module', 'QueryMathSubVector3f',
                         InputA=target_pos, InputB=self_pos)
    xyz = graph.native('DungeonBossCommon.event.root', 'QueryMathVector3fGetElements', Vector=delta)
    flat = graph.native('Animal_Cucco.action.Stop.module', 'QueryMathMakeVector3fFromXYZ',
                        X=(xyz, 0), Y=0., Z=(xyz, 2))
    direction = graph.native('AISchedule.action.ReflectFlyMove.module', 'QueryMathNormalizeVector', Vector3f=flat)

    def within(a, b, limit):
        distance = graph.native('AISchedule.action.ReflectFlyMove.module', 'QueryMathCalcVectorDistance',
                                FromVector=a, ToVector=b)
        return graph.native('DungeonBossCommon.event.root', 'QueryMathLessOrEqualF32', F32=distance, F32Base=limit)

    def play(command, blend=5.0, *, restart=False):
        inputs = character_idle.graph(command)['Nodes'][0]['Parameters']['Inputs']
        booleans = {pin['Name']: pin for pin in inputs['Bool']}
        booleans['BusyUntilFinished']['Default Value'] = False
        booleans['IsIgnoreSameCommand']['Default Value'] = not restart
        next(pin for pin in inputs['Float'] if pin['Name'] == 'ForceFadeInFrame')['Default Value'] = blend
        return graph.add('UserDefined', 'ExecuteASPlayByPlug', inputs=inputs)

    def timed(frames, *actions):
        # A completed one-shot must not end the movement or strike window.
        # The timer is the only branch that returns success.
        held = [graph.sequence(action, graph.sequence(graph.wait_frames(1), loop=True)) for action in actions]
        return graph.parallel(graph.wait_frames(frames), *held, result_policy=1)

    def wait_until(condition):
        return graph.native(WAIT_AI, 'ExecuteWaitInputTrue', Input=condition)

    def compare(a, b):
        return graph.native('Enemy_Lizalfos_LandBattle.actionseq.root', 'QueryMathLessOrEqualS32', S32=a, S32Base=b)

    def emit(key, *, effect=False, sound=True):
        return graph.native('Common.event.root', 'OneShotXLinkSearchAndEmit',
                            ELinkCall=effect, SLinkCall=sound, XLinkKeyName=key)

    def choose_magic(magical, plain):
        # Hold the roll across the whole move so its windup, impact and any
        # teleport all agree on whether to use the effect.
        choice = graph.add('Element_RandomSelector',
                           children=[magical['Node Index'], plain['Node Index']],
                           props={'Int': [talk.prop('JudgeTiming', 0), talk.prop('NumHistory', 0),
                                          talk.prop('NumSharedHistory', 0)],
                                  'Bool': [talk.prop('ChildFrameSync', False),
                                           talk.prop('IsNoSelectWhenChildBusy', True)]})
        for branch, weight in zip(choice['Plugs']['Child'], (1., 2.), strict=True):
            branch['Weight'] = weight
        return choice

    def clear_dark_energy():
        return graph.native('Common.event.root', 'OneShotXLinkFadeByKey',
                            IsELink=True, IsSLink=False, IsKill=True, KeyName=DARK_ENERGY_EFFECT)

    def no_hit(disabled):
        return graph.native('PhantomGanon.action.rushattack.module', 'OneShotChangeForceNoHitModeRigidBody',
                            IsNoHit=disabled, RigidBody=weapon)

    weapon = graph.native('PhantomGanon.action.rushattack.module', 'QueryPhysicsGetRigidBodyByControllerAndBodyName',
                          ControllerName='Atk', RigidBodyName='Body')
    face = graph.native('AISchedule.action.ReflectFlyMove.module', 'ExecutePhysicsSetForwardDir', Vector=direction)
    speed = graph.native('AISchedule.action.ReflectFlyMove.module', 'ExecutePhysicsCctSetForwardSpeedMps',
                         SpeedMps=GARDEN_RUN_MPS if rematch else TEMPLE_RUN_MPS)
    standing = play('Wait')
    settle_pose = timed(2, standing)
    leave_chase = graph.write(realm.PURSUING, False)
    chase = graph.sequence(graph.write(realm.PURSUING, True), timed(TURN_FRAMES, play('Run'), face, speed))
    stop = graph.native('Cct.ResetForwardSpeed.module', 'OneShotPhysicsCctSetForwardSpeedMps', SpeedMps=0.)
    # The arena rails stop Link. This leash keeps the enemy on the platform.
    in_reach = within(self_pos, target_pos, ATTACK_RANGE)
    # Only the Sacred Realm needs to reserve health for its scripted fairies.
    player_life = graph.native('GameSystemActor.event.root', 'QueryLifeGetLifeByActor', Actor=player)
    can_hit = compare(1 if rematch else ONE_HEART, (player_life, 1))
    needs_rescue = compare((player_life, 1), 0 if rematch else ONE_HEART - 1)
    rate = 1.
    if not rematch:
        damage_budget = graph.native('DungeonBossCommon.action.interruptchancetime.module', 'QueryMathSubS32',
                                     InputA=(player_life, 1), InputB=1)
        budget_float = graph.native('NpcZoraRutoChild.action.ExecuteActTogetherReaction.module',
                                    'QueryGenericCastS32ToF32', Input=damage_budget)
        ratio = graph.native('BongoBongo.CctSetAjustForwardSpeed.module', 'QueryMathDivF32',
                             InputA=budget_float, InputB=float(MELEE_DAMAGE))
        rate = graph.native('AISchedule.action.ReflectFlyMove.module', 'QueryMathClampF32', Min=0., Max=1., Value=ratio)
    contact = graph.native('Enemy_Stinger.action.basicattack.module', 'ExecuteSensorHitSetupAttack',
                           AttackType=1, DamageRate=rate)
    arm = graph.select(can_hit, no_hit(False), no_hit(True))
    monitor = graph.sequence(graph.select(can_hit, graph.dummy(), no_hit(True)), graph.wait_frames(1), loop=True)
    window = graph.sequence(graph.wait_frames(CONTACT_START), arm, graph.wait_frames(CONTACT_FRAMES), no_hit(True))
    strike_pose = play(STRIKE, blend=3.0)
    strike_voice = emit(STRIKE_VOICE)
    windup_pose = play('SpearAttack_Ready')
    charge_voice = emit(CHARGE_VOICE)
    clear_streak = graph.native('GameDataActor.event.root', 'OneShotSetNonStructGameDataInt',
                                GameDataFullName=HIT_STREAK, GameDataIndex=-1, Value=0)

    # Blend from the spear thrust into guard at impact while the hit sensor
    # runs its full window.
    guard_on_contact = graph.sequence(graph.wait_frames(CONTACT_START),
                                      play(KNOCKDOWN_GUARD, blend=GUARD_BLEND_FRAMES, restart=True))
    guard = play(KNOCKDOWN_GUARD, blend=GUARD_BLEND_FRAMES)

    def strike_sequence(magic):
        if magic:
            aura = emit(DARK_ENERGY_EFFECT, effect=True, sound=False)
            impact = graph.sequence(graph.wait_frames(CONTACT_START), emit(IMPACT_EFFECT, effect=True, sound=False))
            cue = graph.write(realm.story.MAGIC_SOUND_PENDING, True)
            effects = graph.sequence(emit(ATTACK_RELEASE_EFFECT, effect=True, sound=False), cue), impact
        else:
            aura, effects = graph.dummy(), ()
        # Commit to the direction at the end of the windup. The sensor only
        # becomes active as the spear extends.
        thrust = graph.add('Element_SplitTiming')
        strike = timed(THRUST_FRAMES, strike_pose, guard_on_contact, contact, window, *effects, monitor)
        thrust['Plugs']['Child'] = [
            {'Node Index': node['Node Index'], 'Name': stage}
            for stage, node in (('Enter', graph.sequence(strike_voice, aura)),
                                ('Update', strike), ('Leave', no_hit(True)))
        ]
        windup = timed(WINDUP_FRAMES, windup_pose, face, emit(CHARGE_EFFECT, effect=magic, sound=False))
        return graph.sequence(stop, charge_voice, windup, thrust, no_hit(True), clear_streak)

    magical_strike, plain_strike = strike_sequence(True), strike_sequence(False)
    fade_dark = graph.sequence(graph.wait_frames(DARK_ENERGY_FRAMES - THRUST_FRAMES - RECOVERY_FRAMES),
                                clear_dark_energy())
    recovery = timed(RECOVERY_FRAMES, guard)
    cooldown = timed(COOLDOWN_FRAMES, guard, face, fade_dark)
    attack = graph.sequence(leave_chase, choose_magic(magical_strike, plain_strike), recovery, cooldown)
    floor_y = center[1] + FOOT_CLEARANCE
    deck_center = (center[0], floor_y, center[2])

    def inside_garden(xyz, allowed, outside, margin=0.):
        for axis, (lo, hi) in zip((0, 2), garden_bounds, strict=True):
            allowed = graph.select(graph.less_equal((xyz, axis), hi - margin), allowed, outside, hold=True)
            allowed = graph.select(graph.less_equal(lo + margin, (xyz, axis)), allowed, outside, hold=True)
        return allowed

    def chase_if_reachable(allowed, outside):
        return graph.select(can_chase, allowed, outside, hold=True)

    if rematch:
        # The garden's actual collision is its combat boundary. The wall
        # rectangle is only a safety check for teleports, never a leash.
        player_xyz = graph.xyz(target_pos)
        move = chase
    else:
        can_chase = within(tuple(center), target_pos, LEASH)
        move = chase_if_reachable(chase, graph.sequence(leave_chase, stop, timed(TURN_FRAMES, standing)))

    combat = graph.select(in_reach, attack, move, hold=True)
    # The ground controller normally settles on the arena deck. Keep a
    # controller-only recovery at the start of a combat turn.
    actor_xyz = graph.xyz(self_pos)
    foot = graph.native('Animal_Cucco.action.Stop.module', 'QueryMathMakeVector3fFromXYZ',
                        X=(actor_xyz, 0), Y=floor_y, Z=(actor_xyz, 2))
    level = combat
    if not rematch:
        replant = graph.sequence(leave_chase,
                                graph.native('Animal_Cucco.action.Stop.module', 'OneShotPhysicsCctChangePosition',
                                             TargetPos=foot))
        # Correct displacement between turns on the flat Sacred Realm deck.
        level = graph.select(graph.less_equal((actor_xyz, 1), floor_y - HEIGHT_TOLERANCE), replant,
                             graph.select(graph.less_equal(floor_y + HEIGHT_TOLERANCE, (actor_xyz, 1)),
                                          replant, combat, hold=True), hold=True)
    gravity = graph.native('Enemy_ShellBlade.action.enablegravity.module', 'OneShotPhysicsCctSetGravityScale',
                           GravityScale=1.)

    def receive(enabled):
        return graph.native('Enemy_Poe.utility.root', 'OneShotSensorHitToggleTgSensor', IsEnable=enabled)

    def refill():
        return graph.native('NpcCommon.event.root', 'OneShotLifeSetOwnLife', SetType=1)

    def offset(origin, heading, distance):
        flat = graph.native('ActorCommon.QueryMathWhichSideIsTargetOnDotAndCross.module',
                            'QueryXYZVectorToXZVector', Input=heading)
        unit = graph.native('AISchedule.action.ReflectFlyMove.module', 'QueryMathNormalizeVector', Vector3f=flat)
        shift = graph.native('AISchedule.action.ReflectFlyMove.module', 'QueryMathMulF32AndVector3f',
                             F32=distance, Vector=unit)
        return graph.native('ActorCommon.ExecuteSimpleCctTurn.module', 'QueryMathAddVector3f',
                            InputA=origin, InputB=shift)

    if not rematch:
        player_xyz = graph.xyz(target_pos)
    player_feet = graph.native('Animal_Cucco.action.Stop.module', 'QueryMathMakeVector3fFromXYZ',
                               X=(player_xyz, 0), Y=floor_y, Z=(player_xyz, 2))
    player_forward = graph.native('SignBoard.event.root', 'QueryMathGetActorForwardVec', Actor=player)
    behind = offset(player_feet, player_forward, -TELEPORT_DISTANCE)
    inward = graph.native('AISchedule.decideRoamTarget.module', 'QueryMathSubVector3f',
                          InputA=tuple(center), InputB=player_feet)
    inside_edge = offset(player_feet, inward, TELEPORT_DISTANCE)

    def teleport(position):
        return graph.native('Animal_Cucco.action.Stop.module', 'OneShotPhysicsCctChangePosition',
                            TargetPos=position)

    def garden_landing(position, fallback):
        # Check the courtyard surface under each destination. Casting near
        # the floor height avoids using raised scenery as a landing point.
        ground = graph.native('Kokko.action.forcereturnhome.module', 'QueryPhysicsRayCastDistanceToGroundFromPosition',
                              Position=position, RayLength=2., YOffset=.6, IsOnlyGroundAndObjectAndWater=True)
        landing = graph.look_at((ground, 1), (0., FOOT_CLEARANCE, 0.))
        warp = teleport(landing)
        warp['Properties']['Bool'][0]['Default Value'] = False
        grounded = graph.select(ground, warp, fallback, output=1, hold=True)
        return inside_garden(graph.xyz(position), grounded, fallback, margin=TELEPORT_EDGE_MARGIN)

    pursuing = graph.read(realm.PURSUING)
    not_pursuing = graph.native('BabyDodongo.brain.landbattle.module', 'QueryInvertBool', Bool=pursuing)
    hop_target = offset(foot, flat, PURSUIT_HOP_DISTANCE)
    if rematch:
        skip_hop = graph.dummy()
        hop = garden_landing(hop_target, skip_hop)
    else:
        hop_from_center = graph.native('AISchedule.decideRoamTarget.module', 'QueryMathSubVector3f',
                                       InputA=hop_target, InputB=tuple(center))
        hop = teleport(hop_target)
        hop['Properties']['Bool'][0]['Default Value'] = False
        skip_hop = graph.dummy()
        # Check the six rail planes, including the walkable area in the corners.
        for side in range(6):
            angle = side * math.tau / 6
            projection = graph.native('ActorCommon.QueryMathWhichSideIsTargetOnDotAndCross.module',
                                       'QueryMathDotVector', FromVector=hop_from_center,
                                       ToVector=(math.cos(angle), 0., math.sin(angle)))
            hop = graph.select(graph.less_equal(projection, apothem - .25), hop, skip_hop, hold=True)
    too_close = within(foot, player_feet, PURSUIT_HOP_DISTANCE)
    hop = graph.select(too_close, skip_hop, hop, hold=True)
    if not rematch:
        hop = chase_if_reachable(hop, skip_hop)
    hop = graph.select(in_reach, skip_hop, hop, hold=True)
    sample = ()
    after_chase = hop
    if rematch:
        # A hop straight towards Link can land Ganondorf back in the same
        # pocket against the fountain, bushes or wall. Watch displacement
        # only during continuous pursuit, and use his authored spawn tile to
        # break contact with the scenery if the controller can't move.
        graph.data['Blackboard']['Vec3f'] = [{'Name': GARDEN_CHASE_SAMPLE, 'Notes': '', 'Blackboard Index': 0,
                                              'Inherit Mode': 'DontInherit', 'Default Value': (0., 0., 0.)}]

        def chase_sample(node):
            settings = {'BlackboardKey': GARDEN_CHASE_SAMPLE, 'BlackboardType': 0,
                        'OutputOnlyOnEnter': False, 'ExecuteOnce': True}
            for pins in node['Properties'].values():
                for pin in pins:
                    if pin['Name'] in settings:
                        pin['Default Value'] = settings[pin['Name']]
            return node

        take_sample = chase_sample(graph.native('AISchedule.decideRoamTarget.module',
                                                'ExecuteBlackboardSetVec3fToBlackBoard', Vector=foot))
        previous = chase_sample(graph.native('_LocalModule_8c2f0ee2e805.module', 'QueryBlackboardGetVec3f'))
        blocked = within(previous, foot, GARDEN_MIN_CHASE_PROGRESS)
        # These are the authored first-frame actor/player positions on the
        # open court. Do not raycast into the same obstruction again or put
        # the boss on top of a player currently standing in his spawn.
        spawn, alternate = tuple(garden_spawn), tuple(garden_fallback)
        back_to_spawn, other_side = teleport(spawn), teleport(alternate)
        for warp in (back_to_spawn, other_side):
            warp['Properties']['Bool'][0]['Default Value'] = False
        crowded = within(spawn, player_feet, 1.25)
        escape = graph.select(crowded, other_side, back_to_spawn, hold=True)
        after_chase = graph.select(in_reach, skip_hop, graph.select(blocked, escape, hop, hold=True), hold=True)
        sample = (take_sample,)
    advance = graph.sequence(*sample, graph.wait_frames(PURSUIT_HOP_FRAMES),
                             graph.select(pursuing, after_chase, skip_hop))
    # The normal chase still runs the same short turns. This clock survives
    # those turns, but resets as soon as an attack or other action takes over.
    pursuit_clock = graph.sequence(wait_until(pursuing),
                                   graph.parallel(wait_until(not_pursuing), advance, result_policy=1), loop=True)

    if rematch:
        relocate = garden_landing(behind, garden_landing(inside_edge, escape))
    else:
        # Near a rail, the inward landing keeps the spear within striking range.
        teleport_safe = within(deck_center, behind, apothem - TELEPORT_EDGE_MARGIN)
        relocate = graph.select(teleport_safe, teleport(behind), teleport(inside_edge), hold=True)
    teleport_due = graph.read(realm.TELEPORT_DUE)
    teleport_done = graph.native('BabyDodongo.brain.landbattle.module', 'QueryInvertBool', Bool=teleport_due)
    periodic = graph.sequence(graph.wait_frames(TELEPORT_INTERVAL), graph.write(realm.TELEPORT_DUE, True))
    clock = graph.sequence(graph.parallel(wait_until(teleport_due), periodic, result_policy=1),
                           wait_until(teleport_done), loop=True)

    mortal = graph.native('Scrub_Deku.action.interruptsmallhit.module', 'OneShotLifeSetInvincible', Bool=False)
    prevent_death = graph.native('TreasureBox.module', 'OneShotDeathSetIsRejectAllDeathReasons', IsReject=True)
    life = graph.native('DungeonBossCommon.action.interruptchancetime.module', 'QueryActorLife')
    wounds = graph.native('NpcCommon.event.root', 'QueryGetNonStructGameDataInt',
                          GameDataFullName=WOUND_COUNT, GameDataIndex=-1)

    injured = graph.native('AmosMoveToTarget.actionseq.root', 'QueryMathLessS32',
                           S32=(life, 1), S32Base=(life, 0))
    count = graph.native('GameDataActor.event.root', 'OneShotAddNonStructGameDataInt',
                         GameDataFullName=WOUND_COUNT, GameDataIndex=-1, Value=1)
    def reaches_wounds(hits, ready, otherwise):
        can_advance = graph.select(graph.read(ready), graph.dummy(), graph.write(ready, True))
        return graph.select(compare(hits, wounds), can_advance, otherwise, hold=True)

    def garden_round(link, sheik):
        # The handoff sets this after equipping Sheik. It stays set across
        # missed sealing shots but is cleared by a whole-fight retry.
        return graph.select(graph.read(finale.FIRST_SEAL_FAILED), sheik, link, hold=True)

    milestone = graph.dummy()
    if rematch:
        milestone = garden_round(reaches_wounds(finale.REQUIRED_HITS, finale.WOUNDED, milestone),
                                 reaches_wounds(finale.SHEIK_REQUIRED_HITS, finale.WOUNDED, milestone))
    else:
        for i, (ready, _, _) in enumerate(realm.BATTLE_MILESTONES, 1):
            # Descending priority if more than one threshold has been satisfied.
            milestone = reaches_wounds(i * HITS_PER_PHASE, ready, milestone)

    # A strike must move actual life off the full-health baseline. Close the
    # target during the reaction so a single damage packet never earns two hits.
    fight = graph.parallel(wait_until(injured), wait_until(needs_rescue), wait_until(teleport_due),
                           graph.sequence(level, loop=True), pursuit_clock, result_policy=1)
    increment_streak = graph.native('GameDataActor.event.root', 'OneShotAddNonStructGameDataInt',
                                   GameDataFullName=HIT_STREAK, GameDataIndex=-1, Value=1)
    streak = graph.native('NpcCommon.event.root', 'QueryGetNonStructGameDataInt',
                          GameDataFullName=HIT_STREAK, GameDataIndex=-1)
    mark_teleport = graph.write(realm.TELEPORT_DUE, True)
    no_teleport = graph.dummy()

    def reaches_streak(hits):
        return graph.select(compare(hits, streak), mark_teleport, no_teleport, hold=True)

    streak_limit = reaches_streak(TELEPORT_HITS)
    if rematch:
        streak_limit = garden_round(streak_limit, reaches_streak(finale.SHEIK_TELEPORT_HITS))
    hit_streak = graph.sequence(increment_streak, streak_limit)
    supplies = (finale.drop_low_supplies(graph, self_pos),) if rematch else ()
    react = graph.sequence(receive(False), count, hit_streak, *supplies,
                           timed(STAGGER_FRAMES, play(STAGGER), face, emit(WOUNDED_VOICE)), settle_pose, milestone)
    if rematch:
        # Retry the native refill if its one-shot was interrupted. Until
        # actual life is full the old damage packet cannot earn another hit.
        refill_clock = graph.sequence(refill(), graph.wait_frames(GARDEN_REFILL_RETRY_FRAMES), loop=True)
        ready_target = graph.sequence(receive(False), graph.parallel(wait_until(compare((life, 0), (life, 1))),
                                                                     refill_clock, result_policy=1))
    else:
        ready_target = graph.sequence(receive(False), refill(), wait_until(compare(MAX_LIFE, (life, 1))))
    end_turn = graph.sequence(leave_chase, stop, no_hit(True), clear_dark_energy(),
                              graph.select(injured, react, graph.wait_frames(1), hold=True))
    turn = graph.sequence(ready_target, receive(True), fight, end_turn)
    follow_up = graph.parallel(wait_until(injured), wait_until(needs_rescue), graph.sequence(recovery, cooldown),
                               result_policy=1)
    expanded = graph.native('Enemy_ReDead.action.crouch.module', 'ExecutePhysicsRigidBodySensorChangeScale',
                            EnterScale=TELEPORT_STRIKE_SCALE, LeaveScale=1., RigidBodySensor=(weapon, 3))
    # The stock sensor action restores its original scale at the end of this strike.
    reach = graph.parallel(expanded, graph.add('UserDefined', 'ExecuteGenericSetResultBusy'))

    def lock_on(enabled):
        return graph.native('ExecuteAttentionControlFromNearTarget.module', 'OneShotAttentionSenderChangeClientValidByName',
                            ClientName='LockOn', Bool=enabled)

    # Run the lockout alongside the warp and thrust, and restore the client
    # on leaving the scope even if the attack is interrupted.
    lockout = graph.add('Element_SplitTiming')
    lockout['Plugs']['Child'] = [
        {'Node Index': node['Node Index'], 'Name': stage}
        for stage, node in (('Enter', lock_on(False)), ('Update', graph.wait_frames(TELEPORT_LOCKOUT_FRAMES)),
                            ('Leave', lock_on(True)))
    ]
    wait_after_lockout = graph.sequence(lockout, graph.add('UserDefined', 'ExecuteGenericSetResultBusy'))

    def teleport_strike(strike, departure, arrival):
        attack = graph.sequence(relocate, graph.wait_frames(TELEPORT_SETTLE_FRAMES), arrival,
                                graph.parallel(strike, reach, result_policy=1))
        return graph.sequence(departure, graph.parallel(wait_after_lockout, attack, result_policy=1))

    teleport_attack = choose_magic(teleport_strike(magical_strike, emit(CHARGE_EFFECT, effect=True, sound=False),
                                                  emit(ATTACK_RELEASE_EFFECT, effect=True, sound=False)),
                                   teleport_strike(plain_strike, graph.dummy(), graph.dummy()))
    teleport_turn = graph.sequence(ready_target, stop, no_hit(True),
                                   graph.write(realm.TELEPORT_DUE, False), clear_streak,
                                   teleport_attack, receive(True), follow_up, end_turn)

    initiative = graph.select(teleport_due, teleport_turn, turn, hold=True)
    if rematch:
        graph.data['Blackboard']['Bool'] = [{'Name': GARDEN_TURN_TIMED_OUT, 'Notes': '', 'Blackboard Index': 0,
                                              'Inherit Mode': 'DontInherit', 'Default Value': False}]
        local = {'Int': [talk.prop('BlackboardType', 0)],
                 'String': [talk.prop('BlackboardKey', GARDEN_TURN_TIMED_OUT)]}

        def mark_timeout(value):
            return graph.add('UserDefined', 'ExecuteBlackboardSetBool', inputs={'Bool': [talk.input_value('Bool', value)]},
                             props=dict(local, Bool=[talk.prop('ExecuteOnce', True),
                                                     talk.prop('IsIgnoreNotExistsError', False)]))

        timed_out = graph.add('UserDefined', 'QueryBlackboardGetBool',
                              outputs={'Bool': [{'Name': 'Bool', 'Is Output': True}]},
                              props=dict(local, Bool=[talk.prop('OutputOnlyOnEnter', False)]))
        wounded = graph.read(finale.WOUNDED)
        battling = graph.read(finale.BATTLING)
        leave_pause = graph.native('BabyDodongo.brain.landbattle.module', 'QueryInvertBool', Bool=wounded)
        # The chase clock cannot help if the boss is stuck waiting for a
        # refill, attack or teleport callback with his hurt sensor disabled.
        # Cancel the whole turn before making him vulnerable and moving him
        # to safety. Do not rewind the round, hits, or portal cutscenes.
        unstick = graph.sequence(leave_chase, stop, no_hit(True), clear_dark_energy(), gravity, escape,
                                 graph.wait_frames(TELEPORT_SETTLE_FRAMES), refill(), receive(True), lock_on(True))
        nothing = graph.dummy()
        recover = graph.select(battling, graph.select(wounded, nothing, unstick, hold=True), nothing, hold=True)

        def bounded_turn(task):
            timeout = graph.sequence(graph.wait_frames(GARDEN_TURN_LIMIT), mark_timeout(True))
            race = graph.parallel(task, timeout, result_policy=1)
            return graph.sequence(mark_timeout(False), race, graph.select(timed_out, recover, nothing, hold=True))

        # Play one grounded strike at the entrance before restoring the normal AI.
        opening_turn = bounded_turn(graph.sequence(ready_target, magical_strike, receive(True), recovery, end_turn))
        opening = graph.sequence(emit(finale.OPENING_SHOUT), graph.wait_frames(30),
                                 graph.select(can_hit, opening_turn, graph.dummy(), hold=True))
        first_round = graph.select(graph.read(finale.FIRST_SEAL_FAILED), graph.dummy(), opening, hold=True)
        # The scene controller may recycle a stranded actor without ending
        # the round. Its pending teleport marker skips the entrance attack
        # and preserves the existing hits, including the teleport streak.
        enter = graph.select(teleport_due, graph.write(realm.TELEPORT_DUE, False),
                             graph.sequence(clear_streak, first_round), hold=True)
        pause = graph.sequence(settle_pose, wait_until(leave_pause))
        idle = graph.select(can_hit, bounded_turn(initiative), graph.wait_frames(1), hold=True)
        battle = graph.select(wounded, pause, idle, hold=True)
        graph.root(graph.sequence(gravity, stop, no_hit(True), receive(False), mortal, prevent_death, settle_pose,
                                  wait_until(graph.read(finale.BATTLING)), enter,
                                  graph.parallel(graph.sequence(battle, loop=True), clock)))
        return graph.binary()
    revival = graph.sequence(graph.write(realm.FAIRY_RESCUE, True), settle_pose)
    battle = graph.select(needs_rescue, revival, initiative, hold=True)
    battle = graph.select(graph.read(realm.FAIRY_RESCUE), graph.wait_frames(1), battle, hold=True)
    for ready, _, released in realm.BATTLE_MILESTONES:
        if released is None:
            # Hold the completed fight without restarting Wait over the
            # spear animation that the ending event plays on this actor.
            paused = graph.sequence(settle_pose, graph.add('UserDefined', 'ExecuteGenericSetResultBusy'))
        else:
            paused = graph.select(graph.read(released), battle, graph.sequence(settle_pose,
                                  wait_until(graph.read(released))), hold=True)
        battle = graph.select(graph.read(ready), paused, battle, hold=True)
    # The escape is staged. Cast from the spot without arming the hit sensor
    # or switching back into the fight's movement and damage states.
    escape_charge = timed(WINDUP_FRAMES, play('SpearAttack_Ready', restart=True), face,
                          emit(CHARGE_EFFECT, effect=True, sound=False))
    escape_release = graph.sequence(emit(ATTACK_RELEASE_EFFECT, effect=True, sound=False),
                                    emit(DARK_ENERGY_EFFECT, effect=True, sound=False),
                                    graph.write(realm.story.MAGIC_SOUND_PENDING, True))
    escape_cast = graph.sequence(stop, receive(False), no_hit(True), escape_charge,
                                  timed(THRUST_FRAMES, play(STRIKE, restart=True), escape_release),
                                  clear_dark_energy())
    battle = graph.select(graph.read(finale.ESCAPING), escape_cast, battle, hold=True)
    # Stock boss BGM requests expire without the native sync timer. Maintain
    # the battle cue while the custom AI owns the fight.
    cue = graph.native(SOUND_AI, 'OneShotSoundSetBgmGlobalPropertyString',
                       BgmPropertyName='BattleBgmName', String=realm.story.BATTLE_SCORE)
    enemy_life = graph.native(SOUND_AI, 'OneShotSoundSetBgmGlobalPropertyFloat', BgmPropertyName='EnemyLife', F32=100.)
    sync = graph.native(SOUND_AI, 'OneShotSoundStartBattleBgmNameSyncTimer')
    refresh = graph.select(graph.read(realm.FINALE_SHOWN), graph.dummy(), graph.sequence(cue, enemy_life, sync))
    music = graph.sequence(graph.select(graph.read(realm.BATTLE_STARTED), refresh, graph.dummy()),
                           graph.wait_frames(BOSS_MUSIC_SYNC_FRAMES), loop=True)
    graph.root(graph.sequence(gravity, stop, no_hit(True), receive(False), mortal, prevent_death, settle_pose, clear_streak,
                              wait_until(graph.read(realm.BATTLE_STARTED)),
                              graph.parallel(graph.sequence(battle, loop=True), clock, music)))
    return graph.binary()


def prepare(maps, tables, resource, raw, api, common, center, apothem):
    from light_temple_realm_story import NAVI_HINT

    donor = api.zstool.Sarc(raw(f'Pack/Actor/{APPEARANCE}.pack.zs'))
    model_ref = api.byml.loads(donor.read(api.fmt.actor_path(APPEARANCE)))['Components']['ModelInfoRef']
    appearance = api.byml.loads(donor.read(model_ref[1:]))
    lizalfos = api.zstool.Sarc(raw('Pack/Actor/Enemy_Lizalfos.pack.zs'))
    ganondorf = api.zstool.Sarc(raw(f'Pack/Actor/{VOICE_SOURCE}.pack.zs'))
    gerudo_thief = api.zstool.Sarc(raw(f'Pack/Actor/{FOOT_IK_SOURCE}.pack.zs'))
    grounded_cct = api.byml.loads(lizalfos.read(GROUND_CCT))
    standing = api.byml.loads(ganondorf.read(GROUND_SHAPE))
    melee, = api.byml.loads(lizalfos.read(MELEE_REACTION))['AttackParams']

    def replace(target, stock):
        target.clear()
        target.update(stock)

    def grounded(source, components, param, private):
        for component in ('ActorHolderRef', 'ASOptimize', 'BeforehandLoadEventRef', 'BSARef', 'BattlePresentationRef',
                          'RiderRef', 'ShooterRef', 'XLinkRef', 'ChemicalRef', 'ModelBindRef'):
            components.pop(component, None)
        components['ActorLogicNodeRef'] = 'Work/Logic/NodeDefinition/Node/ActorLogicSimpleActor.aidefn'
        components['ASRef'] = '?' + AS_PATH
        components['DeathRef'] = '?' + DEATH
        components['SLinkRef'] = '?' + VOICE_PARAM
        components['VoiceRef'] = '?' + VOICE_TYPE
        components['XLinkRef'] = '?' + XLINK_PARAM
        components['ELinkRef'] = '?' + EFFECT_PARAM

        components['ModelInfoRef'] = '?' + param(components['ModelInfoRef'][1:],
                                                lambda data: replace(data, appearance))

        def add_animations(data):
            data['AnimationResources'].append({'ModelProjectName': MOTION_PROJECT})

        components['AnimationRef'] = '?' + param(components['AnimationRef'][1:], add_animations)

        def attack_parameter(data):
            body = flags.name_hash('Body')
            spear, = [attack for attack in data['AttackParams'] if body in attack['AtSensors']]
            # Use the stock grounded enemy's hit reaction for routine
            # thrusts. The two scripted blows keep their larger reactions.
            for field in ('DamageAttributres', 'DamageIntensity', 'DamageType', 'KnockbackIntensity'):
                spear[field] = melee[field]
            spear.update(AttackType=flags.name_hash('Default'), IsIncrementAttackFilterID=True)
            data.update(BaseAttackPower=MELEE_DAMAGE, AttackParams=[spear])

        def game_parameters(data):
            params = data['Components']
            params['gamebalance_AttackParam'] = '?' + param(ATTACK, attack_parameter)
            hint = f'Work/Event/EventSetting/{talk.event_name(NAVI_HINT)}.engine__event__EventSettingParam.gyml'
            params['NaviAttentionParam'] = '?' + param(params['NaviAttentionParam'][1:],
                                                       lambda setting: setting.update(HintEventName=hint))

        components['GameParameterTableRef'] = '?' + param(components['GameParameterTableRef'][1:], game_parameters)

        def life(data):
            data['DamageParameters'] = api.fmt.work(DAMAGE)
            data['IsDamagedWhileInvincibile'] = True
            data.pop('HealParameters', None)
            data['LifeParameters'] = api.fmt.work(param(LIFE, lambda settings: settings.update(MaxLife=MAX_LIFE)))

        def controller(data):
            def ground(data):
                replace(data, grounded_cct)
                data.update(DefaultMoveState='OnGround', MatterRigidBodyNames=['Standing'],
                            UserContactCollectionName='Cct')

            data['PathCharacterController'] = api.fmt.work(param(CCT, ground))
            data['PathFootIK'] = api.fmt.work(GROUNDED_FOOT_IK)
            data['HelperBoneList'] = [{'Name': 'Default', 'FilePath': api.fmt.work(HELPER_BONES)}]
            data.pop('PathBoneModifier', None)
            for entry in data['ControllerSensorNamePathAry']:
                path = entry['FilePath'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
                body = 'Tgt' if entry['Name'] == 'Tgt' else 'Body'

                def one_sensor(value):
                    unit = next(unit for unit in value['RigidBodyControllerUnitAry'] if unit['Name'] == body)
                    unit.update(IsSkipTrackingWhenNoHit=False, TrackingBoneName='',
                                ShapeName='Standing' if body == 'Tgt' else 'Weapon')
                    value['RigidBodyControllerUnitAry'] = [unit]

                entry['FilePath'] = api.fmt.work(param(path, one_sensor))

            def sword_target(sensor):
                sensor.update(ShapeName='Standing', EnableLayerHitMask='EnemyReceipt')

            body_shape = next(row for row in data['ShapeNamePathAry'] if row['Name'] == 'Standing')
            shape_path = body_shape['FilePath'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
            body_shape['FilePath'] = api.fmt.work(param(shape_path, lambda value: replace(value, standing)))

            # Use the physical actor origin for both sensors. Capsule shapes
            # take endpoints, unlike shape types that accept a translation.
            weapon = next(row for row in data['ShapeNamePathAry'] if row['Name'] == 'Weapon')
            path = weapon['FilePath'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'

            def forward_hit(shape):
                radius, length = STRIKE_RADIUS, STRIKE_END - STRIKE_START
                capsule, = shape['Capsule']
                capsule.update(CenterA={'X': 0., 'Y': STRIKE_HEIGHT, 'Z': STRIKE_START},
                               CenterB={'X': 0., 'Y': STRIKE_HEIGHT, 'Z': STRIKE_END}, Radius=radius)
                transverse = (3 * radius ** 2 + length ** 2) / 12
                shape['AutoCalc'].update(
                    Center={'X': 0., 'Y': STRIKE_HEIGHT, 'Z': (STRIKE_START + STRIKE_END) / 2},
                    Min={'X': -radius, 'Y': STRIKE_HEIGHT - radius, 'Z': STRIKE_START - radius},
                    Max={'X': radius, 'Y': STRIKE_HEIGHT + radius, 'Z': STRIKE_END + radius},
                    Tensor={'X': transverse, 'Y': transverse, 'Z': radius ** 2 / 2},
                    Volume=math.pi * radius ** 2 * (length + 4 * radius / 3))

            weapon['FilePath'] = api.fmt.work(param(path, forward_hit))
            target = next(row for row in data['RigidBodySensorNamePathAry'] if row['Name'] == 'Tgt')
            path = target['FilePath'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
            target['FilePath'] = api.fmt.work(param(path, sword_target))

        def physics(data):
            path = data['ControllerSetPath'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
            data['ControllerSetPath'] = api.fmt.work(param(path, controller))

        components['LifeRef'] = '?' + param(components['LifeRef'][1:], life)
        components['PhysicsRef'] = '?' + param(components['PhysicsRef'][1:], physics)

    path, native = clone_pack(SOURCE, resource, tables, raw, api, grounded, name=ACTOR)
    stock = api.zstool.Sarc(native)
    files = {entry: stock.read(entry) for entry in stock.names()}
    feet = api.byml.loads(gerudo_thief.read(FOOT_IK))
    # Keep ankle and toe IK while letting the animation control waist
    # height through transitions between Phantom Ganon and grounded poses.
    feet['WaistControlMaxRate'] = 0.
    files[GROUNDED_FOOT_IK] = api.byml.dumps(feet)
    resource.need(GROUNDED_FOOT_IK, len(files[GROUNDED_FOOT_IK]) + 8192)
    spike = api.zstool.Sarc(raw('Pack/Actor/Enemy_Spike.pack.zs'))
    for resource_pack, entry in ((lizalfos, DAMAGE), (spike, DEATH),
                                 (ganondorf, VOICE_PARAM), (ganondorf, VOICE_TYPE),
                                 (ganondorf, XLINK_PARAM), (ganondorf, EFFECT_PARAM),
                                 (gerudo_thief, FOOT_IK_BASE), (donor, HELPER_BONES)):
        files[entry] = resource_pack.read(entry)
        resource.need(entry, max(resource.get(entry), len(files[entry]) + 8192))

    templates = {f'AI/{name}.event.root.ainb': api.zstool.Sarc(raw(f'Pack/Actor/{name}.pack.zs'))
                 for name in ('GameSystemActor', 'GameDataActor', 'SoundSystemActor')}

    class Templates:
        def read(self, entry):
            if entry in templates:
                return templates[entry].read(entry)
            return stock.read(entry) if entry in files else common.read(entry)

    actor_path = api.fmt.actor_path(ACTOR)
    actor = api.byml.loads(files[actor_path])
    ai_info = f'AI/AIInfo/{ACTOR}.engine__actor__AIInfo.bgyml'
    actor['Components']['AIInfoRef'] = '?' + ai_info
    files[actor_path] = api.byml.dumps(actor)
    files[ai_info] = api.byml.dumps({'RootAIRef': f'Work/AI/Root/{Path(ROOT).stem}.ain'})
    files[ROOT] = battle_graph(Templates(), center, apothem)
    for entry in (actor_path, ai_info, ROOT):
        resource.need(entry, len(files[entry]) + 8192)

    stock_as = f'AS/{SOURCE}.root.asb'
    animation = raw(stock_as + '.zs')
    # The mounted run and flinch put the feet more than a metre below the
    # controller. Use grounded locomotion and the same rig's upright recoil.
    animation = character_idle.direct_clip(animation, 'Run', 113, 'Run_1', replacement=RUN_CLIP)
    for command, node, clip in CLIPS:
        animation = character_idle.direct_clip(animation, command, node, clip,
                                                replacement=RECOVERY_CLIP if command == 'Wait' else None)
    maps[AS_PATH + '.zs'] = animation
    resource.need(AS_PATH, max(resource.get(stock_as), len(animation)) + 8192)
    # Wait from Phantom Ganon and Run_F from the Gerudo Thief each have a
    # 1.2x root Y scale. Both bosses keep their own model and physics.
    motion = build_motion(raw, MOTION_PROJECT, RECOVERY_CLIP, RUN_CLIP)
    maps[MOTION_ANIMATION + '.zs'] = motion
    resource.need(MOTION_ANIMATION, len(motion) + 65536)
    actor_info = next(row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == ACTOR)
    model_info = next(row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == APPEARANCE)
    actor_info.update(SLinkUserName=VOICE_SOURCE, ELinkUserName=VOICE_SOURCE,
                      ModelProjectName=model_info['ModelProjectName'],
                      ModelAabbMin=model_info['ModelAabbMin'], ModelAabbMax=model_info['ModelAabbMax'])
    actor_info['AnimationResources'] = api.byml.loads(
        files[actor['Components']['AnimationRef'].removeprefix('?')])['AnimationResources']
    game_actor_info = next(row for row in tables[api.fmt.GAMEACTORINFO] if row['__RowId'] == ACTOR)
    game_actor_info['MaxLife'] = MAX_LIFE
    maps[path] = api.zsmod.sarc_pack(files, like=native)
    resource.need(path, resource.get(path) + max(0, len(maps[path]) - len(native)))


def prepare_cutscene_poses(maps, tables, resource, raw, api):
    if STANDING_CLIP.encode() + b'\0' not in raw(STANDING_SOURCE_AS):
        raise ValueError('Missing native Temple of Time standing clip')
    native_as = f'AS/{SOURCE}.root.asb'
    animation = character_idle.direct_clip(raw(native_as + '.zs'), 'Wait', 109, 'Wait', replacement=STANDING_CLIP)
    animation = character_idle.hold_wait_frame(animation, 0.)
    maps[STANDING_AS + '.zs'] = animation
    resource.need(STANDING_AS, max(resource.get(native_as), len(animation)) + 8192)
    standing = [{'ModelProjectName': STANDING_PROJECT}]
    for name in (STANDING_ACTOR, DIALOGUE_ACTOR):
        prepare_pose_actor(name, STANDING_AS, standing, 0., maps, tables, resource, raw, api)


def prepare_pose_actor(name, as_path, animations, play_rate, maps, tables, resource, raw, api):
    from ainb import AINB
    from light_temple import EVENT_NPC, SAGES

    packs, _ = api.static_props.make(name, APPEARANCE, None, tables, resource, raw, api,
                                    radii={'calc': 24., 'display': 32., 'load': 48.})
    path, data = next(iter(packs.items()))
    stock = api.zstool.Sarc(data)
    files = {entry: stock.read(entry) for entry in stock.names()}
    actor_path = api.fmt.actor_path(name)
    anim_path = f'Component/AnimationParam/{name}.engine__component__AnimationParam.bgyml'
    ai_info = f'AI/AIInfo/{name}.engine__actor__AIInfo.bgyml'
    ai_root = f'AI/{name}.root.ainb'
    actor = api.byml.loads(files[actor_path])
    actor['Components'].update(ASRef='?' + as_path, AnimationRef='?' + anim_path, AIInfoRef='?' + ai_info)
    if name == DIALOGUE_ACTOR:
        performer = api.zstool.Sarc(raw(f'Pack/Actor/{SAGES[0][1]}.pack.zs'))
        files[EVENT_NPC] = performer.read(EVENT_NPC)
        actor['Components']['EventPerformerRef'] = '?' + EVENT_NPC
    files[actor_path] = api.byml.dumps(actor)
    files[anim_path] = api.byml.dumps({'AnimationResources': animations})
    files[ai_info] = api.byml.dumps({'RootAIRef': f'Work/AI/Root/{Path(ai_root).stem}.ain'})
    idle = character_idle.graph('Wait')
    idle['Filename'] = Path(ai_root).stem
    rate, = [pin for pin in idle['Nodes'][0]['Parameters']['Inputs']['Float'] if pin['Name'] == 'PlayRate']
    rate['Default Value'] = play_rate
    files[ai_root] = AINB.from_dict(idle).to_binary()
    for entry in (actor_path, anim_path, ai_info, ai_root):
        resource.need(entry, len(files[entry]) + 8192)
    row = next(row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == name)
    row['AnimationResources'] = animations
    maps[path] = api.zsmod.sarc_pack(files, like=data)
    resource.need(path, len(maps[path]) + 65536)


def prepare_opening_voice(maps, tables, resource, raw, api):
    from light_temple import EVENT_NPC, SAGES

    packs, _ = api.static_props.make(OPENING_VOICE, APPEARANCE, None, tables, resource, raw, api,
                                    radii={'calc': 24., 'display': 32., 'load': 48.})
    path, data = next(iter(packs.items()))
    stock = api.zstool.Sarc(data)
    files = {entry: stock.read(entry) for entry in stock.names()}
    actor_path = api.fmt.actor_path(OPENING_VOICE)
    actor = api.byml.loads(files[actor_path])
    components = actor['Components']
    files.pop(components.pop('ModelInfoRef').removeprefix('?'))
    components.update(EventPerformerRef='?' + EVENT_NPC, SLinkRef='?' + VOICE_PARAM,
                      VoiceRef='?' + VOICE_TYPE, XLinkRef='?' + XLINK_PARAM)
    files[actor_path] = api.byml.dumps(actor)
    voice = api.zstool.Sarc(raw(f'Pack/Actor/{VOICE_SOURCE}.pack.zs'))
    for entry in (VOICE_PARAM, VOICE_TYPE, XLINK_PARAM):
        files[entry] = voice.read(entry)
    performer = api.zstool.Sarc(raw(f'Pack/Actor/{SAGES[0][1]}.pack.zs'))
    files[EVENT_NPC] = performer.read(EVENT_NPC)
    for member in (actor_path, EVENT_NPC, VOICE_PARAM, VOICE_TYPE, XLINK_PARAM):
        resource.need(member, len(files[member]) + 8192)
    row = next(row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == OPENING_VOICE)
    row['SLinkUserName'] = VOICE_SOURCE
    maps[path] = api.zsmod.sarc_pack(files, like=data)
    resource.need(path, len(maps[path]) + 65536)
