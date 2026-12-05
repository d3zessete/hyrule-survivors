"""Recover a stranded garden boss from the scene's independent organ actor."""

import light_temple_finale as finale
from light_temple_phantom import WAIT_AI, WOUND_COUNT
from light_temple_realm import PURSUING, TELEPORT_DUE


STALL_FRAMES = 540  # Longer than the ordinary attack and periodic teleport cycle.
REMOVE_FRAMES = 18  # Let the map's actor binding release the old instance.
MIN_PROGRESS = .45
POSITION = 'GardenWatchPosition'
WOUNDS = 'GardenWatchWounds'
STALLED = 'GardenWatchStalled'


def build(graph):
    for kind, name, default in (('Vec3f', POSITION, (0., 0., 0.)), ('S32', WOUNDS, 0), ('Bool', STALLED, False)):
        graph.data['Blackboard'][kind] = [{'Name': name, 'Blackboard Index': 0, 'Notes': '',
                                           'Inherit Mode': 'DontInherit', 'Default Value': default}]

    def local(node, name):
        for pins in node['Properties'].values():
            for pin in pins:
                settings = {'BlackboardKey': name, 'BlackboardType': 0, 'ExecuteOnce': True, 'OutputOnlyOnEnter': False}
                if pin['Name'] in settings:
                    pin['Default Value'] = settings[pin['Name']]
        return node

    def wait_for(query, output=0):
        return graph.native(WAIT_AI, 'ExecuteWaitInputTrue', Input=(query, output))

    def negate(query):
        return graph.native('BabyDodongo.brain.landbattle.module', 'QueryInvertBool', Bool=query)

    def mark(value):
        return local(graph.native('AISchedule.decideRoamTarget.module', 'ExecuteBlackboardSetBool', Bool=value), STALLED)

    # Find the actor in the live scene instead of depending on an event actor
    # binding, which does not exist when the fight is actively being played.
    link = graph.native('GameSystemActor.event.root', 'QueryActorSearchByName', ActorName=finale.BOSS)
    boss = graph.native('GameSystemActor.event.root', 'QueryActorGetPosFromGameActorLink', ActorLink=link)
    valid_boss = graph.native('SignBoard.event.root', 'QueryActorInputLinkIsValid', Actor=link)
    wound_count = graph.native('NpcCommon.event.root', 'QueryGetNonStructGameDataInt',
                               GameDataFullName=WOUND_COUNT, GameDataIndex=-1)
    last_pos = local(graph.native('_LocalModule_8c2f0ee2e805.module', 'QueryBlackboardGetVec3f'), POSITION)
    last_wounds = local(graph.native('Camera.event.root', 'QueryBlackboardGetS32'), WOUNDS)
    record_pos = local(graph.native('Camera.event.root', 'ExecuteBlackboardSetVec3fToBlackBoard', Vector=(boss, 0)),
                       POSITION)
    record_wounds = local(graph.native('Camera.event.root', 'ExecuteBlackboardSetS32', S32=wound_count), WOUNDS)
    stalled = local(graph.native('_LocalModule_8c2f0ee2e805.module', 'QueryBlackboardGetBool'), STALLED)
    travel = graph.native('AISchedule.action.ReflectFlyMove.module', 'QueryMathCalcVectorDistance',
                          FromVector=last_pos, ToVector=(boss, 0))
    moved = graph.less_equal(MIN_PROGRESS, travel)
    same_wounds = graph.native('Animal_Cucco.action.Stop.module', 'QueryMathEqualS32', S32=last_wounds,
                               S32Base=wound_count)

    live = graph.read(finale.BATTLING)
    present = graph.read(finale.BOSS_PRESENT)
    wounded = graph.read(finale.WOUNDED)
    event = graph.native('Kokko.action.getangry.module', 'QueryIsPlayingMainEvent')
    no_op = graph.dummy()

    def watching(action):
        for query in (valid_boss, present, live, negate(wounded), negate(event)):
            action = graph.select(query, action, no_op, hold=True)
        return action

    # These conditions are sampled throughout the interval, not just at
    # the end. Advancing a round, moving or taking a hit renews the clock.
    timeout = graph.sequence(graph.wait_frames(STALL_FRAMES), mark(True))
    observe = graph.parallel(wait_for(moved), wait_for(negate(same_wounds)), wait_for(negate(live)),
                             wait_for(negate(present)), wait_for(wounded), wait_for(event), timeout, result_policy=1)
    # Use the same create/delete binding as the garden's existing rounds.
    # This resets suspended AI and physics even if Ganondorf stops ticking.
    # A pending teleport at spawn denotes a recovery, not a new round.
    revive = graph.sequence(graph.write(TELEPORT_DUE, True), graph.write(finale.BOSS_PRESENT, True))
    revive_live = graph.select(live, graph.select(wounded, no_op, revive, hold=True), no_op, hold=True)
    recycle = graph.sequence(graph.write(PURSUING, False), graph.write(finale.BOSS_PRESENT, False),
                             graph.wait_frames(REMOVE_FRAMES), revive_live)
    still_stalled = watching(graph.select(moved, no_op, graph.select(same_wounds, recycle, no_op, hold=True), hold=True))
    sample = graph.sequence(mark(False), record_pos, record_wounds, observe,
                            graph.select(stalled, still_stalled, no_op, hold=True))
    graph.root(graph.sequence(watching(sample), graph.wait_frames(12), loop=True))
    return graph.binary()
