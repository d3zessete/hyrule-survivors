"""Normal talk prompts, event hooks, and dialogue flowcharts for the copied NPCs."""
import io
import json
from pathlib import Path
import uuid

import character_idle

SETTINGS = 'RSDB/EventSetting.Product.111.rstbl.byml.zs'
ANALYSIS = 'RSDB/GameAnalyzedEventInfo.Product.111.rstbl.byml.zs'
REGISTRIES = (SETTINGS, ANALYSIS)
ASSETS = Path(__file__).with_name('assets')
LABEL = 'Talk'
ACTION = 'EventTalk'
NAMED_ACTION = 'EventTalkWithSpeakerName'
STARTER = 'Npc_EventStarter'
REGISTER_ACTION = 'OneShotBeforehandLoadEventRequestRegister'
REQUEST_ACTION = 'OneShotEventMemberRequestEventByEventName'
PRELOAD = 'Component/BeforehandLoadEventParam/EventRequestActor.engine__component__BeforehandLoadEventParam.bgyml'
STOCK_PERFORMER = 'Component/EventPerformerParam/SignBoard.engine__component__EventPerformerParam.bgyml'
TALK_ACTION = 1  # QueryAttentionSenderIsReservedDoAction in Scrub_Business.action.do
CHECK_ACTION = 10  # Stock lake tablet's QueryAttentionSenderIsReservedDoAction.
OPEN_ACTION = 4  # SingleDoor_Open reservation in the stock Tricky Door AI.
OPEN_CLIENT = 'Attention/ClientParam/SingleDoor_Open.game__attention__ClientParam.bgyml'
PREFIX = 'MarketRowWindmill_'
OWNER = PREFIX + 'TreasureOwner'
OPERATOR = PREFIX + 'BowlingOperator'
ADULT_OPERATOR = OPERATOR + 'Adult'
OWNER_ROOT = PREFIX + 'TreasureTalk'
TALK_PARENT = 'Attention/ClientParam/NpcStandard_Talk.game__attention__ClientParam.bgyml'
TABLET = 'Obj_LakeHrl_StoneTablet_A_01'
TABLET_CLIENT = f'Attention/ClientParam/{TABLET}.game__attention__ClientParam.bgyml'
SCRUB = 'Enemy_Scrub_Business'
SCRUB_CLIENT = f'Attention/ClientParam/{SCRUB}_EventOn.game__attention__ClientParam.bgyml'
STOCK_TALK_FLOW = 'Event/EventFlow/Npc_Hylia_042_Child.bfevfl'


def event_name(actor):
    return actor + '_Talk'


def flow_path(actor):
    return f'Event/EventFlow/{actor}.bfevfl'


def message_file(actor):
    speaker = OPERATOR if actor == ADULT_OPERATOR else actor
    return 'EventFlowMsg/' + speaker


def pages_table(pages):
    return {f'{LABEL}_{index:02d}': text for index, text in enumerate(pages, 1)}


def prop(name, default):
    return {'Name': name, 'Default Value': default, 'Flags': []}


def input_value(name, default, source=-1, output=0):
    return dict(prop(name, default), **{'Flags': ['Uses Default'] if source < 0 else [],
                                       'Node Index': source, 'Output Index': output})


def graph(path, command):
    data = character_idle.graph()
    data['Filename'] = Path(path).stem
    data['Commands'] = [{'Name': command, 'GUID': str(uuid.uuid5(uuid.NAMESPACE_URL, path)),
                         'Root Node Index': 0}]
    return data


def node(path, index, kind, name='', *, inputs=None, outputs=None, props=None, children=(), queries=()):
    return {'Node Type': kind, 'Node Index': index, 'Name': name,
            'GUID': str(uuid.uuid5(uuid.NAMESPACE_URL, f'{path}/{index}/{name}')),
            'Flags': ['Is Root Node'] if index == 0 else ['Is Query'] if name.startswith('Query') else [],
            'Queries': list(queries), 'Attachments': [], 'Properties': props or {},
            'Parameters': {'Inputs': inputs or {}, 'Outputs': outputs or {}}, 'XLink Actions': [],
            'Plugs': {'Child': [{'Node Index': i, 'Name': ''} for i in children]} if children else {}}


def sequence(loop):
    return {
        'Int': [prop(name, 0) for name in ('BusyPolicy', 'NumLoop', 'PlayPolicy', 'ResultPolicy')],
        'Bool': [prop('IsDelayJudge', False), prop('IsLoop', loop), prop('IsUpdateNextInFrame', True)],
    }


def add_interaction(data, actor, *, action=TALK_ACTION):
    """Register the event, then dispatch it from the native reservation selector."""
    path = 'AI/' + data['Filename'] + '.ainb'
    nodes = data['Nodes']
    index = len(nodes)
    event = event_name(actor)
    once = {'Bool': [prop('ExecuteEveryFrame', False)]}
    preload = node(path, index + 1, 'UserDefined', REGISTER_ACTION,
                   inputs={'String': [input_value('EventName', event)]}, props=once)
    reserved = node(path, index + 2, 'UserDefined', 'QueryAttentionSenderIsReservedDoAction',
                    inputs={'Int': [input_value('DoActionType', action)]},
                    outputs={'Bool': [{'Name': 'IsReserved', 'Is Output': True}]},
                    props={'Bool': [prop('OutputOnlyOnEnter', False)]})
    selector = node(path, index + 3, 'Element_BoolSelector',
                    inputs={'Bool': [input_value('Input', False, index + 2)]}, queries=[index + 2],
                    props={'Int': [prop('CalculateTiming', 0)],
                           'Bool': [prop('ChildFrameSync', False), prop('InputValue', False),
                                    prop('IsNoSelectWhenChildBusy', False)]})
    selector['Plugs'] = {
        'Generic': [{'Node Index': index + 2, 'Name': 'Input', 'Unknown 1': 0, 'Unknown 2': 0}],
        'Child': [{'Node Index': index + 4, 'Name': 'True'}, {'Node Index': index + 5, 'Name': 'False'}],
    }
    request = node(path, index + 4, 'UserDefined', REQUEST_ACTION,
                   inputs={'Bool': [input_value('NoStarter', False)],
                           'String': [input_value('EventName', event)]},
                   outputs={'Bool': [{'Name': 'IsSuccess', 'Is Output': False}]}, props=once)
    nodes[0]['Plugs']['Child'].append({'Node Index': index, 'Name': ''})
    nodes.extend([
        node(path, index, 'Element_Sequential', children=(index + 1, index + 3), props=sequence(False)),
        preload, reserved, selector, request,
        node(path, index + 5, 'UserDefined', 'ExecuteGenericDummyAction'),
    ])
    return data


def interaction_graph(actor, root_name, command=character_idle.COMMAND):
    path = 'AI/' + root_name + '.root.ainb'
    data = graph(path, 'Root')
    idle, = character_idle.graph(command)['Nodes']
    idle.update({'Node Index': 1, 'Flags': []})
    data['Nodes'] = [
        node(path, 0, 'Element_Simultaneous', children=(1,),
             props={'Int': [prop('EndPolicy', 0), prop('ResultPolicy', 0)]}),
        idle,
    ]
    return add_interaction(data, actor)


def flowchart(actor, message, labels, *, configure=None):
    from evfl.actor import Actor
    from evfl.common import ActorIdentifier, StringHolder
    from evfl.container import Container
    from evfl.entry_point import EntryPoint
    from evfl.enums import Version
    from evfl.event import ActionEvent, Event
    from evfl.evfl import EventFlow
    from evfl.flowchart import Flowchart
    from evfl.util import make_index, make_rindex

    speaker = Actor()
    speaker.identifier = ActorIdentifier(STARTER)
    speaker.actions = [StringHolder(ACTION)]
    speaker.concurrent_clips = 1
    # Native V4 flows include actor parameters even for existing actors.
    # Bind type 1 is the NPC that supplied the event request's starter.
    speaker.params = Container()
    speaker.params.data = {
        'EventMemberCreateMethod': 0, 'IsBindNearestActor': False, 'IsGrounding': False,
        'IsWorld': False, 'UseEventModelAnime': '使用しない', 'UseEventAS': '使用しない',
        'ExceptionalBindType': 1,
    }
    cards = []
    for label in labels:
        speak = Event()
        speak.name = 'Speak' if len(labels) == 1 else label
        speak.data = ActionEvent()
        speak.data.actor = make_rindex(speaker)
        speak.data.actor_action = make_rindex(speaker.actions[0])
        speak.data.params = Container()
        speak.data.params.data = {
            'IsWaitEnd': True, 'IsCloseDialog': True, 'EndDialogOption': 0,
            'IsAnimeDriven': False, 'IsPlayASAllSlot': False, 'ChoiceLabel3': 0,
            'ChoiceLabel4': 0, 'ChoiceDefaultNo': 0, 'ChoiceCancelNo': 0,
            'IsNotBecomeSpeaker': False, 'ChangeMstxtForActor': False, 'IsAnonymous': False,
            'NotPlayLipSyncAnim': True, 'IsOverrideStyle': False, 'IsNotOpenIfSkipedMostRecent': False,
            'OverrideStyle': 0, 'ChoiceNumber': 0, 'ChoiceLabel1': 0, 'ChoiceLabel2': 0,
            'ASName': '', 'MessageId': f'{message}:{label}', 'MaintainPerformanceState': 0,
        }
        cards.append(speak)
    for card, following in zip(cards, cards[1:]):
        card.data.nxt = make_index(following)
    entry = EntryPoint(LABEL)
    entry.main_event = make_index(cards[0] if cards else None)
    flow = EventFlow()
    flow.version = Version.V4
    flow.name = actor
    flow.flowchart = Flowchart()
    flow.flowchart.name = actor
    flow.flowchart.actors = [speaker]
    flow.flowchart.events = cards
    flow.flowchart.entry_points = [entry]
    if configure is not None:
        configure(flow.flowchart)
    from housing_localization import SPEAKERS

    if actor in SPEAKERS:
        name_dialogue(flow.flowchart, SPEAKERS[actor])
    stream = io.BytesIO()
    if not flow.write(stream):
        raise ValueError('Could not encode the dialogue event flow')
    return stream.getvalue()


def name_dialogue(chart, speaker, *, cards=None):
    """Use the stock GameSystemActor action for an explicit speaker header."""
    from evfl.actor import Actor
    from evfl.common import ActorIdentifier, StringHolder
    from evfl.container import Container
    from evfl.event import ActionEvent
    from evfl.util import make_rindex

    candidates = chart.events if cards is None else cards
    cards = [event.data for event in candidates if isinstance(event.data, ActionEvent)
             and event.data.actor_action.v.v == ACTION]
    if not cards:
        return
    system = next((a for a in chart.actors if a.identifier.name == 'GameSystemActor'), None)
    if system is None:
        system = Actor()
        system.identifier = ActorIdentifier('GameSystemActor')
        system.concurrent_clips = 1
        system.params = Container()
        system.params.data = {k: v for k, v in cards[0].actor.v.params.data.items() if k != 'ExceptionalBindType'}
        chart.actors.append(system)
    action = next((name for name in system.actions if name.v == NAMED_ACTION), None)
    if action is None:
        action = StringHolder(NAMED_ACTION)
        system.actions.append(action)
    keys = ('IsWaitEnd', 'IsCloseDialog', 'EndDialogOption', 'ChoiceNumber', 'ChoiceDefaultNo',
            'ChoiceCancelNo', 'ChoiceLabel1', 'ChoiceLabel2', 'ChoiceLabel3', 'ChoiceLabel4', 'MessageId')
    for card in cards:
        card.actor, card.actor_action = make_rindex(system), make_rindex(action)
        card.params.data = dict(((key, card.params.data[key]) for key in keys), SpeakerActor=speaker)


def bind_actor(actor, files, root, resource, raw, api, *, check=False, open_door=False, close_talk=False,
               front_talk=False, talk_radius_scale=1.):
    """Give a fixed actor the native Talk prompt and event request components."""
    def read_component(donor, path):
        pack = api.zstool.Sarc(raw(f'Pack/Actor/{donor}.pack.zs'))
        return pack.read(path)

    byml, fmt = api.byml, api.fmt
    verb = 'Open' if open_door else 'Check' if check else 'Talk'
    talk_client = f'Attention/ClientParam/{actor}_{verb}.game__attention__ClientParam.bgyml'
    sender = f'Component/AttentionSenderParam/{actor}.game__component__AttentionSenderParam.bgyml'
    performer = f'Component/EventPerformerParam/{actor}.engine__component__EventPerformerParam.bgyml'
    tablet = read_component(TABLET, TABLET_CLIENT)
    if open_door:
        door = byml.loads(read_component('Obj_Door_NPCHouseB', OPEN_CLIENT))
        client = byml.loads(tablet)
        client.update(ActionType=door['ActionType'], ClientName=door['ClientName'])
        files[talk_client] = byml.dumps(client)
    elif check:
        files[talk_client] = tablet
    else:
        scrub = byml.loads(read_component(SCRUB, SCRUB_CLIENT))
        checks = byml.loads(tablet)['CheckList']
        for entry in checks:
            fan = entry['CheckTypeAreaFan']
            if front_talk and fan['AttentionFanRadius']:
                fan.update(AttentionFanAngle=65., AttentionFanRadius=1.75, IsEnableYRotation=True,
                           IsAreaExpandFromPlayer=False, IsAngleCheckIgnoreWhileLockOn=False)
            elif close_talk and fan['AttentionFanRadius']:
                fan.update(AttentionFanAngle=175., AttentionFanRadius=2.4)
            fan['AttentionFanRadius'] *= talk_radius_scale
        files[talk_client] = byml.dumps({
            '$parent': fmt.work(TALK_PARENT), 'ActionType': scrub['ActionType'], 'ClientName': 'Talk',
            'CheckList': checks,
        })
    files[sender] = byml.dumps({
        '$parent': 'Work/Component/AttentionSenderParam/Default.game__component__AttentionSenderParam.gyml',
        'ClientList': [fmt.work(talk_client)],
    })
    files[PRELOAD] = read_component('EventRequestActor', PRELOAD)
    root['Components'].update(AttentionSenderRef='?' + sender, BeforehandLoadEventRef='?' + PRELOAD)
    files[performer] = read_component(TABLET, STOCK_PERFORMER)
    root['Components']['EventPerformerRef'] = '?' + performer
    resource.need(performer, max(resource.get(STOCK_PERFORMER), len(files[performer])) + 8192)
    resource.need(sender, len(files[sender]) + 8192)
    # The loader allocates parsed checks and inherited client state as well
    # as the BYML payload. Preserve the stock Talk and tablet allocations.
    parsed_client = resource.get(TABLET_CLIENT) + len(files[talk_client]) - len(tablet)
    resource.need(talk_client, max(parsed_client, resource.get(TALK_PARENT)) + 8192)


def register(speakers, resource, raw, api):
    output = {}
    for path, donor_id in zip(REGISTRIES, (TABLET, 'HrlField_Note_00_D_T')):
        original = raw(path)
        rows = api.byml.loads(original)
        stock = {row['__RowId']: row for row in rows}
        for actor in speakers:
            event = event_name(actor)
            if event in stock:
                raise ValueError(f'Dialogue event already exists for {actor} in {path}')
            row = dict(stock[donor_id], __RowId=event)
            if path == SETTINGS:
                row.update(EntryPointName=LABEL, FlowchartFileName=f'Work/Event/EventFlow/{actor}.evfc')
            rows.append(row)
        rows.sort(key=lambda row: row['__RowId'])
        output[path] = api.byml.dumps(rows)
        resource.need(path, max(resource.get(path), len(original)) + len(output[path]) - len(original) + 65536)
    return output


def select_talk_by_flag(chart, flag, yes, no):
    from evfl.actor import Actor
    from evfl.common import ActorIdentifier, StringHolder
    from evfl.container import Container
    from evfl.event import Event, SwitchEvent
    from evfl.util import make_index, make_rindex

    game_data = Actor()
    game_data.identifier = ActorIdentifier('GameDataActor')
    game_data.concurrent_clips = 1
    game_data.queries = [StringHolder('EventQueryIsGameDataBool')]
    game_data.params = Container()
    game_data.params.data = {key: value for key, value in chart.actors[0].params.data.items()
                             if key != 'ExceptionalBindType'}
    chart.actors.append(game_data)

    check = Event()
    check.name = 'SelectTalk'
    check.data = SwitchEvent()
    check.data.actor = make_rindex(game_data)
    check.data.actor_query = make_rindex(game_data.queries[0])
    check.data.params = Container()
    check.data.params.data = {'GameDataName': flag, 'Index': -1}
    check.data.cases = {0: make_rindex(yes), 1: make_rindex(no)}
    chart.events.append(check)
    chart.entry_points[0].main_event = make_index(check)


def compile_assets(actor, assets, message, labels, *, interaction=None, configure=None):
    """Compile private flow and AI once for check-in, with parser read-back."""
    import ainb
    from evfl.evfl import EventFlow

    assets.mkdir(exist_ok=True)
    if interaction is not None:
        binary = ainb.AINB.from_dict(interaction).to_binary()
        assert len(ainb.AINB.from_binary(binary).nodes) == len(interaction['Nodes'])
        (assets / (interaction['Filename'] + '.ainb')).write_bytes(binary)
    binary = flowchart(actor, message, labels, configure=configure)
    EventFlow().read(binary)
    (assets / Path(flow_path(actor)).name).write_bytes(binary)


if __name__ == '__main__':
    config = json.loads((ASSETS.parent.parent / 'row.json').read_text())
    for item in config['scene_experiments']['characters']:
        if 'speech_pages' not in item:
            continue
        actor = PREFIX + item['id']
        labels = tuple(pages_table(item['speech_pages']))
        if actor == OWNER:
            idle = interaction_graph(actor, OWNER_ROOT, item['idle_command'])
            compile_assets(actor, ASSETS, message_file(actor), labels, interaction=idle)
        else:
            for variant in (actor, ADULT_OPERATOR):
                compile_assets(variant, ASSETS, message_file(variant), labels)
