"""Curveball: herramienta de Diamond Dynasty para el jugador (diamond-dynasty.bat la abre con un menú).

    dd_tool.py --game <carpeta de instalación> estado            qué hay instalado y cómo está tu equipo
    dd_tool.py --game <carpeta de instalación> copia             guarda una copia de tu equipo
    dd_tool.py --game <carpeta de instalación> copias            lista las copias
    dd_tool.py --game <carpeta de instalación> restaurar <n>     vuelve a la copia número n de la lista
    dd_tool.py --game <carpeta de instalación> limpiar           deja los archivos del juego como estaban

Sin conexión y solo con la biblioteca estándar."""
import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import dd_guard  # noqa: E402
from core import read_cfg  # noqa: E402

ON = {True: 'sí', False: 'no'}


def running(game):
    """The game is open: Windows doesn't let anybody write to a program that runs."""
    try:
        with open(game / 'mlb.exe', 'r+b'):
            return False
    except PermissionError:
        return True
    except OSError:
        return False


def when(path):
    day, clock = dd_guard.NAME.fullmatch(path.name).groups()
    return f'{day[6:]}/{day[4:6]}/{day[:4]} {clock[:2]}:{clock[2:4]}'


def number(n):
    return f'{n:,}'.replace(',', '.')


def summary(state):
    """One line about a team."""
    import dd_economy
    team = state.get('team')
    if not team:
        return 'equipo todavía sin crear'
    cards = sum(state.get('owned_items', {}).values())
    name = ' '.join(str(team[k]) for k in ('location', 'name') if team.get(k)) or 'sin nombre'
    return f'{name}, {number(dd_economy.wallet(state))} Stubs, {number(cards)} artículos ganados o comprados'


def missing_pictures(content):
    """The pictures that the last download left out (card_art26.py's manifest)."""
    try:
        totals = json.loads((content / 'card-art' / 'manifest.json').read_bytes())['totals']
        return totals['pending'] + totals['failed']
    except (OSError, ValueError, KeyError, TypeError):
        return 0


def status(game, data):
    cfg = read_cfg(data)
    on = lambda key, default='0': cfg.get(key, default) not in ('', '0')    # noqa: E731
    content = HERE / 'content' / 'PPSA30630'
    lists = any((content / 'cards').glob('*.json')) if content.is_dir() else False
    pictures = sum(1 for _ in (content / 'card-art' / 'packages').glob('*.zip')) if content.is_dir() else 0
    print(f'Diamond Dynasty activado:     {ON[on("DIAMOND_DYNASTY")]}')
    print(f'Servidor de paquetes activo:  {ON[on("OFFLINE_PACKAGES")]}')
    print(f'Lista de cartas descargada:   {ON[lists]}')
    print(f'Imágenes de cartas listas:    {number(pictures)}')
    print(f'Stubs al máximo:              {ON[on("DD_MAX_STUBS")]}')
    print(f'Todas las cartas libres:      {ON[on("DD_UNLOCK_ALL_CARDS")]}')
    try:
        print(f'Tu equipo:                    {summary(dd_guard.read(data / dd_guard.STATE))}')
    except FileNotFoundError:
        print('Tu equipo:                    todavía no hay ninguno; se crea al entrar en Diamond Dynasty')
    except ValueError:
        print('Tu equipo:                    EL ARCHIVO ESTÁ DAÑADO. Restaura una copia')
    have = dd_guard.copies(data)
    print(f'Copias guardadas:             {len(have)}' + (f' (la última, {when(have[0])})' if have else ''))
    problems = []
    if on('DIAMOND_DYNASTY') and not on('OFFLINE_PACKAGES'):
        problems.append('Falta el servidor de paquetes: en el instalador, "Diamond Dynasty", Add.')
    if on('DIAMOND_DYNASTY') and not lists:
        problems.append('Solo tienes las cartas Live del juego: ejecuta fetch-cards.bat para bajar el resto.')
    elif on('DIAMOND_DYNASTY') and not pictures:
        problems.append('Las cartas saldrán con silueta: ejecuta fetch-cards.bat para bajar las imágenes.')
    elif on('DIAMOND_DYNASTY') and missing_pictures(content):
        problems.append(f'Faltan {number(missing_pictures(content))} imágenes: ejecuta fetch-cards.bat para seguir '
                        'con la descarga.')
    log = game / 'logs' / 'packages-server.log'
    if log.is_file():
        for line in log.read_text(encoding='utf-8', errors='replace').splitlines():
            if re.search(r'diamond dynasty: (not loaded|.*damaged|no good copy)', line):
                problems.append(f'La última vez el servidor dijo: {line}')
    print()
    print('\n'.join(f'AVISO: {p}' for p in problems) or 'Todo en orden.')
    return 0


def list_copies(data):
    have = dd_guard.copies(data)
    if not have:
        print('No hay copias todavía. Se guarda una cada vez que abres el juego con Diamond Dynasty activado.')
    for n, path in enumerate(have, 1):
        try:
            print(f'{n:3}. {when(path)}  {summary(dd_guard.read(path))}')
        except (OSError, ValueError):
            print(f'{n:3}. {when(path)}  (dañada)')
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--game', type=Path, default=HERE.parent, help='la carpeta de instalación (MLBTS)')
    ap.add_argument('orden', choices=('estado', 'copia', 'copias', 'restaurar', 'limpiar'))
    ap.add_argument('numero', nargs='?', type=int)
    a = ap.parse_args(argv)
    game = a.game.resolve()
    data = game / 'profile' / 'offline-packages'
    if a.orden == 'estado':
        return status(game, data)
    if a.orden == 'copias':
        return list_copies(data)
    if running(game):
        print('El juego está abierto. Ciérralo y vuelve a intentarlo.', file=sys.stderr)
        return 1
    try:
        if a.orden == 'copia':
            path = dd_guard.backup(data)
            print(f'Copia guardada: {path}' if path else 'Todavía no hay ningún equipo que copiar.')
        elif a.orden == 'restaurar':
            have = dd_guard.copies(data)
            if a.numero is None or not 1 <= a.numero <= len(have):
                print(f'Di qué copia, de 1 a {len(have)}.' if have else 'No hay copias.', file=sys.stderr)
                return 1
            source = have[a.numero - 1]
            dated = when(source)
            dd_guard.restore(data, source)
            print(f'Equipo del {dated} restaurado. El que tenías quedó guardado como otra copia.')
        else:
            done = dd_guard.undo(game / 'game' / 'romfs')
            print('Archivos del juego como estaban.' if done else 'No había nada que deshacer.')
    except (OSError, ValueError) as e:
        print(f'No se pudo: {e}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
