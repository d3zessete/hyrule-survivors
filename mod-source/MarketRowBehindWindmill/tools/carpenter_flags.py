"""Append quest records to the stock big-endian GameData list."""
import struct

PATH = 'GameData/GameDataList.Product.110.byml.zs'
FOREST = 'IsGet.Item_Medal_Forest'
GERUDO_PASS = 'IsGet.Item_Token_Gerudo'
ACCEPTED = 'MarketRowWindmill_CarpenterAccepted'
BUILT = 'MarketRowWindmill_CarpenterBuilt'
SITES = {'kakariko': ('A', 'B'), 'lake': ('C', 'D')}
PROJECTS = {'A': 'KakarikoAccess', 'B': 'KakarikoHouses', 'C': 'LakeLab', 'D': 'FishingPond'}
FOUND = {letter: f'CarpenterBlueprint_Found_{project}' for letter, project in PROJECTS.items()}
BLUEPRINT, BLUEPRINT_B = (FOUND[letter] for letter in SITES['kakariko'])
AWAIT_RELOAD = {letter: f'CarpenterBlueprint_AwaitReload_{project}' for letter, project in PROJECTS.items()}
LOADED = {letter: f'CarpenterBlueprint_Loaded_{project}' for letter, project in PROJECTS.items()}
LAB_RESIDENTS = 'LakeHyliaHousing_LabResidents_Exp'
LAB_REQUIREMENTS = (LOADED['C'], LOADED['D'], FOREST, 'IsGet.Item_Medal_Fire', 'IsGet.Item_Medal_Water')
SHARED_LANDING = 'CarpenterBlueprint_Loaded_KakarikoLanding'
FARORE_WELL = 'MarketRowWindmill_FaroreWellUnlocked'
HALL_CLOCK_SHIFTED = 'LakeHyliaHousing_HallClockShifted'
# Reserve the old entry-time flag in the GameData registry.
HALL_EVENING = 'LakeHyliaHousing_HallEvening'
HALL_PAIR = 'LakeHyliaHousing_HallEveningGuests_Exp'
CHEST_OPEN = 'IsTreasureBoxOpen'
FIRE_CHEST_KEY = 'MarketRowWindmill_FireChestKey'
BLUEPRINT_E = 'CarpenterBlueprint_Found_KakarikoDrain'
DRAIN_PENDING = 'CarpenterBlueprint_AwaitReload_KakarikoDrain'
DRAIN_FLOWING = 'CarpenterBlueprint_Loaded_KakarikoDrain'
HIDE_PROJECT = {
    'Water': 'Housing_HideKakarikoWater',
    'Elevator': 'Housing_HideKakarikoElevator',
    'Lab': 'Housing_HideLakesideSunriseHousing',
}
DRAIN_VISIBLE = 'Housing_KakarikoWaterVisible_Exp'
ELEVATOR_VISIBLE = 'Housing_KakarikoElevatorVisible_Exp'
LANDING_VISIBLE = 'Housing_KakarikoLandingVisible_Exp'
LAB_VISIBLE = 'Housing_LakesideSunriseHousingVisible_Exp'
# Keep the former combined quest's Boolean in its previous save position.
ALL_PROJECTS_BUILT = 'CarpenterBlueprint_AllProjectsBuilt'
GERUDO_DODONGO_DEFEATED = 'HousingEncounter_GerudoDodongoDefeated'
WELL_DARK_LINK_DEFEATED = 'HousingEncounter_WellDarkLinkDefeated'
SAVED_ENCOUNTER_DEFEATS = (GERUDO_DODONGO_DEFEATED, WELL_DARK_LINK_DEFEATED)
# Reserve the retired chest and unlock records in their original save slots.
RETIRED_CHEST_PROGRESS = (13356502330773162146, 'HousingEncounter_AdultBoomerang')
MIRROR_DIRECTIONS = 'CapstanMirrorDirIndex'


def name_hash(name):
    """Compute the game's MurmurHash3 name hash with seed zero."""
    data = name.encode('ascii')
    mask = 0xffffffff

    def rotate(value, bits):
        return ((value << bits) | (value >> (32 - bits))) & mask

    def mix(value):
        return (rotate((value * 0xcc9e2d51) & mask, 15) * 0x1b873593) & mask

    result = 0
    end = len(data) & ~3
    for word, in struct.iter_unpack('<I', data[:end]):
        result = (rotate(result ^ mix(word), 13) * 5 + 0xe6546b64) & mask
    result ^= mix(int.from_bytes(data[end:], 'little')) ^ len(data)
    result = ((result ^ (result >> 16)) * 0x85ebca6b) & mask
    result = ((result ^ (result >> 13)) * 0xc2b2ae35) & mask
    return result ^ (result >> 16)


def add(data, chest_ids, *, farore_chest_id=None, secrets=(), upgrades=(), extra_flags=(), journal=False,
        schedule_expressions=None, encounter_progress=(), transient_flags=(), transient_floats=(),
        saved_ints=(), defeat_counters=(), locations=(), independent_flags=(), transient_vectors=(),
        mirror_ids=(), late_upgrades=(), transient_ints=(), trailing_saved_flags=(), trailing_transient_flags=(),
        final_saved_flags=(), final_transient_flags=(), append_saved_flags=(), append_transient_flags=()):
    independent_flags = tuple(independent_flags)
    final_saved_flags = tuple(final_saved_flags)
    if data[:4] != b'BY\x00\x07':
        raise ValueError('Expected the big-endian v7 GameData list')

    def uint(offset):
        return struct.unpack_from('>I', data, offset)[0]

    def count(offset, kind):
        if data[offset] != kind:
            raise ValueError('Unexpected GameData BYML node type')
        return int.from_bytes(data[offset + 1:offset + 4], 'big')

    def strings(offset):
        for i in range(count(offset, 0xc2)):
            start = offset + uint(offset + 4 + 4 * i)
            yield data[start:data.index(b'\0', start)].decode()

    keys = list(strings(uint(4)))

    def fields(offset):
        return {keys[int.from_bytes(data[p:p + 3], 'big')]: p + 4
                for p in range(offset + 4, offset + 4 + 8 * count(offset, 0xc1), 8)}

    def array(offset, kind):
        size = count(offset, 0xc0)
        if data[offset + 4:offset + 4 + size] != bytes([kind]) * size:
            raise ValueError('Unexpected GameData array element type')
        return offset + 4 + ((size + 3) & ~3), size

    root = fields(uint(12))
    tables = fields(uint(root['Data']))
    bool_pointer = tables['Bool']
    pointers, size = array(uint(bool_pointer), 0xc1)
    records = {uint(fields(pointer)['Hash']): pointer
               for pointer in struct.unpack_from(f'>{size}I', data, pointers)}
    forest_hash = name_hash(FOREST)
    if len(records) != size or forest_hash not in records:
        raise ValueError('Unexpected stock Boolean table')
    template = records[forest_hash]
    template_fields = fields(template)
    if any(uint(template_fields[key]) != value for key, value in
           {'DefaultValue': 0, 'ResetTypeValue': 8, 'SaveFileIndex': 0}.items()):
        raise ValueError('Unexpected saved Boolean layout')

    updated = bytearray(data)
    updated.extend(b'\0' * (-len(updated) % 4))

    def append_record(template, **values):
        original = fields(template)
        start = len(updated)
        updated.extend(data[template:template + 4 + 8 * len(original)])
        for key, value in values.items():
            struct.pack_into('>I', updated, start + original[key] - template, value)
        return start

    def write_array(members, kind):
        start = len(updated)
        size = len(members)
        updated.extend(b'\xc0' + size.to_bytes(3, 'big'))
        updated.extend(bytes([kind]) * size + b'\0' * (-size % 4))
        updated.extend(struct.pack(f'>{size}I', *members))
        return start

    def append_array(pointer, members):
        struct.pack_into('>I', updated, pointer, write_array(members, 0xc1))

    def add_flag(flag, reset_type):
        if flag in records:
            raise ValueError(f'GameData already contains {flag:#x}')
        records[flag] = append_record(template, Hash=flag, ResetTypeValue=reset_type)

    for name in (ACCEPTED, BUILT, BLUEPRINT):
        add_flag(name_hash(name), 8)

    # The native chest reads IsTreasureBoxOpen.<decimal instance ID>. Add a
    # struct member pointing to its own saved Boolean, as the stock chests do.
    struct_pointers, struct_count = array(uint(tables['Struct']), 0xc1)
    chest_struct, = [fields(pointer) for pointer in struct.unpack_from(f'>{struct_count}I', data, struct_pointers)
                     if uint(fields(pointer)['Hash']) == name_hash(CHEST_OPEN)]
    member_pointer = chest_struct['DefaultValue']
    member_offsets, member_count = array(uint(member_pointer), 0xc1)
    members = list(struct.unpack_from(f'>{member_count}I', data, member_offsets))
    native_open = fields(records[uint(fields(members[0])['Value'])])
    native_reset = uint(native_open['ResetTypeValue'])
    member_names = {uint(fields(ptr)['Hash']) for ptr in members}

    def add_chest(chest_id, reset_type=native_reset):
        member_name = name_hash(str(chest_id))
        if member_name in member_names:
            raise ValueError('GameData already contains the chest instance')
        member_names.add(member_name)
        chest_flag = name_hash(f'{CHEST_OPEN}.{chest_id}')
        add_flag(chest_flag, reset_type)
        members.append(append_record(members[0], Hash=member_name, Value=chest_flag))

    # Preserve every previously shipped flag's position in the saved table.
    village, lake = SITES.values()
    for letter in village:
        add_chest(chest_ids[letter])
    add_flag(name_hash(BLUEPRINT_B), 8)
    for name in (*(AWAIT_RELOAD[letter] for letter in village), *(LOADED[letter] for letter in village), SHARED_LANDING):
        add_flag(name_hash(name), 8)
    for letter in lake:
        add_chest(chest_ids[letter])
        for name in (FOUND[letter], AWAIT_RELOAD[letter], LOADED[letter]):
            add_flag(name_hash(name), 8)
    if farore_chest_id is not None:
        add_chest(farore_chest_id)
        add_flag(name_hash(FARORE_WELL), 8)
    for name in secrets:
        add_flag(name_hash(name), 8)
    for chest_id, name in upgrades:
        add_chest(chest_id)
        add_flag(name_hash(name), 8)
    for name in extra_flags:
        add_flag(name_hash(name), 8)
    for chest_id, name in encounter_progress:
        if chest_id is not None:
            add_chest(chest_id)
        add_flag(name_hash(name), 8)
    if locations:
        entry, = [fields(p) for p in struct.unpack_from(f'>{struct_count}I', data, struct_pointers)
                  if uint(fields(p)['Hash']) == name_hash('IsVisitLocation')]
        pointer = entry['DefaultValue']
        offset, size_locations = array(uint(pointer), 0xc1)
        location_members = list(struct.unpack_from(f'>{size_locations}I', data, offset))
        for location in locations:
            name = f'IsVisitLocation.{location}'
            key = name_hash(name)
            if name not in independent_flags and name not in final_saved_flags:
                add_flag(key, 8)
            location_members.append(append_record(location_members[0], Hash=name_hash(location), Value=key))
        append_array(pointer, location_members)
    for name in independent_flags:
        add_flag(name_hash(name), 8)
    for chest_id, name in late_upgrades:
        # Temple of Light spells survive ordinary departures and room resets.
        add_chest(chest_id, reset_type=8)
        add_flag(name_hash(name), 8)
    append_array(member_pointer, members)

    saved_bools = len(records) - size
    def append_transient(name, donor):
        key = name_hash(name)
        source = records[name_hash(donor)]
        if key in records or uint(fields(source)['SaveFileIndex']) != 0xffffffff:
            raise ValueError(f'Invalid transient GameData Boolean {name}')
        records[key] = append_record(source, Hash=key)

    for name, donor in transient_flags:
        append_transient(name, donor)

    # Preserve the indices of previously shipped saved and transient records.
    for name in trailing_saved_flags:
        add_flag(name_hash(name), 8)
        saved_bools += 1
    for name, donor in trailing_transient_flags:
        append_transient(name, donor)
    for name in final_saved_flags:
        add_flag(name_hash(name), 8)
        saved_bools += 1
    for name, donor in final_transient_flags:
        append_transient(name, donor)
    for name in append_saved_flags:
        add_flag(name_hash(name), 8)
        saved_bools += 1
    for name, donor in append_transient_flags:
        append_transient(name, donor)

    # Preserve the stock Boolean record order and append the new flags.
    append_array(bool_pointer, list(records.values()))

    saved_ints = tuple(saved_ints)
    defeat_counters = tuple(defeat_counters)
    mirror_ids = tuple(mirror_ids)
    if saved_ints or defeat_counters or mirror_ids or transient_ints:
        int_pointer = tables['Int']
        offsets, number = array(uint(int_pointer), 0xc1)
        ints = {uint(fields(ptr)['Hash']): ptr for ptr in struct.unpack_from(f'>{number}I', data, offsets)}
        stock_time = ints[name_hash('MiniGame_DampeRace_BestTime_Minutes')]
        native_defeat = ints[name_hash('DefeatedEnemyNum.Enemy_TorchSlug')]

        def add_int(name, donor, **values):
            key = name_hash(name)
            if key in ints:
                raise ValueError(f'GameData already contains {name}')
            ints[key] = append_record(donor, Hash=key, **values)
            return key

        for name, default in saved_ints:
            add_int(name, stock_time, DefaultValue=default)
        if mirror_ids:
            entry, = [fields(p) for p in struct.unpack_from(f'>{struct_count}I', data, struct_pointers)
                      if uint(fields(p)['Hash']) == name_hash(MIRROR_DIRECTIONS)]
            pointer = entry['DefaultValue']
            offset, count_mirrors = array(uint(pointer), 0xc1)
            members = list(struct.unpack_from(f'>{count_mirrors}I', data, offset))
            mirror = ints[uint(fields(members[0])['Value'])]
            for instance in mirror_ids:
                name = str(instance)
                key = add_int(f'{MIRROR_DIRECTIONS}.{name}', mirror)
                members.append(append_record(members[0], Hash=name_hash(name), Value=key))
            append_array(pointer, members)
        if defeat_counters:
            entry, = [fields(ptr) for ptr in struct.unpack_from(f'>{struct_count}I', data, struct_pointers)
                      if uint(fields(ptr)['Hash']) == name_hash('DefeatedEnemyNum')]
            ptr = entry['DefaultValue']
            offset, number = array(uint(ptr), 0xc1)
            entries = list(struct.unpack_from(f'>{number}I', data, offset))
            for name in defeat_counters:
                key = add_int(f'DefeatedEnemyNum.{name}', native_defeat, ResetTypeValue=9, SaveFileIndex=0xffffffff)
                entries.append(append_record(entries[0], Hash=name_hash(name), Value=key))
            append_array(ptr, entries)
        for name in transient_ints:
            add_int(name, native_defeat, DefaultValue=0, ResetTypeValue=9, SaveFileIndex=0xffffffff)
        append_array(int_pointer, list(ints.values()))

    if transient_floats:
        pointer = tables['Float']
        offsets, count_floats = array(uint(pointer), 0xc1)
        floats = list(struct.unpack_from(f'>{count_floats}I', data, offsets))
        by_hash = {uint(fields(item)['Hash']): item for item in floats}
        donor = next(item for item in floats if all(uint(fields(item)[key]) == value for key, value in
                     {'DefaultValue': 0, 'ResetTypeValue': 9, 'SaveFileIndex': 0xffffffff}.items()))
        for name, default in transient_floats:
            key = name_hash(name)
            if key in by_hash:
                raise ValueError(f'GameData already contains {name}')
            default_bits, = struct.unpack('>I', struct.pack('>f', default))
            by_hash[key] = append_record(donor, Hash=key, DefaultValue=default_bits)
        append_array(pointer, list(by_hash.values()))

    if transient_vectors:
        pointer = tables['Vector3']
        offsets, number = array(uint(pointer), 0xc1)
        vectors = list(struct.unpack_from(f'>{number}I', data, offsets))
        hashes = {uint(fields(item)['Hash']) for item in vectors}
        # Link's departure position must survive a map reload before it is read.
        donor, = [item for item in vectors if uint(fields(item)['Hash']) == name_hash('Sequence_ReservedNextPosition')]
        donor_fields = fields(donor)
        if uint(donor_fields['SaveFileIndex']) != 0xffffffff or uint(donor_fields['ResetTypeValue']) != 0:
            raise ValueError('Unexpected transient scene-position record')
        for name in transient_vectors:
            key = name_hash(name)
            if key in hashes:
                raise ValueError(f'GameData already contains {name}')
            hashes.add(key)
            vectors.append(append_record(donor, Hash=key))
        append_array(pointer, vectors)

    saved_enums = 0
    if journal:
        import carpenter_mission as mission

        def table_records(kind):
            pointer = tables[kind]
            start, count = array(uint(pointer), 0xc1)
            return pointer, list(struct.unpack_from(f'>{count}I', data, start))

        def named_record(entries, name):
            hashed = name_hash(name)
            record, = [p for p in entries if uint(fields(p)['Hash']) == hashed]
            return record

        def words(values):
            updated.extend(b'\0' * (-len(updated) % 8))
            start = len(updated)
            updated.extend(struct.pack(f'>{len(values)}q', *values))
            return write_array(tuple(range(start, len(updated), 8)), 0xd5)

        enum_pointer, enums = table_records('Enum')
        step = named_record(enums, f'Step_{mission.SAVE_STEP_DONOR}')
        step_fields = fields(step)
        if any(uint(step_fields[key]) != value for key, value in
               {'DefaultValue': name_hash(mission.NOT_STARTED), 'ResetTypeValue': 8, 'SaveFileIndex': 0}.items()):
            raise ValueError('Unexpected stock challenge step layout')

        string_ids = {name: i for i, name in enumerate(strings(uint(8)))}
        expr_pointer, expressions = table_records('BoolExp')
        donor = named_record(expressions, f'{mission.SAVE_EXPR_DONOR}_IsCompleted_Exp')

        def add_expression(name, terms):
            pointers = [words(term) for term in terms]
            expressions.append(append_record(donor, Hash=name_hash(name), Values=write_array(pointers, 0xc0)))

        # Native BoolExp instructions read a Boolean (0), compare an enum (1, 2),
        # and combine Boolean values with AND (3), OR (4), or NOT (5) in postfix order.
        for entry in mission.MISSIONS.values():
            step_hash = name_hash(entry.step_flag)
            enums.append(append_record(step, Hash=step_hash,
                                       RawValues=write_array([string_ids[name] for name in entry.step_values], 0xa0),
                                       Values=words([name_hash(name) for name in entry.step_values])))
            add_expression(entry.completion_expression, [(1, step_hash), (2, name_hash(mission.COMPLETE))])
            for stage in entry.stages:
                if len(stage.requirements) == 2:
                    terms = [(0, name_hash(flag)) for flag in stage.requirements]
                    add_expression(entry.gate(stage), [*terms, (3 if stage.require_all else 4,)])
            saved_enums += 1
        terms = [(0, name_hash(flag)) for flag in LAB_REQUIREMENTS]
        add_expression(LAB_RESIDENTS, [*terms, *([(3,)] * (len(terms) - 1)),
                                       (0, name_hash(HIDE_PROJECT['Lab'])), (5,), (3,)])
        for name, terms in (schedule_expressions or {}).items():
            add_expression(name, terms)
        for project, visible, loaded in (('Water', DRAIN_VISIBLE, DRAIN_FLOWING),
                                         ('Elevator', ELEVATOR_VISIBLE, LOADED['A']),
                                         ('Lab', LAB_VISIBLE, LOADED['C'])):
            add_expression(visible, [(0, name_hash(loaded)), (0, name_hash(HIDE_PROJECT[project])), (5,), (3,)])
        # The shared landing is used by the houses and the elevator route.
        add_expression(LANDING_VISIBLE, [(0, name_hash(LOADED['A'])),
                                         (0, name_hash(HIDE_PROJECT['Elevator'])), (5,), (3,),
                                         (0, name_hash(LOADED['B'])), (4,)])
        append_array(enum_pointer, enums)
        append_array(expr_pointer, expressions)

    # Slot 0 stores eight bytes per saved scalar. Mirror the stock metadata
    # layout for the new slot-0 records.
    growth = 8 * (saved_bools + saved_enums + len(saved_ints) + len(mirror_ids))
    metadata = fields(uint(root['MetaData']))
    for key in ('AllDataSaveOffset', 'AllDataSaveSize'):
        offset = metadata[key]
        struct.pack_into('>I', updated, offset, uint(offset) + growth)
    for key in ('SaveDataOffsetPos', 'SaveDataSize'):
        offset, count_slots = array(uint(metadata[key]), 0xd1)
        if count_slots != 4:
            raise ValueError('Unexpected GameData save slot count')
        struct.pack_into('>I', updated, offset, uint(offset) + growth)
    return bytes(updated)
