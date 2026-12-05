"""Reopen the mansion garden after the seal and let Link call the real sages."""
import copy
from functools import partial
from pathlib import Path

import character_talk as talk
import light_temple_echo as echo
import light_temple_finale as finale
import light_temple_spell as spell
import mansion_garden_sages as sages
import pond_round
from waystone_travel import EventGraph


AREA = 'MarketRowWindmill_MansionGardenSealed'
COMPLETE = 'MansionGarden_SealComplete'
ACTORS = tuple(actor.replace('MansionGarden_', 'MansionGarden_True') for actor in sages.ACTORS)
SUMMONED = tuple(actor + 'Summoned' for actor in ACTORS)
REPLAY_PENDING = 'MansionGarden_SealReplayPending'
SAVE_FLAGS = (COMPLETE, *SUMMONED, REPLAY_PENDING)
MENU = 'MansionGarden_SealedSagesHelp'
LOGIC = f'Logic/{AREA}.logic.module.ainb'
PAGES = ('Secret', 'Confidence', 'Afterward')
TEXT = {
    'en': (
        ("Saria used to listen for footsteps\nlong after everyone had gone home.\nShe still does, you know.",
         "A traveler once told me she\nfollowed a green flicker out\nof the woods just before dawn.",
         "Saria says it was a firefly.\nI have yet to meet a firefly\nthat knows the way home."),
        ("A Gerudo told me she lost her way\nwith her sister in a sandstorm.\nAn old man found her in a dream.",
         "He taught her to read the stars.\nShe got her sister home and swore\nhe had eyebrows like tents.",
         "That was Rauru, all right. Even\nin a dream he'd make you sit\nthrough the whole lesson."),
        ("I guide tired swimmers home now.\nA ripple here, a little current\nthere. All very discreet, for me.",
         "One Zora thanked the river. I was\nabout to take offense when she\nturned back for her friend.",
         "I sent them both a little current.\nThe river can keep the credit.\nIt owes me a great deal already."),
        ("Little Brother, did you know\nRuto still dances? Her father\nsays she visits him in his dreams.",
         "She used to complain he was slow.\nNow she takes the steps at his pace.\nHe wakes up laughing.",
         "I tried to dance with her once.\nI sank. I think I'll leave the\ndancing to the two of them."),
        ("Darunia asked me to teach him\nhow to sing softly. He still tries\nto sing his son to sleep.",
         "His boy says there's a hum in\nthe stones by his bed. He thinks\nit's the mountain dreaming.",
         "Sometimes he hums along. Darunia\nhears that part, even from here.\nI think that's enough for him."),
        ("The Sacred Realm is Ganondorf's\nprison once more. The six sages\nstand watch at its threshold.",
         "He borrowed our voices once.\nLet him call in a voice we love.\nWe will not be fooled again.",
         "You've known me only a few minutes,\nLink. To me, speaking with you\nfeels like greeting an old friend."),
    ),
    'de': (
        ("Salia lauschte noch auf Schritte,\nals längst alle zu Hause waren.\nDas tut sie immer noch.",
         "Eine Reisende erzählte mir, ein\ngrünes Flackern habe sie vor\nSonnenaufgang aus dem Wald geführt.",
         "Salia meint, es war ein Glühwürmchen.\nMir ist noch keines begegnet, das\nden Heimweg kennt."),
        ("Eine Gerudo verirrte sich mit\nihrer Schwester im Sandsturm.\nIm Traum fand sie ein alter Mann.",
         "Er lehrte sie, die Sterne zu lesen.\nSie brachte ihre Schwester heim.\nDer Alte hatte Brauen wie Zelte.",
         "Das war Rauru. Selbst im Traum\nlässt er dich erst gehen, wenn\ndu die ganze Lektion gehört hast."),
        ("Ich helfe müden Schwimmern heim.\nHier eine Welle, da etwas Strömung.\nFür meine Verhältnisse sehr diskret.",
         "Eine Zora dankte dem Fluss. Ich\nwollte mich schon empören, da\nkehrte sie für ihre Freundin um.",
         "Ich half beiden mit etwas Strömung.\nDer Fluss darf den Ruhm behalten.\nEr schuldet mir ohnehin schon viel."),
        ("Kleiner Bruder, wusstest du, dass\nRuto noch immer tanzt? Ihr Vater\nsagt, sie besucht ihn im Traum.",
         "Früher war er ihr zu langsam.\nJetzt tanzt sie in seinem Takt.\nEr wacht lachend auf.",
         "Ich hab mal mit ihr getanzt.\nIch ging unter. Ich glaube,\ndas Tanzen überlasse ich den beiden."),
        ("Darunia bat mich, ihm leises\nSingen beizubringen. Er versucht\nnoch, seinen Sohn in den Schlaf zu singen.",
         "Der Junge hört ein Summen in den\nSteinen neben seinem Bett. Er\nglaubt, dass der Berg träumt.",
         "Manchmal summt er mit. Das kann\nDarunia bis hierher hören.\nIch glaube, das reicht ihm."),
        ("Das Heilige Reich ist wieder\nGanondorfs Gefängnis. Die sechs\nWeisen wachen an seiner Schwelle.",
         "Er lieh sich einst unsere Stimmen.\nMag er mit vertrauter Stimme rufen.\nWir lassen uns nicht mehr täuschen.",
         "Du kennst mich erst seit Minuten,\nLink. Wenn ich mit dir spreche,\ngrüße ich einen alten Freund."),
    ),
    'fr': (
        ("Saria guettait encore les pas\nquand tout le monde était rentré.\nElle le fait toujours, tu sais.",
         "Une voyageuse m’a dit avoir suivi\nune lueur verte hors de la forêt,\njuste avant l’aube.",
         "Saria dit que c’était une luciole.\nJe n’en ai jamais rencontré une\nqui sache le chemin du retour."),
        ("Une Gerudo s’est perdue avec sa\nsœur dans une tempête de sable.\nUn vieil homme l’a trouvée en rêve.",
         "Il lui a appris à lire les étoiles.\nElle a ramené sa sœur. Le vieil homme\navait des sourcils comme des tentes.",
         "C’était bien Rauru. Même en rêve,\nil faut écouter sa leçon\njusqu’au dernier mot."),
        ("Je ramène les nageurs épuisés.\nUne ride ici, un petit courant là.\nTrès discret, venant de moi.",
         "Une Zora a remercié la rivière.\nJ’allais m’en offusquer quand\nelle est retournée aider son amie.",
         "J’ai fait filer un courant vers elles.\nLa rivière peut garder le mérite.\nElle me doit déjà beaucoup."),
        ("Petit frère, tu sais que Ruto\ndanse encore ? Son père dit\nqu’elle lui rend visite en rêve.",
         "Elle le trouvait trop lent, avant.\nMaintenant, elle danse à son pas.\nIl se réveille en riant.",
         "J’ai dansé avec elle une fois.\nJ’ai coulé. Je crois que je vais\nles laisser danser tous les deux."),
        ("Darunia m’a demandé de lui\napprendre à chanter tout bas.\nIl chante encore pour endormir son fils.",
         "Son fils entend un murmure dans\nles pierres près de son lit.\nIl croit que la montagne rêve.",
         "Parfois, il fredonne aussi.\nDarunia l’entend, même d’ici.\nJe crois que ça lui suffit."),
        ("Le Saint Royaume est de nouveau\nla prison de Ganondorf. Les six\nsages en gardent le seuil.",
         "Il a déjà emprunté nos voix.\nQu’il prenne une voix qui nous est\nchère. Il ne nous trompera plus.",
         "Tu me connais depuis quelques\nminutes, Link. En te parlant, j’ai\nl’impression de saluer un vieil ami."),
    ),
    'es': (
        ("Saria seguía atenta a los pasos\ncuando ya todos estaban en casa.\nAún lo hace, ¿sabes?",
         "Una viajera me contó que siguió\nun destello verde hasta salir\ndel bosque justo antes del alba.",
         "Saria dice que era una luciérnaga.\nAún no he visto ninguna que\nconozca el camino de vuelta."),
        ("Una gerudo se perdió con su hermana\nen una tormenta de arena. Un anciano\nla encontró en sueños.",
         "Le enseñó a leer las estrellas.\nLlevó a su hermana a casa. Juró que\nél tenía cejas como tiendas.",
         "Rauru, sin duda. Hasta en sueños\nte hace escuchar la lección\nhasta el final."),
        ("Guío a casa a nadadores cansados.\nUna onda aquí, una corriente allá.\nDe lo más discreto, tratándose de mí.",
         "Una zora le dio las gracias al río.\nYa me iba a ofender cuando\nvolvió para ayudar a su amiga.",
         "Las ayudé a ambas con la corriente.\nEl río puede quedarse con el mérito.\nYa me debe bastante."),
        ("Hermanito, ¿sabías que Ruto\nsigue bailando? Su padre dice\nque ella lo visita en sueños.",
         "Antes se quejaba de que él iba\ndespacio. Ahora sigue su ritmo.\nÉl se despierta riendo.",
         "Una vez probé a bailar con ella.\nMe hundí. Creo que el baile\nse lo voy a dejar a ellos dos."),
        ("Darunia me pidió que le enseñara\na cantar bajito. Aún intenta\narrullar a su hijo con una canción.",
         "Su hijo oye un murmullo en las\npiedras junto a su cama. Cree\nque la montaña está soñando.",
         "A veces tararea con él. Darunia\nlo oye hasta desde aquí.\nCreo que con eso le basta."),
        ("El Reino Sagrado vuelve a ser\nla prisión de Ganondorf. Los seis\nsabios velan en su umbral.",
         "Una vez tomó prestadas nuestras voces.\nQue nos llame con una voz querida.\nNo volverá a engañarnos.",
         "Solo hace unos minutos que me\nconoces, Link. Hablar contigo es\ncomo saludar a un viejo amigo."),
    ),
    'it': (
        ("Saria tendeva l’orecchio ai passi\nquando tutti erano già a casa.\nLo fa ancora, sai?",
         "Una viaggiatrice mi ha raccontato\ndi aver seguito una luce verde\nfuori dal bosco, prima dell’alba.",
         "Saria dice che era una lucciola.\nNon ne ho mai vista una che\nconoscesse la strada di casa."),
        ("Una Gerudo si perse con la sorella\nin una tempesta di sabbia. Un\nvecchio la trovò in sogno.",
         "Le insegnò a leggere le stelle.\nRiportò a casa la sorella. Giurava\nche lui avesse sopracciglia come tende.",
         "Era proprio Rauru. Anche in sogno\nti farebbe ascoltare la lezione\nfino all’ultima parola."),
        ("Riporto a casa i nuotatori stanchi.\nUn’onda qui, un po’ di corrente là.\nDiscretissima, per i miei standard.",
         "Una Zora ha ringraziato il fiume.\nStavo per offendermi quando è\ntornata indietro per la sua amica.",
         "Ho fatto scorrere l’acqua per loro.\nIl fiume può tenersi il merito.\nMi deve già parecchio."),
        ("Fratellino, lo sai che Ruto\nballa ancora? Suo padre dice\nche lei lo viene a trovare in sogno.",
         "Prima si lamentava che fosse lento.\nAdesso balla al suo ritmo.\nLui si sveglia ridendo.",
         "Una volta ho ballato con lei.\nSono andato a fondo. Credo che\nlascerò il ballo a loro due."),
        ("Darunia mi ha chiesto di insegnargli\na cantare piano. Prova ancora a\ncantare la ninnananna a suo figlio.",
         "Suo figlio sente un mormorio\nnelle pietre vicino al letto.\nCrede che la montagna sogni.",
         "A volte canticchia anche lui.\nDarunia lo sente, persino da qui.\nCredo che gli basti."),
        ("Il Reame Sacro è di nuovo\nla prigione di Ganondorf. I sei\nsaggi vegliano sulla soglia.",
         "Prese in prestito le nostre voci.\nChe ci chiami con una voce cara.\nNon ci ingannerà di nuovo.",
         "Mi conosci da pochi minuti, Link.\nParlare con te mi sembra come\nsalutare un vecchio amico."),
    ),
}
ALL_HERE = {
    'en': "Everyone's here!",
    'de': 'Alle sind da!',
    'fr': 'Tout le monde est là !',
    'es': '¡Ya están todos!',
    'it': 'Ci sono tutti!',
}


def messages(language):
    return {
        MENU: {**spell.messages((MENU,), language)[MENU],
               'AllHere': ALL_HERE.get(language, ALL_HERE['en'])},
        **{actor: dict(zip(PAGES, pages, strict=True))
           for actor, pages in zip(ACTORS, TEXT.get(language, TEXT['en']), strict=True)},
    }


def configure_menu(chart):
    from evfl.util import make_index
    from light_temple import SAGES, set_flag, wait
    from light_temple_realm_story import after, bind_nearest

    pond_round.system_speaker(chart)
    prompt, all_here = chart.events
    event = EventGraph(chart)
    bind_nearest(event, finale.PRELUDE_ACTOR)
    close = set_flag(event, 'CloseGardenMenu', spell.REQUESTED, False)
    protect = set_flag(event, 'ResumeGardenProtection', spell.PROTECT, True, close)
    after(all_here, close)
    summon = all_here
    for (sage, *_), flag in reversed(tuple(zip(SAGES, SUMMONED, strict=True))):
        name = sage.removeprefix('LightTemple_')
        song = finale.cast(event, f'Play{name}Song', finale.PRELUDE_ACTOR, '', echo.SAGE_CUES[sage], close)
        appear = set_flag(event, f'Call{name}', flag, True, wait(event, f'WaitFor{name}', 6, song))
        summon = event.switch(f'{name}AlreadyHere', 'GameDataActor', 'EventQueryIsGameDataBool',
                              {0: summon, 1: appear}, {'GameDataName': flag, 'Index': -1})
    pond_round.choice(prompt, event, {0: summon, 1: protect, 2: close},
                      labels=(2, 3, 4), name='GardenNayruAnswer')
    enabled = event.switch('SealComplete', 'GameDataActor', 'EventQueryIsGameDataBool',
                           {0: prompt, 1: close}, {'GameDataName': COMPLETE, 'Index': -1})
    chart.entry_points[0].main_event = make_index(enabled)


def compile_assets(destination, romfs):
    from light_temple import SAGES

    for actor, (sage, _, speaker, _, idle) in zip(ACTORS, SAGES, strict=True):
        idle = sages.idle_command(sage.replace('LightTemple_', 'MansionGarden_'), idle)
        talk.compile_assets(actor, destination, talk.message_file(actor), PAGES,
                            interaction=sages.spirit_graph(actor, idle),
                            configure=partial(talk.name_dialogue, speaker=speaker))
    talk.compile_assets(MENU, destination, talk.message_file(MENU), ('Prompt', 'AllHere'),
                        configure=configure_menu)

    logic = finale.MapLogic(romfs, LOGIC)
    sealed = logic.flag(COMPLETE)
    logic.request(MENU, logic.gate(sealed, logic.flag(spell.REQUESTED))[0])
    for actor, flag in zip(ACTORS, SUMMONED, strict=True):
        show, hide = logic.gate(sealed, logic.flag(flag))
        logic.controller(actor, show, hide)
    logic.write(destination / Path(LOGIC).name)


def add(static, dynamic, *, garden_area, layout, settings, portal, rock, spirits, registry, starts, maps, tables,
        resource, raw, api, scene_path, banc_path):
    from farore_well import identity
    from fortress_visit import work_path
    from lake_details import place
    from lake_talk import make_speaker
    from light_temple import SAGES
    import light_temple_realm as realm
    import light_temple_realm_story as story
    from mansion_garden import PORTAL

    static, dynamic = copy.deepcopy((static, dynamic))
    removed = {portal['hash'], rock['hash'], *(beam['hash'] for beam in portal['beams'].values()),
               *(spirit['hash'] for spirit in spirits)}
    for scene in (static, dynamic):
        scene['Actors'] = [actor for actor in scene['Actors'] if actor['Hash'] not in removed]
        if 'AiGroups' in scene:
            scene['AiGroups'] = [group for group in scene['AiGroups']
                                 if all(ref.get('Reference') not in removed for ref in group.get('References', ()))]
    used, srts = identity((static, dynamic))

    def spawn(actor, name, position, rotation, scale):
        return place(dynamic, actor, f'{AREA}/{name}', position, rotation, scale, used, srts, api)

    black = list(portal['position'])
    black[1] += .12
    seal = spawn(finale.SEALED_PORTAL, 'BlackTriforce', black, portal['rotation'], portal['scale'])
    spawn(finale.PRELUDE_ACTOR, 'SageSongs', finale.world_point(layout, 'portal', 1.), [0.] * 3, [1.] * 3)
    request_name = story.request_actor(MENU)
    request = spawn('EventRequestActor', request_name, black, [0.] * 3, [1.] * 3)
    dynamic['Actors'][-1]['Dynamic'] = {'RequestEventName': talk.event_name(MENU)}
    references = [(request_name, request['hash'])]
    ghosts = []
    for actor, flag, old, (sage, native, speaker, _, idle) in zip(ACTORS, SUMMONED, spirits, SAGES, strict=True):
        command = sages.idle_command(old['actor'], idle)
        animation = (realm.RAURU_AS, realm.RAURU_PROJECT) if command == realm.IDLE else None
        assets = (f'AI/{actor}.root.ainb', talk.flow_path(actor))
        compiled = {path: (talk.ASSETS / Path(path).name).read_bytes() for path in assets}
        maps.update(make_speaker(actor, native, None, command, compiled, tables, resource, raw, api,
                                 close_talk=True, animation_override=animation, talk_radius_scale=.8))
        ghost = spawn(actor, actor, old['position'], old['rotation'], old['scale'])
        references.append((actor, ghost['hash']))
        ghosts.append(dict(ghost, actor=actor, source_actor=native, speaker=speaker, source_hash=old['hash'],
                           source_scene=scene_path(garden_area, 'Dynamic'), flag=flag, song=echo.SAGE_CUES[sage],
                           collision_shape=None, opacity=sages.OPACITY))
    dynamic.setdefault('AiGroups', []).append({
        'Hash': api.windmill_elevator.fresh_id(f'{AREA}/SagesHelp', used), 'Logic': work_path(LOGIC),
        'References': [{'Id': name, 'Path': name, 'Reference': api.byml.U64(value)} for name, value in references],
    })
    supplies = finale.place_supplies(static, layout, used, srts, raw, api, scene_path, area=AREA)
    starts[AREA] = copy.deepcopy(starts[garden_area])
    work = f'Work/Banc/Scene/MarketRowWindmill/{AREA}.bcett.json'
    base_light = portal['light_scene']
    light = api.byml.loads(maps[base_light])
    for direction in ('Above', 'Below'):
        light['GroupSetting'].pop(PORTAL + direction)
    light_path = api.LIGHT_SCENE.format(AREA)
    maps[light_path] = api.byml.dumps(light)
    resource.need(light_path, len(maps[light_path]) + max(resource.get(base_light) - len(maps[base_light]), 65536))
    for layer, scene in (('Static', static), ('Dynamic', dynamic)):
        scene['FilePath'] = work
        path = scene_path(AREA, layer)
        maps[path] = api.byml.dumps(scene)
        resource.need(path, len(maps[path]) + 65536)
    path = banc_path(AREA)
    maps[path] = api.byml.dumps(dict(settings, Banc={'Main': work}, LocationalLightScenePlacement=api.fmt.work(light_path)))
    resource.need(path, len(maps[path]) + 8192)
    donor, = (row for row in registry if row['__RowId'] == garden_area)
    registry.append(dict(donor, __RowId=AREA, BancMain=work))
    for path in (LOGIC, talk.flow_path(MENU)):
        maps[path] = (talk.ASSETS / Path(path).name).read_bytes()
        resource.need(path, len(maps[path]) + 65536)
    return dict(scene=AREA, flag=COMPLETE, seal=dict(seal, actor=finale.SEALED_PORTAL),
                sages=ghosts, supplies=supplies, spell_event=talk.event_name(MENU), light_scene=light_path)
