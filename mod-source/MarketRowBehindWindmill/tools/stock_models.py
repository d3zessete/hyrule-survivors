"""Load a model or animation from the player's ROMFS or the repository reference."""


def read_model(raw, name):
    for folder in ('Model', 'Models'):
        for suffix in ('.zs', ''):
            try:
                return raw(f'{folder}/{name}{suffix}')
            except FileNotFoundError:
                pass
    raise FileNotFoundError(f'The original ROMFS is missing Model/{name}.zs. '
                            'Select a complete ROMFS dump for the installed game version.')
