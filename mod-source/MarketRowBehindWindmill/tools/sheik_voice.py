"""Stop stock melee grunts continuously on the live alternate-outfit player."""

import character_talk as talk
import sheik_blade
import waystone_travel as travel

# Confirmed in the four stock Player.scheduler modules (player action slot 0).
MELEE_VERBS = (112, 114, 118, 119)
STOP_CUE = 'OneShotXLinkFadeByKey'
FADE_VOICE = 'OneShotPlayerFadeVoice'
# These are Voice-event keys in both retail Player_*.root.baev files.
# AtSound, footsteps, injury voices, and effect keys are separate.
SWING_CUES = tuple(f'{family}_{size}_{i:02d}'
                   for family in ('SwordAttack', 'BigSwordAttack')
                   for size in ('S', 'M', 'B') for i in range(1, 6)) + tuple(
                       f'JumpAttack_{i:02d}' for i in range(1, 5)) + tuple(
                       f'RotaryCut_{size}_{i:02d}' for size in ('S', 'B') for i in range(1, 4))
# Charged releases are a player cue, unlike the usual weapon-side whoosh.
ZELDA_SPIN_CUES = ('RotationCut_ChargeNoMP', 'RotationCut_Charge', 'RotationCut_ChargeFull')


def observer(graph, outfits, zelda_outfit, load_flags):
    """Cancel the emitted SLink keys without suppressing a whole voice bank."""
    # Its inputs and properties match the stock Common.event.root SLink
    # fade-by-key action. IsKill requests immediate stop, not a fade-out.
    def stop(key):
        return graph.add('UserDefined', STOP_CUE, inputs={
            'String': [talk.input_value('KeyName', key)],
            'Bool': [talk.input_value(pin, enabled) for pin, enabled in
                     (('IsELink', False), ('IsKill', True), ('IsSLink', True))],
        }, props={'Bool': [talk.prop('ExecuteEveryFrame', True)]})

    idle = graph.add('UserDefined', 'ExecuteGenericSetResultBusy')
    # The player also has a native voice-channel fade. Restrict it to active
    # melee verbs, while the key-specific kill covers the edges of the swing.
    fade = graph.native(sheik_blade.PLAYER, FADE_VOICE)
    fade['Properties']['Bool'][0]['Default Value'] = True
    verb = graph.native('Bokoblin.action.interruptfrozen.module', 'QueryBSAGetActionVerb', ActionSlot=0)
    melee = idle
    for action in MELEE_VERBS:
        match = graph.native('Bokoblin.action.interruptfrozen.module', 'QueryBSAIsMatchActionVerb',
                             ActionA=verb, ActionB=action)
        melee = graph.select(match, fade, melee)
    cancel = graph.parallel(*(stop(key) for key in SWING_CUES), melee, idle)

    def model_slot(index):
        return graph.native(sheik_blade.PLAYER, 'QueryEquipmentUserGetStaticEquipmentGameActorLink', Slot=index)

    head, torso = model_slot(0), model_slot(1)
    silent_spin = graph.parallel(*(stop(key) for key in ZELDA_SPIN_CUES))
    spin_magic = sheik_blade.with_blade_selected(graph, silent_spin, idle)
    zelda = graph.select(sheik_blade.actor_is(graph, head, zelda_outfit), graph.parallel(cancel, spin_magic), idle)
    sheik = idle
    for outfit in outfits:
        sheik = graph.select(sheik_blade.actor_is(graph, torso, outfit), cancel, sheik)
    player_child = graph.native(sheik_blade.PLAYER, 'QueryIsPlayerChild')
    branch = graph.select(graph.read(travel.ERA), graph.select(player_child, zelda, idle),
                          graph.select(player_child, idle, sheik))
    event = graph.native('Area.root', 'QueryIsPlayingMainEvent')
    branch = graph.select(event, idle, branch)
    for flag in load_flags:
        branch = graph.select(graph.read(flag), idle, branch)
    # The Voice animation event can fire independently of the BSA attack
    # observer. Keep the kills active on every update with no wait between
    # passes, and keep checking the costume so they stop immediately on exit.
    return branch
