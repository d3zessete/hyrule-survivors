"""Display standalone stock models for scenery inspection."""
import math

import farore_well


def add(edition, variants, config, shared, resource, raw, scene_path, api):
    from lake_details import place

    byml = api.byml
    maps, report = edition['maps'], edition['report']
    tables = {path: byml.loads(shared[path]) for path in (api.fmt.ACTORINFO, api.fmt.GAMEACTORINFO)}
    models = {row['__RowId']: row for row in tables[api.fmt.ACTORINFO]}
    prefix = config.get('actor_prefix', 'KakarikoPlantSample')
    sources, assets, plans = {}, {}, []
    for group, samples in config['groups'].items():
        for sample in samples:
            source = sample['source_actor']
            path = sample['source_scene']
            if path not in sources:
                sources[path] = {a['Hash']: a for a in byml.loads(raw(path))['Actors']}
            donor = sources[path].get(sample['source_hash'])
            if donor is None or donor['Gyaml'] != source:
                raise ValueError(f'Unexpected plant donor {source} in {path}')
            actor = f'{prefix}_{source}'
            if actor not in assets:
                files, assets[actor] = api.static_props.make(actor, source, None, tables, resource, raw, api)
                maps.update(files)
            if config.get('preserve_orientation'):
                rotation = donor.get('Rotate', [0., 0., 0.])
            else:
                rotation = [math.radians(sample.get('pitch', 0.)), 0., 0.]
            scale = [sample['scale']] * 3
            model = models[source]
            height = sample.get('floor_y', config['floor_y'])
            position = api.static_props.fit(model, sample['center'], height, rotation, scale, api)
            footprint = api.market_groups.bounds(model, rotation, scale, position, api)
            plans.append(dict(assets[actor], id=sample.get('id', source), group=group,
                              source_scene=path, source_hash=sample['source_hash'],
                              position=position, rotation=rotation, scale=scale, bounds=footprint))

    placements = {}
    for variant in variants:
        static_path, dynamic_path = (scene_path(variant, layer) for layer in ('Static', 'Dynamic'))
        static, dynamic = (byml.loads(maps[path]) for path in (static_path, dynamic_path))
        used, srts = farore_well.identity((static, dynamic))
        placements[variant] = []
        for plan in plans:
            label = f'{variant}/PlantInspection/{plan["id"]}'
            placed = place(dynamic, plan['actor'], label, plan['position'], plan['rotation'],
                           plan['scale'], used, srts, api)
            placements[variant].append(dict(plan, hash=placed['hash']))
        maps[dynamic_path] = byml.dumps(dynamic)
        next(info for info in report['scenes'][variant] if info['path'] == dynamic_path)['added'] += len(plans)

    for path, rows in tables.items():
        old_size = len(shared[path])
        shared[path] = byml.dumps(sorted(rows, key=lambda row: row['__RowId']))
        resource.need(path, resource.get(path) + len(shared[path]) - old_size)
    report['plant_inspection'] = placements
