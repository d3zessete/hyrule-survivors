"""Give Sheik her cutscene dagger and control outfit-specific sword rendering."""

import waystone_travel as travel

ACTOR = 'Weapon_Sword_SheikKokiri'
PACK = f'Pack/Actor/{ACTOR}.pack.zs'
DAGGER = 'Dm_Item_Sheik_knife'
DAGGER_MODEL = f'Model/Npc_Hylia_WU_Sheik.{DAGGER}.bfres.zs'
SWORDS = (travel.MASTER_SWORD, travel.KOKIRI_SWORD)
ZELDA_BLADES = {stock: stock + '_HousingZelda' for stock in SWORDS}
ZELDA_PACKS = tuple(f'Pack/Actor/{name}.pack.zs' for name in ZELDA_BLADES.values())
ATTACKS = tuple(f'AI/Player.action.{action}.module.ainb'
                for action in ('basicattack', 'chargeattack', 'dodgeattack', 'jumpattack'))
HIDDEN = 'Housing_YoungZeldaSwordHidden'
HIDE_MASTER_SHEATH = 'Housing_OutfitHideMasterSheath'
MASTER_SHEATH = 'Weapon_Sheath_070'
KOKIRI_SHEATH = 'Weapon_Sheath_Kokiri'
INVISIBLE_SHEATH = 'Weapon_Sheath_HousingHidden'
INVISIBLE_PACK = f'Pack/Actor/{INVISIBLE_SHEATH}.pack.zs'
SHEATHS = {name: f'Pack/Actor/{name}.pack.zs' for name in (MASTER_SHEATH,)}
PLAYER = 'Player.event.root'
SWORD_SLOT = 0  # Native dynamic-equipment slot for the melee weapon.
VISIBILITY_DONOR = 'PoeSisters.action.transformreturnfromdamage.module'
DRAWN_DONOR = 'Player.sub.action.hookshot.module'


def build_weapon(raw, tables, resources, api, *, stock=travel.KOKIRI_SWORD, name=ACTOR):
    native = raw(f'Pack/Actor/{stock}.pack.zs')
    donor = api.zstool.Sarc(native)
    files = {path: donor.read(path) for path in donor.names()}
    actor_path = api.fmt.actor_path(name)
    actor = api.byml.loads(files.pop(api.fmt.actor_path(stock)))
    components = actor['Components']
    tracked = [actor_path]
    if name == ACTOR:
        knife = api.zstool.Sarc(raw(f'Pack/Actor/{DAGGER}.pack.zs'))
        appearance = api.byml.loads(knife.read(api.fmt.actor_path(DAGGER)))['Components']['ModelInfoRef']
        model_data = knife.read(appearance[1:])
        model = api.byml.loads(model_data)
        if model != {'FmdbName': DAGGER, 'ModelProjectName': 'Npc_Hylia_WU_Sheik'} or not resources.get(DAGGER_MODEL):
            raise ValueError('The stock Sheik cutscene knife model is not registered in this ROMFS')
        model_path = f'Component/ModelInfo/{name}.engine__component__ModelInfo.bgyml'
        files.pop(components['ModelInfoRef'][1:])
        components['ModelInfoRef'] = '?' + model_path
        files[model_path] = model_data
        tracked.append(model_path)
    else:
        if name not in ZELDA_BLADES.values() or stock != travel.MASTER_SWORD:
            raise ValueError(f'Unexpected Zelda magic weapon donor: {name} from {stock}')
        # AtSound dispatches the swing to the weapon actor's SLink user.
        # The private magic actors need no sword whoosh. Leave both retail
        # weapons and the player's shared audio bank untouched.
        files.pop(components['SLinkRef'][1:])
        components['SLinkRef'] = ''

    # An empty reference is treated as a fallback by the equipment binder.
    # Give all three routes an explicit sheath actor with no visible model.
    weapon = api.byml.loads(files.pop(components['WeaponRef'][1:]))
    hidden = api.fmt.work(api.fmt.actor_path(INVISIBLE_SHEATH))
    weapon.update(SheathName=hidden, ReplaceSheathName=hidden, ReplaceSheathNameBindZ=hidden)
    weapon_path = f'Component/WeaponParam/{name}.game__component__WeaponParam.bgyml'
    components['WeaponRef'] = '?' + weapon_path
    files[weapon_path] = api.byml.dumps(weapon)
    tracked.append(weapon_path)
    files[actor_path] = api.byml.dumps(actor)
    binary = api.zsmod.sarc_pack(files, like=native)
    for path in tracked:
        resources.need(path, len(files[path]) + 8192)
    resources.need(f'Pack/Actor/{name}.pack.zs', max(resources.get(f'Pack/Actor/{stock}.pack.zs'), len(binary)) + 65536)
    for path, rows in tables.items():
        source, = [row for row in rows if row['__RowId'] == stock]
        row = dict(source, __RowId=name)
        if path == api.fmt.ACTORINFO:
            row['ActorName'] = name
            if name == ACTOR:
                cutscene, = (entry for entry in rows if entry['__RowId'] == DAGGER)
                row.update(**model, ModelAabbMin=cutscene['ModelAabbMin'], ModelAabbMax=cutscene['ModelAabbMax'],
                           InstanceHeapSize=max(source['InstanceHeapSize'], cutscene['InstanceHeapSize']),
                           PreActorRenderInfoHeapSize=max(source['PreActorRenderInfoHeapSize'],
                                                          cutscene['PreActorRenderInfoHeapSize']))
            else:
                row.pop('SLinkUserName', None)
        if 'PouchCategory' in row:
            row.update(IsAutoSaveAfterGet=False, PouchSpecialDeal='NotPushToPouch')
        rows.append(row)
    return binary


def build_invisible_sheath(raw, tables, resources, api):
    source_path = f'Pack/Actor/{KOKIRI_SHEATH}.pack.zs'
    original = raw(source_path)
    pack = api.zstool.Sarc(original)
    files = {path: pack.read(path) for path in pack.names()}
    actor = api.byml.loads(files.pop(api.fmt.actor_path(KOKIRI_SHEATH)))
    components = actor['Components']
    native_model = components.pop('ModelInfoRef')[1:]
    files.pop(native_model)
    path = api.fmt.actor_path(INVISIBLE_SHEATH)
    files[path] = api.byml.dumps(actor)
    resources.need(path, len(files[path]) + 8192)
    binary = api.zsmod.sarc_pack(files, like=original)
    resources.need(INVISIBLE_PACK, max(resources.get(source_path), len(binary)) + 65536)
    for path in (api.fmt.ACTORINFO, api.fmt.GAMEACTORINFO):
        source, = (r for r in tables[path] if r['__RowId'] == KOKIRI_SHEATH)
        row = dict(source, __RowId=INVISIBLE_SHEATH)
        if path == api.fmt.ACTORINFO:
            row.update(ActorName=INVISIBLE_SHEATH, FmdbName='', ModelProjectName='')
            row.pop('PreActorRenderInfoHeapSize', None)
        tables[path].append(row)
    return binary


def current_sword(graph):
    return graph.native(PLAYER, 'QueryEquipmentUserGetDynamicEquipmentActorLink', DynamicEquipmentSlot=SWORD_SLOT)


def actor_is(graph, actor, name):
    return graph.native(PLAYER, 'QueryCheckActorFileName', Actor=actor, ActorFileName=name)


def with_blade_selected(graph, yes, no):
    # The temporary actor never becomes the selected inventory item in the save.
    selected = graph.native('NpcCommon.event.root', 'QueryGetNonStructGameDataString64',
                            GameDataFullName=travel.EQUIPPED_SWORD)
    return graph.select_text(selected, tuple((name, yes) for name in SWORDS), no)


def with_adult_sheik(graph, outfits, yes, no):
    torso = graph.native(PLAYER, 'QueryEquipmentUserGetStaticEquipmentGameActorLink', Slot=1)
    outfit = no
    for name in outfits:
        outfit = graph.select(actor_is(graph, torso, name), yes, outfit, hold=True)
    adult_only = graph.select(graph.native(PLAYER, 'QueryIsPlayerChild'), no, outfit, hold=True)
    return graph.select(graph.read(travel.ERA), no, adult_only, hold=True)


def sword_visible(graph, visible):
    return graph.native(VISIBILITY_DONOR, 'OneShotEquipmentUserRequestSetVisible',
                        DynamicEquipmentSlot=SWORD_SLOT, IsVisible=visible)


def refresh(graph, outfits, zelda_head):
    """Fit the live melee slot to the outfit and restore the pouch selection on exit."""
    sword = current_sword(graph)
    idle = graph.dummy()
    settled = graph.native(PLAYER, 'ExecuteEquipmentUserWaitCreationFinishedAll')
    state = graph.native('Bokoblin.action.strafe.module', 'QueryEquipmentUserGetCurrentEquipmentState',
                         DynamicEquipmentSlot=SWORD_SLOT)

    def equip(name):
        request = graph.native(PLAYER, 'OneShotEquipmentUserRequestCreateDynamicEquipment',
                               EquipmentSlot=SWORD_SLOT, EquipmentState=state, IsNoRelationPouch=True,
                               EquipmentName=name)
        return graph.sequence(request, settled)

    restore = graph.native(PLAYER, 'OneShotPlayerEquipDynamicEquipmentFromGameData', EquipmentSlot=SWORD_SLOT)
    restore_stock = graph.sequence(restore, settled, sword_visible(graph, True), graph.write(HIDDEN, False))
    remove = idle
    for name in (ACTOR, *ZELDA_BLADES.values()):
        remove = graph.select(actor_is(graph, sword, name), restore_stock, remove, hold=True)
    substitute = equip(ACTOR)
    install = graph.select(actor_is(graph, sword, ACTOR), idle, remove, hold=True)
    for name in SWORDS:
        install = graph.select(actor_is(graph, sword, name), substitute, install, hold=True)
    if_sheik = with_adult_sheik(graph, outfits, with_blade_selected(graph, install, remove), remove)

    selected = graph.native('NpcCommon.event.root', 'QueryGetNonStructGameDataString64',
                            GameDataFullName=travel.EQUIPPED_SWORD)
    cases = []
    for stock, name in ZELDA_BLADES.items():
        fit = graph.select(actor_is(graph, sword, stock), equip(name), remove, hold=True)
        cases.append((stock, graph.select(actor_is(graph, sword, name), idle, fit, hold=True)))
    if_zelda = graph.select(zelda_head, graph.select_text(selected, cases, remove), remove, hold=True)
    child = graph.select(graph.native(PLAYER, 'QueryIsPlayerChild'), if_zelda, if_sheik, hold=True)
    # Do not replace gear while a cutscene owns the player.
    event = graph.native('Area.root', 'QueryIsPlayingMainEvent')
    return graph.select(event, idle, child, hold=True)


def outfit_visibility(graph, player_pack, outfits, zelda_worn, main_event):
    """Track visibility by slot, since native equipment can replace the hidden actor."""
    idle = graph.dummy()
    hidden = graph.read(HIDDEN)

    reveal = graph.sequence(sword_visible(graph, True), graph.write(HIDDEN, False))
    restore = graph.select(hidden, reveal, idle, hold=True)
    mark = graph.select(hidden, idle, graph.write(HIDDEN, True))
    hide = graph.sequence(sword_visible(graph, False), mark)
    sword = current_sword(graph)
    # Do not render Sheik's dagger on the stowed attachment. Record this
    # hide too, so a native menu swap to Link's blade also unhides the slot.
    drawn = graph.native(DRAWN_DONOR, 'QueryEquipmentUserIsStateDrawnDynamicEquipmentSlot',
                         archive=player_pack, DynamicEquipmentSlot=SWORD_SLOT)
    dagger = graph.select(drawn, reveal, hide, hold=True)
    proxy = graph.select(actor_is(graph, sword, ACTOR), dagger, restore, hold=True)
    adult = with_adult_sheik(graph, outfits, proxy, restore)
    swords_only = restore
    for actor in (*SWORDS, *ZELDA_BLADES.values()):
        swords_only = graph.select(actor_is(graph, sword, actor), hide, swords_only, hold=True)
    outfit = graph.select(zelda_worn, swords_only, restore, hold=True)
    as_child = graph.select(graph.native(PLAYER, 'QueryIsPlayerChild'), outfit, restore, hold=True)
    in_child_era = graph.select(graph.read(travel.ERA), as_child, adult, hold=True)
    return graph.select(main_event, idle, in_child_era, hold=True)


def build_sheath(sheath, raw, common, resources, api):
    """Hide a separate scabbard without changing either weapon or its socket."""
    import character_idle
    from light_temple_echo import Graph

    pack_path = SHEATHS[sheath]
    original = raw(pack_path)
    pack = api.zstool.Sarc(original)
    files = {path: pack.read(path) for path in pack.names()}
    actor_path = api.fmt.actor_path(sheath)
    actor = api.byml.loads(files[actor_path])
    components = actor['Components']
    if 'AIInfoRef' in components:
        raise ValueError(f'Unexpected stock AI for {sheath}')
    name = f'{sheath}.root'
    info_path = f'AI/AIInfo/{sheath}.engine__actor__AIInfo.bgyml'
    ai_path = f'AI/{name}.ainb'
    components['AIInfoRef'] = '?' + info_path

    data = character_idle.graph()
    data.update(Filename=name, Nodes=[], Commands=[])
    graph = Graph(data, common)
    hidden = graph.read(HIDE_MASTER_SHEATH)
    wait_ai = '_LocalModule_a8365e20ba42.module'
    wait_hide = graph.native(wait_ai, 'ExecuteWaitInputTrue', Input=hidden)
    show_condition = graph.native('BabyDodongo.brain.landbattle.module', 'QueryInvertBool', Bool=hidden)
    wait_show = graph.native(wait_ai, 'ExecuteWaitInputTrue', Input=show_condition)
    fade_type = 'OneShotGameModelControllerSetVisible'
    hide = graph.native('Common.event.root', fade_type, IsVisible=False)
    show = graph.native('Common.event.root', fade_type, IsVisible=True)
    graph.root(graph.sequence(wait_hide, hide, wait_show, show, loop=True))
    files.update({actor_path: api.byml.dumps(actor), ai_path: graph.binary(),
                  info_path: api.byml.dumps({'RootAIRef': f'Work/AI/Root/{name}.ain'})})
    for path in (actor_path, ai_path, info_path):
        resources.need(path, len(files[path]) + 8192)
    binary = api.zsmod.sarc_pack(files, like=original)
    resources.need(pack_path, max(resources.get(pack_path), len(binary)) + 65536)
    return binary
