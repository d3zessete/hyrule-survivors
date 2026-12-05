"""The two light tests in Rauru's downstairs side room."""
import math
from functools import partial
from pathlib import Path

import character_talk as talk


SOLVED = 'LightTemple_06_ReflectionPuzzleSolved'
SOURCE = 'Obj_SpiritTemple_RayShaft_A_01'
REFLECTION_SOURCE = 'Obj_SpiritTemple_RayShaft_A_02'
SOURCE_SCENE = 'Banc/SpiritTemple/SpiritTemple_Static.bcett.byml.zs'
UPPER = 'LightTemple_ReflectionRay'
LOWER = 'LightTemple_ShadowRay'
RAYS = (UPPER, LOWER)
LINKS = ('LightTemple_FinalAdultLink', 'LightTemple_FinalChildLink')
EXPOSED = tuple(actor + 'Exposed' for actor in LINKS)
PACK_ACTORS = (*RAYS, *LINKS)
X1 = 'RauruX1'
X2 = 'RauruX2'
ECHO_SHADOW = 'LightTemple_06_EchoCoversShadowLane'
LANE_OCCUPIED = 'LightTemple_06_FrontPlatePressed'
REFLECTION_LANE = 'LightTemple_06_LinkAtRearBeam'
FLAGS = (ECHO_SHADOW, LANE_OCCUPIED, REFLECTION_LANE)
SOLVE_FRAMES = 6.
CARDS = ('First', 'Second', 'Third', 'Last')
STORIES = {
    'en': (
        ("I was twelve. That morning, the\nKokiri and I raced to the bridge.\nI lost. We ran it again anyway.",
         "That afternoon at the ranch,\nMalon taught me to ride. I held\non so tight my hands hurt.",
         "She told me to loosen my grip.\nEpona knew the way home. We\nwalked all the way back.",
         "I remember hoping the next day\nwould be just like that.", "That's a lie..."),
        ("Saria always saved me a place.\nHowever long I'd been gone,\nthere it was.",
         "After a while, it felt like a\nplace I had to come back to.",
         "She was holding me back. It was\ntime to move on. She could play\nher song without me.",
         "I never wanted her to miss me.", "That's a lie!"),
    ),
    'de': (
        ("Ich war zwölf. Morgens rannten\ndie Kokiri und ich bis zur Brücke.\nIch verlor. Wir liefen noch mal.",
         "Nachmittags gab mir Malon auf\nder Farm Reitunterricht. Ich hielt\nmich fest, bis die Hände wehtaten.",
         "Sie sagte, ich solle lockerlassen.\nEpona kannte den Heimweg. Wir\ngingen den ganzen Weg im Schritt.",
         "Ich weiß noch, wie sehr ich mir\nwünschte, der nächste Tag wäre\ngenauso.", "Das ist gelogen..."),
        ("Salia hielt mir immer einen Platz\nfrei. Egal, wie lange ich fort war,\ner war noch da.",
         "Irgendwann fühlte es sich an, als\nmüsste ich immer wieder dorthin\nzurück.",
         "Sie hielt mich zurück. Es war\nZeit weiterzugehen. Sie konnte\nihr Lied auch ohne mich spielen.",
         "Ich wollte nie, dass sie mich vermisst.", "Das ist gelogen!"),
    ),
}


def messages(language):
    return {actor: dict(zip((*CARDS, '0001'), lines, strict=True))
            for actor, lines in zip(LINKS, STORIES.get(language, STORIES['en']), strict=True)}


def configure_link(chart, *, flag):
    from evfl.util import make_index
    import waystone_travel as travel
    from light_temple import set_flag, wait

    last = chart.events[-1]
    event = travel.EventGraph(chart)
    exposed = set_flag(event, 'ExposeMemory', flag, True)
    vanish = event.action('FadeFalseLink', talk.STARTER, 'EventTriggerStartFadeOut', {'FadeFrame': 18},
                          wait(event, 'WaitForFade', 18, exposed))
    close = event.action('CloseMemory', 'GameSystemActor', 'EventCloseMessageDialog', {'IsWaitEnd': True}, vanish)
    # The UI has one entry. The standard choice query reads its first slot.
    last.data.params.data.update(ChoiceNumber=1, ChoiceLabel1=1, ChoiceDefaultNo=0,
                                 ChoiceCancelNo=-1, EndDialogOption=2)
    last.data.nxt = make_index(event.switch('Answer', 'GameSystemActor', 'EventQueryTalkChoice2', {0: close}))


def compile_link(actor, destination, labels, configure, *, age_index):
    from light_temple_echo import IDLES

    talk.compile_assets(actor, destination, talk.message_file(actor), labels, configure=configure,
                        interaction=talk.interaction_graph(actor, actor, command=IDLES[age_index]))


def compile_links(destination):
    for age_index, (actor, flag) in enumerate(zip(LINKS, EXPOSED, strict=True)):
        compile_link(actor, destination, CARDS, partial(configure_link, flag=flag), age_index=age_index)


def prepare_link(actor, tables, resource, raw, api, *, age_index, talk_radius_scale=1., shape=None):
    from lake_talk import make_speaker
    from light_temple_echo import IDLES, MODELS

    paths = (talk.flow_path(actor), f'AI/{actor}.root.ainb')
    compiled = {path: (talk.ASSETS / Path(path).name).read_bytes() for path in paths}
    return make_speaker(actor, MODELS[age_index], shape, IDLES[age_index], compiled, tables, resource, raw, api,
                        front_talk=True, talk_radius_scale=talk_radius_scale)


def prepare_links(maps, tables, resource, raw, api):
    for age_index, actor in enumerate(LINKS):
        maps.update(prepare_link(actor, tables, resource, raw, api, age_index=age_index))


def rays(config):
    upper, lower = (config[key] for key in ('upper_source', 'lower_source'))
    left = config['lower_target']
    shield = config['shield_spot']
    echo = config['echo_spot']
    full = lower[0] - left[0] + .12
    if not (upper[0] < shield[0] < lower[0] and left[0] < echo[0] < lower[0]
            and lower[1:] == left[1:] and lower[2] == echo[2] and upper[2] == shield[2]):
        raise ValueError('Invalid geometry for Rauru’s two rays')
    return ((UPPER, upper, math.pi / 2, shield[0] - upper[0] + 1., .55),
            (LOWER, lower, -math.pi / 2, full, .23))


def shadow_lane(config):
    left, right = config['shadow_lane_x']
    _, floor, z = config['echo_spot']
    half_width = config['shadow_lane_half_width_m']
    return ([left, floor - .4, z - half_width], [right, floor + .85, z + half_width])


def reflection_lane(config):
    x, y, z = config['shield_spot']
    return ([x - 2.1, y - .9, z - .85], [x + 1.25, y + .9, z + .85])


def track_lanes(graph, config):
    player = graph.xyz(graph.player_position())
    yes, no = (graph.write(LANE_OCCUPIED, value) for value in (True, False))
    front = graph.in_box(player, shadow_lane(config), yes, no)
    rear = graph.in_box(player, reflection_lane(config), graph.write(REFLECTION_LANE, True),
                        graph.write(REFLECTION_LANE, False))
    return graph.sequence(front, rear)


def prepare(config, maps, tables, resource, raw, api):
    from encounters import clone_pack

    for actor, _, _, length, radius in rays(config):
        def light(source, components, param, private):
            def size(data):
                data['Object'][0].update(LightRadiateLength=length, LightRadiateRadius=radius)

            components['ChemicalRef'] = '?' + param(components['ChemicalRef'][1:], size)

        donor = REFLECTION_SOURCE if actor == UPPER else SOURCE
        path, binary = clone_pack(donor, resource, tables, raw, api, light, name=actor)
        maps[path] = binary


def build(config, prop, raw, api):
    from light_temple_puzzle import EMBLEM, SAGE_RECEIVER

    # The two targets share a wall. Only x2 lies on a source's original axis.
    targets = {}
    target_facing = [0., math.pi / 2, 0.]
    for name, key in ((X1, 'upper_target'), (X2, 'lower_target')):
        x, y, z = config[key]
        target = prop(SAGE_RECEIVER, name, [x, y, z], target_facing, scale=[.9] * 3)
        medallion = prop(EMBLEM, name + 'Medallion', [x - .028, y, z], target_facing,
                         scale=[3.7, 3.7, .5], bind=False)
        targets[name] = dict(target, medallion=medallion)
    lights = {name: dict(prop(name, name, position, [0., yaw, 0.]), length_m=length, radius_m=radius)
              for name, position, yaw, length, radius in rays(config)}
    low, high = shadow_lane(config)
    x, y, z = config['echo_spot']
    front_mark = [(low[0] + high[0]) / 2, y, z]
    spots = {}
    for key, name, coords in (('shield_spot', 'RauruReflectionMark', config['shield_spot']),
                              ('echo_spot', 'RauruShadowMark', front_mark)):
        x, y, z = coords
        spots[key] = prop(EMBLEM, name, [x, y + .02, z], [-math.pi / 2, 0., 0.], scale=[1.25, 1.25, .12],
                          bind=False)

    sources = {}
    for actor, source, scene in ((UPPER, REFLECTION_SOURCE, SOURCE_SCENE.replace('_Static', '_Dynamic')),
                                 (LOWER, SOURCE, SOURCE_SCENE)):
        stock = api.byml.loads(raw(scene))['Actors']
        donor = next(a for a in stock if a['Gyaml'] == source)
        sources[actor] = dict(actor=source, scene=scene, hash=donor['Hash'],
                              shape='Obj_LightSourceBase__Chemical')
    return dict(targets=targets, rays=lights, shadow_lane=(low, high),
                reflection_lane=reflection_lane(config), spots=spots, echo_spot=front_mark,
                shield_spot=config['shield_spot'], solved_flag=SOLVED, sources=sources)
