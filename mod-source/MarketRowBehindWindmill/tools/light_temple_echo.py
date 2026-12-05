"""The Temple of Light's summoned sages and same-floor age transfer."""
from copy import deepcopy
from functools import partial
import uuid

import character_idle
import character_talk as talk
import navi_balloon
import outfit_state
import pond_round
import waystone_travel as travel


ACTIVE = 'LightTemple_EchoActive'
# Reserve the former age-stone flags so the GameData table retains its order.
ARMED = 'LightTemple_EchoArmed'
VISIBLE = 'LightTemple_EchoVisible'
AGE_FADE_PENDING = 'LightTemple_EchoReturning'
# Reuse the reserved slot for a cast, which differs from a spirit restored on load.
SONG_PENDING = 'LightTemple_EchoSongPending'
# Reserve the former scheduler-based player restore slot.
RESUME = 'LightTemple_EchoRestorePlayer'
# Reserve the former cube tracking slots for existing packages and saves.
CUBE_CAPTURED = 'LightTemple_CubeCaptured'
TRANSFER_READY = 'LightTemple_EchoTransferReady'
FROZEN_CUBE = 'LightTemple_CubeSnapshotFrozen'
STONE_PLATES = ('LightTemple_StoneOnNorthPlate', 'LightTemple_StoneOnSouthPlate')
FLAGS = (ACTIVE, ARMED, VISIBLE, AGE_FADE_PENDING, SONG_PENDING, RESUME, CUBE_CAPTURED, TRANSFER_READY,
         FROZEN_CUBE, *STONE_PLATES)
FLAG_DONOR = 'Sequence_IsEventBancChangePause'
POSITION = 'LightTemple_EchoPosition'
LOOK_AT = 'LightTemple_EchoLookAt'
CUBE_POSITION = 'LightTemple_CubePosition'
# Keep the old vector slot for the combined GameData table.
CUBE_LOOK_AT = 'LightTemple_CubeLookAt'
CUBE_RESTORE = 'LightTemple_CubeRestoreReady'
SPIRIT_POSITION = 'LightTemple_SpiritPosition'
SPIRIT_LOOK_AT = 'LightTemple_SpiritLookAt'
VECTORS = (POSITION, LOOK_AT, CUBE_POSITION, CUBE_LOOK_AT, SPIRIT_POSITION, SPIRIT_LOOK_AT)
ARRIVE = 'LightTemple_EchoArrive'
RETURN_REQUEST = 'ReturnToEcho'
MODELS = ('Player_Adult', 'Player_Child')
IDLES = ('EvtWait', 'EvtWait')
POSITION_PACK = 'Pack/Actor/Animal_Cucco_SavePosition.pack.zs'
POSITION_AI = 'Animal_Cucco_SavePosition.utility.root'
RESTORE_ACTION = 'EventPlayerWarpToGameDataSafePos'
SAGE_CUES = {
    'LightTemple_Impa': 'ExampleMelody_ShadowNocturne',
    'LightTemple_Nabooru': 'ExampleMelody_SpiritRequiem',
    'LightTemple_Ruto': 'ExampleMelody_WaterSerenade',
    'LightTemple_Darunia': 'ExampleMelody_FireBolero',
    'LightTemple_Saria': 'ExampleMelody_SariaSong',
    'LightTemple_Rauru': 'ExampleMelody_LightPrelude',
}


def return_flow(area):
    return f'{area}_ReturnToEcho'


def spirit_actor(sage):
    return f'{sage}Spirit'


def entrance_position(center):
    x, y, z = center
    return (x, y + .06, z)


def set_flags(event, name, changes, following=None):
    from light_temple import set_flag

    for flag, value in reversed(tuple(changes)):
        following = set_flag(event, name + flag.removeprefix('LightTemple_'), flag, value, following)
    return following


def clear(event, name, following=None):
    return set_flags(event, name, ((flag, False) for flag in (*FLAGS, CUBE_RESTORE)), following)


def change_age(event, area, boot):
    from light_temple import AGE_ARRIVAL, set_flag, wait

    reload = pond_round.change_scene(event, 'ReloadAtEcho' + boot, area, AGE_ARRIVAL,
                                     boot=talk.event_name(boot), item_warp=True, fade_out=False)
    adult = set_flag(event, 'BecomeAdult' + boot, travel.ERA, False, reload)
    child = set_flag(event, 'BecomeChild' + boot, travel.ERA, True, reload)
    era = travel.select_era(event, 'CurrentAge' + boot, adult, child)
    return event.action('CoverAgeChange', 'UISystemActor', 'EventEventFadeOut',
                        {'Color': 0, 'IsWaitEnd': True, 'IsNoPlayAnime': False, 'Length': 1},
                        wait(event, 'DrawBlackFrame', 2, era))


def configure_event(chart, *, area=None):
    from evfl.util import make_index
    from light_temple import wait

    chart.events.clear()
    event = travel.EventGraph(chart)
    if area is not None:
        transfer = change_age(event, area, ARRIVE)
        entry = set_flags(event, 'PrepareAgeChange', ((RESUME, False), (TRANSFER_READY, False)), transfer)
    else:
        fade = event.action('FadeIn', 'UISystemActor', 'EventEventFadeIn',
                            {'Color': 0, 'IsWaitEnd': True, 'IsNoPlayAnime': False, 'Length': 1})
        loading_closed = event.action('WaitForLoadingFadeToClose', 'UISystemActor', 'EventWaitCloseLoadingFade',
                                      {'IsWaitEnd': True}, fade)
        follow = event.action('FollowRestoredLink', 'EventCamera', 'EventChangeTemporarilyToPlayerCamera',
                              {'IsWaitEnd': False, 'EnableControle': False},
                              wait(event, 'SettlePlayerCamera', 6, loading_closed))
        reset = event.action('FrameRestoredLink', 'EventCamera',
                             'EventTriggerSendReserveCameraResetMessageToPlayerCamera',
                             {'CameraResetPolicy': 1, 'CameraResetInterpolateCountScale': 0.}, follow)
        restore = event.action('RestoreLinkPositionAndFacing', 'Player_Event', RESTORE_ACTION,
                               {'IsWaitEnd': True, 'UseDemoWait': False, 'ASCommand': '',
                                'SafePosGameDataVector3': POSITION, 'TargetPosGameDataVector3': LOOK_AT},
                               wait(event, 'SettlePlayerTransform', 2, reset))
        loaded = set_flags(event, 'Loaded', ((VISIBLE, False),), outfit_state.dress_child(event, restore))
        entry = event.action('KeepScreenBlack', 'UISystemActor', 'EventEventFadeOut',
                             {'Color': 0, 'IsWaitEnd': True, 'IsNoPlayAnime': True, 'Length': 0}, loaded)
    chart.entry_points[0].main_event = make_index(entry)
    del chart.actors[0]


def compile_events(areas, destination):
    for actor, area in ((ARRIVE, None), *((return_flow(area), area) for area in areas)):
        talk.compile_assets(actor, destination, talk.message_file(actor), ('Unused',),
                            configure=partial(configure_event, area=area))


class Templates:
    def __init__(self, common, position):
        self.common = common
        self.position = position

    def read(self, path):
        if path == 'AI/' + POSITION_AI + '.ainb':
            return self.position.read(path)
        return self.common.read(path)


class Graph:
    """Wire AI inputs using the native node types and their typed output ports."""

    def __init__(self, data, common):
        self.data = data
        self.common = common
        self.nodes = data['Nodes']

    def add(self, kind, name='', **params):
        node = talk.node(self.data['Filename'], len(self.nodes), kind, name, **params)
        self.nodes.append(node)
        return node

    def native(self, path, name, *, archive=None, **inputs):
        from ainb import AINB

        source = AINB.from_binary((self.common if archive is None else archive).read('AI/' + path + '.ainb')).as_dict()
        donor = next(node for node in source['Nodes'] if node['Name'] == name)
        node = self.add('UserDefined', name, outputs=deepcopy(donor['Parameters']['Outputs']),
                        props=deepcopy(donor['Properties']))
        if 'Is Query' in donor['Flags'] and 'Is Query' not in node['Flags']:
            node['Flags'].append('Is Query')
        for kind, pins in donor['Parameters']['Inputs'].items():
            pins = deepcopy(pins)
            node['Parameters']['Inputs'][kind] = pins
            for pin in pins:
                param = inputs.pop(pin['Name'], pin['Default Value'])
                for key in ('Blackboard Index', 'Expression Index', 'Sources'):
                    pin.pop(key, None)
                pin.update(talk.input_value(pin['Name'], pin['Default Value']))
                if isinstance(param, dict):
                    param = (param, 0)
                if isinstance(param, tuple) and len(param) == 2 and isinstance(param[0], dict):
                    output, output_index = param
                    output['Parameters']['Outputs'][kind][output_index]['Is Output'] = True
                    source_index = output['Node Index']
                    pin.update(talk.input_value(pin['Name'], pin['Default Value'], source_index, output_index))
                    node['Queries'].append(source_index)
                    node['Plugs'].setdefault('Generic', []).append({'Node Index': source_index, 'Name': pin['Name']})
                else:
                    pin['Default Value'] = param
        if inputs:
            raise ValueError(f'Unexpected inputs for {name}: {inputs}')
        node['Queries'] = list(dict.fromkeys(node['Queries']))
        return node

    def player_position(self):
        return self.native('Enemy_BubbleBase.action.root', 'QueryDungeonGetPlayerPos')

    def get_vector(self, name):
        return self.native('Player.event.root', 'QueryGetNonStructGameDataVector3', GameDataFullName=name)

    def read(self, flag):
        return self.native('Kokko.utility.root', 'QueryGetNonStructGameDataBool',
                           GameDataFullName=flag, GameDataIndex=-1)

    def write(self, flag, value):
        return self.native('Kokko.action.getangry.module', 'OneShotSetNonStructGameDataBool',
                           GameDataFullName=flag, GameDataIndex=-1, Value=value)

    def save_vector(self, name, value):
        return self.native(POSITION_AI, 'OneShotSetNonStructGameDataVector3',
                           GameDataFullName=name, GameDataIndex=-1, Value=value)

    def xyz(self, vector):
        return self.native('DungeonBossCommon.event.root', 'QueryMathVector3fGetElements', Vector=vector)

    def less_equal(self, a, b):
        return self.native('DungeonBossCommon.event.root', 'QueryMathLessOrEqualF32', F32=a, F32Base=b)

    def facing(self, rotation):
        return self.native('DungeonBossCommon.event.root', 'QueryMathRotateMat33FAndVector3f',
                           Mat33F=rotation, Vector=(0., 0., 1.))

    def look_at(self, position, facing):
        return self.native('DungeonBossCommon.event.root', 'QueryMathAddVector3f', InputA=position, InputB=facing)

    def relocate(self, position, look_at=None):
        pos = self.get_vector(position)
        target = self.get_vector(look_at) if look_at else self.look_at(pos, (0., 0., 1.))
        rotation = self.native('Player.event.root', 'QueryMathCalcRotTowardTarget',
                               FromPos=pos, TargetPos=target, UpVec=(0., 1., 0.))
        return self.native(POSITION_AI, 'OneshotWarpToTargetPosAndRot',
                           Position=pos, Rotation=rotation, UseRayCheck=False)

    def in_box(self, xyz, bounds, inside, outside):
        for axis, (lo, hi) in enumerate(zip(*bounds, strict=True)):
            inside = self.select(self.less_equal(lo, (xyz, axis)),
                                 self.select(self.less_equal((xyz, axis), hi), inside, outside), outside)
        return inside

    def sequence(self, *actions, loop=False):
        return self.add('Element_Sequential', children=[a['Node Index'] for a in actions], props=talk.sequence(loop))

    def parallel(self, *actions, result_policy=0):
        return self.add('Element_Simultaneous', children=[a['Node Index'] for a in actions],
                        props={'Int': [talk.prop('EndPolicy', 0), talk.prop('ResultPolicy', result_policy)]})

    def wait_frames(self, frames):
        return self.native('ReservedDoActionOnceOrManyTimes.module', 'ExecuteGenericWaitFramByPlug', S32=frames)

    def select(self, query, yes, no, *, output=0, hold=False):
        source = query['Node Index']
        query['Parameters']['Outputs']['Bool'][output]['Is Output'] = True
        node = self.add('Element_BoolSelector', inputs={'Bool': [talk.input_value('Input', False, source, output)]},
                        queries=[source], props={'Int': [talk.prop('CalculateTiming', 0)],
                                                'Bool': [talk.prop('ChildFrameSync', False), talk.prop('InputValue', False),
                                                         talk.prop('IsNoSelectWhenChildBusy', hold)]})
        node['Plugs'] = {
            'Generic': [{'Node Index': source, 'Name': 'Input', 'Unknown 1': 0, 'Unknown 2': 0}],
            'Child': [{'Node Index': branch['Node Index'], 'Name': case}
                      for branch, case in ((yes, 'True'), (no, 'False'))],
        }
        return node

    def select_text(self, source, cases, default, *, output=0):
        index = source['Node Index']
        source['Parameters']['Outputs']['String'][output]['Is Output'] = True
        node = self.add('Element_StringSelector',
                        inputs={'String': [talk.input_value('Input', '', index, output)]},
                        queries=[index] if 'Is Query' in source['Flags'] else [],
                        props={'Int': [talk.prop('CalculateTiming', 0)],
                               'Bool': [talk.prop('ChildFrameSync', False), talk.prop('InputValue', False),
                                        talk.prop('IsNoSelectWhenChildBusy', False)]})
        node['Plugs'] = {
            'String': [{'Node Index': index, 'Name': 'Input', 'Unknown': 0, 'Default Value': ''}],
            'Child': [{'Node Index': branch['Node Index'], 'Name': '', 'Condition': label} for label, branch in cases]
                     + [{'Node Index': default['Node Index'], 'Name': '', 'Is Default': True}],
        }
        return node

    def dummy(self):
        return self.add('UserDefined', 'ExecuteGenericDummyAction')

    def root(self, node, command='Root'):
        if self.nodes[0] is not node and not self.data['Commands']:
            self.nodes[0]['Flags'].remove('Is Root Node')
        node['Flags'].append('Is Root Node')
        self.data['Commands'].append({'Name': command, 'GUID': str(uuid.uuid5(uuid.NAMESPACE_URL, command)),
                                      'Root Node Index': node['Node Index']})

    def binary(self):
        from ainb import AINB

        binary = AINB.from_dict(self.data).to_binary()
        if AINB.from_binary(binary).to_binary() != binary:
            raise ValueError(f'{self.data["Filename"]} failed its round trip')
        return binary


def grounded_position(graph):
    player = graph.native('AISchedule.action.ReflectFlyMove.module', 'QueryActorGetPosition')
    rotation = graph.native('AISchedule.action.ReflectFlyMove.module', 'QueryActorGetMat33F')
    look_at = graph.look_at(player, graph.facing(rotation))
    xyz = graph.xyz(player)
    ground = graph.native('Kokko.action.forcereturnhome.module', 'QueryPhysicsRayCastDistanceToGroundFromPosition',
                          Position=player, RayLength=2., YOffset=.60, IsOnlyGroundAndObjectAndWater=True)
    return player, look_at, xyz, ground


def on_floor(graph, xyz, ground, on_ground, off_ground):
    return graph.select(graph.less_equal(58., (xyz, 1)),
                        graph.select(graph.less_equal((xyz, 1), 80.5),
                                     graph.select(ground, on_ground, off_ground, output=1), off_ground), off_ground)


def capture_departure(graph, position, fallback):
    player, look_at, xyz, ground = position
    x, y, z = fallback
    record = graph.sequence(graph.save_vector(POSITION, player), graph.save_vector(LOOK_AT, look_at))
    safe_start = graph.sequence(graph.save_vector(POSITION, fallback),
                                graph.save_vector(LOOK_AT, (x, y, z + 1.)))
    return on_floor(graph, xyz, ground, record, safe_start)


def summon(graph, position, optics, plates, complete):
    import light_temple_rauru as rauru

    player, look_at, xyz, _ = position
    lanes = ((rauru.ECHO_SHADOW, rauru.shadow_lane(optics)), *zip(STONE_PLATES, plates, strict=True))
    on_weight = [graph.in_box(xyz, bounds, graph.write(flag, True), graph.write(flag, False))
                 for flag, bounds in lanes]
    return graph.sequence(graph.save_vector(SPIRIT_POSITION, player), graph.save_vector(SPIRIT_LOOK_AT, look_at),
                          *on_weight, graph.write(SONG_PENDING, True), graph.write(VISIBLE, False),
                          graph.write(ACTIVE, True), complete)


def actor_graph(actor, common):
    data = character_idle.graph()
    data.update(Filename=actor + '.root', Commands=[], Nodes=[])
    return Graph(data, common)


def compile_spirit(destination, common, sage, idle):
    actor = spirit_actor(sage)
    graph = actor_graph(actor, common)
    animation = character_idle.graph(idle)['Nodes'][0]
    graph.nodes.append(animation)
    silence = graph.dummy()
    play = graph.native('Common.event.root', 'OneShotXLinkSearchAndEmit',
                        ELinkCall=False, SLinkCall=True, XLinkKeyName=SAGE_CUES[sage])
    song = graph.select(graph.read(SONG_PENDING), graph.sequence(graph.write(SONG_PENDING, False), play), silence)
    relocate = graph.sequence(graph.relocate(SPIRIT_POSITION, SPIRIT_LOOK_AT),
                              graph.write(VISIBLE, True), song, navi_balloon.once(graph, 'EchoCreated'))
    monitor = graph.select(graph.read(VISIBLE), silence, relocate, hold=True)
    graph.root(graph.parallel(animation, graph.sequence(monitor, graph.wait_frames(2), loop=True)))
    (destination / f'{actor}.root.ainb').write_bytes(graph.binary())
