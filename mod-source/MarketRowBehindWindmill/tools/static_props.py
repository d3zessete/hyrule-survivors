"""Reuse native prop models and solid shapes on fixed bodies."""

def make(name, source, shape_name, tables, resource, raw, api, *, radii=None, body_layer='GroundObject',
         body_hit_mask=None, instance_headroom=2 * 1024 * 1024):
    fmt = api.fmt
    template_raw = raw(f'Pack/Actor/{fmt.FLAG}.pack.zs')
    template = api.zstool.Sarc(template_raw)
    source_raw = raw(f'Pack/Actor/{source}.pack.zs')
    native = api.zstool.Sarc(source_raw)
    pack, files, originals = api.make_pack(name, source, source_raw, template_raw, shape_name, body_layer=body_layer,
                                           body_hit_mask=body_hit_mask)
    pack_path = f'Pack/Actor/{name}.pack.zs'
    resource.need(pack_path, len(pack) + 65536)
    for new, old in originals.items():
        archive = native if old in native.names() else template
        size = len(files[new])
        resource.need(new, max(size, resource.get(old) + size - len(archive.read(old))) + 8192)

    original = next(row for row in tables[fmt.ACTORINFO] if row['__RowId'] == source)
    row = {k: v for k, v in original.items() if not k.startswith('ASInfo') and k not in
           ('AnimationResources', 'SLinkUserName', 'ELinkUserName', 'PreActorRenderInfoHeapSize')}
    radii = radii or {'calc': 150., 'display': 300., 'load': 400.}
    row.update(__RowId=name, ClassName='GameActor', IsFarActor=False, UsePreActorRenderer=False,
               IsNotTurnToActor=False, IsSinglePreActorRender=False,
               CalcRadius=radii['calc'], DisplayRadius=radii['display'], LoadRadius=radii['load'])
    if 'ActorName' in row:
        row['ActorName'] = name
    heap = original['InstanceHeapSize']
    row['InstanceHeapSize'] = type(heap)(max(heap, 26912) + instance_headroom)
    tables[fmt.ACTORINFO].append(row)
    game = next(row for row in tables[fmt.GAMEACTORINFO] if row['__RowId'] == fmt.FLAG)
    game = dict(game, __RowId=name, IsBakeCaster=False)
    meshes = []
    if shape_name:
        game['MainRigidBodyLayer'] = body_layer
        shape = api.byml.loads(files[api.paths(name)['shape']])
        for mesh in shape.get('PhshMesh', ()):
            dependency = mesh['PhshMeshPath'].removeprefix('Work/').removesuffix('.phsh') + '.Nin_Ounce_NVN2.bphsh'
            if resource.get(dependency) <= 0:
                raise ValueError(f'Missing native collision resource {dependency}')
            meshes.append(dependency)
    else:
        game.pop('MainRigidBodyLayer', None)
    tables[fmt.GAMEACTORINFO].append(game)
    return {pack_path: pack}, {'actor': name, 'source_actor': source, 'collision_shape': shape_name,
                               'native_mesh_dependencies': meshes, 'physical': bool(shape_name)}


def fit(model, center_xz, y, rotation, scale, api):
    relative = api.market_groups.bounds(model, rotation, scale, [0., 0., 0.], api)
    lo, hi = relative['min'], relative['max']
    x, z = center_xz
    return [x - (lo[0] + hi[0]) / 2, y - lo[1], z - (lo[2] + hi[2]) / 2]
