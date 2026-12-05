"""Send the mounted pony through the native safe return in deep water."""

import struct
from pathlib import Path


GLOBAL_AI = 'Pack/AI.Global.Product.111.pack.zs'
BRAIN = 'AI/Animal_Epona_Child.brain.root.ainb'
RIDDEN = 'AI/Animal_Horse.brain.ridden.module.ainb'
CHECK = 'AI/Animal_Horse.CheckChangeToMoveToSafePosition.module.ainb'
DEPTH_QUERY_DONOR = 'AI/QuadrupedCommon.action.fall.module.ainb'
PONY_RIDDEN = 'AI/Animal_Epona_Child.brain.ridden.module.ainb'
PONY_CHECK = 'AI/Animal_Epona_Child.CheckRiddenWaterDepth.module.ainb'
PRIVATE_MODULES = (PONY_RIDDEN, PONY_CHECK)
DEPTH_M = .75


def graph(data):
    from ainb import AINB

    return AINB.from_binary(data).as_dict()


def encode(data):
    from ainb import AINB

    binary = AINB.from_dict(dict(data, Blackboard=data['Blackboard'] or {'F32': []})).to_binary()
    if graph(binary) != data:
        raise ValueError(f'The {data["Filename"]} graph failed its round-trip check')
    return binary


def redirect(data, original, replacement):
    source, target = Path(original), Path(replacement)
    module, = [item for item in data['Modules'] if item['Path'] == source.name]
    node, = [item for item in data['Nodes'] if item['Name'] == source.stem and 'Is Module' in item['Flags']]
    module['Path'] = target.name
    node['Name'] = target.stem


def patch(brain, ridden, safe_check, depth_donor):
    from fortress_visit import add_node

    brain, ridden, check, donor = map(graph, (brain, ridden, safe_check, depth_donor))
    redirect(brain, RIDDEN, PONY_RIDDEN)
    redirect(ridden, CHECK, PONY_CHECK)
    ridden['Filename'] = Path(PONY_RIDDEN).stem
    check['Filename'] = Path(PONY_CHECK).stem

    root = check['Nodes'][check['Commands'][0]['Root Node Index']]
    branches = {child['Name']: child for child in root['Plugs']['Child']}
    action, idle = (branches[name]['Node Index'] for name in ('True', 'False'))
    native = check['Nodes'][root['Queries'][0]]
    rider = ridden['Nodes'][0]
    water, threshold = (donor['Nodes'][i] for i in (11, 12))
    if (native['Name'], check['Nodes'][action]['Name'], check['Nodes'][idle]['Name'], rider['Name'],
            water['Name'], threshold['Name']) != (
            'QueryHorseHasToReturnToSafePos', 'OneShotBSABrainVerbSetter', 'ExecuteGenericSetResultNone',
            'QueryRidableIsRidden', 'QueryPhysicsCctGetWaterDepth', 'QueryMathLessF32'):
        raise ValueError('Unexpected native horse water safety templates')

    # Keep the existing safe-position trigger first. If it has not fired,
    # apply the depth limit only while the pony carries the player.
    mounted = add_node(check, rider)['Node Index']
    depth = add_node(check, water)['Node Index']
    limit = add_node(check, threshold)
    literal, measured = limit['Parameters']['Inputs']['Float']
    # AINB stores F32 values. Normalize the literal before its exact round-trip check.
    literal['Default Value'], = struct.unpack('<f', struct.pack('<f', DEPTH_M))
    measured['Node Index'] = depth
    limit['Queries'] = [depth]
    limit['Plugs']['Generic'][0]['Node Index'] = depth

    def select(query, on_true, on_false):
        selector = add_node(check, root)
        selector['Flags'] = []
        selector['Queries'] = [query]
        selector['Parameters']['Inputs']['Bool'][0]['Node Index'] = query
        selector['Plugs']['Generic'][0]['Node Index'] = query
        for child in selector['Plugs']['Child']:
            child['Node Index'] = {'True': on_true, 'False': on_false}[child['Name']]
        return selector['Node Index']

    deep = select(limit['Node Index'], action, idle)
    branches['False']['Node Index'] = select(mounted, deep, idle)
    return dict(zip((BRAIN, *PRIVATE_MODULES), map(encode, (brain, ridden, check)), strict=True))


def add(files, resource, raw, api):
    import young_epona_retreat

    common = api.zstool.Sarc(raw(GLOBAL_AI))
    updates = patch(files[BRAIN], common.read(RIDDEN), common.read(CHECK), files[DEPTH_QUERY_DONOR])
    for path, source in zip((BRAIN, *PRIVATE_MODULES), (BRAIN, RIDDEN, CHECK), strict=True):
        if path != BRAIN and path in files:
            raise ValueError(f'The pony pack already contains {path}')
        binary = updates[path]
        resource.need(path, max(resource.get(source), len(binary) + 8192))
    files.update(updates)
    young_epona_retreat.add(files, resource, common, api)
