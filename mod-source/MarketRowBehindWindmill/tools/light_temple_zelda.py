"""Place Zelda's temple guides and the garden's seal magic."""
from functools import partial
import math
from pathlib import Path

import character_talk as talk
import light_temple_finale as finale
import waystone_travel as travel


CHILD = 'LightTemple_ZeldaChild'
ADULT = 'LightTemple_ZeldaAdult'
ACTORS = (CHILD, ADULT)
FINAL_BATTLEFIELD = 'Banc/GanonCastle/FinalBattleField_Static.bcett.byml.zs'
DONORS = {
    CHILD: ('Npc_Hylia_Zelda_Child', 'Banc/HyruleCastle/HyruleCastle_Static.bcett.byml.zs', 13027585550451396507),
    ADULT: (finale.ZELDA_SOURCE, FINAL_BATTLEFIELD, 13583410613592314525),
}
SHAPES = {CHILD: 'Npc_Kokiri_WC_cct_Standing', ADULT: 'Npc_Hylia_WU_Zelda_Adult_cct_Standing'}
MAGIC_SOURCE_HASH = 18414257531123946238
IDLE = 'Act_Normal_Wait'
CARDS = {
    CHILD: ('ChildLink', 'ChildClue', 'AdultLink', 'AdultClue'),
    ADULT: ('ChildLink', 'ChildShadow', 'ChildHelp', 'AdultLink', 'AdultShadow', 'AdultHelp'),
}
TEXT = {
    'en': (
        ("Link! When we get out, let's\ncatch a frog in the castle moat.\nJust think how high it'll jump!",
         "On each floor below, catch one\nlie as a kid and one when you're\ngrown up. I know you can do it!",
         "Link? Oh! You got so tall.\nDo you still get scared sometimes?\nI do. Please come back safe.",
         "On each floor below, catch one\nlie as a grown-up and one as\na child. I'll be cheering for you."),
        ("I remember you in the courtyard,\nLink. I have carried the courage\nyou gave me ever since.",
         "There is a shadow here that wants\nyou to doubt your own heart.\nBreak its hold, and the way opens.",
         "Call on Sage's Help through\nNayru's Love. A friend will hold\na switch while you go ahead.",
         "The years gave us so few moments,\nLink. Yet I would know your heart\nin any age.",
         "I can only reach you as an echo.\nBreak the dark presence's hold,\nand the way forward will open.",
         "When two switches must be held,\ncall on Sage's Help. A friend\nwill stand where you cast it."),
    ),
    'de': (
        ("Link! Wenn wir hier raus sind,\nfangen wir am Schloss einen Frosch.\nStell dir vor, wie hoch der springt!",
         "Entlarve auf jeder Etage unten\neine Lüge als Kind und eine als\nErwachsener. Du schaffst das!",
         "Link? Oh! Bist du groß geworden!\nHast du manchmal noch Angst?\nIch schon. Komm heil zurück.",
         "Entlarve auf jeder Etage unten\neine Lüge als Großer und eine als\nKind. Ich drück dir die Daumen."),
        ("Ich erinnere mich an dich im Hof,\nLink. Den Mut, den du mir gabst,\ntrage ich seither in mir.",
         "Ein Schatten will dich an dir\nzweifeln lassen. Brich seine Macht\nüber dich. Dann öffnet sich der Weg.",
         "Wähle in Nayrus Umarmung den\nRuf der Weisen. Ein Freund hält\nden Schalter für dich gedrückt.",
         "Die Jahre schenkten uns so wenig\nZeit, Link. Dein Herz würde ich\nin jedem Zeitalter erkennen.",
         "Nur als Echo erreiche ich dich.\nBrich die Macht der Dunkelheit\nüber dich, dann öffnet sich der Weg.",
         "Musst du zwei Schalter halten,\nnutze den Ruf der Weisen. Ein Freund\nbleibt dort, wo du ihn rufst."),
    ),
    'fr': (
        ("Link ! Quand on sortira d’ici,\nattrapons une grenouille aux douves.\nImagine comme elle sautera haut !",
         "À chaque étage plus bas, démasque\nun mensonge enfant et un autre\nadulte. Je sais que tu y arriveras !",
         "Link ? Oh, comme tu as grandi !\nEst-ce que tu as encore peur ?\nMoi, oui. Reviens sain et sauf.",
         "À chaque étage plus bas, démasque\nun mensonge adulte et un autre\nenfant. Je penserai à toi."),
        ("Je me souviens de toi dans la cour,\nLink. Le courage que tu m’as donné\nm’accompagne depuis ce jour.",
         "Une ombre veut te faire douter\nde toi. Brise son emprise,\net la voie s’ouvrira.",
         "Dans l’amour de Nayru, choisis\nAppeler le sage. Un ami tiendra\nun interrupteur pour toi.",
         "Le temps nous a si peu réunis, Link.\nPourtant je reconnaîtrais ton cœur\nà n’importe quelle époque.",
         "Seul mon écho peut te parvenir.\nBrise l’emprise de cette présence\nobscure, et la voie s’ouvrira.",
         "Pour tenir deux interrupteurs,\nchoisis Appeler le sage. Un ami\nrestera là où tu l’appelles."),
    ),
    'es': (
        ("¡Link! Cuando salgamos de aquí,\natrapemos una rana en el foso.\n¡Imagina qué salto dará!",
         "En cada piso de abajo, descubre\nuna mentira de niño y otra de\nmayor. ¡Sé que puedes hacerlo!",
         "¿Link? ¡Cuánto has crecido!\n¿Todavía pasas miedo a veces?\nYo sí. Por favor, vuelve a salvo.",
         "En cada piso de abajo, descubre\nuna mentira de mayor y otra de\nniño. Estaré animándote."),
        ("Te recuerdo en el patio, Link.\nDesde entonces llevo conmigo\nel valor que me diste.",
         "Una sombra quiere que dudes\nde ti. Rompe el dominio que ejerce\nsobre ti y se abrirá el camino.",
         "En el amor de Nayru, elige\nLlamar al sabio. Un amigo mantendrá\npulsado un interruptor por ti.",
         "Los años nos dieron tan poco\ntiempo, Link. Reconocería tu\ncorazón en cualquier época.",
         "Solo mi eco puede llegar a ti.\nLíbrate del poder de esa presencia\noscura y se abrirá el camino.",
         "Para mantener dos interruptores,\nelige Llamar al sabio. Un amigo\nse quedará donde lo llames."),
    ),
    'it': (
        ("Link! Quando usciremo di qui,\nprendiamo una rana nel fossato.\nImmagina che salto farà!",
         "A ogni piano più in basso, scopri\nuna bugia da bambino e una da\ngrande. So che puoi farcela!",
         "Link? Oh, come sei cresciuto!\nHai ancora paura, a volte?\nIo sì. Torna sano e salvo.",
         "A ogni piano più in basso, scopri\nuna bugia da grande e una da\nbambino. Farò il tifo per te."),
        ("Ti ricordo nel cortile, Link.\nDa quel giorno porto con me\nil coraggio che mi hai dato.",
         "Un’ombra vuole farti dubitare\ndi te. Spezzane la presa\ne la via si aprirà.",
         "Nell’amore di Nayru scegli\nChiama il saggio. Un amico terrà\npremuto un interruttore per te.",
         "Gli anni ci hanno dato così poco\ntempo, Link. Riconoscerei il tuo\ncuore in qualsiasi epoca.",
         "Solo la mia eco può raggiungerti.\nSpezza il potere di quell’ombra\ne la via si aprirà.",
         "Per tenere premuti due interruttori,\nscegli Chiama il saggio. Un amico\nresta dove lo invochi."),
    ),
}


def messages(language):
    question = {'en': 'Am I real or are you?', 'de': 'Bin ich echt oder bist du es?',
                'fr': 'Est-ce moi qui suis réelle, ou toi ?', 'es': '¿Soy real yo o lo eres tú?',
                'it': 'Sono vera io o lo sei tu?'}
    return {actor: dict(zip(CARDS[actor], lines, strict=True),
                        Reflection=question.get(language, question['en']))
            for actor, lines in zip(ACTORS, TEXT.get(language, TEXT['en']), strict=True)}


def configure_talk(chart, speaker):
    from evfl.util import make_index
    import outfit_state

    reflection = chart.events[-1]
    split = (len(chart.events) - 1) // 2
    chart.events[split - 1].data.nxt = make_index(None)
    chart.events[-2].data.nxt = make_index(None)
    talk.name_dialogue(chart, speaker)
    event = travel.EventGraph(chart)
    link = travel.select_era(event, 'LinkAge', chart.events[0], chart.events[split])
    entry = event.switch('IsZeldaOrSheik', 'GameDataActor', 'EventQueryIsGameDataBool',
                         {0: reflection, 1: link}, {'GameDataName': outfit_state.ACTIVE, 'Index': -1})
    chart.entry_points[0].main_event = make_index(entry)


def compile_assets(destination):
    for actor, (speaker, _, _) in DONORS.items():
        talk.compile_assets(actor, destination, talk.message_file(actor), (*CARDS[actor], 'Reflection'),
                            configure=partial(configure_talk, speaker=speaker),
                            interaction=talk.interaction_graph(actor, actor, command=IDLE))


def prepare(maps, tables, resource, raw, api):
    from lake_talk import make_speaker

    stock = {scene: {a['Hash']: a['Gyaml'] for a in api.byml.loads(raw(scene))['Actors']}
             for _, scene, _ in DONORS.values()}
    if stock[FINAL_BATTLEFIELD].get(MAGIC_SOURCE_HASH) != finale.ZELDA_MAGIC:
        raise ValueError('Unexpected stock Zelda magic placement')
    for actor, (source, scene, hash_) in DONORS.items():
        if stock[scene].get(hash_) != source:
            raise ValueError(f'Unexpected stock speaker for {actor}')
        paths = (talk.flow_path(actor), f'AI/{actor}.root.ainb')
        compiled = {path: (talk.ASSETS / Path(path).name).read_bytes() for path in paths}
        maps.update(make_speaker(actor, source, SHAPES[actor], IDLE, compiled, tables, resource, raw, api,
                                 close_talk=True))


def place_guides(scene, area, settings, portrait, shadow, used, srts, api):
    from lake_details import place

    targets = {CHILD: portrait, ADULT: shadow}
    speakers = []
    for actor, (source, stock_scene, stock_hash) in DONORS.items():
        position = settings[actor]['position']
        rotation = [0., finale.facing(position, targets[actor]), 0.]
        info = place(scene, actor, f'{area}/{actor}', position, rotation, [1.] * 3, used, srts, api)
        speakers.append(dict(info, actor=actor, source_actor=source, source_scene=stock_scene,
                             source_hash=stock_hash, collision_shape=SHAPES[actor], idle=IDLE,
                             event=talk.event_name(actor), message_file=talk.message_file(actor) + '.msbt'))
    return speakers


def place_magic(scene, area, name, position, rotation, used, srts, api):
    from lake_details import place

    placement = place(scene, finale.ZELDA_MAGIC, f'{area}/ZeldaMagic/{name}', position,
                      rotation, [1.] * 3, used, srts, api)
    return dict(placement, actor=finale.ZELDA_MAGIC, source_scene=FINAL_BATTLEFIELD,
                source_hash=MAGIC_SOURCE_HASH, collision_shape=None)


def place_tapestry_magic(scene, area, tapestries, model, behind_cloth, used, srts, api):
    from light_temple_decor import tapestry_center

    thickness = model['ModelAabbMax']['Z'] - model['ModelAabbMin']['Z']
    face_into_room = api.euler_matrix([math.pi / 2., 0., 0.])
    effects = {}
    for cloth in tapestries:
        name = cloth['name']
        center = tapestry_center(cloth, model, api)
        setback = thickness * cloth['scale'][2] / 2. + behind_cloth
        position = api.local_offset(center, cloth['rotation'], [0., 0., -setback])
        rotation = api.matrix_euler(api.matmul(api.euler_matrix(cloth['rotation']), face_into_room))
        effects[name] = dict(place_magic(scene, area, name, position, rotation, used, srts, api),
                             tapestry_hash=cloth['hash'])
    return effects
