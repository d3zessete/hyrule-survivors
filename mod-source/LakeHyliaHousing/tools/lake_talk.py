"""Place the Castle Town speakers with private talk events at adult Lake Hylia."""
import json
import math
from pathlib import Path

import character_idle
import character_talk

ACTOR = 'LakeHyliaHousing_MaskHintMan'
ITCHY = 'LakeHyliaHousing_ItchyWoman'
SOLDIER = 'LakeHyliaHousing_WoundedSoldier'
SPEAKERS = {ACTOR: 'adult_mask_hint_man', ITCHY: 'adult_itchy_woman', SOLDIER: 'adult_wounded_soldier'}
EVENT = character_talk.event_name(ACTOR)
MESSAGE_FILE = character_talk.message_file(ACTOR)
LABEL = character_talk.LABEL
FLOW = character_talk.flow_path(ACTOR)
RESTORED_FLOW = ACTOR + '.restored.bfevfl'
WATER_MEDALLION = 'IsGet.Item_Medal_Water'
ROOT = f'AI/{ACTOR}.root.ainb'
SETTINGS = character_talk.SETTINGS
ASSETS = Path(__file__).with_name('assets')
SHAPE = 'Npc_Hylia_MN_0XX_Tgt_0'


def configure_water_dialogue(chart, dry_count):
    from evfl.util import make_index

    chart.events[dry_count - 1].data.nxt = make_index(None)
    character_talk.select_talk_by_flag(chart, WATER_MEDALLION, chart.events[dry_count], chart.events[0])


def assets(actor=ACTOR):
    return {path: (ASSETS / Path(path).name).read_bytes()
            for path in (f'AI/{actor}.root.ainb', character_talk.flow_path(actor))}


def add(config, scene, tables, resource, raw, api, used, srts, *, actor=ACTOR, shape_name=SHAPE):
    import lake_adult

    byml = api.byml
    native, original_path = config['source_actor'], api.MARKET.format('Static')
    donor, = [a for a in byml.loads(raw(original_path))['Actors'] if a['Hash'] == config['source_hash']]
    if donor['Gyaml'] != native:
        raise ValueError(f'Unexpected Castle Town donor for {actor}')

    command = config.get('animation_command', character_idle.COMMAND)
    output = make_speaker(actor, native, shape_name, command, assets(actor), tables, resource, raw, api)
    flow = character_talk.flow_path(actor)
    placement = lake_adult.place(scene, actor, actor, config['position'],
                                [0., math.radians(config['yaw_degrees']), 0.],
                                [1., 1., 1.], used, srts, api)
    return output, dict(placement, actor=actor, source_actor=native, source_scene=original_path,
                        source_hash=config['source_hash'], event=character_talk.event_name(actor), flowchart=flow,
                        message_file=character_talk.message_file(actor) + '.msbt', label=LABEL,
                        speech_pages=config.get('adult_speech_pages', config['speech_pages']), animation_command=command)


def make_speaker(actor, native, shape_name, command, compiled, tables, resource, raw, api, *,
                 passive=False, close_talk=False, ambient_clip=None, event_performer=None,
                 animation_override=None, front_talk=False, keep_equipment=False, talk_radius_scale=1.,
                 slink_user=None):
    byml, fmt = api.byml, api.fmt

    def pack(name):
        return api.zstool.Sarc(raw(f'Pack/Actor/{name}.pack.zs'))

    output, _ = api.static_props.make(actor, native, shape_name, tables, resource, raw, api)
    pack_path = f'Pack/Actor/{actor}.pack.zs'
    base = api.zstool.Sarc(output[pack_path])
    files = {name: base.read(name) for name in base.names()}
    donor_pack = pack(native)
    donor = byml.loads(donor_pack.read(fmt.actor_path(native)))
    donor_components = donor.get('Components', {})
    required_components = {'AnimationRef', 'ASRef'}
    if keep_equipment:
        required_components.add('EquipmentUserRef')
    while '$parent' in donor and not required_components <= donor_components.keys():
        parent = donor['$parent'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
        donor = byml.loads(donor_pack.read(parent))
        donor_components = donor.get('Components', {}) | donor_components
    paths = api.paths(actor)
    root = byml.loads(files[paths['actor']])
    model = byml.loads(files[paths['model']])
    while '$parent' in model:
        parent = model['$parent'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
        native_model = donor_pack.read(parent) if parent in donor_pack.names() else raw(parent)
        files[parent] = native_model
        resource.need(parent, max(resource.get(parent), len(native_model) + 8192))
        model = byml.loads(native_model)
    animation = donor_components['AnimationRef'].removeprefix('?')
    native_as = donor_components['ASRef'].removeprefix('?')
    animation_data = donor_pack.read(animation)
    animation_param = byml.loads(animation_data)
    if animation_override:
        native_as, project = animation_override
        animation = f'Component/AnimationParam/{actor}.engine__component__AnimationParam.bgyml'
        animation_param['AnimationResources'].append({'ModelProjectName': project})
        animation_data = byml.dumps(animation_param)
        resource.need(animation, len(animation_data) + 8192)
    as_data = raw(native_as + '.zs')
    if command not in character_idle.command_roots(as_data):
        raise ValueError(f'No {command} animation for {actor}')
    as_path = native_as
    if ambient_clip:
        as_path = f'AS/{actor}.root.asb'
        output[as_path + '.zs'] = character_idle.direct_clip(as_data, command, **ambient_clip)
        resource.need(as_path, max(resource.get(native_as), len(as_data)) + 8192)
    files[animation] = animation_data
    root['Components'].update(ASRef='?' + as_path, AnimationRef='?' + animation)
    if keep_equipment:
        ref = donor_components['EquipmentUserRef']
        root['Components']['EquipmentUserRef'] = ref
        pending = [ref.removeprefix('?')]
        while pending:
            path = pending.pop()
            if path in files:
                continue
            data = donor_pack.read(path)
            files[path] = data
            resource.need(path, len(data) + 8192)
            params = byml.loads(data)
            pending.extend(params[key].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
                           for key in ('$parent', 'BlackboardTableRef') if key in params)

    if passive:
        source, performer = event_performer or (character_talk.TABLET, character_talk.STOCK_PERFORMER)
        source_pack = pack(source)
        files[performer] = source_pack.read(performer)
        root['Components']['EventPerformerRef'] = '?' + performer
        resource.need(performer, len(files[performer]) + 8192)
    else:
        character_talk.bind_actor(actor, files, root, resource, raw, api, close_talk=close_talk,
                                  front_talk=front_talk, talk_radius_scale=talk_radius_scale)
    if slink_user:
        sound = f'Component/SLink/{actor}.engine__component__SLinkParam.bgyml'
        root['Components'].update(SLinkRef='?' + sound,
                                  XLinkRef='?Component/XLink/ActorBasic.engine__component__XLinkParam.bgyml')
        files[sound] = byml.dumps({'UserName': slink_user})
        resource.need(sound, len(files[sound]) + 8192)
    ai_info = f'AI/AIInfo/{actor}.engine__actor__AIInfo.bgyml'
    root['Components']['AIInfoRef'] = '?' + ai_info
    files[ai_info] = byml.dumps({'RootAIRef': f'Work/AI/Root/{actor}.root.ain'})
    files[paths['actor']] = byml.dumps(root)
    if shape_name:
        shape = byml.loads(files[paths['shape']])
        shape.pop('$parent', None)
        for capsule in shape.get('Capsule', ()):
            capsule['MaterialPresets'] = ['Material_Character']
        files[paths['shape']] = byml.dumps(shape)
    ai_root = f'AI/{actor}.root.ainb'
    files[ai_root] = compiled[ai_root]
    output[pack_path] = api.zsmod.sarc_pack(files)
    resource.need(pack_path, len(output[pack_path]) + 65536)
    for path in (ai_info, ai_root):
        resource.need(path, len(files[path]) + 8192)
    row = next(row for row in tables[fmt.ACTORINFO] if row['__RowId'] == actor)
    row['AnimationResources'] = animation_param['AnimationResources']
    if slink_user:
        row['SLinkUserName'] = slink_user

    if passive:
        return output
    flow = character_talk.flow_path(actor)
    output[flow] = compiled[flow]
    resource.need(flow, max(len(output[flow]) + 8192, resource.get(character_talk.STOCK_TALK_FLOW)))
    return output


if __name__ == '__main__':
    from functools import partial
    from evfl import EventFlow

    config = json.loads((ASSETS.parent.parent / 'housing.json').read_text())
    for actor, key in SPEAKERS.items():
        speaker = config[key]
        labels = tuple(character_talk.pages_table(speaker.get('adult_speech_pages', speaker['speech_pages'])))
        command = speaker.get('animation_command', character_idle.COMMAND)
        character_talk.compile_assets(actor, ASSETS, character_talk.message_file(actor), labels,
                                      interaction=character_talk.interaction_graph(actor, actor, command=command))
    mask_hint = config[SPEAKERS[ACTOR]]
    dry, restored = mask_hint['speech_pages'], mask_hint['restored_speech_pages']
    binary = character_talk.flowchart(ACTOR, MESSAGE_FILE, tuple(character_talk.pages_table(dry + restored)),
                                     configure=partial(configure_water_dialogue, dry_count=len(dry)))
    EventFlow().read(binary)
    (ASSETS / RESTORED_FLOW).write_bytes(binary)
