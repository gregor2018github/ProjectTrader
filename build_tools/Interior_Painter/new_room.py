"""Start a new room: its Tiled map, ready to furnish (docs/interiors.md, 4.4).

    python build_tools/Interior_Painter/new_room.py cottage 10 6 --door 3 --outside-door 812

makes assets/interiors/cottage/cottage.tmx: a floor of 10 x 6 tiles of beaten earth (or `--floor` another
kind), the back wall's face above it and the walls' tops round it, a door gap in the front wall at
floor column 3 leading out through the town map's door point 812, the player's entry just inside, the
floors tileset and the furniture collection, and empty layers for the furniture, windows and what hangs
on the wall. Then it builds the room's pictures (build_room.py). Open it in Tiled to paint the floor's
kinds, place furniture and windows, then run build_room.py again. Name the town's building's `Interior`
after the room to let the player in.
"""

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import farmhouse_pieces as fp  # noqa: E402
from paint_interiors import ASSETS, TILED_VERSION, _properties, _xml  # noqa: E402
from paint_kit import T  # noqa: E402

FURNITURE_FIRSTGID = 1001     # leaves the floors tileset room to grow


def skeleton(name: str, width: int, depth: int, door: int, outside_door: int, floor_kind: str = 'earth'):
    """The TMX root of an empty room of `width` x `depth` floor tiles, its door gap at floor column `door`."""
    wall_tiles = -(-(fp.WALL_H + fp.CAP) // T)                 # the back wall and its top above the floor
    map_w, map_h = width + 2, depth + wall_tiles + 2
    floor = (T, wall_tiles * T, width * T, depth * T)
    root = ET.Element('map', {'version': TILED_VERSION[0], 'tiledversion': TILED_VERSION[1],
                              'orientation': 'orthogonal', 'renderorder': 'right-down',
                              'width': str(map_w), 'height': str(map_h), 'tilewidth': str(T),
                              'tileheight': str(T), 'infinite': '0', 'nextlayerid': '8', 'nextobjectid': '4'})
    _properties(root, {'Display_name': name.replace('_', ' ').title(), 'Wall_height': fp.WALL_H,
                       'Floor_kind': floor_kind})
    ET.SubElement(root, 'tileset', {'firstgid': '1', 'source': '../floors.tsx'})
    ET.SubElement(root, 'tileset', {'firstgid': str(FURNITURE_FIRSTGID), 'source': '../furniture.tsx'})
    layer = ET.SubElement(root, 'layer', {'id': '1', 'name': 'Floor', 'width': str(map_w), 'height': str(map_h)})
    data = ET.SubElement(layer, 'data', {'encoding': 'csv'})
    data.text = '\n' + ',\n'.join(','.join('0' for _ in range(map_w)) for _ in range(map_h)) + '\n'

    def group(layer_id, layer_name):
        return ET.SubElement(root, 'objectgroup', {'id': str(layer_id), 'name': layer_name})

    room = group(2, 'Room')
    ET.SubElement(room, 'object', {'id': '1', 'name': 'Floor', 'x': str(floor[0]), 'y': str(floor[1]),
                                   'width': str(floor[2]), 'height': str(floor[3])})
    group(3, 'Furniture')
    group(4, 'Windows')
    group(5, 'Wall_Deco')
    gap_x = floor[0] + door * T + 4
    gap_w = 40
    exits = group(6, 'Exits')
    ex = ET.SubElement(exits, 'object', {'id': '2', 'name': 'Door', 'x': str(gap_x), 'y': str(floor[1] + floor[3]),
                                         'width': str(gap_w), 'height': str(T)})
    _properties(ex, {'Outside_door': outside_door})
    entry = ET.SubElement(group(7, 'Entry'), 'object', {'id': '3', 'name': 'Entry', 'x': str(gap_x + gap_w // 2),
                                                        'y': str(floor[1] + floor[3] - 16)})
    _properties(entry, {'Facing': 'back'})
    ET.SubElement(entry, 'point')
    return root


def main(argv=None):
    import os
    os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('name')
    parser.add_argument('width', type=int, help='floor tiles across')
    parser.add_argument('depth', type=int, help='floor tiles from the back wall to the front')
    parser.add_argument('--door', type=int, default=None, help='floor column of the door gap (default: middle)')
    parser.add_argument('--outside-door', type=int, required=True, help="the town map's door point it leads to")
    parser.add_argument('--floor', default='earth', help='the floor kind to start with')
    args = parser.parse_args(argv)
    path = ASSETS / args.name / f'{args.name}.tmx'
    if path.exists():
        raise SystemExit(f'{path} exists already; build_room.py rebuilds it')
    door = args.width // 2 if args.door is None else args.door
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_xml(skeleton(args.name, args.width, args.depth, door, args.outside_door, args.floor)),
                    encoding='utf-8', newline='\n')
    import build_room
    build_room.build(args.name, write=True)
    print(f'Made {path}; open it in Tiled to furnish it, then run build_room.py {args.name} --write')


if __name__ == '__main__':
    main()
