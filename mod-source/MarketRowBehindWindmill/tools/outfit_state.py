"""Remember the chosen outfit across player creation and changes of age."""
import character_talk as talk
import sheik_blade
import sheik_voice
import waystone_travel as travel

ACTIVE = 'Housing_PlayAsSheik'
GORON = 'Housing_SheikGoronTunic'
ZORA = 'Housing_SheikZoraTunic'
SWAPPING = 'Housing_SheikOutfitSwapping'
TRACKING = 'Housing_OutfitTracking'
TRACKING_CHILD = 'Housing_OutfitTrackingChild'
GARDEN_OUTFIT_LOCK = 'LightTemple_FinaleOutfitLock'
HEAD_SELECTION = 'Housing_OutfitHeadSelection'
BOOT_SELECTION = 'Housing_OutfitBootSelection'
TUNIC_SELECTION = 'Housing_OutfitTunicSelection'
EQUIPPED_TUNIC = 'PlayerStatus.EquipArmor'
MENU_RETURNED = 'Housing_OutfitReturnedFromGearMenu'
MENU_SEQUENCE = 'Sequence/MinusMenuToMain.module.ainb'
OTHER_GEAR = ('EquipHeadArmor', 'EquipBoot', 'EquipWeapon', 'EquipShield', 'EquipArrow')
MASK_ACTIVE = 'PlayerStatus.IsActiveHeadArmor'
LENS_ACTIVE = 'PlayerStatus.IsActiveGlassTruth'
ZELDA_YIELDED_HEAD = 'HousingZeldaYieldedHead'
SAVED_FLAGS = (ACTIVE, GORON, ZORA)
TRANSIENT_FLAGS = (SWAPPING, TRACKING, TRACKING_CHILD, sheik_blade.HIDDEN, MENU_RETURNED)
# Keep the first two registry entries in place for existing builds.
TRANSIENT_INTS = (HEAD_SELECTION, BOOT_SELECTION, TUNIC_SELECTION)
SHEIK_MODEL = 'Armor_Adult_SheikOutfit'
ZELDA_MODEL = 'Armor_Child_ZeldaOutfit'
ADULT_HEAD = 'Armor_Adult_Default_Head'
CHILD_HEAD = 'Armor_Child_Default_Head'
CHILD_TORSO = 'Armor_Child_OutfitEmptyTorso'
OUTFITS = {f'Armor_Adult_{tunic}': SHEIK_MODEL + ('' if tunic == 'Normal' else f'_{tunic}')
           for tunic in ('Normal', 'Goron', 'Zora')}
SCHEDULER = 'AI/Player.scheduler.root.ainb'
EVENT_ROOT = 'Player.event.root'
TORSO = 1
HEAD = 0
PREVIEW_ACTOR = 'PouchPlayer_Child'
PREVIEW_PACK = f'Pack/Actor/{PREVIEW_ACTOR}.pack.zs'
PREVIEW_STOCK = 'AI/PouchPlayer.root.ainb'
PREVIEW_ROOT = 'HousingChildPouchPlayer.root'
# Only used to clear a lingering inventory preview from the removed trial.
LEGACY_BOOT_BODY = 'Armor_Child_ZeldaOutfit_BootBody'
EQUIP = 'EventTriggerEquipmentUserRequestCreateStaticEquipment'
WAIT = 'EventWaitCreationFinishedEquipment'
CHILD_ARRIVAL = 'Housing_ChildZeldaArrival'
ADULT_ARRIVAL = 'Housing_AdultSheikArrival'
ARRIVALS = (CHILD_ARRIVAL, ADULT_ARRIVAL)
CHILD_SONG_ARRIVAL = 'Housing_ChildLakesideSongArrival'
ADULT_SONG_ARRIVAL = 'Housing_AdultLakesideSongArrival'
SONG_ARRIVALS = (CHILD_SONG_ARRIVAL, ADULT_SONG_ARRIVAL)
OUTFIT_FADE = {'Color': 0, 'IsWaitEnd': True, 'IsNoPlayAnime': False, 'Length': 1}


def preference(tunic):
    return ((GORON, tunic.endswith('_Goron')), (ZORA, tunic.endswith('_Zora')))


def write_flag(event, name, flag, value, following=None):
    return event.action(name, 'GameDataActor', 'EventTriggerSetGameDataBool',
                        {'GameDataName': flag, 'Index': -1, 'Value': value}, following)


def remember(event, name, tunic, following):
    for flag, value in reversed(preference(tunic)):
        following = write_flag(event, name + flag, flag, value, following)
    return following


def equip(event, name, armor, following):
    return event.action(name, 'Player_Event', EQUIP,
                        {'EquipmentActorName': armor, 'IsActive': True, 'DynamicEquipmentState': 0}, following)


def remember_adult_tunic(event, name, following):
    select_tunic = remember(event, name + 'Normal', 'Armor_Adult_Normal', following)
    for kind in ('Goron', 'Zora'):
        tunic = f'Armor_Adult_{kind}'
        saved = remember(event, name + kind, tunic, following)
        select_tunic = event.switch(name + 'Has' + kind, 'Player_Event', 'EventQueryPlayerIsEquipArmor',
                                    {0: saved, 1: select_tunic}, {'ArmorSlot': TORSO, 'ArmorName': tunic})
    return select_tunic


def adult_torso(event, name, armors, following):
    finished = event.action(name + 'WaitForOutfit', 'Player_Event', WAIT, {}, following)
    normal, goron, zora = (equip(event, name + armor, armor, finished) for armor in armors)
    zora_or_normal = event.switch(name + 'WasWearingZora', 'GameDataActor', 'EventQueryIsGameDataBool',
                                  {0: zora, 1: normal}, {'GameDataName': ZORA, 'Index': -1})
    return event.switch(name + 'WasWearingGoron', 'GameDataActor', 'EventQueryIsGameDataBool',
                        {0: goron, 1: zora_or_normal}, {'GameDataName': GORON, 'Index': -1})


def change_here(event, name, *, is_child, active):
    reveal = event.action(name + 'Reveal', 'UISystemActor', 'EventEventFadeIn', OUTFIT_FADE.copy())
    hold = event.action(name + 'HoldBlack', 'GameSystemActor', 'EventWait',
                        {'Frames': 60, 'IsWaitEnd': True}, reveal)
    end = write_flag(event, name + 'Finish', SWAPPING, False, hold)
    track = write_flag(event, name + 'TrackNewOutfit', TRACKING, False, end)
    selected = write_flag(event, name + 'SetOutfit', ACTIVE, active, track)
    if is_child:
        finished = event.action(name + 'WaitForHead', 'Player_Event', WAIT, {}, selected)
        change = equip(event, name + 'WearHead', ZELDA_MODEL if active else CHILD_HEAD, finished)
    else:
        change = adult_torso(event, name, OUTFITS.values() if active else OUTFITS, selected)
        if active:
            change = remember_adult_tunic(event, name, change)
    start = write_flag(event, name + 'Begin', SWAPPING, True, change)
    blackout = event.action(name + 'Fade', 'UISystemActor', 'EventEventFadeOut', OUTFIT_FADE.copy(), start)
    # Choosing the character already in play preserves its current equipment.
    return event.switch(name + 'NeedsChange', 'GameDataActor', 'EventQueryIsGameDataBool',
                        {int(active): blackout}, {'GameDataName': ACTIVE, 'Index': -1})


def clear_departing_costume(event, name, *, is_child, following):
    if is_child:
        finished = event.action(name + 'WaitForChildHead', 'Player_Event', WAIT, {}, following)
        clear = equip(event, name + 'RestoreChildHead', CHILD_HEAD, finished)
    else:
        clear = adult_torso(event, name, OUTFITS, following)
    return event.switch(name + 'HasTravelCostume', 'GameDataActor', 'EventQueryIsGameDataBool',
                        {0: clear, 1: following}, {'GameDataName': ACTIVE, 'Index': -1})


def dress_child(event, following=None):
    finished = event.action('WaitForChildZeldasOutfit', 'Player_Event', WAIT, {}, following)
    wear = equip(event, 'WearChildZeldasOutfit', ZELDA_MODEL, finished)
    skip = {1: following} if following is not None else {}
    active = event.switch('KeepSheiksOutfitAsAChild', 'GameDataActor', 'EventQueryIsGameDataBool',
                          {0: wear, **skip}, {'GameDataName': ACTIVE, 'Index': -1})
    return event.switch('HasChildPlayerLoaded', 'Player_Event', 'EventQueryPlayerIsChild',
                        {0: active, **skip})


def dress_adult(event, following):
    outfit = adult_torso(event, 'Arrival', OUTFITS.values(), following)
    active = event.switch('KeepSheiksOutfitAsAnAdult', 'GameDataActor', 'EventQueryIsGameDataBool',
                          {0: outfit, 1: following}, {'GameDataName': ACTIVE, 'Index': -1})
    return event.switch('HasAdultPlayerLoaded', 'Player_Event', 'EventQueryPlayerIsChild',
                        {0: following, 1: active})


def arrival_flow(actor, dress, *, before_reveal=None):
    from evfl import EventFlow
    from evfl.util import make_index
    from light_temple import keep_screen_black, wait_for_loading

    def configure(chart):
        chart.events.clear()
        event = travel.EventGraph(chart)
        reveal = event.action('RevealLakesideArrival', 'UISystemActor', 'EventEventFadeIn',
                              {'Color': 0, 'IsWaitEnd': True, 'IsNoPlayAnime': False, 'Length': 1})
        following = before_reveal(event, reveal) if before_reveal is not None else reveal
        arrival = wait_for_loading(event, dress(event, following))
        chart.entry_points[0].main_event = make_index(keep_screen_black(event, arrival))
        del chart.actors[0]

    binary = talk.flowchart(actor, talk.message_file(actor), ('Unused',), configure=configure)
    EventFlow().read(binary)
    return binary


def compile_arrival(destination):
    for actor, dress in zip(ARRIVALS, (dress_child, dress_adult), strict=True):
        (destination / f'{actor}.bfevfl').write_bytes(arrival_flow(actor, dress))


def mark_inventory_return(raw):
    """Mark a normal inventory exit after native equipment has settled."""
    from ainb import AINB
    from light_temple_echo import Graph

    data = AINB.from_binary(raw).as_dict()
    data['Blackboard'] = data['Blackboard'] or {'F32': []}  # Sequence 0x408 always has the header.
    graph = Graph(data, None)
    root = graph.nodes[data['Commands'][0]['Root Node Index']]
    wait, close = root['Plugs']['Child']
    if graph.nodes[wait['Node Index']]['Name'] != 'WaitEquip.module':
        raise ValueError(f'Unexpected equipment wait in {MENU_SEQUENCE}')
    form, after_load = graph.nodes[19:21]
    if (form['Node Type'], after_load['Node Type']) != ('Element_ModuleIF_Input_String', 'Element_ModuleIF_Input_Bool'):
        raise ValueError(f'Unexpected menu caller inputs in {MENU_SEQUENCE}')
    set_flag = graph.add('UserDefined', 'SeqOneShotSetNonStructGameDataBool',
                         inputs={'Int': [talk.input_value('GameDataIndex', -1)],
                                 'Bool': [talk.input_value('Value', True)],
                                 'String': [talk.input_value('GameDataFullName', MENU_RETURNED)]},
                         props={'Bool': [talk.prop('ExecuteEveryFrame', False)]})
    idle = graph.add('UserDefined', 'SeqOneShotEnd')
    normal = graph.select(after_load, idle, set_flag)
    mark = graph.select_text(form, (('Pouch', normal),), idle)
    root['Plugs']['Child'] = [wait, {'Node Index': mark['Node Index'], 'Name': ''}, close]
    return graph.binary()


def child_preview(raw, common):
    """Clear a stale Zelda attachment from the inventory's separate child actor."""
    from ainb import AINB
    from light_temple_echo import Graph

    data = AINB.from_binary(raw).as_dict()
    root = data['Nodes'][data['Commands'][0]['Root Node Index']]
    update, = (plug for plug in root['Plugs']['Child'] if plug['Name'] == 'Update')
    parallel = data['Nodes'][update['Node Index']]
    if parallel['Node Type'] != 'Element_Simultaneous':
        raise ValueError(f'Unexpected inventory preview in {PREVIEW_STOCK}')
    data['Filename'] = PREVIEW_ROOT
    graph = Graph(data, common)
    idle = graph.dummy()

    def clear(slot, name, replacement=None):
        equipped = graph.native(EVENT_ROOT, 'QueryEquipmentUserGetStaticEquipmentGameActorLink', Slot=slot)
        stale = graph.native(EVENT_ROOT, 'QueryCheckActorFileName', Actor=equipped, ActorFileName=name)
        if replacement is None:
            fix = graph.add('UserDefined', 'OneShotEquipmentUserRemoveStaticEquipment',
                            inputs={'Int': [talk.input_value('EquipmentSlot', slot)]},
                            props={'Bool': [talk.prop('ExecuteEveryFrame', False)]})
        else:
            fix = graph.native(EVENT_ROOT, 'OneShotEquipmentUserRequestCreateStaticEquipment',
                               IsActive=True, EquipmentSlot=slot, IsSearchEquipmentSlot=(slot == HEAD),
                               EquipmentName=replacement)
        settled = graph.native(EVENT_ROOT, 'ExecuteEquipmentUserWaitCreationFinishedAll')
        return graph.select(stale, graph.sequence(fix, settled), idle, hold=True)

    repair = graph.sequence(clear(HEAD, ZELDA_MODEL, CHILD_HEAD), clear(TORSO, ZELDA_MODEL, CHILD_TORSO),
                            clear(2, LEGACY_BOOT_BODY))
    repair = graph.select(graph.read(travel.ERA), repair, idle, hold=True)
    for flag in (ACTIVE, SWAPPING, 'Sequence_IsLoadingBanc', 'System_IsSaveLoading'):
        repair = graph.select(graph.read(flag), idle, repair, hold=True)
    # The menu can create its mirror equipment after preview AI starts.
    refresh = graph.sequence(repair, graph.wait_frames(6), loop=True)
    parallel['Plugs']['Child'].append({'Name': '', 'Node Index': refresh['Node Index']})
    return graph.binary()


def scheduler(raw, common, temple_cutscenes, player_pack, *, recovery_slots=None):
    from ainb import AINB
    from light_temple_echo import Graph

    data = AINB.from_binary(raw).as_dict()
    data['Blackboard'] = data['Blackboard'] or {'F32': []}
    root, = [node for node in data['Nodes'] if 'Is Root Node' in node['Flags']]
    if root['Node Type'] != 'Element_Simultaneous':
        raise ValueError(f'Unexpected player scheduler root in {SCHEDULER}')
    graph = Graph(data, common)
    current = {slot: graph.native(EVENT_ROOT, 'QueryEquipmentUserGetStaticEquipmentGameActorLink', Slot=slot)
               for slot in (TORSO, HEAD)}
    idle = graph.dummy()

    def equipped(outfit, slot=TORSO):
        return graph.native(EVENT_ROOT, 'QueryCheckActorFileName', Actor=current[slot], ActorFileName=outfit)

    def replace(outfit, slot):
        request = graph.native(EVENT_ROOT, 'OneShotEquipmentUserRequestCreateStaticEquipment',
                               IsActive=True, EquipmentSlot=slot, IsSearchEquipmentSlot=(slot == HEAD),
                               EquipmentName=outfit)
        return graph.sequence(request, graph.native(EVENT_ROOT, 'ExecuteEquipmentUserWaitCreationFinishedAll'))

    def when_sheik(on, off):
        for outfit in OUTFITS.values():
            off = graph.select(equipped(outfit), on, off, hold=True)
        return off

    def by_tunic(actions):
        normal, goron, zora = actions
        return graph.select(graph.read(GORON), goron, graph.select(graph.read(ZORA), zora, normal), hold=True)

    stop = graph.write(ACTIVE, False)
    restore_tunic = by_tunic(replace(tunic, TORSO) for tunic in OUTFITS)
    zelda_worn = equipped(ZELDA_MODEL, HEAD)
    old_zelda_torso = equipped(ZELDA_MODEL)
    restore_adult = graph.select(old_zelda_torso, restore_tunic, when_sheik(restore_tunic, idle), hold=True)
    clear_adult_head = graph.select(zelda_worn, replace(ADULT_HEAD, HEAD), idle, hold=True)
    clear_child_head = graph.select(zelda_worn, replace(CHILD_HEAD, HEAD), idle, hold=True)
    empty_torso = replace(CHILD_TORSO, TORSO)
    clear_child_torso = graph.select(old_zelda_torso, empty_torso, when_sheik(empty_torso, idle), hold=True)

    # Resynchronizing boots/headgear and finishing a save load can recreate
    # the stock torso without any change to the inventory tunic. Look at the
    # save-backed selection, not the live torso alone, before leaving Sheik.
    selected = graph.native('NpcCommon.event.root', 'QueryGetNonStructGameDataString64',
                            GameDataFullName=EQUIPPED_TUNIC)
    previous = graph.native('NpcCommon.event.root', 'QueryGetNonStructGameDataInt',
                            GameDataFullName=TUNIC_SELECTION)
    tunics = tuple(enumerate(OUTFITS.items(), 1))

    def store(index):
        return graph.native('NpcCommon.event.root', 'OneShotSetNonStructGameDataInt',
                            GameDataFullName=TUNIC_SELECTION, Value=index)

    def same_selection(index):
        return graph.native('AmosMoveToTarget.actionseq.root', 'QueryMathEqualS32',
                            S32=index, S32Base=previous)

    def local(node, key):
        for pins in node['Properties'].values():
            for pin in pins:
                if pin['Name'] in ('BlackboardType', 'BlackboardKey'):
                    pin['Default Value'] = 0 if pin['Name'] == 'BlackboardType' else key
        return node

    # A head/boot/weapon change can rebuild the torso as a side effect.
    # Require the old and new non-tunic selections to match before treating
    # a stock copy of the *same* tunic as an intentional outfit change.
    gear = []
    for kind in OTHER_GEAR:
        key = 'HousingTunicLast' + kind
        entries = data['Blackboard'].setdefault('String', [])
        entries.append({'Blackboard Index': len(entries), 'Name': key, 'Notes': '',
                        'Inherit Mode': 'DontInherit', 'Default Value': ''})
        live = graph.native('NpcCommon.event.root', 'QueryGetNonStructGameDataString64',
                            GameDataFullName='PlayerStatus.' + kind)
        prior = local(graph.native('NpcCommon.action.GetUp.module', 'QueryBlackboardGetString'), key)
        equal = graph.native('Enemy_Stalfos_LandBattle.actionseq.root', 'QueryStringIsEqual', StringA=live, StringB=prior)
        save = local(graph.native('Bokoblin.action.interruptsmash.module', 'ExecuteBlackboardSetString', String=live), key)
        gear.append((equal, save))
    remember_gear = graph.sequence(*(graph.select(equal, idle, save) for equal, save in gear))

    from_menu = graph.read(MENU_RETURNED)
    clean_menu = graph.select(from_menu, graph.write(MENU_RETURNED, False), idle)

    def reselected(tunic, repair):
        confirmed = graph.select(equipped(tunic), stop, repair, hold=True)
        for unchanged, _ in reversed(gear):
            confirmed = graph.select(unchanged, confirmed, repair, hold=True)
        return graph.select(from_menu, confirmed, repair, hold=True)

    remembered = {index: store(index) for index, _ in tunics}
    selections = tuple((actor, remembered[index]) for index, pair in tunics for actor in pair)
    marked = graph.write(TRACKING, True)
    dress_choices, watch_choices = [], []
    for index, (expected, outfit) in tunics:
        fit = graph.select(equipped(outfit), idle, replace(outfit, TORSO), hold=True)
        snapshot = graph.select_text(selected, selections, remembered[index])
        dress_choices.append(graph.sequence(snapshot, fit, graph.write(TRACKING_CHILD, False), marked))
        # A different stock tunic must be confirmed by both the selected
        # inventory item and the live body. The first snapshot is taken
        # after load, so old saves can keep their chosen character even if
        # they saved a mismatched native tunic before the outfit was rebuilt.
        same = reselected(expected, fit)
        watch = [(expected, same)]
        if index == 1:  # The stock default tunic can also have the empty saved selection.
            watch.append(('', same))
        for other, (tunic, _) in tunics:
            if other != index:
                deliberate = graph.select(equipped(tunic), stop, fit, hold=True)
                watch.append((tunic, graph.select(same_selection(other), reselected(tunic, fit), deliberate, hold=True)))
        watch_choices.append(graph.select_text(selected, watch, fit))
    dress_adult = by_tunic(dress_choices)
    watch_adult = by_tunic(watch_choices)
    # The child uses the head attachment for the fitted Zelda body. A
    # valid head actor can survive unequip, so only the native active
    # flags should let a mask or the Lens hold the slot indefinitely.
    entries = data['Blackboard'].setdefault('Bool', [])
    entries.append({'Blackboard Index': len(entries), 'Name': ZELDA_YIELDED_HEAD, 'Notes': '',
                    'Inherit Mode': 'DontInherit', 'Default Value': False})
    yielded = local(graph.native('Animal_Cucco.action.Stop.module', 'QueryBlackboardGetBool'), ZELDA_YIELDED_HEAD)

    def remember_yield(value):
        node = local(graph.native('AISchedule.DoTerrorReaction.module', 'ExecuteBlackboardSetBool', Bool=value),
                     ZELDA_YIELDED_HEAD)
        next(pin for pin in node['Properties']['Bool'] if pin['Name'] == 'ExecuteOnce')['Default Value'] = True
        return node

    reset_yield = remember_yield(False)
    yield_head = graph.select(yielded, idle, remember_yield(True), hold=True)
    wear_zelda = replace(ZELDA_MODEL, HEAD)
    resume = graph.select(yielded, graph.sequence(wear_zelda, reset_yield),
                          graph.select(zelda_worn, idle, wear_zelda, hold=True), hold=True)
    # The stock EventQueryPlayerIsEquipMask takes 0 and 1 as "no mask".
    # Track Lens use separately, since it has an independent active flag.
    selected_head = graph.native(EVENT_ROOT, 'QueryPlayerGetSelectedHeadArmor')
    stock_mask = graph.native('Enemy_Lizalfos_LandBattle.actionseq.root', 'QueryMathLessOrEqualS32',
                              S32=2, S32Base=selected_head)
    mask = graph.select(graph.read(MASK_ACTIVE), graph.select(stock_mask, yield_head, resume, hold=True),
                        resume, hold=True)
    fit_kid = graph.select(graph.read(LENS_ACTIVE), yield_head, mask, hold=True)
    dress_kid = graph.sequence(fit_kid, graph.write(TRACKING_CHILD, True), marked)
    clean_kid = graph.sequence(clear_child_head, graph.select(yielded, reset_yield, idle, hold=True))

    def dress_or_watch(first, monitor, clean, *, is_child):
        branches = (monitor, first) if is_child else (first, monitor)
        described_age = graph.select(graph.read(TRACKING_CHILD), *branches, hold=True)
        equipped_age = graph.select(graph.read(TRACKING), described_age, first, hold=True)
        return graph.select(graph.read(ACTIVE), equipped_age, clean, hold=True)

    settled = graph.native(EVENT_ROOT, 'ExecuteEquipmentUserWaitCreationFinishedAll')
    # Clear only a stale costume, never a real head item.
    adult = graph.sequence(settled, clear_adult_head,
                           dress_or_watch(dress_adult, watch_adult, restore_adult, is_child=False),
                           graph.select(graph.read(ACTIVE), remember_gear, idle, hold=True), clean_menu)
    child = graph.sequence(settled, clear_child_torso,
                           dress_or_watch(dress_kid, fit_kid, clean_kid, is_child=True), clean_menu)
    # Travel can write the destination era before the old player is gone.
    # Suspend both costume and weapon changes until the native age agrees.
    player_child = graph.native(EVENT_ROOT, 'QueryIsPlayerChild')
    saved_child = graph.read(travel.ERA)

    def when_loaded(child_action, adult_action):
        return graph.select(saved_child, graph.select(player_child, child_action, idle, hold=True),
                            graph.select(player_child, idle, adult_action, hold=True), hold=True)

    age = when_loaded(child, adult)
    event = graph.native('Area.root', 'QueryIsPlayingMainEvent')
    # Native sword events can remove head armor without changing the saved
    # outfit, and the player can change age without going through a mod warp.
    # Refit after the event even when its equipment changes happen at the same age.
    reset = graph.write(TRACKING, False)
    in_event = graph.select_text(event, dict.fromkeys(temple_cutscenes, reset).items(), idle, output=0)
    stable = graph.select(event, in_event, age, hold=True)
    available = graph.select(graph.read(GARDEN_OUTFIT_LOCK), idle, stable, hold=True)
    sheath_flag = graph.read(sheik_blade.HIDE_MASTER_SHEATH)
    hide_sheath = graph.select(sheath_flag, idle, graph.write(sheik_blade.HIDE_MASTER_SHEATH, True), hold=True)
    show_sheath = graph.select(sheath_flag, graph.write(sheik_blade.HIDE_MASTER_SHEATH, False), idle, hold=True)
    sheath = when_loaded(graph.select(zelda_worn, hide_sheath, show_sheath, hold=True),
                         when_sheik(hide_sheath, show_sheath))

    equipment = graph.sequence(sheik_blade.refresh(graph, OUTFITS.values(), zelda_worn),
                               sheik_blade.outfit_visibility(graph, player_pack, OUTFITS.values(), zelda_worn, event))
    equipment = when_loaded(equipment, equipment)
    load_flags = ('Sequence_IsLoadingBanc', 'System_IsSaveLoading', SWAPPING)
    for flag in load_flags:
        loaded = graph.read(flag)
        available = graph.select(loaded, idle, available, hold=True)
        equipment = graph.select(loaded, idle, equipment, hold=True)
        sheath = graph.select(loaded, idle, sheath, hold=True)
    refresh = graph.sequence(available, equipment, sheath, graph.wait_frames(6), loop=True)
    voice = sheik_voice.observer(graph, OUTFITS.values(), ZELDA_MODEL, load_flags)
    root['Plugs']['Child'].append({'Name': '', 'Node Index': voice['Node Index']})
    if recovery_slots is not None:
        import sheik_dagger_recovery

        observer = sheik_dagger_recovery.observer(graph, OUTFITS.values(), recovery_slots, load_flags, player_pack)
        root['Plugs']['Child'].append({'Name': '', 'Node Index': observer['Node Index']})
    root['Plugs']['Child'].append({'Name': '', 'Node Index': refresh['Node Index']})
    return graph.binary()
