"""Small v34/v36 XLNK edits that preserve native action-trigger indices."""

from bisect import bisect_right
from struct import pack, pack_into, unpack_from
from zlib import crc32

from garden_organ import CALL_SIZE, HEADER_SIZE, USER_HEADER_SIZE, align_8

EMPTY_CONDITION = 0xffffffff


class BankEdit:
    """Edit one user. Call indices, container offsets and name offsets stay stable."""

    def __init__(self, stock, user, version):
        self.stock = stock
        self.user = user
        tag, size, number, self.num_params, self.num_assets = unpack_from('<4s4I', stock)
        if (tag, size, number) != (b'XLNK', len(stock), version):
            raise ValueError(f'Expected an XLNK v{version} bank')
        self.triggers, self.properties = unpack_from('<2Q', stock, 24)
        self.num_properties, ne, self.num_direct = unpack_from('<3I', stock, 40)
        self.property_end = self.properties + 8 * self.num_properties
        self.direct_end = self.property_end + 8 * ne + 4 * self.num_direct
        self.extended, self.user_count, self.conditions, self.names = unpack_from('<QI4x2Q', stock, 64)
        self.index = align_8(HEADER_SIZE + 4 * self.user_count)
        self.hashes = unpack_from(f'<{self.user_count}I', stock, HEADER_SIZE)
        self.offsets = unpack_from(f'<{self.user_count}Q', stock, self.index)
        self.definitions = self.index + 8 * self.user_count
        size, self.num_user, num_asset, _, num_trigger = unpack_from('<5I', stock, self.definitions)
        self.asset_table = align_8(self.definitions + size)
        fields = self.definitions + 24
        definitions_names = fields + 24 * (self.num_user + num_asset + num_trigger)
        self.fields = {}
        for i in range(num_asset):
            offset, = unpack_from('<Q', stock, fields + 24 * (self.num_user + i))
            self.fields[self.string(definitions_names + offset)] = i
        self.start = self.user_start(user)
        self.end = min((p for p in (*self.offsets, self.conditions) if p > self.start))
        self.prefix_count, self.call_count, self.asset_count = unpack_from('<H2xII', stock, self.start + 4)
        self.locals_end = self.start + USER_HEADER_SIZE + 8 * self.prefix_count
        self.prefix = self.locals_end + 4 * self.num_user
        table = (self.prefix + 2 * self.call_count + 3) & ~3
        self.table_end = table + self.call_count * CALL_SIZE
        self.user_triggers = self.start + unpack_from('<Q', stock, self.start + 48)[0]
        if not self.direct_end <= self.extended <= self.start < table <= self.table_end <= self.user_triggers <= self.end:
            raise ValueError(f'Unexpected sections in XLNK user {user}')
        self.records = [bytearray(stock[table + i * CALL_SIZE:table + (i + 1) * CALL_SIZE])
                        for i in range(self.call_count)]
        self.keys = [self.string(self.names + unpack_from('<Q', row)[0]) for row in self.records]
        self.sorted_ids = list(unpack_from(f'<{self.call_count}H', stock, self.prefix))
        self.sorted_keys = [self.keys[i] for i in self.sorted_ids]
        if self.sorted_keys != sorted(self.sorted_keys):
            raise ValueError(f'Unexpected name order in XLNK user {user}')
        self.new_assets = bytearray()
        self.new_direct = bytearray()
        self.new_conditions = bytearray()
        self.new_names = bytearray()
        self.new_locals = bytearray()
        self.new_properties = bytearray()
        self.new_containers = bytearray()
        self.extra_params = self.extra_assets = 0

    def string(self, offset):
        return self.stock[offset:self.stock.index(0, offset)]

    def user_start(self, name):
        return self.offsets[self.hashes.index(crc32(name.encode()))]

    def native_call(self, user, name):
        start = self.user_start(user)
        loc, calls = unpack_from('<H2xI', self.stock, start + 4)
        table = (start + USER_HEADER_SIZE + 8 * loc + 4 * self.num_user + 2 * calls + 3) & ~3
        key = name.encode()
        row, = (self.stock[off:off + CALL_SIZE] for off in range(table, table + calls * CALL_SIZE, CALL_SIZE)
                if self.string(self.names + unpack_from('<Q', self.stock, off)[0]) == key)
        return row

    def params(self, row):
        flags, = unpack_from('<H', row, 10)
        if flags & 1:
            raise ValueError('Expected an XLNK asset, not a container')
        offset, = unpack_from('<Q', row, 32)
        mask, = unpack_from('<Q', self.stock, self.asset_table + offset)
        values = iter(unpack_from(f'<{mask.bit_count()}I', self.stock, self.asset_table + offset + 8))
        return {key: next(values) for key, i in self.fields.items() if mask & (1 << i)}

    def name(self, value):
        offset = len(self.stock) - self.names + len(self.new_names)
        if offset >= 1 << 24:
            raise ValueError('XLNK string pool cannot fit another string')
        self.new_names.extend(value.encode() + b'\0')
        return offset

    def direct(self, value):
        index = self.num_direct + len(self.new_direct) // 4
        self.new_direct.extend(pack('<f', value))
        return index

    def condition(self, data):
        index = self.names - self.conditions + len(self.new_conditions)
        self.new_conditions.extend(data)
        return index

    def local(self, name):
        where = self.name(name)
        # A switch stores the global name-ref index. The individual user's
        # list declares that this property belongs to that actor.
        index = self.num_properties + len(self.new_properties) // 8
        self.new_properties.extend(pack('<Q', where))
        self.new_locals.extend(pack('<Q', where))
        return index, where

    def add_asset(self, fields):
        offset = self.triggers - self.asset_table + len(self.new_assets)
        keys = sorted(fields, key=self.fields.__getitem__)
        mask = sum(1 << self.fields[k] for k in keys)
        self.new_assets.extend(pack(f'<Q{len(keys)}I', mask, *(fields[k] for k in keys)))
        self.extra_params += len(keys)
        n = self.asset_count + self.extra_assets
        self.extra_assets += 1
        return n, offset

    def add_call(self, row, name, *, asset, ref, parent=-1, condition=EMPTY_CONDITION):
        key = name.encode()
        pos = bisect_right(self.sorted_keys, key)
        if pos and self.sorted_keys[pos - 1] == key:
            raise ValueError(f'Duplicate new XLNK call {name}')
        index = len(self.records)
        row = bytearray(row)
        pack_into('<Qh', row, 0, self.name(name), asset)
        pack_into('<iII', row, 16, parent, crc32(self.user.encode() + b'/' + key), crc32(key))
        pack_into('<2Q', row, 32, ref, condition)
        self.records.append(row)
        self.sorted_keys.insert(pos, key)
        self.sorted_ids.insert(pos, index)
        return index

    def switch(self, row, prop_index, prop_name, first, last):
        _, old_flags = unpack_from('<hH', row, 8)
        offset = self.user_triggers - self.table_end + len(self.new_containers)
        self.new_containers.extend(pack('<B3xii4xQIhBB', 0, first, last, prop_name, 0xffffffff, prop_index, 0, 0))
        pack_into('<hH', row, 8, -1, old_flags | 1)
        pack_into('<Q', row, 32, offset)

    def build(self):
        stock = self.stock
        header = bytearray(stock[self.start:self.locals_end])
        pack_into('<H', header, 4, self.prefix_count + len(self.new_locals) // 8)
        pack_into('<2I', header, 8, len(self.records), self.asset_count + self.extra_assets)
        front = header + self.new_locals + stock[self.locals_end:self.prefix]
        front.extend(pack(f'<{len(self.sorted_ids)}H', *self.sorted_ids))
        front.extend(bytes(-(self.start + len(front)) % 4))
        for row in self.records:
            front.extend(row)
        front.extend(stock[self.table_end:self.user_triggers])
        front.extend(self.new_containers)
        pack_into('<Q', front, 48, len(front))
        front.extend(stock[self.user_triggers:self.end])
        shift_user = len(front) - (self.end - self.start)
        shift_assets = len(self.new_assets)
        shift_direct = shift_assets + len(self.new_properties) + len(self.new_direct)
        shift_cond = shift_direct + shift_user
        result = bytearray(stock[:self.triggers] + self.new_assets + stock[self.triggers:self.property_end]
                           + self.new_properties + stock[self.property_end:self.direct_end]
                           + self.new_direct + stock[self.direct_end:self.start] + front
                           + stock[self.end:self.names] + self.new_conditions + stock[self.names:] + self.new_names)
        result.extend(bytes(-len(result) % 8))
        pack_into('<I', result, 4, len(result))
        pack_into('<2I', result, 12, self.num_params + self.extra_params, self.num_assets + self.extra_assets)
        pack_into('<2Q', result, 24, self.triggers + shift_assets, self.properties + shift_assets)
        pack_into('<I', result, 40, self.num_properties + len(self.new_properties) // 8)
        pack_into('<I', result, 48, self.num_direct + len(self.new_direct) // 4)
        pack_into('<QI4x2Q', result, 64, self.extended + shift_direct, self.user_count,
                  self.conditions + shift_cond, self.names + shift_cond + len(self.new_conditions))
        for i, old in enumerate(self.offsets):
            pack_into('<Q', result, self.index + 8 * i, old + shift_direct + (shift_user if old > self.start else 0))
        return bytes(result)
