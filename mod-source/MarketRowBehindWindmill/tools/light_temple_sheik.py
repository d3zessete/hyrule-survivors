"""Frame Sheik's welcome and sweep across the tapestries in the gallery."""
from functools import partial

import character_talk as talk
import light_temple_decor as decor
import light_temple_realm as realm
import light_temple_upgrades as upgrades
import outfit_state
import waystone_travel as travel


# The first adult arrival in the Temple of Time includes wide hall angles and
# close character shots. These camera positions are fitted to our gallery.
REFERENCE_EVENT = 'Dm_TimeTemple_0050'
REFERENCE_CAMERA = f'CameraAnimation/{REFERENCE_EVENT}.camera.bfres.zs'
INSTANCE = 'TempleWelcomeSheik'
TAPESTRY_SHOTS = ('FrameWestTapestry', 'FrameTapestryTop', 'SettleOnSpotlight')
CARDS = {
    'OpenBothChests': "Open both chests beside me, Link.\nThe two upgrades will prepare you\nfor the tests in the Temple of Light.",
    'StairsAreOpen': "The stairs are open, Link.\nSage's Help will serve you well below.",
    'TempleOfLight': 'This is the Temple of Light, Link.\nThe Temple of Time was built above\nus to keep this place safe.',
    'GuardTheSeal': "Far below lies the entrance to\nthe Sacred Realm. You must reach\nit so Ganon's seal never breaks.",
}
OUTFIT_CARDS = {
    'Awkward': 'Well, this is awkward.',
    'Scheme': 'You already know this is all an\nillusion. You know whose scheme it is.',
    'Again': 'So why go through it again?\nWhat are you hoping will change?',
    'DoingThis': 'Why are we even doing this?',
    'GoAlready': 'Oh, just go already...',
}


def outfit_cards(language):
    if language == 'de':
        return dict(zip(OUTFIT_CARDS, (
            'Na, das ist unangenehm.',
            'Du weißt doch, dass das alles nur\neine Täuschung ist. Und wer dahintersteckt.',
            'Warum also noch einmal?\nWas soll sich denn diesmal ändern?',
            'Warum machen wir das hier überhaupt?',
            'Ach, geh einfach schon ...',
        ), strict=True))
    return OUTFIT_CARDS


def ensure_loaded(event, position, following):
    from light_temple import SHEIK

    settled = event.action('LoadAroundSheik', 'GameSystemActor', 'EventTraverseAroundAndWaitCreateActor',
                           {'IsFastLoad': True, 'IsWaitEnd': True}, following)
    request = event.action('RequestSheik', 'GameSystemActor', 'EventWaitForActorPresence',
                           {'ActorName': SHEIK, 'InstanceName': INSTANCE, 'IsActorCreateRequest': True,
                            'IsWaitEnd': False}, settled)
    load = event.action('IncludeSheikInActorCulling', 'GameSystemActor', 'EventTriggerAddPreComputedCullingBasePos',
                        {'StartPos': position, 'EndPos': position}, request)
    return event.switch('IsSheikLoaded', 'GameSystemActor', 'EventQueryExistActor', {0: settled, 1: load},
                        {'ActorName': SHEIK, 'IsCheckEquippedEnemy': False,
                         'IsCheckEquippedNPC': False, 'IsCheckLife': False})


def configure(chart, native, config, shots):
    from evfl.event import ForkEvent, JoinEvent
    from evfl.util import make_index, make_rindex
    from light_temple import set_flag, wait

    welcome, memories, ages, switches, hint, after, temple, seal, awkward, scheme, again, doing, leave = chart.events
    hint.data.nxt = make_index(None)
    after.data.nxt = make_index(None)
    seal.data.nxt = make_index(welcome)
    awkward.data.nxt = make_index(None)
    talk.name_dialogue(chart, native)
    chart.actors = [welcome.data.actor.v]
    event = travel.EventGraph(chart)

    def check(name, flag, yes, no):
        return event.switch(name, 'GameDataActor', 'EventQueryIsGameDataBool', {0: yes, 1: no},
                            {'GameDataName': flag, 'Index': -1})

    def as_sheik(name, yes, no):
        return check(name + 'Outfit', outfit_state.ACTIVE, yes, no)

    reset = set_flag(event, 'ClearLowerGate', upgrades.LOWER_GATE, False)
    finished = set_flag(event, 'FinishWelcome', upgrades.WELCOME_COMPLETE, True, reset)
    lowering = set_flag(event, 'LowerStairFence', upgrades.LOWER_GATE, True,
                        wait(event, 'LetFenceLower', upgrades.GATE_SHOT_FRAMES, finished))
    restore = event.action('RestorePlayerCamera', 'EventCamera', 'EventMoveCameraToSavePoint', {
        'IsWaitEnd': True, 'MoveFrame': 0, 'CollisionInterpolateSkip': True,
        'ReviseMode': 0, 'IsRestoreDoF': True,
    }, lowering)
    switches.data.nxt = leave.data.nxt = make_index(restore)
    last_card = as_sheik('SelectSpotlightDialogue', leave, switches)
    hold = event.action('HoldSpotlight', 'EventSystemActor', 'EventWait', {'IsWaitEnd': True, 'Frames': 54}, last_card)

    def gallery_view(shot, following=None):
        return realm.story.shot(event, shot['name'], shot['position'], shot['target'],
                                shot['frames'], shot['fovy'], following)

    def watch_while_talking(name, card, camera, following):
        card.data.nxt = make_index(None)
        join = JoinEvent()
        join.nxt = make_index(following)
        fork = ForkEvent()
        fork.forks = [make_rindex(camera), make_rindex(card)]
        fork.join = make_rindex(event.append(name + 'Finished', join))
        return event.append(name, fork)

    west, top, bottom, lit = shots['tapestries']
    # Give both cards their own camera move. Fast readers can close a card
    # early while the shot finishes before the next card opens.
    spotlight = gallery_view(top, gallery_view(bottom, gallery_view(lit)))
    second_sweep = watch_while_talking('TapestryPanAndDialogue', ages, spotlight, hold)
    alternate_second = watch_while_talking('SheikTapestryPanAndDialogue', doing, spotlight, hold)
    gallery = gallery_view(shots['wide'], gallery_view(west))
    first_sweep = watch_while_talking('GalleryPanAndDialogue', memories, gallery, second_sweep)
    alternate_first = watch_while_talking('SheikGalleryPanAndDialogue', again, gallery, alternate_second)
    welcome.data.nxt = make_index(first_sweep)
    scheme.data.nxt = make_index(alternate_first)

    close = config['sheik_cutscene']
    origin = config['sheik_position']
    eye = [base + offset for base, offset in zip(origin, close['sheik_position_offset'], strict=True)]
    target = [base + offset for base, offset in zip(origin, close['sheik_target_offset'], strict=True)]
    intro = as_sheik('SelectWelcomeDialogue', scheme, temple)
    reveal = event.action('ShowSheiksCutscene', 'UISystemActor', 'EventEventFadeIn',
                          {'Color': 0, 'IsWaitEnd': True, 'IsNoPlayAnime': True, 'Length': 0}, intro)
    frame_sheik = realm.story.shot(event, 'FrameSheik', eye, target, 0, 40., reveal)
    save = event.action('SavePlayerCamera', 'EventCamera', 'EventTriggerCameraSavePoint', {}, frame_sheik)
    before_welcome = as_sheik('SelectChestHint', awkward, hint)
    after_welcome = as_sheik('SelectStairsHint', awkward, after)
    sage = check('SagesHelpChestOpened', upgrades.SAGES_HELP, save, before_welcome)
    age = check('ChangeAgeChestOpened', upgrades.CHANGE_AGE, sage, before_welcome)
    chart.entry_points[0].main_event = make_index(
        check('WelcomeAlreadyPlayed', upgrades.WELCOME_COMPLETE, after_welcome, age))


def compile_assets(actor, native, idle, labels, destination, config, shots):
    talk.compile_assets(actor, destination, talk.message_file(actor), labels,
                        configure=partial(configure, native=native, config=config, shots=shots),
                        interaction=talk.interaction_graph(actor, actor, command=idle))


def gallery_views(config, tapestries, model, api):
    cutscene = config['sheik_cutscene']
    targets = {cloth['name']: cloth for cloth in tapestries}
    chosen = (*cutscene['tapestries'], config['decoration']['spotlights']['tapestry_name'])
    views = []
    for name, cloth, shot in zip(TAPESTRY_SHOTS, chosen, cutscene['gallery_shots'], strict=True):
        target = targets[cloth]
        views.append(dict(shot, name=name, target=decor.tapestry_center(target, model, api),
                          tapestry_hash=target.get('hash')))
    west, top, lit = views
    cloth = targets[chosen[1]]
    bounds = api.market_groups.bounds(model, cloth['rotation'], cloth['scale'], cloth['position'], api)
    low, high = bounds['min'][1], bounds['max'][1]
    x, _, z = top['target']
    top['target'] = [x, low + .85 * (high - low), z]
    bottom = dict(top, name='PanDownTapestry', frames=cutscene['tapestry_descent_frames'],
                  target=[x, low + .15 * (high - low), z])
    return dict(reference_event=REFERENCE_EVENT, reference_camera=REFERENCE_CAMERA,
                wide=dict(cutscene['wide_gallery'], name='WideGallery'), tapestries=[west, top, bottom, lit])
