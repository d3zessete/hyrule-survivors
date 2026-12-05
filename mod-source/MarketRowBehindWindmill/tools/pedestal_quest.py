"""Saved secrets, pedestal routes, and fixed Farore’s Wind destinations."""
import carpenter_flags as flags
import character_dialogue as dialogue

CHILD = 'Sequence_IsChildhood'
FARORE = 'IsGet.Item_FaroreWind'
SECRETS = {'kakariko': 'MarketRowWindmill_ForestPedestalKnown',
           'lake': 'LakeHyliaHousing_SpiritPedestalKnown'}
CLUES = {
    'kakariko': {
        'PedestalIntro': ("Thanks for saving me from the\nGerudo women. The forest seal did\n"
                          "nothing until I learned its secret."),
        'PedestalPassage': (b"Knowing the secret lets you pass.\nTake this secret with you\nfor "
                            + dialogue.colored_text('all time', 3) + b"."),
        'PedestalSecret': (b"Think of rustling leaves on the seal.\nIt'll take you to a "
                           + dialogue.colored_text('spooky house', 3) + b"\nin the middle of the forest."),
        'PedestalTiming': (b"It seems like you've already been\nthere. Why go there again? Maybe\n"
                           + dialogue.colored_text('now', 3) + b" is not the right time for that?"),
    },
    'lake': {
        'PedestalIntro': ("I owe you one for getting me out\nof that Gerudo cell. The spirit seal\n"
                          "sat idle until I cracked its secret."),
        'PedestalPassage': (b"That's what opens the way through.\nKeep this secret for "
                            + dialogue.colored_text('all time', 3) + b"."),
        'PedestalSecret': "On the spirit seal, breathe out fast\nthree times. It'll take you to the\nGerudo horseback archery grounds.",
    },
}

GERUDO = 'GerudoFortress_Adult'
GERUDO_START = 'LakeHyliaHousing_SpiritPedestalArrival'
GERUDO_CHILD_START = 'HousingEncounter_GerudoArcheryArrival'
GERUDO_GO = 'LakeHyliaHousing_SpiritPedestal'
GERUDO_ARRIVE = 'LakeHyliaHousing_SpiritPedestalArrive'
ADULT_VALLEY = 'GerudoValley_Adult'
GERUDO_RESCUE_ROAD = 'LakeHyliaHousing_GerudoRescueRoad'
CHILD_VALLEY = 'GerudoValley_Child'
CHILD_VALLEY_START = 'GerudoValley_FromGerudoFortress'
CHILD_VALLEY_GO = 'MarketRowWindmill_ChildValleyExit'
CHILD_VALLEY_ARRIVE = 'MarketRowWindmill_ChildValleyArrive'
CHILD_FORTRESS_START = 'GerudoFortress_FromGerudoValley'
CHILD_FORTRESS_GO = 'MarketRowWindmill_ChildFortressEntrance'
CHILD_FORTRESS_ARRIVE = 'MarketRowWindmill_ChildFortressArrive'
SPIRIT_PAD = 'Obj_DesertColossus_WarpPoint_A_01'
SPIRIT_PAD_DONOR = 4947927808708721576
WELL = 'BottomOfTheWell'
WELL_START = 'MarketRowWindmill_FaroreWellArrival'
WELL_CHILD_START = 'EntrancePos'
WELL_BASEMENT_ROOM = 9
SHADOW = 'ShadowTemple'
SHADOW_START = 'MarketRowWindmill_FaroreShadowArrival'
SPIRIT = 'SpiritTemple'
SPIRIT_START = 'MarketRowWindmill_FaroreSpiritArrival'
DEKU = 'InsideTheDekuTree'
DEKU_START = 'MarketRowWindmill_FaroreDekuArrival'
DEKU_BOSS_DOOR_START = 'HousingEncounter_DekuBossDoorArrival'
DEKU_BOSS_DOOR_ARRIVE = 'HousingEncounter_DekuBossDoorArrive'
DEKU_BOSS_DOOR_ROOM = 9
FIRE = 'FireTemple'
FIRE_START = 'MarketRowWindmill_FaroreFireArrival'
FIRE_FLAG = 'MarketRowWindmill_FaroreFireUnlocked'
FIRE_ROOM = 5
FIRE_UPPER_ROOM = 8
SPELLS = {
    'Well': (WELL, WELL_START, flags.FARORE_WELL, 4, 'Bottom of the Well'),
    'Shadow': (SHADOW, SHADOW_START, 'MarketRowWindmill_FaroreShadowUnlocked', 5, 'Shadow Temple'),
    'Spirit': (SPIRIT, SPIRIT_START, 'MarketRowWindmill_FaroreSpiritUnlocked', 6, 'Spirit Temple'),
    'Deku': (DEKU, DEKU_START, 'MarketRowWindmill_FaroreDekuUnlocked', 7, 'Inside the Deku Tree'),
    'Fire': (FIRE, FIRE_START, FIRE_FLAG, 11, 'Fire Temple'),
}
ROOMS = {WELL_START: WELL_BASEMENT_ROOM, SHADOW_START: 14, SPIRIT_START: 13, FIRE_START: FIRE_ROOM}
NEW_WAYPOINT = 'New Waypoint'
KAKARIKO_ALTERNATIVE = 'Sequence_IsAlternative_KakarikoAdult'
LIGHT_RETURN = 'TempleOfTime'
LIGHT_RETURN_PADS = ('Shadow', 'Spirit')
ADULT_RETURN_PADS = (*LIGHT_RETURN_PADS, 'Deku', 'Well')
RETURN_SITES = {
    'Kakariko': ('KakarikoVillage_Child', 'KakarikoVillage_Adult', 'KakarikoVillage_Adult_Alternative'),
    'Lake': ('HyruleField_Child', 'HyruleField_Adult'),
    LIGHT_RETURN: ('Market_Child', 'Market_Adult'),
}
RETURN_ARRIVALS = {
    'Kakariko': ([-49.43, 96.78, 46.6], [0., -1.13, 0.]),
    'Lake': ([-87.62, 138.82, 391.66], [0., -1.23, 0.]),
}
RETURN_MODELS = {
    'Kakariko': ('Graveyard_Adult', 'Obj_Graveyard_WarpPoint_A_01', 5876409080749639739),
    'Lake': ('HyruleField_Adult', 'Obj_LakeHrl_WarpPoint_A_01', 17850999026065271209),
    LIGHT_RETURN: ('Market_Child', 'Obj_TimeTemple_WarpPoint_A_01', 15388247093283360095),
}
RETURN_PADS = {
    'Shadow': ('Kakariko', [-230.50, 47.80, -45.90]),
    'Spirit': ('Lake', [19.60, 129.17, -51.18]),
    'Deku': ('Lake', [-29.85, 119.91, 10.93]),
    'Fire': (LIGHT_RETURN, [35.75, 194.03, -13.65]),
}
RETURN_PAD_ROOMS = {'Shadow': 20, 'Spirit': 7, 'Deku': 3, 'Fire': FIRE_UPPER_ROOM}
PEDESTAL_GATES = tuple((flag, None) for flag in SECRETS.values()) + tuple(
    (spell[2], age) for key, spell in SPELLS.items()
    for age in (('adult', 'child') if key in LIGHT_RETURN_PADS else
                ('adult',) if key in ADULT_RETURN_PADS else (None,)))
TEST_START = 'MarketRowWindmill_UpperSquareStart'
DISPLAY_START = 'MarketRowWindmill_WindmillPedestalStart'
TEST_ARRIVE = 'MarketRowWindmill_UpperSquareArrive'
TEST_PADS = {'Reset': ('MarketRowWindmill_ResetPad', 'Lake')}


def return_names(site):
    name = f'MarketRowWindmill_Return{site}'
    return name + 'Start', name + 'Go', name + 'Arrive'


def chest_parts(key):
    return (f'MarketRowWindmill_Farore{key}Chest', f'MarketRowWindmill_Farore{key}Reward', SPELLS[key][2])


def reward_messages():
    return {f'{chest_parts(key)[1]}_{label}': text for key, (_, _, _, _, title) in SPELLS.items()
            for label, text in {
                'Name': NEW_WAYPOINT,
                'Caption': f"Farore's Wind can now take you to {title}.",
                'GetMessage': dialogue.colored_text(NEW_WAYPOINT, 3) + b' added to Farore\'s Wind!',
                'GetCaption': title,
            }.items()}


def presence(flag, *, negated=False):
    return {'FlagName': flag, 'IsCheckLazy': False, 'IsNegation': negated}
