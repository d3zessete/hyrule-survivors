"""Shared BYML, compressed archive, and resource-table helpers."""
from pathlib import Path
import struct
import sys
import zlib

sys.path.insert(0, str(Path(__file__).resolve().with_name("vendor")))
import byml
import zsmod
import zstool

FLAG = "Obj_Flag_A_01"
STATIC = "Banc/KakarikoVillage/KakarikoVillage_Child_Static.bcett.byml.zs"
DYNAMIC = "Banc/KakarikoVillage/KakarikoVillage_Child_Dynamic.bcett.byml.zs"
ACTORINFO = "RSDB/ActorInfo.Product.111.rstbl.byml.zs"
GAMEACTORINFO = "RSDB/GameActorInfo.Product.111.rstbl.byml.zs"
RESTBL = "System/Resource/ResourceSizeTable.Product.111.Nin_Ounce_NVN2.rsizetable.zs"


def f3(values):
    return dict(zip("XYZ", map(float, values)))


def actor_path(name):
    return f"Actor/{name}.engine__actor__ActorParam.bgyml"


def physics_path(name):
    return f"Component/Physics/{name}.engine__component__PhysicsParam.bgyml"


def controller_path(name):
    return f"Phive/ControllerSetParam/{name}.phive__ControllerSetParam.bgyml"


def shape_path(name):
    return f"Phive/ShapeParam/{name}__Physical.phive__ShapeParam.bgyml"


def work(path):
    assert path.endswith('.bgyml')
    return "Work/" + path[:-6] + ".gyml"


class ResourceTable:
    def __init__(self, raw):
        assert raw[:6] == b"RESTBL" and struct.unpack_from('<I', raw, 6)[0] == 1
        self.header = raw[:22]
        width, count, named = struct.unpack_from('<III', raw, 10)
        end = 22 + 8 * count
        assert len(raw) == end + (width + 4) * named
        pairs = list(struct.iter_unpack('<II', raw[22:end]))
        assert pairs == sorted(pairs) and len(dict(pairs)) == count
        self.entries = dict(pairs)
        self.named = raw[end:]
        self.changes = {}

    def get(self, path):
        return self.entries.get(zlib.crc32(path.removesuffix('.zs').encode()), 0)

    def need(self, path, size):
        path = path.removesuffix('.zs')
        crc = zlib.crc32(path.encode())
        old = self.entries.get(crc, 0)
        new = max(old, (size + 7) & ~7)
        self.entries[crc] = new
        if old != new:
            self.changes[path] = {'before': old, 'after': new}

    def dumps(self):
        header = bytearray(self.header)
        struct.pack_into('<I', header, 14, len(self.entries))
        return bytes(header) + b''.join(struct.pack('<II', *r) for r in sorted(self.entries.items())) + self.named
