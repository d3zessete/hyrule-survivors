"""Native Threads of Time entries for the carpenter projects."""
from dataclasses import dataclass

import carpenter_flags as flags
import character_dialogue as dialogue
import pedestal_quest as pedestal

SAVE_STEP_DONOR = 'MiniGame_Fishing'
SAVE_EXPR_DONOR = 'SageOfShadow'
NOT_STARTED, READY, COMPLETE = 'NotReady', 'Ready', 'Complete'
START = 'Step01'
PRICE = 500
WALLET = 'PlayerStatus.CurrentRupee'
LAKE_BANC = 'HyruleField_Adult'
LAKE_START = 'LakeHyliaHousing_CarpenterBuildStart'
LAKE_LANDING = (-81., 133.65, 423.)

REGISTRY = 'RSDB/Challenge.Product.111.rstbl.byml.zs'
BOOTUP = 'Pack/Bootup.Nin_Ounce_NVN2.pack.zs'
MENU = 'Game/UI/ChallengeMenu/ChallengeMenuTable/ChallengeMenuTable.game__ui__ChallengeMenuTable.bgyml'
MENU_PARSE_HEADROOM = 64 * 1024
PROGRESS_DONOR = 'Logic/ForestTemple_Level_Room_02_Prefab_c570.logic.module.ainb'
FLAG_DONOR = 'Logic/GerudoFortress_Common_c105.logic.module.ainb'
UPGRADE_SITES = {'kakariko': ('Well', 'Shadow'), 'lake': ('Spirit', 'Deku')}
OBJECTIVE_COLOR = 0


@dataclass(frozen=True)
class Stage:
    step: str
    objective: str
    description: str
    requirements: tuple[str, ...]
    emphasis: str
    require_all: bool = True
    notify: bool = False


@dataclass(frozen=True)
class Mission:
    name: str
    title: str
    slot_x: float
    stages: tuple[Stage, ...]
    completion: str
    carpenter: str

    @property
    def step_flag(self):
        return f'Step_{self.name}'

    @property
    def completion_expression(self):
        return f'{self.name}_IsCompleted_Exp'

    @property
    def message_path(self):
        return f'ChallengeMsg/Info_{self.name}.msbt'

    @property
    def step_values(self):
        return (NOT_STARTED, READY, *(stage.step for stage in self.stages), COMPLETE)

    def gate(self, stage):
        if len(stage.requirements) == 1:
            return stage.requirements[0]
        return f'{self.name}_{stage.step}_Exp'

    def messages(self):
        messages = {'Name': self.title, COMPLETE: self.completion}
        name = self.carpenter.encode('utf-8')
        colored_name = dialogue.colored_text(self.carpenter, OBJECTIVE_COLOR)
        for stage in self.stages:
            phrase = stage.emphasis.encode('utf-8')
            colored = dialogue.colored_text(stage.emphasis, OBJECTIVE_COLOR)
            description = stage.description.encode('utf-8').replace(phrase, colored)
            messages[stage.step] = description.replace(name, colored_name)
            messages[f'{stage.step}_NextAction'] = stage.objective.encode('utf-8').replace(phrase, colored)
        return messages


def counted_stages(site, waypoints, find, find_text, hand_in, hand_in_text):
    upgrades = tuple(pedestal.SPELLS[key][2] for key in waypoints)
    builds = tuple(flags.LOADED[letter] for letter in flags.SITES[site])
    return (
        Stage(START, find, f'{find_text}\nUpgrades found: 0/2', upgrades, 'two upgrades', require_all=False),
        Stage('Step02', find, f'{find_text}\nUpgrades found: 1/2', upgrades, 'two upgrades', notify=True),
        Stage('Step03', hand_in, f'{hand_in_text}\nFinished builds: 0/2', builds, 'two blueprints', require_all=False),
        Stage('Step04', hand_in, f'{hand_in_text}\nFinished builds: 1/2', builds, 'two blueprints', notify=True),
    )


MISSIONS = {
    # Keep the former combined quest's saved identity for the Hillside quest.
    'kakariko': Mission(
        'MarketRowWindmill_CarpenterMission', 'Hylian Hillside Homes', -.095,
        (*counted_stages(
            'kakariko', UPGRADE_SITES['kakariko'],
            'Find two upgrades deep in the forest.',
            'Saburo, the carpenter in Kakariko, shared the\nsecret of the village square’s travel point. Use it\nto find two upgrades deep in the forest.',
            'Hand in two blueprints.',
            'Follow your new Farore’s Wind waypoints, then\nbring two blueprints to Saburo, the carpenter\nin Kakariko.',
         ),
         Stage('Step05', 'Find the final blueprint.',
               'Saburo, the carpenter in Kakariko, can help you\ndiscover and build the final blueprint.',
               (flags.DRAIN_FLOWING,), 'final blueprint', notify=True)),
        'The Hillside Homes and walkways are finished.\nWater flows through Kakariko again.',
        carpenter='Saburo',
    ),
    'lake': Mission(
        'LakeHyliaHousing_CarpenterMission', 'Hylian Lakeside Homes', .095,
        counted_stages(
            'lake', UPGRADE_SITES['lake'],
            'Find two upgrades in the Gerudo lands.',
            'Jiro, the carpenter at Lake Hylia, shared the\nsecret of the lake’s travel point. Use it to find\ntwo upgrades in the Gerudo lands.',
            'Bring back two blueprints.',
            'Search your new Farore’s Wind waypoints for\ntwo blueprints. Take them to Jiro, the carpenter\nat Lake Hylia.',
        ),
        'Morning Light and Evening Light Housing are both ready\nfor people to move in.',
        carpenter='Jiro',
    ),
}


def row_id(name):
    return f'Work/Challenge/{name}.game__challenge__Challenge.gyml'


def progress_params(journal, step):
    return {'ChallengeName': journal.name, 'StepName': step,
            'IsIgnoreChallengeProgressUI': True, 'IsIgnoreCompletedChallenge': False}


def add_progress_logic(graph, romfs, site, *, upgrades_only=False):
    """Use native quest transitions to display the milestone popups."""
    from ainb import AINB
    from fortress_visit import add_node, bind_bool, bool_gate

    def read(path):
        return AINB.from_binary((romfs / path).read_bytes()).as_dict()['Nodes']

    native = read(PROGRESS_DONOR)
    stage_check = next(node for node in native if node['Name'] == 'HoldChallengeCurrentStepCheckOrder')
    transition = next(node for node in native if node['Name'] == 'TriggerChallengeSetStep')
    condition_nodes = {node['Name']: node for node in read(FLAG_DONOR)}
    both = next(node for node in native if node['Name'] == 'OperateAND')
    journal = MISSIONS[site]
    for stage, target in zip(journal.stages, journal.step_values[3:], strict=True):
        if not stage.notify or (upgrades_only and stage.step != 'Step02'):
            continue
        current = add_node(graph, stage_check)
        for slot, value in zip(current['Parameters']['Inputs']['String'], (row_id(journal.name), stage.step), strict=True):
            slot['Default Value'] = value
        check = 'HoldGameDataGetBoolSimple' if len(stage.requirements) == 1 else 'HoldGameDataGetBoolExpSimple'
        ready = add_node(graph, condition_nodes[check])
        inputs = ready['Parameters']['Inputs']
        inputs['String'][0]['Default Value'] = journal.gate(stage)
        if 'Int' in inputs:
            inputs['Int'][0]['Default Value'] = -1
        equal = 2
        current['Parameters']['Outputs']['Bool'][equal]['Is Output'] = True
        gate = bool_gate(graph, both, (current['Node Index'], equal), (ready['Node Index'], 0))
        progress = add_node(graph, transition)
        for slot, value in zip(progress['Parameters']['Inputs']['String'], (row_id(journal.name), target), strict=True):
            slot['Default Value'] = value
        bind_bool(progress, 'IsDrive', gate)


def package(resource, raw, api, *, bootup_updates=None):
    stock_registry = raw(REGISTRY)
    registry = api.byml.loads(stock_registry)
    donor, = [row for row in registry if row['__RowId'] == row_id('SubEvent_GetMelodySun')]
    ready, active = donor['Steps']
    for journal in MISSIONS.values():
        steps = [dict(active, Name=stage.step, ForceProgressGameData='' if stage.notify else journal.gate(stage))
                 for stage in journal.stages]
        registry.append(dict(donor, __RowId=row_id(journal.name), Steps=[ready, *steps]))
    registry.sort(key=lambda row: row['__RowId'])

    stock_pack = raw(BOOTUP)
    archive = api.zstool.Sarc(stock_pack)
    files = {name: archive.read(name) for name in archive.names()}
    for path, binary in (bootup_updates or {}).items():
        overhead = max(resource.get(path) - len(files.get(path, b'')), 8192)
        files[path] = binary
        resource.need(path, len(binary) + overhead)
    stock_menu = files[MENU]
    menu = api.byml.loads(stock_menu)
    slots = menu['ChallengeMenuParamArray']
    side_quest, = [slot for slot in slots if slot['ChallengeShort'] == 'SubEvent_GetStormSong']
    for journal in MISSIONS.values():
        slots.append(dict(side_quest, ChallengeShort=journal.name, ActorPos={'X': journal.slot_x, 'Y': -.395}))
    files[MENU] = api.byml.dumps(menu)
    # Longshot rc.5 booted and showed the new entry with this extra parse space.
    menu_overhead = max(resource.get(MENU) - len(stock_menu), 8192)
    resource.need(MENU, len(files[MENU]) + menu_overhead + MENU_PARSE_HEADROOM)
    # Bootup's members use eight-byte alignment. Treating coincidental larger
    # offsets as alignment adds enough padding to outgrow the stock allocation.
    bootup = api.zsmod.sarc_pack(files, like=stock_pack, member_alignment_cap=8, deduplicate_members=True)
    output = {REGISTRY: api.byml.dumps(registry), BOOTUP: bootup}
    for path, stock in ((REGISTRY, stock_registry), (BOOTUP, stock_pack)):
        resource.need(path, max(resource.get(path) - len(stock), 65536) + len(output[path]))
    return output
