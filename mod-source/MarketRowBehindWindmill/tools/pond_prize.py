"""The pond's one-time capacity bonus, retained through native bag upgrades."""
from pathlib import Path
import re

import carpenter_flags as flags
import fortress_visit as logic


CLAIMED = 'LakeHyliaHousing_PondBombBonus'
BAG_DUE = 'LakeHyliaHousing_PondBagPresentationDue'
RESET_USED = 'LakeHyliaHousing_PondRewardResetUsed'
SAVED_FLAGS = (CLAIMED, BAG_DUE, RESET_USED)
CAPACITY = 'PouchContentMaxNum.Bomb'
STOCK = 'PouchData.Item_Bomb.StockNum'
PENDING = 'LakeHyliaHousing_PondPendingReward'
BAG, RUPEES = 1, 2
TIERS = (('Small', 20), ('Medium', 30), ('Large', 40))
BONUS = 10
MINUTES = 1
PAYOUT_RUPEES = 20
NO_RECORD = 99
BEST = tuple(f'LakeHyliaHousing_PondBest{part}' for part in ('Minutes', 'Seconds', 'Milliseconds'))
SAVED_BEST = tuple(zip(BEST, (NO_RECORD, 0, 0)))
SAVED_INTS = (*SAVED_BEST, (PENDING, 0))
SEQUENCES = ('Sequence/AfterEvent.module.ainb', 'Sequence/AfterLoadSaveData.module.ainb')
ITEM = 'Item_BombBag_Medium'
RED_RUPEE = 'Obj_Rupee_Red'
TEXT = {
    'en': 'Now you can carry 10 additional bombs!\nThe days of having only 40 bombs are finally\nover, phew.',
    'de': 'Jetzt kannst du 10 Bomben mehr tragen!\nDie Zeiten mit nur 40 Bomben sind endlich\nvorbei. Puh!',
    'es': '¡Ahora puedes llevar 10 bombas más!\nPor fin se acabaron los días de llevar\nsolo 40 bombas. ¡Uf!',
    'it': 'Ora puoi portare 10 bombe in più!\nI tempi in cui ne avevi solo 40 sono\nfinalmente finiti. Uff!',
    'fr': 'Tu peux maintenant porter 10 bombes de plus !\nLe temps où tu n’en avais que 40 est\nenfin révolu. Ouf !',
}
RED_TEXT = {
    'en': 'You got a Red Rupee!\nIt’s worth 20 rupees.',
    'de': 'Du hast einen roten Rubin erhalten!\nEr ist 20 Rubine wert.',
    'es': '¡Has recibido una rupia roja!\nVale 20 rupias.',
    'it': 'Hai ricevuto una rupia rossa!\nVale 20 rupie.',
    'fr': 'Tu as reçu un rubis rouge !\nIl vaut 20 rubis.',
}


def bag_flag(tier):
    return 'IsGet.Item_BombBag_' + tier


def update_bag_captions(data, dialogue):
    labels, strings, *_ = dialogue.message_index(data)
    updates = {}
    for tier, capacity in TIERS:
        label = f'Item_BombBag_{tier}_Caption'
        caption = strings[labels[label]].rstrip(b'\0')
        pattern = rb'(?<![0-9])' + str(capacity).encode() + rb'(?![0-9])'
        updated, count = re.subn(pattern, str(capacity + BONUS).encode(), caption)
        if count != 1:
            raise ValueError(f'Unexpected capacity in {label}')
        updates[label] = updated
    return dialogue.replace_messages(data, updates)


def set_int(event, name, key, value, after):
    return event.action(name, 'GameDataActor', 'EventTriggerSetGameDataInt',
                        {'GameDataName': key, 'Index': -1, 'Value': value}, after)


def compared(event, name, key, value, cases):
    return event.switch(name, 'GameDataActor', 'EventQueryIsGameDataInt', cases,
                        {'GameDataName': key, 'Index': -1, 'Value': value})


def flag_event(event, name, key, value, after):
    return event.action(name, 'GameDataActor', 'EventTriggerSetGameDataBool',
                        {'GameDataName': key, 'Index': -1, 'Value': value}, after)


def check_flag(event, name, key, yes, no):
    return event.switch(name, 'GameDataActor', 'EventQueryIsGameDataBool', {0: yes, 1: no},
                        {'GameDataName': key, 'Index': -1})


def owned_bag(event, stage, routes, fallback):
    for tier, route in routes:
        fallback = event.switch(stage + tier, 'GameDataActor', 'EventQueryIsGameDataBool',
                                {0: route, 1: fallback}, {'GameDataName': bag_flag(tier), 'Index': -1})
    return fallback


def award_bonus(event, after):
    routes = []
    for tier, normal in TIERS:
        capacity = normal + BONUS
        increase = set_int(event, 'SetBombCapacity' + tier, CAPACITY, capacity, after)
        routes.append((tier, compared(event, 'CheckBombCapacity' + tier, CAPACITY, capacity,
                                      {0: increase, 1: after, 2: after})))
    apply = owned_bag(event, 'AwardBagTier', routes, after)
    return flag_event(event, 'ClaimBombPrize', CLAIMED, True, apply)


def queue(event, timer, result, prize):
    save = event.action('SaveQualifiedRun', 'GameSystemActor', 'EventTriggerRequestAutoSave', {}, prize)
    bag = award_bonus(event, flag_event(event, 'QueueBagPresentation', BAG_DUE, True, save))
    money = set_int(event, 'QueueRupees', PENDING, RUPEES, save)

    def qualify(name, otherwise):
        first = check_flag(event, name + 'AlreadyEarnedBag', CLAIMED, otherwise, bag)
        return compared(event, name + 'UnderTargetTime', timer[0], MINUTES, {0: first, 1: otherwise, 2: otherwise})

    finish = qualify('Clear', result)
    new_record = qualify('Record', money)
    return personal_best(event, timer, new_record, finish)


def present(event, card, item, label, after):
    from evfl.util import make_index

    restore = event.action('Restore' + label + 'Camera', 'EventCamera', 'EventMoveCameraToSavePoint',
                           {'IsWaitEnd': True, 'MoveFrame': 0, 'CollisionInterpolateSkip': False,
                            'ReviseMode': 0, 'IsRestoreDoF': True}, after)
    remove = event.action('Hide' + label, 'Player_Event', 'EventDeleteShowItem',
                          {'IsWaitEnd': True, 'IsFadeOut': False, 'IsScaleOut': False,
                           'ChangeVisibleOffWithRequestDelete': False}, restore)
    end = event.action('Stop' + label + 'Effect', 'EventEffectEmitter', 'EventEffectStopGetItem', {}, remove)
    card.data.nxt = make_index(end)
    flash = event.action(label + 'Effect', 'EventEffectEmitter', 'EventEffectStartGetItem',
                         {'GameDataName': '', 'ActorName': item, 'IsBottleDemo': False}, card)
    fanfare = event.action(label + 'Fanfare', 'SoundSystemActor', 'EventTriggerSoundStartFanfare',
                           {'GameDataName': '', 'IsEnableIntro': False, 'ActorName': item}, flash)
    show = event.action('Show' + label, 'Player_Event', 'EventIgnitionShowItem', {
        'IsWaitEnd': True, 'ItemPos': [0., 0., 0.], 'IsScale': False, 'CreateTime': 0.,
        'IsInvalidateShadow': True, 'IsAsPlay': True, 'ASCommand': 'Rotate_GetDemo',
    }, fanfare)
    pose = event.action('Hold' + label, 'Player_Event', 'EventPlayerPlayASForFlowchart', {
        'IsAllSlot': False, 'ForceFadeFrame': -1., 'KeepOneTimeAnm': True, 'ASCommand': 'EvtShowItemSuccess',
        'UseAnmDriven': True, 'IsWaitEnd': False, 'ClothWarpMode': 0,
    }, show)
    # Use the adult item-get framing relative to Link, so the custom payout
    # can keep its own item and currency logic.
    bag = item == ITEM
    camera = event.action(label + 'ItemCamera', 'EventCamera', 'EventMoveToTargetPosCamera', {
        'IsWaitEnd': True, 'MoveTime': 0, 'PosVectorSetType': 3, 'AtVectorSetType': 4,
        'Actor1ActorName': 'Player_Event', 'Actor2ActorName': 'Player_Event',
        'Actor1InstanceName': '', 'Actor2InstanceName': '',
        'PosVector': [0., 2.65, 1.75], 'AtVector': [0., 1.46, -.35],
        'IsIgnorePosVectorReferenceActorRot': False, 'IsIgnoreAtVectorReferenceActorRot': False,
        'IsPosVectorReferenceActorPosOnce': True, 'IsAtVectorReferenceActorPosOnce': False,
        'TargetFovy': 44.1 if bag else 41.7, 'FovySetType': 0, 'CameraCollisionMode': 1,
        'CameraCollisionLookAtActor': 0, 'CameraCollisionLookAtActorOffset': [0., 1.5, 0.],
        'LookAtDis': -1., 'MoveTotargetPosType': 0, 'MoveToTargetPosCalcMode': 0,
        'MoveTimeLater': 0, 'DelayLater': 0, 'StartAccelerateRate': 0., 'EndRecelerateRate': 0.,
        'IsLinearMove': False, 'LatShiftRange': 0., 'LongShiftRange': 0.,
        'EnableCameraAlpha': True, 'IsEnableRevertFast': False,
    }, pose)
    model = event.action('Create' + label, 'Player_Event', 'EventCreateShowItemFromActorFileName',
                         {'IsWaitEnd': True, 'Actor': item}, camera)
    return event.action('Save' + label + 'Camera', 'EventCamera', 'EventTriggerCameraSavePoint', {}, model)


def pending_reward(event, bag, rupees, otherwise=None):
    cases = {1: bag, 2: rupees}
    if otherwise is not None:
        cases[0] = otherwise
    pending = compared(event, 'PendingReward', PENDING, BAG, cases)
    return check_flag(event, 'BagPresentationDue', BAG_DUE, bag, pending)


def recover_reward(event, payout, otherwise):
    # Recover a saved qualifying record once, unless the player reset the reward.
    bag = flag_event(event, 'RecoverBagPresentation', BAG_DUE, True, payout)
    seconds = compared(event, 'SavedRecordHasSeconds', BEST[1], 0, {0: otherwise, 1: otherwise, 2: bag})
    fraction = compared(event, 'SavedRecordHasFraction', BEST[2], 0, {0: seconds, 1: seconds, 2: bag})
    fast = compared(event, 'SavedRecordUnderTarget', BEST[0], MINUTES, {0: fraction, 1: otherwise, 2: otherwise})
    eligible = check_flag(event, 'RewardWasReset', RESET_USED, otherwise, fast)
    return check_flag(event, 'AlreadyHasBonus', CLAIMED, otherwise, eligible)


def claim(event, cards):
    from evfl.util import make_index

    save = event.action('SavePayout', 'GameSystemActor', 'EventTriggerRequestAutoSave', {})
    wallet = event.action('CloseRupeeDisplay', 'UISystemActor', 'EventCloseRupeeDisplay', {'IsWaitEnd': True}, save)
    settled = event.action('WaitForWallet', 'UISystemActor', 'EventWaitStableNumDisplay', {'IsWaitEnd': True}, wallet)
    red = present(event, cards['RedRupee'], RED_RUPEE, 'RedRupee', settled)
    receive = event.action('ReceiveRedRupee', 'PouchSystemActor', 'EventTriggerAddOrRemovePouchContent', {
        'Actor': RED_RUPEE, 'Num': 1, 'IsEquipDIrect': False, 'IsSetMessageTargetActorName': True, 'IsGetEvent': True,
    }, red)
    opened = event.action('OpenRupeeDisplay', 'UISystemActor', 'EventOpenRupeeDisplay', {
        'IsWaitEnd': True, 'IsNeedMaxNum': False, 'IsWaitOpenAnim': True, 'IsWaitChoiceBtnIn': False,
    }, receive)
    cards['Rupees'].data.nxt = make_index(set_int(event, 'ClearPendingRupees', PENDING, 0, opened))
    paid = set_int(event, 'ClearPendingBag', PENDING, 0, save)
    shown = flag_event(event, 'ClearBagPresentation', BAG_DUE, False, paid)
    cards['Bag'].data.nxt = make_index(present(event, cards['Prize'], ITEM, 'Bag', shown))
    bag = award_bonus(event, cards['Bag'])
    return pending_reward(event, bag, cards['Rupees'])


def reset(event, done):
    save = event.action('SaveReset', 'GameSystemActor', 'EventTriggerRequestAutoSave', {}, done)
    routes = []
    for tier, capacity in TIERS:
        clamp = set_int(event, 'TrimBombStock' + tier, STOCK, capacity, save)
        stock = compared(event, 'CheckBombStock' + tier, STOCK, capacity, {0: save, 1: save, 2: clamp})
        lower = set_int(event, 'RestoreBombCapacity' + tier, CAPACITY, capacity, stock)
        routes.append((tier, compared(event, 'CheckResetCapacity' + tier, CAPACITY, capacity + BONUS,
                                      {0: stock, 1: lower, 2: lower})))
    resize = owned_bag(event, 'ResetBagTier', routes, save)
    clear = flag_event(event, 'ClearBombPrize', CLAIMED, False, resize)
    return flag_event(event, 'RememberRewardReset', RESET_USED, True, clear)


def personal_best(event, timer, record, following, *, best=BEST):
    faster = record
    for index, (source, target) in reversed(tuple(enumerate(zip(timer, best, strict=True)))):
        faster = event.action(f'SaveFasterTime{index}', 'GameDataActor', 'EventTriggerCopyGameDataInt',
                              {'SrcGameDataName': source, 'SrcGameDataIndex': -1,
                               'DstGameDataName': target, 'DstGameDataIndex': -1}, faster)
    cursor = following
    for index, (source, target) in reversed(tuple(enumerate(zip(timer, best, strict=True)))):
        args = {'GameDataA': source, 'GameDataB': target}
        equal = following
        if index < len(best) - 1:
            equal = event.switch(f'EqualRecordPart{index}', 'GameDataActor', 'EventQueryCompareGameDataInt',
                                 {0: cursor, 1: following}, dict(args, Operator=0))
        cursor = event.switch(f'FasterRecordPart{index}', 'GameDataActor', 'EventQueryCompareGameDataInt',
                              {0: faster, 1: equal}, dict(args, Operator=4))
    return compared(event, 'HasRecordedTime', best[0], NO_RECORD, {0: cursor, 1: faster, 2: faster})


def compile_assets(romfs, destination):
    from ainb import AINB
    from light_temple import AREAS, waypoints

    def read(path):
        return AINB.from_binary((romfs / path).read_bytes()).as_dict()

    after_event, after_load = map(read, SEQUENCES)
    retry = read('Sequence/Retry.module.ainb')['Nodes']
    boolean, dummy = (after_event['Nodes'][i] for i in (36, 39))
    parent, current, write, less, selector = (retry[i] for i in (7, 9, 10, 11, 12))
    if [n['Name'] for n in (boolean, dummy, parent, current, write, less)] != [
        'SeqQueryGetNonStructGameDataBool', 'SeqExecuteGenericDummyAction', 'SeqQueryGetNonStructGameDataStruct',
        'SeqQueryGetGameDataInt', 'SeqOneShotSetGameDataInt', 'SeqQueryMathLessS32',
    ]:
        raise ValueError('Unexpected native bomb-capacity sequence templates')

    for path, graph, root in zip(SEQUENCES, (after_event, after_load), (9, 15), strict=True):
        def add(template, *, queries=(), replace=None, **values):
            node = logic.add_node(graph, template)
            node['Flags'] = [f for f in node['Flags'] if f != 'Is Root Node']
            node['Queries'] = list(queries)
            for slots in node['Parameters']['Inputs'].values():
                for slot in slots:
                    if slot['Name'] in values:
                        slot['Default Value'] = values[slot['Name']]
                    if replace is not None and slot['Node Index'] >= 0:
                        slot['Node Index'] = replace
            return node

        def branch(query, yes, no):
            node = add(selector, queries=(query,), replace=query)
            node['Plugs']['Generic'][0]['Node Index'] = query
            node['Plugs']['Child'] = [{'Node Index': item, 'Name': case}
                                      for item, case in ((yes, 'True'), (no, 'False'))]
            return node['Node Index']

        end = add(dummy)['Node Index']
        struct_name, field = CAPACITY.split('.')
        group = add(parent, GameDataFullName=struct_name)
        group['Plugs'] = {}
        group_index = group['Node Index']
        cap = add(current, queries=(group_index,), replace=group_index, GameDataName=field)['Node Index']
        route = end
        for tier, stock in TIERS:
            wanted = stock + BONUS
            change = add(write, queries=(group_index,), replace=group_index,
                         GameDataName=field, Value=wanted)['Node Index']
            lower = add(less, queries=(cap,), replace=cap, S32Base=wanted)
            lower['Plugs']['Int'][0]['Node Index'] = cap
            needs_bonus = branch(lower['Node Index'], change, end)
            owned = add(boolean, GameDataFullName=bag_flag(tier), IsDirect=False)['Node Index']
            route = branch(owned, needs_bonus, route)
        won = add(boolean, GameDataFullName=CLAIMED)['Node Index']
        start = branch(won, route, end)
        node = graph['Nodes'][root]
        if node['Node Type'] != 'Element_Sequential':
            raise ValueError(f'Unexpected sequence root in {path}')
        node['Plugs']['Child'].insert(0, {'Node Index': start, 'Name': ''})
        if path == SEQUENCES[1]:
            waypoints.append_save_checks(graph, root, romfs, AREAS)
        binary = AINB.from_dict(dict(graph, Blackboard=graph['Blackboard'] or {'F32': []})).to_binary()
        if AINB.from_binary(binary).to_binary() != binary:
            raise ValueError(f'Could not round-trip {path}')
        (destination / Path(path).name).write_bytes(binary)


def add_sequences(output, resource, raw, assets, api):
    from carpenter_prototype import reserve

    stock = api.zstool.Byml(raw(flags.PATH)).root['Data']
    if flags.name_hash(CAPACITY) not in {entry['Hash'] & 0xffffffff for entry in stock['Int']}:
        raise ValueError('The stock bomb-capacity GameData field is missing')
    for path in SEQUENCES:
        output[path] = (assets / Path(path).name).read_bytes()
        reserve(output, resource, raw, path, path)
