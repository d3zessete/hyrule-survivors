"""Preface the Death Mountain gate guard's stock talks as young Zelda."""

from copy import deepcopy

import character_talk as talk
import outfit_state
from waystone_travel import EventGraph, select_era


ACTOR = 'Npc_Hylia_Soldier_003'
FLOW = 'Housing_KakarikoGateGreeting'
PATH = talk.flow_path(FLOW)
MESSAGE = f'{talk.message_file(FLOW)}.msbt'
ROUTES = {
    f'{ACTOR}_D_T': (ACTOR, 'Talk'),
    '3838149862_1074906282_3291007288_D_T': ('Get_StoneOfFire', f'KakarikoVillageNpc_{ACTOR}_Talk'),
    '3838149862_1295163081_3291007288_D_T': ('Get_StoneOfFire', f'KakarikoVillageLetter_{ACTOR}_Talk'),
    # The named Step01 transition called by stock Talk keeps its original entry.
    '538778178_3949112793_3291007288_D_T': ('SubEvent_MaskSalesman', f'Step01_{ACTOR}_Talk'),
    '538778178_240843480_3291007288_D_T': ('SubEvent_MaskSalesman', f'Step02_{ACTOR}_Talk'),
    'ShowItem_ZeldaLetter': (ACTOR, 'ShowItem_ZeldaLetter'),
}
LINES = {
    'en': (
        "Y-Your Highness! I was, er... inspecting the inside of my helmet.",
        "That was a salute. A very advanced one. We don't teach it to recruits.",
        "And, um... you have very pretty handwriting, Your Highness.",
    ),
    'de': (
        "I-Ihre Hoheit! Ich habe nur, äh ... meinen Helm von innen geprüft.",
        "Das war ein Gruß. Ein sehr anspruchsvoller. Den zeigen wir den Rekruten nicht.",
        "Und, äh ... Ihr habt eine sehr schöne Handschrift, Eure Hoheit.",
    ),
    'es': (
        "¡A-Alteza! Estaba, eh... inspeccionando el interior de mi casco.",
        "Eso era un saludo militar. Muy avanzado. No se lo enseñamos a los reclutas.",
        "Y, eh... tenéis una letra muy bonita, Alteza.",
    ),
    'it': (
        "A-Altezza! Stavo, ehm... ispezionando l'interno del mio elmo.",
        "Era un saluto militare. Molto avanzato. Non lo insegniamo alle reclute.",
        "E, ehm... avete una calligrafia davvero graziosa, Altezza.",
    ),
    'fr': (
        "V-Votre Altesse ! J'étais, euh... en train d'inspecter l'intérieur de mon casque.",
        "C'était un salut militaire. Très avancé. On ne l'apprend pas aux recrues.",
        "Et, euh... vous avez une très jolie écriture, Votre Altesse.",
    ),
}


def messages(language):
    from housing_localization import format_message

    labels = talk.pages_table(LINES.get(language, LINES['en']))
    return {label: format_message(MESSAGE, label, text, language) for label, text in labels.items()}


def redirect_talk(rows, path):
    for event, (stock, entry) in ROUTES.items():
        row = rows[event]
        if path == talk.SETTINGS:
            if (row['FlowchartFileName'], row['EntryPointName']) != (f'Work/Event/EventFlow/{stock}.evfc', entry):
                raise ValueError(f'Unexpected stock mountain gate event {event}')
            rows[event] = dict(row, FlowchartFileName=f'Work/Event/EventFlow/{FLOW}.evfc')
        else:
            rows[event] = dict(row, SubFlowList=sorted({*row.get('SubFlowList', ()), stock}))


def build_flow():
    from evfl import EventFlow
    from evfl.entry_point import EntryPoint
    from evfl.util import make_index

    def configure(chart):
        event = EventGraph(chart)
        cards = tuple(chart.events)
        chart.events.clear()
        chart.entry_points.clear()
        for stock, entry in ROUTES.values():
            original = event.call(entry + 'ResumeStock', stock, entry)
            hello = original
            for card in reversed(cards):
                hello = event.action(entry + card.name, talk.STARTER, talk.ACTION,
                                     deepcopy(card.data.params.data), hello)
            # The saved character choice is authoritative for the costume. Zelda's
            # static replacement head isn't the armor selected in the player's pouch.
            outfit = event.switch(entry + 'CheckZeldaMode', 'GameDataActor', 'EventQueryIsGameDataBool',
                                  {0: hello, 1: original}, {'GameDataName': outfit_state.ACTIVE, 'Index': -1})
            child = select_era(event, entry + 'CheckChild', outfit, original)
            point = EntryPoint(entry)
            point.main_event = make_index(child)
            chart.entry_points.append(point)

    binary = talk.flowchart(FLOW, talk.message_file(FLOW), tuple(talk.pages_table(LINES['en'])), configure=configure)
    EventFlow().read(binary)
    return binary
