#!/usr/bin/env python3
"""Build the pond walkway and the house placements in child Lake Hylia."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import zlib
import lake_details

MOD = Path(__file__).resolve().parents[1]
PREFIX = 'LakeHyliaHousing_'
STATIC = 'Banc/HyruleField/HyruleField_Child_Static.bcett.byml.zs'
BANC = 'Banc/GameBancParam/HyruleField_Child.game__banc__GameBancParam.bgyml'


def fit_lab_facade(config, left, lady, info, api):
    """Fit the flipped copy at the lady house's roof height and gable."""
    donor = info[left['source_actor']]
    host = info[lady['source_actor']]
    lo, hi = donor['ModelAabbMin'], donor['ModelAabbMax']
    host_lo, host_hi = host['ModelAabbMin'], host['ModelAabbMax']
    left_x = (host_lo['X'] + host_hi['X']) / 2
    right_x = host_hi['X'] + config['end_projection_m']
    # The mesh bounds include eaves and trim. The screenshot gives a
    # provisional inset from those bounds to the gable wall.
    front_z = host_hi['Z'] - config['host_wall_inset_m'] + config['front_gap_m']
    # After the half-turn, local X maps to -Z and local Z to +X.
    scale = [config['depth_m'] / (hi['X'] - lo['X']),
             host_hi['Y'] / hi['Y'],
             (right_x - left_x) / (hi['Z'] - lo['Z'])]
    dx, dz = config['offset_xz']
    offset = [left_x - lo['Z'] * scale[2] + dx, 0., front_z + lo['X'] * scale[0] + dz]
    rotation = api.matmul(api.euler_matrix(lady['rotation']), api.euler_matrix([0., math.pi / 2, 0.]))
    return api.local_offset(lady['position'], lady['rotation'], offset), api.matrix_euler(rotation), scale


def prepare(raw, tables, resource, api):
    """Register the lake actors and return this mod's scene and resources.

    The windmill builder owns the shared registries. It invokes this before
    finalizing them, so both folders ship identical union registry/resource
    files and work together regardless of overlay order.
    """
    fmt, byml = api.fmt, api.byml
    config = json.loads((MOD / 'housing.json').read_text())
    scene = byml.loads(raw(config['scene']))
    anchors = {int(a['Hash']): a for p in (STATIC, config['scene']) for a in byml.loads(raw(p))['Actors']}
    used = set(anchors)
    info = {r['__RowId']: r for r in tables[fmt.ACTORINFO]}
    pond, lab = config['pond_house'], config['lab_pair']
    front_door = anchors[pond['front_door_hash']]
    # The fishing door's local +Z points into the hut. Local -X is right
    # when viewed from outside looking in, along the front wall.
    pond_slide = api.local_offset([0., 0., 0.], front_door['Rotate'],
                                  [-pond['right_along_wall_m'], 0., pond['back_from_front_m']])
    items = [pond, *lab['houses']]
    sources = {p: {int(a['Hash']): a for a in byml.loads(raw(p))['Actors']}
               for p in {item['source_scene'] for item in items}}
    first = lab['houses'][0]
    lab_source_origin = sources[first['source_scene']][first['source_hash']]['Translate']
    lab_ground = anchors[lab['ground_anchor_hash']]
    lab_origin = [a + b for a, b in zip(lab_ground['Translate'], lab['origin_offset'])]

    def anchor_report(actor):
        return {'actor': actor['Gyaml'], 'hash': int(actor['Hash']), 'position': actor['Translate']}

    output, placements, meshes = {}, [], set()

    def place_house(item, name, position, rotation, scale, turn, collision, dependencies, wall, ground, basis):
        bounds = api.market_groups.bounds(info[item['source_actor']], rotation, scale, position, api)
        label = PREFIX + item['id']
        h = api.windmill_elevator.fresh_id(label, used)
        scene['Actors'].append({'Gyaml': name, 'Hash': h, 'Bakeable': False,
                                 'Phive': {'Placement': {'ID': h}}, 'SRTHash': byml.U32(zlib.crc32(label.encode())),
                                 'Translate': position, 'Rotate': rotation, 'Scale': scale})
        placements.append({'id': item['id'], 'actor': name, 'hash': int(h), 'source_actor': item['source_actor'],
                           'source_hash': item['source_hash'], 'source_scene': item['source_scene'],
                           'position': position, 'rotation': rotation, 'scale': scale,
                           'relative_turn_degrees': turn,
                           'model_center_xz': [(bounds['min'][i] + bounds['max'][i]) / 2 for i in (0, 2)],
                           'world_bounds': bounds, 'collision_bounds': collision, 'shape_name': item['shape'],
                           'wall_anchor': anchor_report(wall), 'ground_anchor': anchor_report(ground),
                           'native_mesh_dependencies': dependencies, 'basis': basis})

    for item in items:
        source = sources[item['source_scene']][item['source_hash']]
        source_name, name = item['source_actor'], PREFIX + item['id']
        assert source['Gyaml'] == source_name and name not in info
        actor_output, collision, dependencies = lake_details.make_runtime_actor(
            name, source_name, item['shape'], tables, resource, raw, api, config['radii_m'])
        output.update(actor_output)
        meshes.update(dependencies)
        scale = [1., 1., 1.]
        if item is pond:
            wall, ground = anchors[pond['wall_anchor_hash']], anchors[pond['ground_anchor_hash']]
            turn, basis = pond['turn_degrees'], pond['basis']
            _, rotation = api.transformed(source, source['Translate'], [0., 0., 0.], math.radians(turn))
            relative = api.market_groups.bounds(info[source_name], rotation, scale, [0., 0., 0.], api)
            center_x = wall['Translate'][0] + pond['center_offset_xz'][0] + pond_slide[0]
            center_z = wall['Translate'][2] + pond['center_offset_xz'][1] + pond_slide[2]
            position = [center_x - (relative['min'][0] + relative['max'][0]) / 2,
                        ground['Translate'][1] + pond['street_height_offset'],
                        center_z - (relative['min'][2] + relative['max'][2]) / 2]
        else:
            wall, ground = anchors[lab['cliff_anchor_hash']], lab_ground
            turn, basis = lab['turn_degrees'], lab['basis']
            position, rotation = api.transformed(source, lab_source_origin, lab_origin, math.radians(turn))
        place_house(item, name, position, rotation, scale, turn, collision, dependencies, wall, ground, basis)

    _, left, lady = placements
    placements[0]['front_wall_slide'] = {'door': anchor_report(front_door), 'offset': pond_slide}
    facade = lab['facade']
    position, rotation, scale = fit_lab_facade(facade, left, lady, info, api)
    front = [position[0], position[1] - facade['front_sink_m'], position[2]]
    rear = api.local_offset(position, lady['rotation'], [0., 0., -facade['rear_setback_m']])
    place_house(dict(first, id=facade['id']), left['actor'], front, rotation, scale, lab['turn_degrees'] + 90.,
                left['collision_bounds'], left['native_mesh_dependencies'], anchors[lab['cliff_anchor_hash']], lab_ground,
                'Lower front copy of the green facade.')
    place_house(dict(first, id=facade['rear_id']), left['actor'], rear, rotation, scale, lab['turn_degrees'] + 90.,
                left['collision_bounds'], left['native_mesh_dependencies'], anchors[lab['cliff_anchor_hash']], lab_ground,
                'Full-height rear copy, set back in the lady-house frame.')
    detail_output, details = lake_details.add(config, placements, scene, anchors, tables, resource, raw, api, used)
    meshes.update(details['shed_walk']['native_mesh_dependencies'])
    for item in details['outdoor_dressing']:
        meshes.update(item['native_mesh_dependencies'])
    output.update(detail_output)
    output[config['scene']] = byml.dumps(scene)
    resource.need(config['scene'], max(len(output[config['scene']]) + 65536,
                                      resource.get(config['scene']) + len(output[config['scene']]) - len(raw(config['scene'])) + 65536))
    banc = byml.loads(raw(BANC))
    report = {'status': 'Pond walkway and terrace follow the housing frontage. Lab facade has a low front copy and a full-height rear copy. Both house groups and the pond paths use neutral-white fill.',
              'scene': config['scene'], 'placements': placements, 'radii_m': config['radii_m'],
              'details': details,
              'native_mesh_dependencies': sorted(meshes),
              'loading_evidence': {'banc_param': BANC, 'main_banc': banc['Banc']['Main'],
                                   'enable_lod_setting': banc['EnableLODSetting'],
                                   'adjacent_banc_names': sorted({x['BancParamName'] for x in banc['OptimizeChangeBancUnits']}),
                                   'interpretation': 'Lake geometry and the location volume belong to HyruleField_Child. No separate LakeHylia Banc entry occurs in the field adjacency list. Private clones use local actor radii, not the source 900-1700m far-scenery radii. Exact resource residency/pop-in cannot be established from descriptors alone.'},
              'outputs': {p: {'uncompressed_bytes': len(data)} for p, data in output.items()}}
    return output, report


def build(romfs, out):
    if out.exists() and any(out.iterdir()):
        raise ValueError('Use a new or empty output directory')
    sys.path.insert(0, str(MOD.parent / 'MarketRowBehindWindmill/tools'))
    import build_row as api
    # One build computes the union tables and budgets for both folders.
    with tempfile.TemporaryDirectory() as tmp:
        result = api.build(romfs, Path(tmp))
        output, report = result['lake_output'], result['lake_report']
        dictionaries = api.zsmod.dicts_by_id(romfs / 'Pack/ZsDic.pack.zs')
        for path, data in output.items():
            dest = out / 'romfs' / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            did = 4 if path.startswith('Pack/') else 3
            dest.write_bytes(api.zsmod.zs(data, did, dictionaries) if path.endswith('.zs') else data)
        shared = [api.fmt.ACTORINFO, api.fmt.GAMEACTORINFO, api.fmt.RESTBL]
        report['shared_with'] = 'MarketRowBehindWindmill'
        report['shared_registry_sha256'] = {}
        for path in shared:
            data = (Path(tmp) / 'romfs' / path).read_bytes()
            dest = out / 'romfs' / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            report['shared_registry_sha256'][path] = hashlib.sha256(data).hexdigest()
            report['outputs'][path] = {'uncompressed_bytes': len(api.zsmod.unzs(data, dictionaries)[0])}
        (out / 'BUILD.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'Built {len(report["placements"])} lake house placements in {len(output) + len(shared)} ROMFS files at {out}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--romfs', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    build(args.romfs, args.out)
