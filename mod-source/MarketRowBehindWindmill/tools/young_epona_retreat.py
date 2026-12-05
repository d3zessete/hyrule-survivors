"""Give young Epona a private destination for the stock mounted rescue."""

from pathlib import Path
from types import SimpleNamespace

from young_epona_water import encode, graph, redirect


BSA = 'Component/BSAParam/Animal_Epona_Child.game__component__BSAParam.bgyml'
ACTION_ROOT_DONOR = 'AI/Animal_Horse.action.root.ainb'
ACTION_DONOR = 'AI/GameRomHorse.action.ReturnToSafePosition.module.ainb'
WARP_DONOR = 'AI/HorseReturnToSafePositionWithEvent.module.ainb'
PONY_ACTION_ROOT = 'AI/Animal_Epona_Child.action.root.ainb'
PONY_ACTION = 'AI/Animal_Epona_Child.action.ReturnToSafePosition.module.ainb'
PONY_WARP = 'AI/Animal_Epona_Child.ReturnToSafePositionWithEvent.module.ainb'
DONORS = (ACTION_ROOT_DONOR, ACTION_DONOR, WARP_DONOR)
PRIVATE_MODULES = (PONY_ACTION_ROOT, PONY_ACTION, PONY_WARP)


def action_slot(path):
    return f'Work/AI/Root/{Path(path).stem}.ain'


def route(files, common):
    """Duplicate only the safe return command's module chain for the pony."""
    main = graph(common.read(ACTION_ROOT_DONOR))
    action, warp = (graph(files[path]) for path in (ACTION_DONOR, WARP_DONOR))
    commands = {entry['Name']: main['Nodes'][entry['Root Node Index']]['Name'] for entry in main['Commands']}
    if (commands['ReturnToSafePosition'], commands['InterruptDrown']) != (
            Path(ACTION_DONOR).stem, 'Animal_Horse.action.interruptdrown.module'):
        raise ValueError('Unexpected native horse action routes')
    redirect(main, ACTION_DONOR, PONY_ACTION)
    redirect(action, WARP_DONOR, PONY_WARP)
    updates = dict(zip(PRIVATE_MODULES, (main, action, warp), strict=True))
    for path, data in updates.items():
        data['Filename'] = Path(path).stem
    return updates


def add(files, resource, common, api):
    from young_epona_retreat_target import patch

    settings = api.byml.loads(files[BSA])
    if settings['ActionSlotMainAin'] != action_slot(ACTION_ROOT_DONOR):
        raise ValueError('Unexpected main action slot for young Epona')
    if set(PRIVATE_MODULES).intersection(files):
        raise ValueError('The pony pack already contains a private safe return')

    updates = route(files, common)
    templates = SimpleNamespace(read=lambda path: files[path] if path in files else common.read(path))
    patch(updates[PONY_WARP], templates)
    settings['ActionSlotMainAin'] = action_slot(PONY_ACTION_ROOT)
    bsa = api.byml.dumps(settings)
    binaries = {path: encode(data) for path, data in updates.items()}
    for path, donor in zip(PRIVATE_MODULES, DONORS, strict=True):
        resource.need(path, max(resource.get(donor), len(binaries[path]) + 8192))
    resource.need(BSA, max(resource.get(BSA), len(bsa) + 8192))
    files.update(binaries)
    files[BSA] = bsa
