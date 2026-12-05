"""Build the Lake Hylia scene transitions for the waystone and Scarecrow’s Song."""
import io
from pathlib import Path

ADULT = 'HyruleField_Adult'
CHILD = 'HyruleField_Child'
START = 'FairyWaystone'
FOREST_COMPLETE = 'SageOfForest_IsCompleted_Exp'
ERA = 'Sequence_IsChildhood'
FIRST_RETURN = 'Market_Adult_Firsttime_GobacktoChild'
EQUIPPED_SWORD = 'PlayerStatus.EquipWeapon'
KOKIRI_SWORD = 'Weapon_Sword_Kokiri'
MASTER_SWORD = 'Weapon_Sword_Master'
SONG_FLOW = 'Event/EventFlow/Dm_SY_Ocarina.bfevfl'
SONG_CARD = 'Lakeside'
SCARECROW = 12
YES, NO = 2, 1
LINK_TRAVELER, ZELDA_TRAVELER, SHEIK_TRAVELER = 3, 4, 5
TRAVELERS = {LINK_TRAVELER: 'Link', ZELDA_TRAVELER: 'Zelda', SHEIK_TRAVELER: 'Sheik'}


def select_era(graph, name, child, adult):
    return graph.switch(name, 'GameDataActor', 'EventQueryIsGameDataBool', {0: child, 1: adult},
                        {'GameDataName': ERA, 'Index': -1})


def song_file(romfs):
    for path in (SONG_FLOW + '.zs', SONG_FLOW):
        if (romfs / path).is_file():
            return path
    return None


class EventGraph:
    def __init__(self, chart):
        self.chart = chart

    def actor(self, name):
        from evfl.actor import Actor
        from evfl.common import ActorIdentifier
        from evfl.container import Container

        existing = next((a for a in self.chart.actors if a.identifier.name == name), None)
        if existing is not None:
            return existing
        actor = Actor()
        actor.identifier = ActorIdentifier(name)
        actor.concurrent_clips = 1
        actor.params = Container()
        actor.params.data = {key: val for key, val in self.chart.actors[0].params.data.items()
                             if key != 'ExceptionalBindType'}
        if name == 'Player_Event':
            actor.params.data.update(ExceptionalBindType=4, BindTargetActorNameComponent='Player')
        self.chart.actors.append(actor)
        return actor

    def append(self, name, data, params=None):
        from evfl.container import Container
        from evfl.event import Event

        if params:
            data.params = Container()
            data.params.data = params
        event = Event()
        event.name, event.data = name, data
        self.chart.events.append(event)
        return event

    def command(self, actor_name, command, commands):
        from evfl.common import StringHolder
        from evfl.util import make_rindex

        actor = self.actor(actor_name)
        values = getattr(actor, commands)
        index = next((v for v in values if v.v == command), None)
        if index is None:
            index = StringHolder(command)
            values.append(index)
        return make_rindex(actor), make_rindex(index)

    def action(self, name, actor, command, params, following=None):
        from evfl.event import ActionEvent
        from evfl.util import make_index

        data = ActionEvent()
        data.actor, data.actor_action = self.command(actor, command, 'actions')
        data.nxt = make_index(following)
        return self.append(name, data, params)

    def switch(self, name, actor, command, cases, params=None):
        from evfl.event import SwitchEvent
        from evfl.util import make_rindex

        data = SwitchEvent()
        data.actor, data.actor_query = self.command(actor, command, 'queries')
        data.cases = {value: make_rindex(event) for value, event in cases.items()}
        return self.append(name, data, params)

    def call(self, name, chart, entry, params=None, following=None):
        from evfl.event import SubFlowEvent
        from evfl.util import make_index

        data = SubFlowEvent()
        data.res_flowchart_name, data.entry_point_name = chart, entry
        data.nxt = make_index(following)
        return self.append(name, data, params)


def offer_time_travel(graph, cards):
    from evfl.util import make_index
    import character_talk as talk
    from light_temple import FINISHED_ONCE, wait
    import outfit_state
    import pond_round

    def character_choice(label, is_child, as_link, as_companion):
        card = cards[label]
        pond_round.choice(card, graph, {0: as_link, 1: as_companion}, name=label + 'Answer',
                          labels=(LINK_TRAVELER, ZELDA_TRAVELER if is_child else SHEIK_TRAVELER))
        card.data.params.data['ChoiceCancelNo'] = -1
        return card

    def departure(target):
        to_child = target == CHILD
        name = 'ToChild' if to_child else 'ToAdult'
        boot = outfit_state.CHILD_ARRIVAL if to_child else outfit_state.ADULT_ARRIVAL
        traveler = 'Zelda' if to_child else 'Sheik'
        reserve = graph.action(name + 'Reload', 'GameSystemActor', 'EventReserveBancChange', {
            'IsWaitEnd': True, 'IsStartOnEvent': False, 'NextBanc': target, 'NextStartPos': START,
            'FadePattern': 1, 'BootEventName': talk.event_name(boot), 'EventStarterName': '', 'IsItemWarp': False,
            'NextPosition': [0., 0., 0.], 'NextStartRot': [0., 0., 0.],
        })
        # The next player and field are selected from the committed era.
        reserve = wait(graph, name + 'CommitEra', 2, reserve)
        if to_child:
            reserve = graph.action(name + 'RememberReturn', 'GameDataActor', 'EventTriggerSetGameDataBool',
                                   {'GameDataName': FIRST_RETURN, 'Index': -1, 'Value': True}, reserve)
        set_era = graph.action(name + 'Age', 'GameDataActor', 'EventTriggerSetGameDataBool',
                               {'GameDataName': ERA, 'Index': -1, 'Value': to_child}, reserve)

        def leave(prefix, following):
            clear = outfit_state.clear_departing_costume(graph, prefix, is_child=not to_child, following=following)
            return graph.action(prefix + 'Fade', 'UISystemActor', 'EventEventFadeOut',
                                {'Color': 0, 'IsWaitEnd': True, 'IsNoPlayAnime': False, 'Length': 1}, clear)

        as_link = outfit_state.write_flag(graph, name + 'SelectLink', outfit_state.ACTIVE, False, set_era)
        companion_prefix = name + 'As' + traveler
        companion = outfit_state.write_flag(graph, name + 'Select' + traveler, outfit_state.ACTIVE, True, set_era)
        if to_child:
            remember = outfit_state.remember_adult_tunic(graph, companion_prefix, companion)
            companion = graph.switch('AlreadyTravelingAsSheik', 'GameDataActor', 'EventQueryIsGameDataBool',
                                     {0: companion, 1: remember}, {'GameDataName': outfit_state.ACTIVE, 'Index': -1})
        age = 'Child' if to_child else 'Adult'
        card = character_choice(f'Choose{age}Traveler', to_child,
                                leave(name + 'AsLink', as_link), leave(companion_prefix, companion))
        depart = graph.switch(name + 'FinishedTemple', 'GameDataActor', 'EventQueryIsGameDataBool',
                              {0: card, 1: leave(name, set_era)}, {'GameDataName': FINISHED_ONCE, 'Index': -1})
        if not to_child:
            return depart
        timer = graph.switch('TimeTravelTimerIdle', 'ChallengeSystemActor', 'EventQueryMiniGameTimerIsCounting',
                             {1: depart})
        return graph.action('TimeTravelWarnTimedTrade', 'EventSystemActor', 'EventTransition', {
            'IsWaitEnd': True, 'SpecialEventActionType': 1, 'FadeInTypeEventEnd': 2,
            'EventName': 'SubEvent_TimerCheck_ToChild',
        }, timer)

    def stay(is_child):
        age = 'Child' if is_child else 'Adult'
        as_link = outfit_state.change_here(graph, f'Stay{age}AsLink', is_child=is_child, active=False)
        as_companion = outfit_state.change_here(graph, f'Stay{age}InCostume', is_child=is_child, active=True)
        card = character_choice(f'Choose{age}Here', is_child, as_link, as_companion)
        return graph.switch(f'Stay{age}FinishedTemple', 'GameDataActor', 'EventQueryIsGameDataBool',
                            {0: card}, {'GameDataName': FINISHED_ONCE, 'Index': -1})

    for card, target in (('BecomeChild', CHILD), ('BecomeAdult', ADULT)):
        choice = cards[card].data
        choice.params.data.update(ChoiceNumber=2, ChoiceLabel1=YES, ChoiceLabel2=NO,
                                  ChoiceDefaultNo=1, ChoiceCancelNo=1, EndDialogOption=2)
        choice.nxt = make_index(graph.switch(card + 'Answer', 'GameSystemActor', 'EventQueryTalkChoice2',
                                             {0: departure(target), 1: stay(is_child=target == ADULT)}))
    cards['TimeLocked'].data.nxt = make_index(None)
    select_age = select_era(graph, 'CurrentEra', cards['BecomeAdult'], cards['BecomeChild'])
    return graph.switch('TimeTravelUnlocked', 'GameDataActor', 'EventQueryIsGameDataBoolExp',
                        {0: select_age, 1: cards['TimeLocked']}, {'GameDataName': FOREST_COMPLETE})


def scripted_replay(chart):
    from evfl.event import ActionEvent, SubFlowEvent, SwitchEvent

    # Free play and NPC lessons also replay songs with PlayAuto. Only the
    # scripted ocarina spots dispatch on the recommended melody immediately after it.
    calls = [event.data for event in chart.events if isinstance(event.data, SubFlowEvent)
             and event.data.res_flowchart_name in ('', chart.name) and event.data.entry_point_name == 'PlayAuto'
             and event.data.nxt.v is not None and isinstance(event.data.nxt.v.data, SwitchEvent)
             and event.data.nxt.v.data.actor_query.v.v == 'EventQueryIsRecommendedMelody']
    if len(calls) != 1 or calls[0].nxt.v.data.cases.keys() != {0, 1}:
        raise ValueError('Expected the scripted ocarina replay and its two result branches')
    play_auto, = calls
    cleanup = {}
    for case, result in play_auto.nxt.v.data.cases.items():
        data = result.v.data
        if (not isinstance(data, SwitchEvent) or data.actor_query.v.v != 'EventQueryMelodyTypeForNormal'
                or SCARECROW not in data.cases):
            raise ValueError('Expected a scripted Scarecrow’s Song result')
        replay = data.cases[SCARECROW].v.data
        if (not isinstance(replay, ActionEvent) or replay.actor_action.v.v not in ('EventWait', 'EventWaitFrameOrSkip')
                or replay.params.data.get('Frames') != 80 or replay.nxt.v is None):
            raise ValueError('Expected the native Scarecrow’s Song replay and cleanup')
        following = replay.nxt.v
        if isinstance(following.data, ActionEvent) and following.data.actor_action.v.v == 'EventCloseMessageDialog':
            following = following.data.nxt.v
        cleanup[case] = following
    return play_auto, cleanup


def patch_song(stock, message, *, child_arrival_event='', adult_arrival_event=''):
    from evfl import EventFlow
    from evfl.enums import Version
    from evfl.event import ActionEvent, SubFlowSwitchEvent, SwitchEvent
    from evfl.util import make_index, make_rindex

    flow = EventFlow()
    flow.read(stock)
    chart = flow.flowchart
    if flow.version != Version.V4 or chart is None or chart.name != Path(SONG_FLOW).stem:
        raise ValueError('Expected the stock V4 Dm_SY_Ocarina flow')
    routes = [event for event in chart.events if isinstance(event.data, SwitchEvent)
              and event.data.actor_query.v.v == 'EventQueryCheckContactAreaCanCallPierre'
              and event.data.cases.keys() == set(range(17))]
    if len(routes) != 1:
        raise ValueError('Expected one Scarecrow’s Song branch with a no-contact case')
    route, = routes
    unmatched = route.data.cases[0].v.data
    if not isinstance(unmatched, SwitchEvent) or unmatched.actor_query.v.v != 'EventQueryIsRecommendedMelody':
        raise ValueError('Unexpected no-contact Scarecrow’s Song branch')
    parents = [event for event in chart.events if isinstance(event.data, SwitchEvent)
               and event.data.actor_query.v.v == 'EventQueryMelodyTypeForNormal'
               and SCARECROW in event.data.cases and event.data.cases[SCARECROW].v is route]
    if len(parents) != 1:
        raise ValueError('Expected the no-contact check under the Scarecrow’s Song result')
    sequence, sequence_cleanup = scripted_replay(chart)
    graph = EventGraph(chart)
    cleanup = route.data.cases[0].v
    prompt_donors = [event.data.params.data for event in chart.events if isinstance(event.data, ActionEvent)
                     and event.data.actor.v.identifier.name == 'SystemTextNPC'
                     and event.data.actor_action.v.v == 'EventTalk'
                     and event.data.params.data.get('ChoiceNumber') == 2
                     and event.data.params.data.get('ChoiceLabel1') == YES]
    if len(prompt_donors) != 1:
        raise ValueError('Expected the stock song warp confirmation card')
    prompt_params, = prompt_donors

    save = graph.action('LakesideSongSave', 'GameSystemActor', 'EventTriggerRequestAutoSave', {})

    def arrive(age, target, sword, other_sword):
        boot = adult_arrival_event if target == ADULT else child_arrival_event
        reserve = graph.action(f'LakesideSongArrive{age}', 'GameSystemActor', 'EventReserveBancChange', {
            'IsWaitEnd': True, 'NextPosition': [0., 0., 0.], 'NextStartRot': [0., 0., 0.],
            'NextBanc': target, 'NextStartPos': START, 'IsStartOnEvent': False,
            'EventStarterName': '', 'BootEventName': boot, 'IsItemWarp': not boot, 'FadePattern': 1,
        }, save)
        equipped = graph.action(f'LakesideSongEquip{age}', 'GameDataActor', 'EventTriggerSetGameDataString64',
                                {'GameDataName': EQUIPPED_SWORD, 'Index': -1, 'Value': sword}, reserve)
        owns_sword = graph.switch(f'LakesideSongOwnsSword{age}', 'PouchSystemActor', 'EventQueryIsExistInPouch',
                                  {0: equipped, 1: reserve}, {'Actor': sword, 'Num': 1})
        return graph.switch(f'LakesideSongCarryingSword{age}', 'GameDataActor', 'EventQueryIsGameDataString64',
                            {0: owns_sword, 1: reserve},
                            {'GameDataName': EQUIPPED_SWORD, 'Index': -1, 'Value': other_sword})

    # Use the same persistent era that controls the field’s actor presence.
    age = select_era(graph, 'LakesideSongAge', arrive('Child', CHILD, KOKIRI_SWORD, MASTER_SWORD),
                     arrive('Adult', ADULT, MASTER_SWORD, KOKIRI_SWORD))
    fade = graph.action('LakesideSongFade', 'UISystemActor', 'EventEventFadeOut',
                        {'IsWaitEnd': True, 'IsNoPlayAnime': False, 'Color': 0, 'Length': 1}, age)
    lights = graph.call('LakesideSongLightOff', '', 'LightOff', following=fade)
    fade_melody = graph.action('LakesideSongFadeMelody', 'GameSystemActor', 'EventTriggerFadeOcarinaMelodyHandle',
                               {}, lights)
    # Keep the native trade and horse-race prompts. The temple songs' ability
    # check and departure cutscene are tied to their own melody results.
    warp_checks = []
    for scene, entry in (('Get_Epona', 'SubEvent_AfterWonGambleRace_OcarinaWarp'),
                         ('SubEvent_GetSwordBigGoron', 'SubEvent_TimerCheck_Warp')):
        donor, = [event.data for event in chart.events if isinstance(event.data, SubFlowSwitchEvent)
                  and (event.data.res_flowchart_name, event.data.entry_point_name) == (scene, entry)]
        warp_checks.append(donor)

    def offer(prefix, cleanup, close_replay=False):
        departure = fade_melody
        for donor in warp_checks:
            check = SubFlowSwitchEvent()
            check.res_flowchart_name, check.entry_point_name = donor.res_flowchart_name, donor.entry_point_name
            check.cases = {1303515621: make_rindex(departure), 184981848: make_rindex(cleanup)}
            departure = graph.append(prefix + 'Check' + donor.res_flowchart_name, check,
                                     donor.params.data if donor.params else None)
        answer = graph.switch(prefix + 'Answer', 'GameSystemActor', 'EventQueryTalkChoice2',
                              {0: departure, 1: cleanup})
        prompt = graph.action(prefix + 'Prompt', 'SystemTextNPC', 'EventTalk',
                              dict(prompt_params, MessageId=f'{message}:{SONG_CARD}', ChoiceDefaultNo=0,
                                   ChoiceCancelNo=1), answer)
        if close_replay:
            prompt = graph.action(prefix + 'CloseReplay', 'GameSystemActor', 'EventCloseMessageDialog',
                                  {'IsWaitEnd': True}, prompt)
        return graph.action(prefix + 'Replay', 'GameSystemActor', 'EventWaitFrameOrSkip',
                            {'IsWaitEnd': True, 'Frames': 80}, prompt)

    route.data.cases[0] = make_rindex(offer('LakesideSong', cleanup))

    # Leave the original result switches intact. Free play shares a result
    # branch with scripted play when it cleans up a cancelled prompt.
    prefix = 'LakesideScriptedSong'
    dispatch = sequence.nxt.v
    scripted_cleanup = graph.switch(prefix + 'Cleanup', 'GameSystemActor',
                                    'EventQueryIsRecommendedMelody', sequence_cleanup)
    scripted_offer = offer(prefix, scripted_cleanup, close_replay=True)
    contact = graph.switch(prefix + 'Contact', 'GameSystemActor', 'EventQueryCheckContactAreaCanCallPierre',
                           {0: scripted_offer, **dict.fromkeys(range(1, 17), dispatch)})
    sequence.nxt = make_index(graph.switch(prefix + 'Result', 'GameSystemActor', 'EventQueryMelodyTypeForNormal',
                                          {**dict.fromkeys(range(SCARECROW), dispatch), SCARECROW: contact}))
    output = io.BytesIO()
    if not flow.write(output):
        raise ValueError('The patched ocarina flow could not be serialized')
    binary = output.getvalue()
    EventFlow().read(binary)
    return binary
