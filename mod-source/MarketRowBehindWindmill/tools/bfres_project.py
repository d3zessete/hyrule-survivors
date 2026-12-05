"""Write compact BFRES resources with no GPU buffers."""

import struct

from bfres import Fres, resdic_build

STRING_POOL = 0xD0
FILE_HEADER_SIZE = 0xF0


class BfresProject:
    """Assemble a BFRES project with a local string pool and relocation table."""

    def __init__(self, source):
        self.data = source.data[:FILE_HEADER_SIZE]
        # Preserve the format and alignment. The project owns all its pointers.
        self.data[0x10:] = bytes(FILE_HEADER_SIZE - 0x10)
        self.strings = {}
        self.pointers = set()

    def append(self, data, alignment=8):
        self.data.extend(bytes(-len(self.data) % alignment))
        start = len(self.data)
        self.data.extend(data)
        return start

    def point(self, location, target):
        struct.pack_into('<Q', self.data, location, target)
        self.pointers.add(location)

    def string(self, location, name):
        self.strings[location] = name

    def dictionary(self, names):
        nodes = resdic_build([name.encode('utf-8') for name in names])
        start = self.append(struct.pack('<Ii', 0, len(names)) + b''.join(
            struct.pack('<iHHQ', *node, 0) for node in nodes))
        for i, name in enumerate(('', *names)):
            self.string(start + 16 + i * 16, name)
        return start

    def move(self, source, start, end, header, size, destination, *, rename=None):
        if not (header + size <= start < end <= source.str_block):
            raise ValueError('Unexpected stock BFRES animation data range')
        data_start = self.append(source.data[start:end])
        self.data[destination:destination + size] = source.data[header:header + size]
        for _, location in source.pointers():
            if header <= location < header + size:
                output = destination + location - header
            elif start <= location < end:
                output = data_start + location - start
            else:
                continue
            target = source.u64(location)
            if start <= target < end:
                self.point(output, data_start + target - start)
            elif source.u64(STRING_POOL) <= target < source.rlt_off:
                name = source.string(target)
                self.string(output, rename[1] if rename and name == rename[0] else name)
            elif target:
                raise ValueError(f'Unsupported stock BFRES animation pointer at {location:#x}')

    def finish(self, name):
        self.string(0x20, name)
        self.string(STRING_POOL, '')
        names = sorted(set(self.strings.values()))
        pool = self.append(struct.pack('<4sIQI', b'_STR', 0, 0, len(names) - 1))
        offsets = {}
        for key in names:
            raw = key.encode('utf-8')
            offsets[key] = self.append(struct.pack('<H', len(raw)) + raw + b'\0', alignment=2)
        for location, key in self.strings.items():
            self.point(location, offsets[key])
        pool_end = len(self.data)
        relocation = self.append(b'')
        struct.pack_into('<Q', self.data, pool + 8, relocation - pool)
        # The header stores the low 16 bits of the first block's offset.
        struct.pack_into('<IHH', self.data, 0x10, offsets[name] + 2, 0, pool & 0xFFFF)
        struct.pack_into('<I', self.data, 0xD8, pool_end - pool)

        entries = []
        for location in sorted(self.pointers):
            if entries and entries[-1][2] < 255 and location == entries[-1][0] + entries[-1][2] * 8:
                entries[-1][2] += 1
            else:
                entries.append([location, 1, 1, 0])
        self.data.extend(struct.pack('<4sIII', b'_RLT', relocation, 6, 0))
        self.data.extend(struct.pack('<QIIii', 0, 0, pool_end, 0, len(entries)))
        self.data.extend(struct.pack('<QIIii', 0, pool_end, 0, len(entries), 0) * 5)
        self.data.extend(b''.join(struct.pack('<IHBB', *entry) for entry in entries))
        struct.pack_into('<II', self.data, 0x18, relocation, len(self.data))
        raw = bytes(self.data)
        Fres(raw)  # Check that every pointer lands in a valid relocation section.
        return raw
