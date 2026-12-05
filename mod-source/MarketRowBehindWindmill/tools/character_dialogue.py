"""Append private dialogue tables to the stock locale archives."""
import struct

POUCH_MESSAGES = 'ActorMsg/PouchContent.msbt'


def colored_text(text, color):
    """Encode the stock MSBT color tag and restore the current style after it."""
    tag = struct.pack('<BHHH', 0x0e, 0, 3, 2)
    return tag + struct.pack('<H', color) + text.encode('utf-8') + tag + b'\xff\xff'


def make_message_table(lines):
    """Write a little-endian UTF-8 MSBT with label and text sections."""
    labels = bytearray(struct.pack('<III', 1, len(lines), 12))
    strings = [(text.encode('utf-8') if isinstance(text, str) else text) + b'\0' for text in lines.values()]
    offsets = bytearray(struct.pack('<I', len(strings)))
    cursor = 4 + 4 * len(strings)
    for index, (key, string) in enumerate(zip(lines, strings)):
        label = key.encode('ascii')
        labels += struct.pack('<B', len(label)) + label + struct.pack('<I', index)
        offsets += struct.pack('<I', cursor)
        cursor += len(string)
    header = bytearray(32)
    struct.pack_into('<8sHHBBH', header, 0, b'MsgStdBn', 0xFEFF, 0, 0, 3, 2)
    for name, section in ((b'LBL1', labels), (b'TXT2', offsets + b''.join(strings))):
        header += struct.pack('<4sI8x', name, len(section)) + section
        header += b'\xab' * (-len(header) % 16)
    struct.pack_into('<I', header, 18, len(header))
    return bytes(header)


def message_index(table):
    """Read label indices and UTF-8 strings without interpreting MSBT control tags."""
    label_size, = struct.unpack_from('<I', table, 36)
    labels = table[48:48 + label_size]
    section = (48 + label_size + 15) & ~15
    if table[32:36] != b'LBL1' or table[section:section + 4] != b'TXT2':
        raise ValueError('Expected LBL1 and TXT2 in a housing message table')
    size, count = struct.unpack_from('<I8xI', table, section + 4)
    text = table[section + 16:section + 16 + size]
    offsets = (*struct.unpack_from(f'<{count}I', text, 4), size)
    strings = [text[a:b] for a, b in zip(offsets, offsets[1:])]
    indices = {}
    for bucket in range(struct.unpack_from('<I', labels)[0]):
        count, offset = struct.unpack_from('<II', labels, 4 + bucket * 8)
        for _ in range(count):
            end = offset + 1 + labels[offset]
            name = labels[offset + 1:end].decode('ascii')
            indices[name], = struct.unpack_from('<I', labels, end)
            offset = end + 4
    return indices, strings, section, size


def replace_messages(table, replacements):
    """Replace text at existing labels while retaining the native label buckets."""
    indices, strings, section, size = message_index(table)
    for label, text in replacements.items():
        strings[indices[label]] = text + b'\0'
    pos = 4 + 4 * len(strings)
    offsets = bytearray(struct.pack('<I', len(strings)))
    for text in strings:
        offsets += struct.pack('<I', pos)
        pos += len(text)
    result = bytearray(table[:section + 16])
    struct.pack_into('<I', result, section + 4, pos)
    result += offsets + b''.join(strings)
    result += b'\xab' * (-len(result) % 16)
    result += table[(section + 16 + size + 15) & ~15:]
    struct.pack_into('<I', result, 18, len(result))
    return bytes(result)


def append_message_labels(table, lines):
    """Add text or encoded MSBT messages and retain the stock text and indices."""
    if table[:16] != b'MsgStdBn\xff\xfe\0\0\0\x03\x02\0' or table[32:36] != b'LBL1':
        raise ValueError('Expected a UTF-8 MSBT with label and text sections')
    label_size, = struct.unpack_from('<I', table, 36)
    stock_labels = table[48:48 + label_size]
    text_section = (48 + label_size + 15) & ~15
    if table[text_section:text_section + 4] != b'TXT2':
        raise ValueError('Expected a TXT2 section after the labels')
    text_size, = struct.unpack_from('<I', table, text_section + 4)
    stock_text = table[text_section + 16:text_section + 16 + text_size]
    text_count, = struct.unpack_from('<I', stock_text)
    bucket_count, = struct.unpack_from('<I', stock_labels)
    buckets = []
    for bucket in range(bucket_count):
        count, cursor = struct.unpack_from('<II', stock_labels, 4 + bucket * 8)
        records = {}
        for _ in range(count):
            end = cursor + 1 + stock_labels[cursor]
            name = stock_labels[cursor + 1:end]
            records[name], = struct.unpack_from('<I', stock_labels, end)
            cursor = end + 4
        buckets.append(records)

    new_text = bytearray()
    new_offsets = []
    offset_shift = 4 * len(lines)
    for index, (name, value) in enumerate(lines.items(), text_count):
        name = name.encode('ascii')
        hashed = 0
        for byte in name:
            hashed = (hashed * 0x492 + byte) & 0xffffffff
        bucket = buckets[hashed % bucket_count]
        if name in bucket:
            raise ValueError(f'Message label already exists: {name!r}')
        bucket[name] = index
        new_offsets.append(len(stock_text) + offset_shift + len(new_text))
        new_text.extend((value.encode('utf-8') if isinstance(value, str) else value) + b'\0')

    labels = bytearray(struct.pack('<I', bucket_count))
    records = bytearray()
    for bucket in buckets:
        labels += struct.pack('<II', len(bucket), 4 + 8 * bucket_count + len(records))
        for name, index in bucket.items():
            records += struct.pack('<B', len(name)) + name + struct.pack('<I', index)
    labels += records
    offsets = struct.unpack_from(f'<{text_count}I', stock_text, 4)
    texts = bytearray(struct.pack('<I', text_count + len(lines)))
    texts += struct.pack(f'<{text_count}I', *(offset + offset_shift for offset in offsets))
    texts += struct.pack(f'<{len(lines)}I', *new_offsets)
    texts += stock_text[4 + 4 * text_count:] + new_text

    result = bytearray(table[:32])
    for start, section in ((32, labels), (text_section, texts)):
        result += table[start:start + 4] + struct.pack('<I', len(section)) + table[start + 8:start + 16]
        result += section
        result += b'\xab' * (-len(result) % 16)
    struct.pack_into('<I', result, 18, len(result))
    return bytes(result)


def add(romfs, tables, api, resource, raw, *, pouch_messages):
    messages = {name + '.msbt': make_message_table(table) for name, table in tables.items()}
    stock_pouch_budget = resource.get(POUCH_MESSAGES)
    output = {}
    for file in sorted((romfs / 'Mals').glob('*.Product.110.sarc.zs')):
        path = file.relative_to(romfs).as_posix()
        original = raw(path)
        archive = api.zstool.Sarc(original)
        files = {entry: archive.read(entry) for entry in archive.names()}
        if files.keys() & messages.keys():
            raise ValueError(f'Private message path already exists in {path}')
        stock_pouch = files[POUCH_MESSAGES]
        pouch = append_message_labels(stock_pouch, pouch_messages)
        resource.need(POUCH_MESSAGES, max(len(pouch), stock_pouch_budget + len(pouch) - len(stock_pouch)) + 8192)
        files[POUCH_MESSAGES] = pouch
        files.update(messages)
        output[path] = api.zsmod.sarc_pack(files, like=original)
    if not output:
        raise ValueError('No stock message archives found for the NPC dialogue')
    for path, data in messages.items():
        resource.need(path, len(data) + 8192)
    return output
