"""Build the cross-era pedestal routes and fixed Farore’s Wind destinations."""
import argparse
from copy import copy
import json
import hashlib
import io
from pathlib import Path

import carpenter_flags as flags
import carpenter_mission as mission
import carpenter_prototype as prototype
import character_talk as talk
import ferry_witches
import fire_blueprint as fire
import forest_temple_warp as forest
from housing_translations import DISPLAY_TEXT
import pedestal_quest as quest
import shadow_ferry

STOCK_SHA256 = '54b24d4b73f76e18a7b996d305e41cc6b57af218e39c55e618f12e5ae26d373e'
ASSET = 'WarpEvent.bfevfl'
ARRIVAL_SEQUENCE = 'OnLoadBancParam_Warp.module.ainb'
WELL_ARRIVE = 'MarketRowWindmill_FaroreWellArrive'
NO_POINT_PROMPT = 'Talk_08'
WAYPOINTS_LABEL = 8
MORE_LABEL = 9
BACK_LABEL = 10
QUIT_LABEL = 3
TRAVEL_YES = 12
TRAVEL_NO = 13
DISPLAY_MENU = 20
RESET_OPTION = 21
DISPLAY_OPTIONS = {'Water': 22, 'Elevator': 23, 'Lab': 24}
SHOW_OPTION = 25
HIDE_OPTION = 26
PEDESTAL_PROMPTS = {
    'ForestPad': 'Travel to Forest Temple?',
    'GerudoPad': 'Travel to Gerudo Fortress?',
    'ReturnKakariko': 'Travel to Kakariko Village?',
    'ReturnLake': 'Travel to Lake Hylia?',
    'ReturnTempleOfTime': 'Travel to the Temple of Time?',
    'ShadowFerrySail': 'Set sail?',
    'QuestReset': 'Reset the carpenter sidequest?',
    'QuestResetConfirm': 'Reset both carpenters’ projects,\nrewards, and boss encounters?',
}
MENU_MESSAGES = {f'{label:04d}': f'{title}.' for _, _, _, label, title in quest.SPELLS.values()}
MENU_MESSAGES.update({f'{WAYPOINTS_LABEL:04d}': 'Waypoints.', f'{MORE_LABEL:04d}': 'More Waypoints.',
                      f'{BACK_LABEL:04d}': 'Back.', NO_POINT_PROMPT: "Use Farore's Wind?",
                      'Talk_09': 'Choose a waypoint.', f'{TRAVEL_YES:04d}': 'Yes', f'{TRAVEL_NO:04d}': 'No',
                      **PEDESTAL_PROMPTS, **{label: lines[0] for label, lines in DISPLAY_TEXT.items()}})


def reset_chests():
    from build_row import windmill_elevator

    instances = (*(item[0] for item in prototype.CHESTS.values()), fire.BLUEPRINT,
                 *(quest.chest_parts(key)[0] for key in quest.SPELLS))
    used = set()
    return tuple(int(windmill_elevator.fresh_id(instance, used)) for instance in instances)


def reset_flags():
    return (flags.ACCEPTED, flags.BUILT, *flags.FOUND.values(), *flags.AWAIT_RELOAD.values(),
            *flags.LOADED.values(), flags.SHARED_LANDING, *quest.SECRETS.values(),
            *(spell[2] for spell in quest.SPELLS.values()), flags.FIRE_CHEST_KEY, flags.BLUEPRINT_E,
            flags.DRAIN_PENDING, flags.DRAIN_FLOWING, flags.ALL_PROJECTS_BUILT,
            *flags.SAVED_ENCOUNTER_DEFEATS,
            *(f'{flags.CHEST_OPEN}.{actor_id}' for actor_id in reset_chests()))


def patch(stock):
    from evfl import EventFlow
    from evfl.common import StringHolder
    from evfl.container import Container
    from evfl.entry_point import EntryPoint
    from evfl.event import ActionEvent, Event, ForkEvent, JoinEvent, SubFlowSwitchEvent, SwitchEvent
    from evfl.util import make_index, make_rindex

    if hashlib.sha256(stock).hexdigest() != STOCK_SHA256:
        raise ValueError('Expected the stock Product.111 WarpEvent V4 flow')
    flow = EventFlow()
    flow.read(stock)
    chart = flow.flowchart
    native = {e.name: e for e in chart.events}

    def append(name, node):
        event = Event()
        event.name, event.data = name, node
        chart.events.append(event)
        return event

    def params(values):
        if values:
            container = Container()
            container.data = values
            return container
        return None

    def actor_command(template, command, kind):
        actor = native[template].data.actor.v if isinstance(template, str) else template
        commands = getattr(actor, kind)
        value = next((item for item in commands if item.v == command), None)
        if value is None:
            value = StringHolder(command)
            commands.append(value)
        return make_rindex(actor), make_rindex(value)

    def action(name, template, command, values, after=None):
        node = ActionEvent()
        node.actor, node.actor_action = actor_command(template, command, 'actions')
        node.params, node.nxt = params(values), make_index(after)
        return append(name, node)

    def switch(name, template, command, cases, values=None):
        node = SwitchEvent()
        node.actor, node.actor_query = actor_command(template, command, 'queries')
        node.params = params(values)
        node.cases = {value: make_rindex(event) for value, event in cases.items()}
        return append(name, node)

    def fork(name, template, branches, after=None):
        node = ForkEvent()
        node.forks = [make_rindex(event) for event in branches]
        if after is None:
            node.join = native[template].data.join
        else:
            join = JoinEvent()
            join.nxt = make_index(after)
            node.join = make_rindex(append(name + 'Join', join))
        return append(name, node)

    def entry(name, event):
        point = EntryPoint(name)
        point.main_event = make_index(event)
        chart.entry_points.append(point)

    def reserve(name, banc, start, boot, fade, *, item_warp=True):
        # Dm_SY_Ocarina's adult item warp uses this native GameSystemActor
        # action. NextStartPos resolves in the target Banc's StartPos table.
        return action(name, 'Event31', 'EventReserveBancChange', {
            'IsWaitEnd': True, 'NextPosition': [0., 0., 0.], 'NextStartRot': [0., 0., 0.],
            'NextBanc': banc, 'NextStartPos': start, 'BootEventName': boot,
            'IsStartOnEvent': False, 'EventStarterName': '', 'IsItemWarp': item_warp, 'FadePattern': fade,
        })

    def cast_destination(name, banc, start):
        arrival = reserve(name + 'Reserve', banc, start, WELL_ARRIVE, 2)
        adult = fork(name + 'Cast', 'Event49', [r.v for r in native['Event49'].data.forks], arrival)
        child = fork(name + 'ChildCast', 'Event133', [r.v for r in native['Event133'].data.forks], arrival)
        cast = switch(name + 'CastAge', 'Event15', 'EventQueryPlayerIsChild', {0: child, 1: adult})
        mp = switch(name + 'Magic', 'Event44', 'EventQueryPlayerIsEnoughMPFaroreWindWarp',
                    {0: cast, 1: native['Event46']})

        # Keep the stock timed-trade and ranch-race warning for fixed destinations.
        race_answer = switch(name + 'RaceAnswer', 'Event135', 'EventQueryTalkChoice2', {0: mp})
        race = action(name + 'RaceWarning', 'Event127', 'EventTalk', native['Event127'].data.params.data, race_answer)
        in_race = switch(name + 'Race', 'Event136', 'EventQueryIsGameDataBool', {0: race, 1: mp},
                         native['Event136'].data.params.data)
        face = action(name + 'Face', 'Event139', 'EventTriggerPlayerRequestLookAtTheFrontLock',
                      native['Event139'].data.params.data, in_race)
        timer = SubFlowSwitchEvent()
        template = native['Event109'].data
        timer.res_flowchart_name, timer.entry_point_name = template.res_flowchart_name, template.entry_point_name
        timer.params = params(template.params.data)
        timer.cases = {value: make_rindex(face) for value in template.cases}
        allow = switch(name + 'WarpAllowed', 'Event44', 'EventQueryPlayerIsAbleWarp',
                       {0: append(name + 'Timer', timer), 1: native['Event16']})
        return action(name + 'Selected', 'Event81', 'EventTriggerSetGameDataBool',
                      native['Event81'].data.params.data, allow)

    targets = {name: cast_destination(name, banc, start)
               for name, (banc, start, _, _, _) in quest.SPELLS.items()}

    def menu(name, card, answer, label, selected, *, setup=None, prompt=None):
        source = native[card].data.params.data
        old_answer = native[answer].data
        count = source['ChoiceNumber']
        options = [source[f'ChoiceLabel{i}'] for i in range(1, count + 1)]
        options.insert(-1, label)
        choices = {key: ref.v for key, ref in old_answer.cases.items()}
        choices[count - 1], choices[count] = selected, choices[count - 1]
        result = switch(name + 'Answer', answer, f'EventQueryTalkChoice{count + 1}', choices)
        if setup:
            result = action(name + 'Setup', setup, 'EventTriggerSetGameDataBool',
                            native[setup].data.params.data, result)
        values = dict(source, ChoiceNumber=count + 1)
        values.update({f'ChoiceLabel{i}': label for i, label in enumerate(options, 1)})
        if prompt:
            values['MessageId'] = f'EventFlowMsg/WarpEvent:{prompt}'
        return action(name, card, 'EventTalk', values, result)

    def check_flag(name, flag, yes, no):
        return switch(name, 'Event225', 'EventQueryIsGameDataBool', {0: yes, 1: no},
                      {'GameDataName': flag, 'Index': -1})

    def waypoint_card(name, options):
        labels, answers = zip(*options)
        reply = switch(name + 'Answer', 'Event12', f'EventQueryTalkChoice{len(options)}',
                       dict(enumerate(answers)))
        text = dict(native['Event10'].data.params.data, ChoiceNumber=len(options),
                    MessageId='EventFlowMsg/WarpEvent:Talk_09')
        text.update({f'ChoiceLabel{i}': label for i, label in enumerate((*labels, 0, 0, 0)[:4], 1)})
        return action(name, 'Event10', 'EventTalk', text, reply)

    quit_option = (QUIT_LABEL, native['Event83'])
    keys = tuple(quest.SPELLS)

    def waypoint_picker(remaining, known=()):
        name = 'Waypoints' + ''.join(known)
        if remaining:
            first, *rest = remaining
            return check_flag(name + 'Check' + first, quest.SPELLS[first][2],
                              waypoint_picker(rest, (*known, first)), waypoint_picker(rest, known))
        options = [(quest.SPELLS[key][3], targets[key]) for key in known]
        if not options:
            return quit_option[1]
        if len(options) < 4:
            return waypoint_card(name, (*options, quit_option))
        split = len(options) - 2
        more = waypoint_card(name + 'More', (*options[split:], (BACK_LABEL, quit_option[1]), quit_option))
        first_options = (*options[:split], (MORE_LABEL, more))
        first = waypoint_card(name, first_options if split == 3 else (*first_options, quit_option))
        more.data.nxt.v.data.cases[2] = make_rindex(first)
        return first

    chooser = waypoint_picker(keys)

    def dispatch(name, card, answer, stock_event, *, setup=None, prompt=None):
        expanded = menu(name + 'Menu', card, answer, WAYPOINTS_LABEL, chooser, setup=setup, prompt=prompt)
        for key in reversed(keys):
            stock_event = check_flag(name + 'Check' + key, quest.SPELLS[key][2], expanded, stock_event)
        return stock_event

    for name, card, answer, gate, preview in (
        ('SavedWaypoint', 'Event10', 'Event12', 'Event217', 'Event79'),
        ('OtherEraWaypoint', 'Event53', 'Event54', 'Event218', 'Event102'),
    ):
        branch = dispatch(name, card, answer, native[card])
        native[gate].data.cases[0] = make_rindex(branch)
        native[preview].data.nxt = make_index(branch)
    empty = dispatch('NoPersonalWaypoint', 'Event9', 'Event11', native['Event9'],
                     setup='Event224', prompt=NO_POINT_PROMPT)
    native['Event219'].data.cases[0] = make_rindex(empty)
    for event in ('Event169', 'Event72'):
        native[event].data.nxt = make_index(dispatch('FirstCast' + event, 'Event9', 'Event11',
                                                    native['Event225'], setup='Event224', prompt=NO_POINT_PROMPT))

    # The saved-waypoint arrival updates the personal marker. This branch
    # keeps the native player reappearance and camera while skipping that update.
    animate = action('WellReappearAnimation', 'Event63', 'EventPlayerPlayASForFlowchart',
                     native['Event63'].data.params.data, native['Event187'])
    reappear = fork('WellReappear', 'Event273', [animate, native['Event193']])
    entry(WELL_ARRIVE, fork('WellArrival', 'Event182', [reappear, native['Event140'], native['Event188']]))

    def confirm_travel(name, departure):
        # As in the stock Farore warning, the second answer ends the event.
        answer = switch(name + 'Answer', 'Event11', 'EventQueryTalkChoice2', {0: departure})
        text = dict(native['Event9'].data.params.data, ChoiceNumber=2,
                    ChoiceLabel1=TRAVEL_YES, ChoiceLabel2=TRAVEL_NO,
                    MessageId=f'EventFlowMsg/WarpEvent:{name}')
        return action(name + 'Confirm', 'Event9', 'EventTalk', text, answer)

    # The step-in pad reserves the map directly after confirmation.
    def pad_arrival(name, arrival):
        location = action(name + 'Location', 'Event185', 'EventTriggerOpenCurrentSmallLocationUI', {})
        entry(arrival, action(name + 'Arrive', 'Event193', 'EventWait', {'IsWaitEnd': True, 'Frames': 30}, location))

    for name, depart, arrival, banc, start in (
        ('ForestPad', forest.DEPART_EVENT, forest.ARRIVE_EVENT, forest.DESTINATION, forest.MAIN_START),
        ('GerudoPad', quest.GERUDO_GO, quest.GERUDO_ARRIVE, quest.GERUDO, quest.GERUDO_START),
    ):
        route = reserve(name + 'Reserve', banc, start, arrival, 1)
        if name == 'ForestPad':
            courtyard = reserve('ForestChildPadReserve', banc, forest.CHILD_START, arrival, 1)
            route = switch('ForestPadAge', 'Event15', 'EventQueryPlayerIsChild', {0: courtyard, 1: route})
        else:
            # The native valley crossing dispatches the fortress introduction
            # and the normal arrival event before the rescue quest is complete.
            road = reserve('GerudoRescueRoadReserve', quest.ADULT_VALLEY, quest.GERUDO_RESCUE_ROAD, arrival, 1)
            adult = check_flag('GerudoPassForArcheryArrival', flags.GERUDO_PASS, route, road)
            route = switch('GerudoPadAge', 'Event15', 'EventQueryPlayerIsChild', {0: route, 1: adult})
        entry(depart, confirm_travel(name, route))
        pad_arrival(name, arrival)
    for name, depart, arrival, banc, start in (
        ('ChildValley', quest.CHILD_VALLEY_GO, quest.CHILD_VALLEY_ARRIVE, quest.CHILD_VALLEY, quest.CHILD_VALLEY_START),
        ('ChildFortress', quest.CHILD_FORTRESS_GO, quest.CHILD_FORTRESS_ARRIVE, quest.GERUDO, quest.CHILD_FORTRESS_START),
    ):
        entry(depart, reserve(name + 'Reserve', banc, start, arrival, 1))
        pad_arrival(name, arrival)
    sail = action('ShadowFerryDepart', 'Event97', 'EventTriggerSetGameDataBool',
                  {'Index': -1, 'Value': True, 'GameDataName': shadow_ferry.DEPARTURE_FLAG})
    prompt = confirm_travel('ShadowFerrySail', sail)
    entry(shadow_ferry.SAIL_EVENT, switch('ShadowFerryChild', 'Event15', 'EventQueryPlayerIsChild', {0: prompt}))
    for site, variants in quest.RETURN_SITES.items():
        start, depart, arrive = quest.return_names(site)
        name = 'Return' + site
        child, *grown = variants
        route = reserve(name + 'Child', child, start, arrive, 1)
        if grown:
            adult, *alternative = grown
            adult_route = reserve(name + 'Adult', adult, start, arrive, 1)
            if alternative:
                alternate_route = reserve(name + 'Alternative', alternative[0], start, arrive, 1)
                adult_route = check_flag(name + 'WellDestroyed', quest.KAKARIKO_ALTERNATIVE,
                                         alternate_route, adult_route)
            route = switch(name + 'Age', 'Event15', 'EventQueryPlayerIsChild', {0: route, 1: adult_route})
        else:
            route = switch(name + 'Age', 'Event15', 'EventQueryPlayerIsChild', {0: route})
        entry(depart, confirm_travel(name, route))
        pad_arrival(name, arrive)
    variants = quest.RETURN_SITES['Kakariko']
    as_child, as_adult, as_alternative = (
        reserve('UpperSquare' + era + 'Load', bank, quest.TEST_START, quest.TEST_ARRIVE, 1, item_warp=False)
        for era, bank in zip(('Child', 'Adult', 'Alternative'), variants, strict=True))
    adult_variant = check_flag('UpperSquareAdultVariant', quest.KAKARIKO_ALTERNATIVE, as_alternative, as_adult)
    reset = switch('QuestResetCurrentAge', 'Event15', 'EventQueryPlayerIsChild', {0: as_child, 1: adult_variant})
    reset = add_quest_reset(chart, native['Event97'], reset)
    entry(quest.TEST_PADS['Reset'][0], confirm_travel('QuestReset', confirm_travel('QuestResetConfirm', reset)))
    pad_arrival('UpperSquare', quest.TEST_ARRIVE)

    add_encounter_arrivals(chart)
    reset_ferry_witches(chart)
    add_pedestal_display(chart)
    return encode_warp(flow)


def add_pedestal_display(chart):
    from evfl.common import StringHolder
    from evfl.util import make_index, make_rindex
    from waystone_travel import EventGraph

    graph = EventGraph(chart)
    events = {event.name: event for event in chart.events}
    pedestal = next(point for point in chart.entry_points if point.name == quest.TEST_PADS['Reset'][0])
    reset = pedestal.main_event.v
    talk_template = events['Event9'].data
    choice_template = events['Event11'].data
    def choice(label, options):
        count = len(options)
        # Use the same bound SystemTextNPC and GameSystemActor instances as WarpEvent.
        command = f'EventQueryTalkChoice{count}'
        queries = choice_template.actor.v.queries
        query = next((query for query in queries if query.v == command), None)
        if query is None:
            query = StringHolder(command)
            queries.append(query)
        reply = copy(choice_template)
        reply.actor_query, reply.cases = make_rindex(query), {}
        answer = graph.append(label + 'Answer', reply)
        params = dict(talk_template.params.data, ChoiceNumber=count, ChoiceDefaultNo=count - 1,
                      ChoiceCancelNo=count - 1, MessageId=f'EventFlowMsg/WarpEvent:{label}')
        params.update({f'ChoiceLabel{i}': option for i, option in enumerate(options, 1)})
        card = copy(talk_template)
        card.nxt = make_index(answer)
        return graph.append(label, card, params), answer

    reloads = []
    for era in ('Child', 'Adult', 'Alternative'):
        donor = events[f'UpperSquare{era}Load'].data
        reload = graph.append('WindmillPedestal' + era + 'Load', copy(donor),
                              dict(donor.params.data, NextStartPos=quest.DISPLAY_START))
        reloads.append(reload)
    child, adult, alternative = reloads
    adult = graph.switch('WindmillPedestalAdultVariant', 'GameDataActor', 'EventQueryIsGameDataBool',
                         {0: alternative, 1: adult}, {'GameDataName': quest.KAKARIKO_ALTERNATIVE, 'Index': -1})
    routes = copy(events['QuestResetCurrentAge'].data)
    routes.cases = {0: make_rindex(child), 1: make_rindex(adult)}
    reload = graph.append('WindmillPedestalCurrentAge', routes)

    menu, menu_answer = choice('CarpenterPedestal', (DISPLAY_MENU, RESET_OPTION, QUIT_LABEL))
    display, display_answer = choice('ProjectVisibility', (*DISPLAY_OPTIONS.values(), BACK_LABEL))
    menu_answer.data.cases = {0: make_rindex(display), 1: make_rindex(reset)}
    for index, (project, flag) in enumerate(flags.HIDE_PROJECT.items()):
        card, answer = choice('Display' + project, (SHOW_OPTION, HIDE_OPTION, BACK_LABEL))
        display_answer.data.cases[index] = make_rindex(card)
        for option, hidden in enumerate((False, True)):
            action = graph.action(f'{project}Hidden{hidden}', 'GameDataActor', 'EventTriggerSetGameDataBool',
                                  {'GameDataName': flag, 'Index': -1, 'Value': hidden}, reload)
            answer.data.cases[option] = make_rindex(action)
        answer.data.cases[2] = make_rindex(display)
    display_answer.data.cases[len(DISPLAY_OPTIONS)] = make_rindex(menu)
    pedestal.main_event = make_index(menu)


def add_quest_reset(chart, game_data, after):
    from evfl.actor import Actor
    from evfl.common import ActorIdentifier, StringHolder
    from evfl.container import Container
    from evfl.event import ActionEvent, Event
    from evfl.util import make_index, make_rindex

    def action(name, actor, command, values, next_event):
        actions = actor.actions
        holder = next((item for item in actions if item.v == command), None)
        if holder is None:
            holder = StringHolder(command)
            actions.append(holder)
        node = ActionEvent()
        node.actor, node.actor_action, node.nxt = make_rindex(actor), make_rindex(holder), make_index(next_event)
        node.params = Container()
        node.params.data = values
        event = Event()
        event.name, event.data = name, node
        chart.events.append(event)
        return event

    data_actor = game_data.data.actor.v
    challenge = next((actor for actor in chart.actors if actor.identifier.name == 'ChallengeSystemActor'), None)
    if challenge is None:
        challenge = Actor()
        challenge.identifier = ActorIdentifier('ChallengeSystemActor')
        challenge.concurrent_clips = 1
        challenge.params = Container()
        challenge.params.data = dict(data_actor.params.data)
        chart.actors.append(challenge)
    for site, journal in reversed(tuple(mission.MISSIONS.items())):
        # Refresh the quest through the native system, then put its saved
        # step back at the hidden default rather than the visible Ready step.
        clear = action('ClearCarpenterJournal_' + site, data_actor, 'EventTriggerSetGameDataEnum',
                       {'GameDataName': journal.step_flag, 'Index': -1, 'Value': mission.NOT_STARTED}, after)
        after = action('ResetCarpenterMission_' + site, challenge, 'EventExecuteRollbackChallengeStep',
                       {'ChallengeName': journal.name, 'ChallengeStep': mission.READY,
                        'IsIgnoreChallengeProgressUI': True, 'IsIgnoreCompletedChallenge': False, 'IsWaitEnd': True}, clear)
    for index, flag in reversed(tuple(enumerate(reset_flags()))):
        after = action(f'QuestResetFlag{index}', data_actor, 'EventTriggerSetGameDataBool',
                       {'Index': -1, 'Value': False, 'GameDataName': flag}, after)
    return after


def add_encounter_arrivals(chart):
    from evfl.container import Container
    from evfl.entry_point import EntryPoint
    from evfl.event import ActionEvent, Event, ForkEvent
    from evfl.util import make_index, make_rindex

    events = {event.name: event for event in chart.events}

    def append(name, node):
        event = Event()
        event.name, event.data = name, node
        chart.events.append(event)
        return event

    def action_clone(original, name, **params):
        node = ActionEvent()
        node.actor, node.actor_action, node.nxt = original.data.actor, original.data.actor_action, original.data.nxt
        node.params = Container()
        node.params.data = dict(original.data.params.data, **params)
        return append(name, node)

    def route(origin, old, new, start):
        original = events[old]
        if origin.v is events.get(new):
            return origin.v
        if origin.v is not original:
            raise ValueError(f'Unexpected travel action for {new}')
        return action_clone(original, new, NextStartPos=start)

    age = events['GerudoPadAge'].data
    age.cases[0] = make_rindex(route(age.cases[0], 'GerudoPadReserve', 'GerudoChildPadReserve',
                                     quest.GERUDO_CHILD_START))
    adult = events['DekuCast'].data.join.v.data
    deku = route(adult.nxt, 'DekuReserve', 'DekuAdultBossDoorReserve', quest.DEKU_BOSS_DOOR_START)
    deku.data.params.data['BootEventName'] = quest.DEKU_BOSS_DOOR_ARRIVE
    adult.nxt = make_index(deku)
    well_child = events['WellChildCast'].data.join.v.data
    well_child.nxt = make_index(route(well_child.nxt, 'WellReserve', 'WellChildReserve', quest.WELL_CHILD_START))

    if not any(entry.name == quest.DEKU_BOSS_DOOR_ARRIVE for entry in chart.entry_points):
        camera = action_clone(events['Event194'], 'DekuBossDoorCamera',
                              PosVector=[0.25, 1.95, -3.4], AtVector=[0., 1.45, .6])
        arrival = ForkEvent()
        arrival.forks = [make_rindex(event) for event in (events['WellReappear'], camera, events['Event188'])]
        arrival.join = events['WellArrival'].data.join
        entry = EntryPoint(quest.DEKU_BOSS_DOOR_ARRIVE)
        entry.main_event = make_index(append('DekuBossDoorArrival', arrival))
        chart.entry_points.append(entry)


def reset_ferry_witches(chart):
    """Clear the last crossing's two temporary flags before casting off."""
    from evfl.container import Container
    from evfl.event import ActionEvent, Event
    from evfl.util import make_index, make_rindex

    events = {event.name: event for event in chart.events}
    choice = events['ShadowFerrySailAnswer'].data
    depart = events['ShadowFerryDepart']
    if choice.cases[0].v is events.get('ShadowFerryResetWitchExit'):
        return
    if choice.cases[0].v is not depart:
        raise ValueError('Unexpected child ferry departure action')
    launch = depart.data
    after = depart
    for event_name, flag in (('ShadowFerryResetWitchIntro', ferry_witches.INTRO_FLAG),
                             ('ShadowFerryResetWitchExit', ferry_witches.LEAVE_FLAG)):
        node = ActionEvent()
        node.actor, node.actor_action, node.nxt = launch.actor, launch.actor_action, make_index(after)
        node.params = Container()
        node.params.data = dict(launch.params.data, GameDataName=flag, Value=False)
        after = Event()
        after.name, after.data = event_name, node
        chart.events.append(after)
    choice.cases[0] = make_rindex(after)


def encode_warp(flow):
    from evfl import EventFlow

    output = io.BytesIO()
    if not flow.write(output):
        raise ValueError('WarpEvent did not serialize')
    binary = output.getvalue()
    decoded = EventFlow()
    decoded.read(binary)
    if [point.name for point in decoded.flowchart.entry_points] != [point.name for point in flow.flowchart.entry_points]:
        raise ValueError('WarpEvent did not preserve its entry points')
    return binary


def compile_arrival_sequence(romfs, courtyard_room):
    import carpenter_construction as construction
    import community_hall
    import organ_room_explore
    import light_temple
    import mansion_garden
    import outfit_state
    import sheik_blade

    construction.compile_asset(romfs, talk.ASSETS, asset_name=ARRIVAL_SEQUENCE,
                               arrival_rooms=(*quest.ROOMS.items(), (forest.MAIN_START, forest.MAIN_ROOM),
                                              (forest.CHILD_START, courtyard_room),
                                              (forest.POISON_ROOM_START, forest.POISON_ROOM),
                                              (quest.DEKU_BOSS_DOOR_START, quest.DEKU_BOSS_DOOR_ROOM)),
                               drain_repair=True, hall_light=construction.LIGHT_SCENE.format(community_hall.AREA),
                               reset_flags=(*outfit_state.TRANSIENT_FLAGS, sheik_blade.HIDE_MASTER_SHEATH),
                               no_autosave=(mansion_garden.AREA, community_hall.AREA,
                                            *light_temple.AREAS, light_temple.realm.AREA, mansion_garden.finale.AREA,
                                            organ_room_explore.AREA))


def compile_assets(romfs, source):
    from functools import partial

    import build_row as api
    import bowling_schedule
    import organ_room_explore
    import carpenter_tent
    import fortress_visit
    import hall_guests
    import housing_residents
    import pond_playarea
    import pond_tower
    import pond_zora
    import light_temple
    import ainb

    dictionaries = api.zsmod.dicts_by_id(romfs / 'Pack/ZsDic.pack.zs')
    stock = api.zsmod.unzs(source.read_bytes(), dictionaries)[0]
    (talk.ASSETS / ASSET).write_bytes(patch(stock))
    for flag, age in (*quest.PEDESTAL_GATES, (None, None)):
        forest.compile_gate(romfs, talk.ASSETS, flag, age)
    fortress_visit.compile_assets(romfs, talk.ASSETS)
    forest.compile_child_routes(romfs, talk.ASSETS)
    carpenter_tent.compile_assets(romfs, talk.ASSETS)
    shadow_ferry.compile_assets(romfs, talk.ASSETS)
    config = json.loads((api.MOD / 'row.json').read_text())
    lake_config = json.loads((api.MOD.parent / 'LakeHyliaHousing/housing.json').read_text())
    pond_playarea.compile_assets(romfs, talk.ASSETS)
    organ_room_explore.compile_assets(talk.ASSETS)
    hall_guests.compile_assets(lake_config['hall_guests'], talk.ASSETS)
    pond_zora.compile_assets(lake_config['pond_zora_route'], talk.ASSETS)
    pond_zora.compile_presence(romfs, lake_config['pond_zora_route'], talk.ASSETS)
    bowling_schedule.compile_asset(romfs, talk.ASSETS)
    pond_tower.compile_assets(romfs, talk.ASSETS)
    light_temple.compile_assets(talk.ASSETS, romfs)
    light_temple.puzzle.compile_logic(romfs, talk.ASSETS)
    light_temple.spell.compile_player(romfs, talk.ASSETS)
    housing_residents.compile_assets({'kakariko': config['neighborhood'], 'lake': lake_config['neighborhood']})
    pond_zora.compile_outdoor(lake_config['pond_zora_route'], lake_config['adult_itchy_woman']['adult_speech_pages'],
                              lake_config['neighborhood']['residents'][pond_zora.ACTOR]['speech_pages'], talk.ASSETS)
    for guard, pages in config['fortress_child_dialogue'].items():
        actor = fortress_visit.speaker(guard)
        talk.compile_assets(actor, talk.ASSETS, talk.message_file(actor), list(talk.pages_table(pages)))
    fortress_visit.compile_captain(talk.ASSETS, config['fortress_child_dialogue'][fortress_visit.CAPTAIN_SOURCE])
    for owl, site in ((fortress_visit.OWL, 'fortress_owl'), (fortress_visit.FOREST_OWL, 'forest_courtyard')):
        talk.compile_assets(owl, talk.ASSETS, talk.message_file(owl), list(talk.pages_table(config[site]['speech_pages'])),
                            interaction=talk.interaction_graph(owl, owl))
    native_chest = (romfs / prototype.CHEST_LOGIC_DONOR).read_bytes()
    chests = [(chest, flag, native_chest, None)
              for name in quest.SPELLS if name != 'Fire' for chest, _, flag in (quest.chest_parts(name),)]
    fire_chest, _, fire_flag = quest.chest_parts('Fire')
    chests.extend(((fire_chest, fire_flag, (romfs / fire.LOCK_DONOR).read_bytes(), flags.FIRE_CHEST_KEY),
                   (fire.BLUEPRINT, flags.BLUEPRINT_E, native_chest, None)))
    upgrade_sites = {quest.chest_parts(key)[0]: site
                     for site, keys in mission.UPGRADE_SITES.items() for key in keys}
    for chest, flag, template, unlock in chests:
        graph = prototype.chest_graph(template, chest, flag, unlock=unlock)
        if chest in upgrade_sites:
            mission.add_progress_logic(graph, romfs, upgrade_sites[chest], upgrades_only=True)
        binary = ainb.AINB.from_dict(graph).to_binary()
        if ainb.AINB.from_binary(binary).as_dict()['Nodes'] != graph['Nodes']:
            raise ValueError(f'{chest} failed its round-trip check')
        (talk.ASSETS / f'{chest}.logic.module.ainb').write_bytes(binary)
    for site, speaker in prototype.CAMP_ACTORS.items():
        trial = site == 'kakariko'
        pages = (*prototype.ADULT_CAMP_PAGES[site], *prototype.BUILD_TIMING_PAGES,
                 *quest.CLUES[site], *(fire.PAGES if trial else ()))
        data = talk.flowchart(speaker, talk.message_file(speaker), pages,
                              configure=partial(prototype.configure_flow, letters=flags.SITES[site],
                                                secret_site=site, fire_trial=trial))
        (talk.ASSETS / f'{speaker}.secret.bfevfl').write_bytes(data)
    compile_arrival_sequence(romfs, config['forest_courtyard']['room_id'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--romfs', required=True, type=Path)
    parser.add_argument('--warp', required=True, type=Path)
    args = parser.parse_args()
    compile_assets(args.romfs, args.warp)
