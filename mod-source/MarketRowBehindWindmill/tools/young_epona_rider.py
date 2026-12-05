"""Fit the stock riding clips to Child Link without replacing his skeleton."""

import math
import struct

from bfres import Fres
from light_temple_motion import SKELETAL_ARRAY, SKELETAL_DICT, SKELETAL_SIZE, records
from stock_models import read_model

ADULT_PROJECT = 'Player_Adult_02_H_Animation'
CHILD_PROJECT = 'Player_Child_02_H_Animation'
ANIMATION = f'Model/{CHILD_PROJECT}.anim.bfres.zs'
STOCK_ANIMATION = f'Model/{ADULT_PROJECT}.anim.bfres.zs'
EVENTS = f'AnimationEvent/Animation/{CHILD_PROJECT}.anim.baev.zs'
STOCK_EVENTS = f'AnimationEvent/Animation/{ADULT_PROJECT}.anim.baev.zs'
# Stock young Epona's idle retarget scales saddle height to 62% of adult height.
SADDLE_SCALE = .62
BONE_TRACK_SIZE = 0x38
CURVE_SIZE = 0x30
SCALE_AXES = {0x04: 0, 0x08: 1, 0x0C: 2}
TRANSLATION_AXES = {0x10: 0, 0x14: 1, 0x18: 2}
ROTATION_AXES = {0x20: 0, 0x24: 1, 0x28: 2}
HAS_SCALE, HAS_ROTATION, HAS_TRANSLATION = 0x08, 0x10, 0x20


def parents(model):
    return {bone.name: model.bones[bone.parent].name if bone.parent >= 0 else None for bone in model.bones}


def fit_track(project, track, adult, child, proportion, *, face, reparented):
    data = project.data
    flags = project.u32(track + 0x28)
    base = project.u64(track + 0x10)
    if flags & HAS_SCALE:
        if face:
            struct.pack_into('<3f', data, base, *child.scale)
        base += 12
    if flags & HAS_ROTATION:
        if face:
            struct.pack_into('<4f', data, base, *child.rotate)
        base += 16

    scale = proportion
    offset = tuple(target - source * scale for source, target in zip(adult.translate, child.translate, strict=True))
    if adult.name == 'Root':
        scale, offset = SADDLE_SCALE, (0., 0., 0.)
    elif adult.name == 'Skl_Root':
        # This track is already local to the animated saddle position.
        offset = (0., 0., 0.)
    elif face or reparented:
        # The child face has different local axes. The child knee and some
        # clothing joints also have different parents.
        scale, offset = 0., child.translate
    elif adult.name in ('Leg_1_L', 'Leg_1_R') and flags & HAS_TRANSLATION:
        original = struct.unpack_from('<3f', data, base)
        if math.dist(original, adult.translate) > .005:
            # Keep the authored leg spread in riding poses, scaled to the child hips.
            scale = math.hypot(*child.translate) / math.hypot(*adult.translate)
            offset = (0., 0., 0.)

    if flags & HAS_TRANSLATION:
        original = struct.unpack_from('<3f', data, base)
        struct.pack_into('<3f', data, base, *(value * scale + shift
                                             for value, shift in zip(original, offset, strict=True)))
    curves = project.u64(track + 0x08)
    for curve in range(curves, curves + data[track + 0x2E] * CURVE_SIZE, CURVE_SIZE):
        channel = project.u32(curve + 0x14)
        values = curve + 0x24
        if channel in TRANSLATION_AXES:
            amplitude, origin, delta = struct.unpack_from('<3f', data, values)
            struct.pack_into('<3f', data, values, amplitude * scale,
                             origin * scale + offset[TRANSLATION_AXES[channel]], delta * scale)
        elif face and channel in ROTATION_AXES:
            struct.pack_into('<3f', data, values, 0., child.rotate[ROTATION_AXES[channel]], 0.)
        elif face and channel in SCALE_AXES:
            struct.pack_into('<3f', data, values, 0., child.scale[SCALE_AXES[channel]], 0.)


def build(raw):
    project = Fres(read_model(raw, f'{ADULT_PROJECT}.anim.bfres'))
    adult, child = (Fres(read_model(raw, f'Player_{age}.Player_{age}.bfres')).model() for age in ('Adult', 'Child'))
    adult_bones, child_bones = ({bone.name: bone for bone in model.bones} for model in (adult, child))
    adult_parents, child_parents = parents(adult), parents(child)
    face = {'Face_Root'}
    for bone, parent in child_parents.items():
        if parent in face:
            face.add(bone)
    proportion = child_bones['Skl_Root'].translate[1] / adult_bones['Skl_Root'].translate[1]

    # Keep the native project layout, offsets, bind tables, and curve keys. Only
    # the equal-width file name and numeric pose data in the riding clips change.
    name = project.u64(0x20)
    old, new = f'{ADULT_PROJECT}.anim', f'{CHILD_PROJECT}.anim'
    if project.string(name) != old or len(old) != len(new):
        raise ValueError(f'Unexpected file name in {STOCK_ANIMATION}')
    project.data[name + 2:name + 2 + len(new)] = new.encode('ascii')
    for clip, header in records(project, SKELETAL_ARRAY, SKELETAL_DICT, SKELETAL_SIZE).items():
        if 'Horse' not in clip:
            continue
        count, = struct.unpack_from('<H', project.data, header + 0x4C)
        bind = project.u64(header + 0x20)
        if project.u64(header + 0x18) or project.data[bind:bind + count * 2] != b'\xff\xff' * count:
            raise ValueError(f'Expected an unbound stock riding clip for {clip}')
        tracks = project.u64(header + 0x28)
        for track in range(tracks, tracks + count * BONE_TRACK_SIZE, BONE_TRACK_SIZE):
            bone = project.string(project.u64(track))
            if bone in adult_bones and bone in child_bones:
                fit_track(project, track, adult_bones[bone], child_bones[bone], proportion,
                          face=bone in face, reparented=adult_parents[bone] != child_parents[bone])
    return bytes(project.data)
