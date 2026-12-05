"""Optional comic conversations on the six Temple of Light floors."""
from dataclasses import dataclass
from functools import partial
import math
from pathlib import Path

import character_talk as talk
import pond_round
import waystone_travel as travel


FIELD = 'Banc/HyruleField/HyruleField_Child_Static.bcett.byml.zs'
SCARECROW_IDLE = 'Act_Scarecrow_Wait'


@dataclass(frozen=True)
class Guest:
    name: str
    native: str
    source_scene: str
    source_hash: int
    english: tuple[str, str, str]
    german: tuple[str, str, str]
    idle: str = 'Act_Normal_Wait'
    adult_english: tuple[str, str, str] | None = None
    adult_german: tuple[str, str, str] | None = None
    portrait_comment: tuple[str, str] | None = None

    @property
    def actor(self):
        return 'LightTemple_Guest' + self.name


GUESTS = (
    Guest('Bonooru', 'Npc_Bonooru', FIELD, 1125074059967473719,
          ("I'm just here for the vibe.", "Nice threads.",
           "Thanks. I grew it myself."),
          ("Ich bin nur wegen der Stimmung hier.", "Schicke Klamotten.",
           "Danke. Selbst angebaut."),
          idle=SCARECROW_IDLE),
    Guest('Talon', 'Npc_Hylia_Talon_Child', FIELD, 13992935491369868918,
          ("You ought to marry Malon someday.\nSomeone has to get up early\nwith her.",
           "And you?", "I'll be there in spirit.\nWith my eyes closed."),
          ("Du solltest Malon mal heiraten.\nEiner muss ja mit ihr morgens\nfrüh aufstehen.",
           "Und du?", "Ich bin im Geiste dabei.\nMit geschlossenen Augen."),
          adult_english=("You should've married Malon!\nI even practiced walking her\ndown the aisle.",
                         "How'd it go?", "Ingo caught me halfway and\nmade me finish the milking."),
          adult_german=("Du hättest Malon heiraten sollen!\nIch hab schon geübt, wie ich sie\nzum Altar führe.",
                        "Und, wie lief's?", "Basil hat mich auf halbem Weg\nerwischt. Ich musste melken.")),
    Guest('Ingo', 'Npc_Hylia_Ingo_001_Adult', 'Banc/HyruleField/HyruleField_Adult_Static.bcett.byml.zs',
          5686909296024784791,
          ("Talon says the cows like music.\nI say they'd like it better if\nsomebody milked them.",
           "Play a song?", "Fine. Hold a bucket in your\nother hand."),
          ("Talon sagt, Kühe mögen Musik.\nIch sage, sie würden lieber\ngemolken werden.",
           "Ein Lied spielen?", "Gut. Halt mit der anderen Hand\nden Eimer."),
          adult_english=("I knew it was you before Talon did.\nEpona never complained about\nanyone else's footwork.",
                         "She complained?", "That's what I call stepping\non my boots twice."),
          adult_german=("Ich hab dich vor Talon erkannt.\nBei keinem anderen hat Epona\nsich über die Fußarbeit beschwert.",
                        "Beschwert?", "Zweimal auf meinen Stiefel.\nDas war deutlich."),
          portrait_comment=("A magnificent painting, isn't it?\nI must've made quite an impression\nto end up in your gallery.",
                            "Ein prächtiges Gemälde, nicht wahr?\nIch muss dich schwer beeindruckt\nhaben, um hier zu hängen.")),
    Guest('Malon', 'Npc_Hylia_Malon_Child', FIELD, 16230097737274633186,
          ("I taught Epona to come when I sing.\nPapa only comes when I yell\n'Dinner!'",
           "Sing for dinner?", "Tried it. The horse got there first."),
          ("Epona kommt, wenn ich singe.\nPapa kommt nur, wenn ich\n»Essen!« rufe.",
           "Sing fürs Essen?", "Hab ich versucht. Das Pferd\nwar zuerst da."),
          adult_english=("Are you the uncle of Fairy Boy,\nFairy Man?", "How come?",
                         "Epona likes his singing.\nDo you know the same song?"),
          adult_german=("Bist du der Onkel vom Feenkind,\nFeenmann?", "Wieso fragst du?",
                        "Epona hört ihm gern beim Singen zu.\nKennst du dasselbe Lied?")),
    Guest('MalonAdult', 'Npc_Hylia_Malon_Adult', 'Banc/HyruleField/HyruleField_Adult_Static.bcett.byml.zs',
          14412290844336489598,
          ("Fairy Boy! How have you been?\nAsking for a friend.\nA friend with a mane.",
           "Is it Epona?", "She was hoping you'd sing for her."),
          ("Feenkind! Wie geht’s dir so?\nIch frage für eine Freundin.\nEine Freundin mit einer Mähne.",
           "Ist es Epona?", "Sie hofft, du singst ihr was vor."),
          adult_english=("Fairy Boy? You got taller!\nTry singing to Epona again.",
                         "My voice?", "She'll come running if it cracks.\nShe thinks that's an emergency."),
          adult_german=("Feenkind? Du bist gewachsen!\nSing Epona noch mal was vor.",
                        "Meine Stimme?", "Wenn sie kippt, kommt sie gerannt.\nSie hält das für einen Notfall.")),
    Guest('Dampe', 'Npc_Hylia_Dampe_001', 'Banc/Graveyard/Graveyard_Child_Static.bcett.byml.zs',
          12178544538281952965,
          ("You came down through a hole?\nI usually charge for those.",
           "Temple's tab.", "Fine. Who do I talk to about\nthe ceiling?"),
          ("Du bist durch ein Loch gefallen?\nFür so was nehme ich Geld.",
           "Der Tempel zahlt.", "Na gut. Wer ist für die Decke\nzuständig?")),
    Guest('MaskShopkeeper', 'Npc_Hylia_023_Shop_Child', 'Banc/Market/Market_Child_Static.bcett.byml.zs',
          7999639835085697318,
          ("I met a kid in the forest.\nHe asked me for a mask.",
           "To hide?", "His loneliness, maybe."),
          ("Ich traf ein Kind im Wald.\nEs bat mich um eine Maske.",
           "Zum Verstecken?", "Seine Einsamkeit vielleicht.")),
    Guest('Pierre', 'Npc_Pierre', FIELD, 8913377100760149895,
          ("I really dig the music.", "Watch for rocks.", "Then I'll have a rock band."),
          ("Die Musik geht mir in die Wurzeln.", "Achtung, Steine!",
           "Dann gründe ich eine Rockband."),
          idle=SCARECROW_IDLE),
    Guest('RunningMan', 'Npc_Hylia_RunningMan_Child', FIELD, 11288815573724425940,
          ("I've been warming up for a race\nback to the entrance. Which way\nare the stairs?",
           "Race you upstairs.", "You're on. I'll give you a head start.\nYou'll need it."),
          ("Ich laufe mich schon warm für\ndas Rennen zurück zum Eingang.\nWo geht's zur Treppe?",
           "Wer zuerst oben?", "Abgemacht. Ich gebe dir Vorsprung.\nDu wirst ihn brauchen.")),
)
ACTORS = tuple(guest.actor for guest in GUESTS)

# Malon's stock nickname for Link is Feenkind, niño del bosque, garçon de la
# forêt, or ragazzino della foresta. The adult nickname plays off that wording.
MALON_TRANSLATIONS = {
    'Malon': {
        'es': (("Le enseñé a Epona a venir cuando\ncanto. Papá solo viene cuando\ngrito: «¡A cenar!»",
                "¿Cantar para cenar?", "Lo intenté. La yegua llegó primero."),
               ("¿Eres el tío del niño del bosque,\nseñor del bosque?", "¿Por qué preguntas?",
                "A Epona le gusta oírlo cantar.\n¿Tú sabes la misma canción?")),
        'fr': (("J’ai appris à Épona à venir quand\nje chante. Papa ne vient que si\nje crie « À table ! »",
                "En chantant ?", "J’ai essayé. Épona est arrivée\nla première."),
               ("Tu es l’oncle du garçon de la forêt,\nmonsieur de la forêt ?", "Comment ça ?",
                "Épona aime l’entendre chanter.\nTu connais la même chanson ?")),
        'it': (("Ho insegnato a Epona a venire\nquando canto. Papà viene solo\nse grido «A tavola!»",
                "Cantare per cena?", "Ci ho provato. Epona è arrivata\nper prima."),
               ("Sei lo zio del ragazzino della\nforesta, signore della foresta?", "Perché lo chiedi?",
                "A Epona piace sentirlo cantare.\nConosci la stessa canzone?")),
    },
    'MalonAdult': {
        'es': (("¡Niño del bosque! ¿Cómo te va?\nLo pregunta una amiga.\nUna amiga con crin.",
                "¿Es Epona?", "Tenía ganas de oírte cantar."),
               ("¿Niño del bosque? ¡Has crecido!\nPrueba a cantarle a Epona otra vez.",
                "¿Con mi voz?", "Si te sale un gallo, vendrá corriendo.\nSe creerá que estás en apuros.")),
        'fr': (("M. Le garçon de la forêt !\nTu vas bien ? Une amie demande.\nUne amie qui a une crinière.",
                "C’est Épona ?", "Elle espérait que tu lui chantes\nquelque chose."),
               ("Le garçon de la forêt ? Tu as grandi !\nEssaie de chanter encore pour Épona.",
                "Ma voix ?", "Si ta voix déraille, elle accourra.\nElle croira que tu appelles à l’aide.")),
        'it': (("Ragazzino della foresta! Come stai?\nLo chiedo per un’amica.\nUn’amica con la criniera.",
                "È forse Epona?", "Sperava che le cantassi qualcosa."),
               ("Ragazzino della foresta? Sei cresciuto!\nProva a cantare ancora per Epona.",
                "La mia voce?", "Se ti si spezza la voce, accorrerà.\nPenserà che tu sia in pericolo.")),
    },
}


def messages(language):
    result = {}
    for guest in GUESTS:
        child, adult = (guest.german, guest.adult_german) if language == 'de' else (guest.english, guest.adult_english)
        child, adult = MALON_TRANSLATIONS.get(guest.name, {}).get(language, (child, adult))
        cards = dict(zip(('Setup', '0001', 'Punchline'), child, strict=True))
        if adult is not None:
            cards.update(zip(('AdultSetup', '0002', 'AdultPunchline'), adult, strict=True))
        if guest.portrait_comment:
            english, german = guest.portrait_comment
            cards['Portrait'] = german if language == 'de' else english
        result[guest.actor] = cards
    return result


def configure(chart, guest):
    from evfl.util import make_index

    dialogue = chart.events
    portrait = None
    if guest.portrait_comment:
        portrait, *dialogue = dialogue
    setup, punchline, *adult = dialogue
    talk.name_dialogue(chart, guest.native)
    event = travel.EventGraph(chart)
    pond_round.choice(setup, event, {0: punchline}, labels=(1,))
    entry = setup
    if adult:
        adult_setup, adult_punchline = adult
        pond_round.choice(adult_setup, event, {0: adult_punchline}, labels=(2,), name='AdultAnswer')
        punchline.data.nxt = make_index(None)
        entry = travel.select_era(event, 'LinkAge', setup, adult_setup)
    if portrait is not None:
        portrait.data.nxt = make_index(entry)
        entry = portrait
    chart.entry_points[0].main_event = make_index(entry)


def compile_assets(destination):
    for guest in GUESTS:
        actor = guest.actor
        cards = ('Setup', 'Punchline')
        if guest.adult_english:
            cards += ('AdultSetup', 'AdultPunchline')
        if guest.portrait_comment:
            cards = ('Portrait',) + cards
        talk.compile_assets(actor, destination, talk.message_file(actor), cards,
                            configure=partial(configure, guest=guest),
                            interaction=talk.interaction_graph(actor, actor, command=guest.idle))


def prepare(config, maps, tables, resource, raw, api):
    from lake_talk import make_speaker
    from light_temple import AREAS

    stock = {scene: {actor['Hash']: actor['Gyaml'] for actor in api.byml.loads(raw(scene))['Actors']}
             for scene in sorted({guest.source_scene for guest in GUESTS})}
    for guest in GUESTS:
        actor = guest.actor
        if stock[guest.source_scene].get(guest.source_hash) != guest.native:
            raise ValueError(f'Unexpected stock speaker for {actor}')
        paths = (talk.flow_path(actor), f'AI/{actor}.root.ainb')
        compiled = {path: (talk.ASSETS / Path(path).name).read_bytes() for path in paths}
        radius_scale = .8 if config[guest.name]['area'] == AREAS[0] else 1.
        maps.update(make_speaker(actor, guest.native, None, guest.idle, compiled, tables,
                                 resource, raw, api, front_talk=True, keep_equipment=guest.name == 'Dampe',
                                 talk_radius_scale=radius_scale))


def place_guest(static, area, guest, config, models, used, srts, api):
    from lake_details import place

    settings = config[guest.name]
    x, y, z = settings['position']
    actor = guest.actor
    rotation = [0., math.radians(settings['yaw_degrees']), 0.]
    scale = [1.] * 3
    position = api.static_props.fit(models[actor], [x, z], y, rotation, scale, api)
    placement = place(static, actor, f'{area}/{actor}', position, rotation, scale, used, srts, api)
    return dict(placement, actor=actor, source_actor=guest.native, source_scene=guest.source_scene,
                source_hash=guest.source_hash, collision_shape=None, idle=guest.idle,
                event=talk.event_name(actor), message_file=talk.message_file(actor) + '.msbt')
