"""Build the two grounded Ganondorf clips from the original boss animation files."""

import struct

from bfres import Fres
from bfres_project import BfresProject
from stock_models import read_model

SKELETAL_ARRAY, SKELETAL_DICT = 0x58, 0x60
MATERIAL_ARRAY, MATERIAL_DICT = 0x68, 0x70
USER_ARRAY, USER_DICT = 0xB8, 0xC0
SKELETAL_SIZE = 0x50
MATERIAL_SIZE = 0x70
USER_SIZE = 0x10


def records(source, array, dictionary, stride):
    start = source.u64(array)
    names, _ = source.read_dict(source.u64(dictionary))
    return {name: start + i * stride for i, name in enumerate(names)}


def build_motion(raw, project, recovery_clip, run_clip):
    phantom = Fres(read_model(raw, 'Enemy_DungeonBoss_PhantomGanon_Animation.anim.bfres'))
    thief = Fres(read_model(raw, 'Enemy_MiddleBoss_GerudoThief_Animation.anim.bfres'))
    output = BfresProject(phantom)
    clips = output.append(bytes(2 * SKELETAL_SIZE))
    damage = output.append(bytes(MATERIAL_SIZE))
    user_data = output.append(bytes(USER_SIZE))
    damage_name = 'Mta_Npc_DungeonBoss_PhantomGanon_Damage'
    user_name = 'LoadAnimEventSet.flag'
    for array, dictionary, start, names in (
            (SKELETAL_ARRAY, SKELETAL_DICT, clips, [recovery_clip, run_clip]),
            (MATERIAL_ARRAY, MATERIAL_DICT, damage, [damage_name]),
            (USER_ARRAY, USER_DICT, user_data, [user_name]),
    ):
        output.point(array, start)
        output.point(dictionary, output.dictionary(names))
    struct.pack_into('<7H', output.data, 0xE2, 2, 1, 0, 0, 0, 1, 0)

    material = records(phantom, MATERIAL_ARRAY, MATERIAL_DICT, MATERIAL_SIZE)[damage_name]
    material_start = phantom.u64(material + 0x20)
    movements = ((phantom, 'Wait', recovery_clip, material_start),
                 (thief, 'Run_F', run_clip, thief.str_block))
    for i, (source, old, new, last) in enumerate(movements):
        skeletal = records(source, SKELETAL_ARRAY, SKELETAL_DICT, SKELETAL_SIZE)
        clip = skeletal[old]
        start = source.u64(clip + 0x20)
        # Each stock clip owns the data between its bind table and the next clip.
        starts = [source.u64(record + 0x20) for record in skeletal.values()]
        end = min((offset for offset in starts if offset > start), default=last)
        destination = clips + i * SKELETAL_SIZE
        output.move(source, start, end, clip, SKELETAL_SIZE, destination, rename=(old, new))
        root, = struct.unpack_from('<Q', output.data, destination + 0x28)
        base, = struct.unpack_from('<Q', output.data, root + 0x10)
        flags, = struct.unpack_from('<I', output.data, root + 0x28)
        if output.strings[root] != 'Root' or not flags & (1 << 3):
            raise ValueError(f'{old} has no stock root scale to adjust')
        # Clear ScaleOne and ScaleUniform, then apply the existing 20% height adjustment.
        struct.pack_into('<I', output.data, root + 0x28, flags & ~0x03000000)
        struct.pack_into('<f', output.data, base + 4, 1.2)

    output.move(phantom, material_start, phantom.str_block, material, MATERIAL_SIZE, damage)
    user = records(phantom, USER_ARRAY, USER_DICT, USER_SIZE)[user_name]
    if any(phantom.data[user:user + USER_SIZE]):
        raise ValueError(f'Unexpected data for the stock {user_name} flag')
    return output.finish(project)
