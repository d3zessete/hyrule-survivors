"""Open the stock next-slash window earlier for Sheik's substituted dagger."""

from struct import unpack_from

import sheik_blade
import waystone_travel as travel

BASIC_ATTACK = 112
WAIT, LOCK_ON_WAIT = 40, 65
ADULT_AS = 'AS/Player_Adult.root.asb.zs'
SEEK = 'OneShotASSetFrame'
PLAY_IDLE = 'ExecuteASPlayByPlug'
CLEAR_PARTIAL = 'OneShotASRemoveNoMorph'
FINISHED = 'QueryASIsCurrentCommandFinished'
FRAME = 'QueryASGetCurrentFrame'
COMMAND = 'QueryASGetCurrentCommand'
CONTACT = 'QueryASGetHoldEventAtCollision'
PARTIAL_QUERY = 'QueryASCheckEnableAndSearchPartialSlot'
PARTIALS = ('Upper', 'Lower')
OWNER = 'SheikRecoveryOwner'
TOKEN = 'SheikRecoveryToken'
TICKS = 'SheikRecoveryTicks'
SPENT = 8  # The six cut commands occupy tokens 0 through 5.
SETTLED = 16
IDLE_GRACE_TICKS = 4
IDLE_BLEND = 4.
# The adult Sword branches have these AtCollision end and SwordCancel start
# markers in Player_Adult.root.baev. The finishers also open AcceptInput at 14.
# Leave one frame after contact (two on the finisher) and land just before
# SwordCancel so the engine still crosses the native cancel markers itself.
WINDOWS = (
    (('CutS1', 'CutS2', 'CutS4', 'CutS5'), 7., 8., 15.),
    (('CutS3', 'CutSF'), 13., 15., 27.),
)


def stock_slots(data):
    """Read the slot IDs from the retail v0x41b partial descriptors."""
    if unpack_from('<4sI', data) != (b'ASB ', 0x41b):
        raise ValueError('Expected the retail adult animation graph')
    count, partials = unpack_from('<II', data, 0x24)
    pool, = unpack_from('<I', data, 0x3c)
    if not 0 < partials < partials + 16 * count <= pool < len(data):
        raise ValueError('Invalid retail player partial table')
    slots = {}
    for i in range(count):
        offset, slot = unpack_from('<II', data, partials + 16 * i)
        start = pool + offset
        name = data[start:data.index(b'\0', start)].decode()
        if name in PARTIALS:
            slots[name] = slot
    if set(slots) != set(PARTIALS) or len({0, *slots.values()}) != 3 or max(slots.values()) > 15:
        raise ValueError('Unexpected retail player combat slots')
    return slots


def route_cut(graph, slots, player_pack, off, branch):
    """Sample the live main slash, or its named partial when the main slot is not slashing."""
    def recovery(partial, slot, fallback):
        command = graph.native('Player.action.grabpushpull.module', COMMAND, archive=player_pack)
        command['Properties']['Int'][0]['Default Value'] = slot
        frame = graph.native('Capstan.module', FRAME, Slot=slot)
        in_contact = graph.native('Enemy_Tentacle_Red.utility.root', CONTACT, Partial=partial)
        return graph.select_text(command, branch(partial, slot, frame, in_contact), fallback)

    active = off
    for partial in reversed(PARTIALS):
        slot = slots[partial]
        live = graph.native('EventRemoveASPartial.module', PARTIAL_QUERY, PartialName=partial)
        expected = graph.native('Animal_Cucco.action.Stop.module', 'QueryMathEqualS32', S32=live, S32Base=slot)
        active = graph.select(live, graph.select(expected, recovery(partial, slot, active), active), active)
    return recovery('', 0, active)


def action_is(graph, verb, action):
    return graph.native('Bokoblin.action.interruptfrozen.module', 'QueryBSAIsMatchActionVerb',
                        ActionA=verb, ActionB=action)


def while_sheik_slashes(graph, outfits, load_flags, player_pack, active, idle, verb, actions):
    slash = idle
    for action in actions:
        slash = graph.select(action_is(graph, verb, action), active, slash)
    drawn = graph.native(sheik_blade.DRAWN_DONOR, 'QueryEquipmentUserIsStateDrawnDynamicEquipmentSlot',
                         archive=player_pack, DynamicEquipmentSlot=sheik_blade.SWORD_SLOT)
    armed = graph.select(drawn, slash, idle)
    dagger = sheik_blade.actor_is(graph, sheik_blade.current_sword(graph), sheik_blade.ACTOR)
    selected = sheik_blade.with_blade_selected(graph, graph.select(dagger, armed, idle), idle)
    torso = graph.native(sheik_blade.PLAYER, 'QueryEquipmentUserGetStaticEquipmentGameActorLink', Slot=1)
    dressed = idle
    for outfit in outfits:
        dressed = graph.select(sheik_blade.actor_is(graph, torso, outfit), selected, dressed)
    adult = graph.select(graph.native(sheik_blade.PLAYER, 'QueryIsPlayerChild'), idle, dressed)
    adult = graph.select(graph.read(travel.ERA), idle, adult)
    ready = graph.select(graph.native('Area.root', 'QueryIsPlayingMainEvent'), idle, adult)
    for flag in load_flags:
        ready = graph.select(graph.read(flag), idle, ready)
    return ready


def guard_knockdown_seeks(graph, stock):
    """Leave the two Sacred Realm cutscene handoff swings to the game."""
    import light_temple_phantom as phantom
    import light_temple_realm as realm
    import light_temple_spell as spell

    milestones = {ready: index * phantom.HITS_PER_PHASE
                  for index, (ready, _, _) in enumerate(realm.BATTLE_MILESTONES, 1)}
    wounds = graph.native('NpcCommon.event.root', 'QueryGetNonStructGameDataInt',
                          GameDataFullName=phantom.WOUND_COUNT, GameDataIndex=-1)
    scene = graph.native('NpcCommon.event.root', 'QueryGetNonStructGameDataString64',
                         GameDataFullName=spell.CURRENT_SCENE)

    def near(flag):
        # The boss may count the hit before or after this scheduler update.
        # Block the seek on either side of the final hit's receipt.
        return graph.native('Enemy_Lizalfos_LandBattle.actionseq.root', 'QueryMathLessOrEqualS32',
                            S32=milestones[flag] - 1, S32Base=wounds)

    first, final = near(realm.PHASE_ONE_DONE), near(realm.PHASE_TWO_DONE)
    second_round, battling = graph.read(realm.PHASE_TWO_READY), graph.read(realm.BATTLE_STARTED)

    def safe_seek(fast):
        phase = graph.select(second_round, graph.select(final, stock, fast), graph.select(first, stock, fast))
        in_fight = graph.select(battling, phase, fast)
        return graph.select_text(scene, ((realm.AREA, in_fight),), fast)

    return safe_seek


def observer(graph, outfits, slots, load_flags, player_pack):
    """Advance a real cut once, and settle the pose only if its tail sticks."""
    idle = graph.dummy()

    # The token is private to the player scheduler and never touches input,
    # combat state or the stock animation blackboard.
    for key, default in ((OWNER, -1), (TOKEN, -1), (TICKS, 0)):
        entries = graph.data['Blackboard'].setdefault('S32', [])
        entries.append({'Blackboard Index': len(entries), 'Name': key, 'Notes': '',
                        'Inherit Mode': 'DontInherit', 'Default Value': default})

    def local(node, key):
        for props in node['Properties'].values():
            for pin in props:
                overrides = {'BlackboardType': 0, 'BlackboardKey': key,
                             'OutputOnlyOnEnter': False, 'ExecuteOnce': True}
                if pin['Name'] in overrides:
                    pin['Default Value'] = overrides[pin['Name']]
        return node

    def write(key, value):
        return local(graph.native('Player.action.grabpushpull.module', 'ExecuteBlackboardSetS32',
                                  archive=player_pack, S32=value), key)

    def read(key):
        return local(graph.native('Camera.event.root', 'QueryBlackboardGetS32'), key)

    def equal(a, b):
        return graph.native('Animal_Cucco.action.Stop.module', 'QueryMathEqualS32', S32=a, S32Base=b)

    owner, token, elapsed = read(OWNER), read(TOKEN), read(TICKS)
    unowned = equal(owner, -1)
    clear_ticks = write(TICKS, 0)
    reset = graph.select(unowned, idle, graph.parallel(write(OWNER, -1), write(TOKEN, -1), clear_ticks))
    advance = write(TICKS, graph.native('Enemy_Stalchild.brain.root', 'QueryMathAddS32', InputA=elapsed, InputB=1))
    expired = equal(elapsed, IDLE_GRACE_TICKS - 1)
    verb = graph.native('Bokoblin.action.interruptfrozen.module', 'QueryBSAGetActionVerb', ActionSlot=0)
    basic = action_is(graph, verb, BASIC_ATTACK)
    lock_wait = action_is(graph, verb, LOCK_ON_WAIT)
    camera_locked = graph.native('Enemy_Stalfos.utility.root', 'QueryGenericIsGameCameraLockOn')
    safe_seek = guard_knockdown_seeks(graph, idle)

    def cuts(partial, slot, frame, contact):
        belongs_here = equal(owner, slot)
        before_contact = graph.less_equal(0., (frame, 0))
        claim = write(OWNER, slot)
        finished = graph.native('Player.action.usenayrulove.module', FINISHED, archive=player_pack)
        finished['Properties']['String'][0]['Default Value'] = partial
        if partial:
            # Only clear the overlay we actually advanced, not the pose that
            # the native scheduler is already playing on the main body.
            restore = graph.native('NpcCommon.action.interruptwet.module', CLEAR_PARTIAL, ASSlotIndex=slot)
        else:
            def play_idle(command):
                return graph.native('NpcCommon.action.CowerTurn.module', PLAY_IDLE, ASCommand=command, Partial='',
                                    PlayRate=1., DefaultMorphFrame=IDLE_BLEND, ForceFadeInFrame=IDLE_BLEND,
                                    BusyUntilFinished=False, IsIgnoreSameCommand=True, IsAllSlot=False,
                                    RestorePlayRateOnLeave=False)

            locked = play_idle('LockOnWait')
            restore = graph.select(lock_wait, locked, graph.select(camera_locked, locked, play_idle('Wait')))
        index = 0
        for commands, contact_end, first, cancel in WINDOWS:
            before_cancel = cancel - 0.5
            seek = graph.native('Capstan.module', SEEK, IsAllSlot=False, Partial=partial, ASFrame=before_cancel)
            in_window = graph.less_equal((frame, 0), contact_end)
            early = graph.less_equal((frame, 0), before_cancel - 1.)
            ready = graph.less_equal(first, (frame, 0))
            past_cancel = graph.less_equal(cancel, (frame, 0))
            for command in commands:
                # A cut must first be seen inside its real AtCollision hold.
                # No contact sample means no seek; normal stock timing takes over.
                seeked = equal(token, index + SPENT)
                settled = equal(token, index + SETTLED)
                new_cut = graph.parallel(claim, write(TOKEN, index), clear_ticks)
                arm = graph.select(settled, idle, graph.select(seeked, idle,
                                   graph.select(equal(token, index), idle, new_cut)))
                evidence = graph.select(before_contact, graph.select(in_window, arm, idle), idle)
                evidence = graph.select(unowned, evidence, graph.select(belongs_here, evidence, idle))
                consume = safe_seek(graph.parallel(write(TOKEN, index + SPENT), clear_ticks, seek))
                early_combo = graph.select(early, graph.select(ready, consume, idle), idle)
                early_combo = graph.select(belongs_here, graph.select(equal(token, index), early_combo, idle), idle)
                # The only way to request idle is consuming this cut's seek
                # ticket. Burn it on the same update as the visual change;
                # an unchanged command, or another layer, cannot retry it.
                release = graph.parallel(write(TOKEN, index + SETTLED), restore)
                deadline = graph.select(expired, release, advance)
                after_seek = graph.select(past_cancel, graph.select(finished, release, deadline), deadline)
                after_seek = graph.select(basic, graph.select(ready, after_seek, idle), release)
                old_cut = graph.select(belongs_here, graph.select(seeked, after_seek, idle), idle)
                # Give the native combo a window to replace the cut first.
                # If native has already gone idle, a stale visual should
                # settle now, even when its old contact flag never cleared.
                no_contact = graph.select(seeked, old_cut, early_combo)
                active = graph.select(contact, graph.select(in_window, evidence, old_cut), no_contact)
                yield command, graph.select(basic, active, old_cut)
                index += 1

    # A quiet, naturally idle scheduler with no leftover cut ends this
    # stroke's ownership. A transient missing clip during BasicAttack does
    # not re-arm it or replace a normal combo.
    active = route_cut(graph, slots, player_pack, graph.select(basic, idle, reset), cuts)
    guarded = while_sheik_slashes(graph, outfits, load_flags, player_pack, active, reset, verb,
                                  (BASIC_ATTACK, WAIT, LOCK_ON_WAIT))
    # Only the stock scheduler can start or end the gameplay action. The
    # fallback above is visual, with no BSA writes, new swing or input reset.
    return graph.sequence(guarded, graph.wait_frames(1), loop=True)
