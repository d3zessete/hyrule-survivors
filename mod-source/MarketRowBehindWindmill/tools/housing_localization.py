"""Apply housing text to existing MSBT labels and use native speaker names."""
from pathlib import Path
import re

import character_dialogue as dialogue
from housing_story_translations import TRANSLATIONS as STORY_TRANSLATIONS
from housing_translations import LABELS, LANGUAGES, TEXT

NPC_NAMES = 'ActorMsg/Npc.msbt'
ENEMY_NAMES = 'ActorMsg/Enemy.msbt'
NATIVE_NAMES = {
    'saburo': 'Npc_Hylia_015_Adult', 'jiro': 'Npc_Hylia_014_Adult',
    'mido': 'Npc_Kokiri_Mido_Child', 'saria': 'Npc_Kokiri_Saria_Child',
    'ruto': 'Npc_Zora_Ruto_Adult_001', 'darunia': 'Npc_Goron_Darunia_Child',
    'koume': 'Enemy_DungeonBoss_Koume', 'kotake': 'Enemy_DungeonBoss_Kotake',
}
GHOSTS = ('Enemy_MiddleBoss_Poe_Meg', 'Enemy_Poe_Joelle')
GORON_SPEAKER = 'LakeHyliaHousing_DaruniaJr'
SPEAKERS = {
    'MarketRowWindmill_PrototypeCarpenter': NATIVE_NAMES['saburo'],
    'LakeHyliaHousing_Carpenter': NATIVE_NAMES['jiro'],
    'LakeHyliaHousing_Mido': NATIVE_NAMES['mido'],
    GORON_SPEAKER: GORON_SPEAKER,
    'HousingEncounter_FerryWitchesIntro': NATIVE_NAMES['koume'],
    'HousingEncounter_FerryWitchesArrival': NATIVE_NAMES['kotake'],
    'HousingEncounter_MegDefeat': GHOSTS[0],
    'HousingEncounter_JoelleDefeat': GHOSTS[1],
}
NAME_TOKEN = re.compile(r'@([a-z]+)@')
COLOR = re.compile(r'<c(\d+)>(.*?)</c>', re.DOTALL)
COLOR_TAG = re.compile(r'</?c\d*>')


def plain_name(text):
    """Skip formatting and grammar metadata used by stock localized names."""
    plain = bytearray()
    offset = 0
    while offset < len(text):
        value = text[offset]
        if value == 14:
            offset += 7 + int.from_bytes(text[offset + 5:offset + 7], 'little')
        elif value == 15:
            offset += 5
        else:
            plain.append(value)
            offset += 1
    return plain.decode('utf-8').strip('\0\n ')


def localized_names(table):
    indices, strings, *_ = dialogue.message_index(table)
    return {key: plain_name(strings[indices[f'{actor}_Name']]) for key, actor in NATIVE_NAMES.items()}


def speaker_labels(npc, enemies):
    indices, *_ = dialogue.message_index(npc)
    enemy_indices, enemy_strings, *_ = dialogue.message_index(enemies)
    additions = {}
    for actor in GHOSTS:
        label = f'{actor}_Name'
        if label not in indices:
            additions[label] = plain_name(enemy_strings[enemy_indices[label]]).partition(',')[0]
    label = f'{GORON_SPEAKER}_Name'
    if label not in indices:
        additions[label] = 'Link'
    return additions


def layout(text, width):
    """Wrap visible words without counting the hidden color markers."""
    lines = []
    for paragraph in text.split('\n'):
        line, length = [], 0
        for word in paragraph.split(' '):
            size = len(COLOR_TAG.sub('', word))
            if line and length + 1 + size > width:
                lines.append(' '.join(line))
                line, length = [], 0
            length += size + bool(line)
            line.append(word)
        lines.append(' '.join(line))
    return lines


def encode(text):
    result = bytearray()
    pos = 0
    for match in COLOR.finditer(text):
        result.extend(text[pos:match.start()].encode('utf-8'))
        result.extend(dialogue.colored_text(match[2], int(match[1])))
        pos = match.end()
    result.extend(text[pos:].encode('utf-8'))
    return bytes(result)


def localized_message(table, label, index, language, names):
    text = NAME_TOKEN.sub(lambda m: names[m[1]], TEXT[index][LANGUAGES.index(language)])
    return format_message(table, label, text, language)


def format_message(table, label, text, language):
    if language == 'fr':
        text = re.sub(r' (?=[:?!»])|(?<=«) ', '\u00a0', text)
    if table.startswith('ChallengeMsg/'):
        return encode('\n'.join(layout(text, 54)))
    if not label.isdecimal():
        width = 46
        lines = layout(text, width)
        if len(lines) > 3:
            lines = layout(text.replace('\n', ' '), width)
        if len(lines) > 3:
            raise ValueError(f'{language} {table}:{label} needs more than three lines: {text}')
        text = '\n'.join(lines)
    return encode(text)


def story_replacements(table, language):
    if language == 'en':
        return {}
    index = LANGUAGES[1:].index(language)
    return {label: format_message(table, label, texts[index], language)
            for label, texts in STORY_TRANSLATIONS.get(table, {}).items() if texts[index] is not None}


def apply(archive_path, files, english_names):
    locale = Path(archive_path).name.split('.')[0]
    language = locale[-2:]
    supported = language in LANGUAGES
    names = localized_names(files[NPC_NAMES]) if supported else english_names
    language = language if supported else 'en'
    for table, entries in LABELS.items():
        replacements = {label: localized_message(table, label, index, language, names)
                        for label, index in entries.items()}
        files[table] = dialogue.replace_messages(files[table], replacements)
    for table in STORY_TRANSLATIONS:
        if replacements := story_replacements(table, language):
            files[table] = dialogue.replace_messages(files[table], replacements)
    names = speaker_labels(files[NPC_NAMES], files[ENEMY_NAMES])
    if names:
        files[NPC_NAMES] = dialogue.append_message_labels(files[NPC_NAMES], names)
