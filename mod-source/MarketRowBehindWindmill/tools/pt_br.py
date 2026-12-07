import json
from pathlib import Path
import re
import struct

import character_dialogue as dialogue

DATA = Path(__file__).with_name('pt_br.json')
TOKEN = re.compile(r'\{t:(\d+)\.(\d+):([0-9a-f]*)\}|\{e:([0-9a-f]{8})\}|<c(\d+)>|</c>')


def encode(text):
    out, pos = bytearray(), 0
    for match in TOKEN.finditer(text):
        out += text[pos:match.start()].encode('utf-8')
        if match.group(1) is not None:
            payload = bytes.fromhex(match.group(3))
            out += struct.pack('<BHHH', 0x0e, int(match.group(1)), int(match.group(2)), len(payload)) + payload
        elif match.group(4) is not None:
            out += b'\x0f' + bytes.fromhex(match.group(4))
        else:
            color = 0xffff if match.group(0) == '</c>' else int(match.group(5))
            out += struct.pack('<BHHHH', 0x0e, 0, 3, 2, color)
        pos = match.end()
    return bytes(out + text[pos:].encode('utf-8'))


def apply(files, tables=None):
    kept = []
    for table, entries in json.loads(DATA.read_text(encoding='utf-8')).items():
        if table not in files or tables is not None and table not in tables:
            continue
        indices, strings, _, _ = dialogue.message_index(files[table])
        replacements = {}
        for label, entry in entries.items():
            if label not in indices:
                continue
            if strings[indices[label]] == encode(entry['en']) + b'\0':
                replacements[label] = encode(entry['pt'])
            else:
                kept.append(f'{table}:{label}')
        if replacements:
            files[table] = dialogue.replace_messages(files[table], replacements)
    if kept:
        print(f'Portuguese kept English for {len(kept)} changed messages: {", ".join(kept)}')
    return kept
