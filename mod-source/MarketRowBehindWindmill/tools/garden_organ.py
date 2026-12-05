"""Add garden-only organ gains to the stock v34 SLink bank."""

from struct import pack, pack_into, unpack_from
from zlib import crc32


BANK = 'SLink2/slink2.Product.111.bslnk.zs'
HEADER_SIZE = 96
USER_HEADER_SIZE = 56
CALL_SIZE = 48


def align_8(size):
    return (size + 7) & ~7


def with_organ_gains(stock, source, user, gains):
    # XLNK v34 uses absolute offsets in the file header and user index.
    # User call tables address asset parameters and strings relative to their sections.
    # Layout reference: https://github.com/dt-12345/xlink2/blob/main/src/db/load.cpp
    tag, size, version, param_count, asset_count = unpack_from('<4s4I', stock)
    if (tag, size, version) != (b'XLNK', len(stock), 0x22):
        raise ValueError('Unexpected SLink bank format for the garden organ')
    triggers, properties = unpack_from('<2Q', stock, 24)
    prop_count, enum_count, direct_count = unpack_from('<3I', stock, 40)
    extended, user_count, conditions, names = unpack_from('<QI4x2Q', stock, 64)
    offset_table = align_8(HEADER_SIZE + 4 * user_count)
    hashes = unpack_from(f'<{user_count}I', stock, HEADER_SIZE)
    offsets = unpack_from(f'<{user_count}Q', stock, offset_table)
    new_hash = crc32(user.encode())
    if new_hash in hashes:
        raise ValueError(f'SLink already defines {user}')
    definitions = offset_table + 8 * user_count
    definition_size, user_params, asset_params, _, trigger_params = unpack_from('<5I', stock, definitions)
    asset_table = align_8(definitions + definition_size)
    definition_records = definitions + 24
    definition_names = definition_records + 24 * (user_params + asset_params + trigger_params)

    def name_at(start, offset):
        start += offset
        return stock[start:stock.index(0, start)].decode()

    volume_fields = []
    for index in range(asset_params):
        record = definition_records + 24 * (user_params + index)
        name_offset, kind, value = unpack_from('<QI4xd', stock, record)
        if name_at(definition_names, name_offset) == 'Volume' and kind == 1:
            volume_fields.append((index, value))
    (volume_index, default_gain), = volume_fields
    volume_bit = 1 << volume_index

    donor = offsets[hashes.index(crc32(source.encode()))]
    local_props, calls = unpack_from('<H2xI', stock, donor + 4)
    if local_props or any(unpack_from('<7I', stock, donor + 16)):
        raise ValueError(f'Unexpected properties or triggers on SLink user {source}')
    user_prefix_end = donor + USER_HEADER_SIZE + 4 * user_params
    call_table = (user_prefix_end + 2 * calls + 3) & ~3
    available = {}
    for index in range(calls):
        record = call_table + CALL_SIZE * index
        key, asset, flags, parent = unpack_from('<QhH4xi', stock, record)
        if asset >= 0 and not flags and parent == -1:
            available[name_at(names, key)] = record

    direct_table = properties + 8 * (prop_count + enum_count)
    direct_end = direct_table + 4 * direct_count
    new_calls, new_assets, new_values = bytearray(), bytearray(), bytearray()
    extra_params = 0
    for index, (cue, gain) in enumerate(sorted(gains.items())):
        record = available[cue]
        param_offset, = unpack_from('<Q', stock, record + 32)
        mask, = unpack_from('<Q', stock, asset_table + param_offset)
        params = list(unpack_from(f'<{mask.bit_count()}I', stock, asset_table + param_offset + 8))
        value_index = (mask & (volume_bit - 1)).bit_count()
        stock_gain = default_gain
        if mask & volume_bit:
            ref = params.pop(value_index)
            if ref >= direct_count:
                raise ValueError(f'Expected a direct SLink gain for {cue}')
            stock_gain, = unpack_from('<f', stock, direct_table + 4 * ref)
        params.insert(value_index, direct_count + index)
        new_values.extend(pack('<f', stock_gain * gain))
        call = bytearray(stock[record:record + CALL_SIZE])
        pack_into('<h', call, 8, index)
        pack_into('<I', call, 20, crc32(f'{user}/{cue}'.encode()))
        pack_into('<Q', call, 32, triggers - asset_table + len(new_assets))
        new_calls.extend(call)
        new_assets.extend(pack(f'<Q{len(params)}I', mask | volume_bit, *params))
        extra_params += len(params)

    # Preserve the tower's mixer settings and give the garden user only its two manual cues.
    clone = bytearray(stock[donor:user_prefix_end])
    count = len(gains)
    pack_into('<2I', clone, 8, count, count)
    clone.extend(pack(f'<{count}H', *range(count)))
    clone.extend(bytes(-len(clone) % 4))
    clone.extend(new_calls)
    pack_into('<Q', clone, 48, len(clone))

    new_count = user_count + 1
    new_offset_table = align_8(HEADER_SIZE + 4 * new_count)
    index_growth = new_offset_table + 8 * new_count - definitions
    param_growth = index_growth + len(new_assets)
    user_growth = param_growth + len(new_values)
    name_growth = user_growth + len(clone)
    entries = sorted([(key, where + user_growth) for key, where in zip(hashes, offsets, strict=True)]
                     + [(new_hash, conditions + user_growth)])
    result = bytearray(stock[:HEADER_SIZE])
    result.extend(pack(f'<{new_count}I', *(key for key, _ in entries)))
    result.extend(bytes(new_offset_table - len(result)))
    result.extend(pack(f'<{new_count}Q', *(where for _, where in entries)))
    result.extend(stock[definitions:triggers] + new_assets)
    result.extend(stock[triggers:direct_end] + new_values)
    result.extend(stock[direct_end:conditions] + clone)
    result.extend(stock[conditions:] + user.encode() + b'\0')
    result.extend(bytes(-len(result) % 8))
    pack_into('<I', result, 4, len(result))
    pack_into('<2I', result, 12, param_count + extra_params, asset_count + count)
    pack_into('<2Q', result, 24, triggers + param_growth, properties + param_growth)
    pack_into('<I', result, 48, direct_count + count)
    pack_into('<QI4x2Q', result, 64, extended + user_growth, new_count,
              conditions + name_growth, names + name_growth)
    return bytes(result)
