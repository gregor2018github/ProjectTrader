"""An interior's map (models/interior/interior_map.py): read from its TMX, where feet may stand, the way out.

Most tests run on the Farmhouse's own file, `assets/interiors/farmhouse/farmhouse.tmx`, so they also
check that it is laid out soundly: everything on its floor, the entry free, the door leading out, and
that its pictures, the floors tileset, the furniture and assets/interiors/catalog.json (written by
build_tools/Interior_Painter/) fit together.
"""
import os
import textwrap

import pygame
import pytest

from src.models.interior.interior_map import EXIT_DEPTH, exists, interior_named, load_catalog, load_interior

FARMHOUSE_DOOR = 761            # the Farmhouse's door point on Map1.tmx's Doors layer


@pytest.fixture(scope="module")
def farmhouse():
    return interior_named("farmhouse")


def feet_box(x, y, tile=32):
    """The feet box MapPlayer.can_move_to tests, for feet standing at (x, y)."""
    height = tile / 2 - 2
    return pygame.Rect(round(x - tile / 2), round(y - height), tile, round(height))


def test_the_farmhouse_is_read_from_its_file(farmhouse):
    assert exists("farmhouse") and not exists("no_such_house") and not exists("")
    assert farmhouse.display_name == "Farmhouse"
    assert farmhouse.tile_size == 32
    assert (farmhouse.width, farmhouse.height) == (15, 12)
    assert farmhouse.floor == pygame.Rect(32, 96, 13 * 32, 7 * 32)
    assert farmhouse.wall_height == 80
    assert [ex.outside_door for ex in farmhouse.exits] == [FARMHOUSE_DOOR]
    assert len(farmhouse.windows) == 2
    assert farmhouse.piece_used_as("hearth").flat
    assert farmhouse.piece_used_as("bed") is not None


def test_everything_in_the_farmhouse_stands_on_its_floor(farmhouse):
    for piece in farmhouse.pieces:
        assert farmhouse.floor.contains(piece.rect), piece.name
    for window in farmhouse.windows:
        wall_top = farmhouse.floor.top - farmhouse.wall_height
        assert wall_top <= window.rect.top and window.rect.bottom <= farmhouse.floor.top, "on the back wall's face"
    assert [w.shows_sky for w in farmhouse.windows] == [True, False], "the shutters open, the straw hole does not"


def test_the_entry_is_free_and_the_way_out_runs_through_the_front_wall(farmhouse):
    assert farmhouse.is_standable(*farmhouse.entry)
    ex = farmhouse.exits[0].rect
    assert ex.top == farmhouse.floor.bottom
    assert farmhouse.floor.left <= ex.left and ex.right <= farmhouse.floor.right
    assert farmhouse.is_standable(ex.centerx, ex.top + EXIT_DEPTH + 2)


def test_feet_stay_on_the_floor(farmhouse):
    floor = farmhouse.floor
    assert not farmhouse.check_object_collision(feet_box(floor.centerx, floor.bottom - 40))
    assert farmhouse.check_object_collision(feet_box(floor.left + 4, floor.bottom - 40)), "into the west wall"
    assert farmhouse.check_object_collision(feet_box(floor.centerx, floor.top + 4)), "into the back wall"
    # Down past the front wall only through the gap of the door
    ex = farmhouse.exits[0].rect
    assert not farmhouse.check_object_collision(feet_box(ex.centerx, floor.bottom + 8))
    assert farmhouse.check_object_collision(feet_box(ex.right + 20, floor.bottom + 8))


def test_furniture_blocks_unless_it_lies_loose_on_the_floor(farmhouse):
    hearth = farmhouse.piece_used_as("hearth")
    assert farmhouse.check_object_collision(feet_box(*hearth.rect.center))
    rug = next(piece for piece in farmhouse.pieces if not piece.solid)
    assert not farmhouse.check_object_collision(feet_box(rug.rect.centerx, rug.rect.bottom))


def test_the_player_goes_out_only_once_past_the_front_wall(farmhouse):
    ex = farmhouse.exits[0]
    assert farmhouse.exit_at((ex.rect.centerx, farmhouse.floor.bottom + EXIT_DEPTH - 1)) is None
    assert farmhouse.exit_at((ex.rect.centerx, farmhouse.floor.bottom + EXIT_DEPTH)) is ex
    assert farmhouse.exit_at((ex.rect.right + 5, farmhouse.floor.bottom + EXIT_DEPTH + 4)) is None


def test_an_interior_without_a_floor_is_refused(tmp_path):
    path = tmp_path / "empty.tmx"
    path.write_text(textwrap.dedent("""\
        <?xml version="1.0" encoding="UTF-8"?>
        <map version="1.10" orientation="orthogonal" renderorder="right-down" width="4" height="4"
             tilewidth="32" tileheight="32" infinite="0" nextlayerid="2" nextobjectid="1">
         <objectgroup id="1" name="Room"/>
        </map>
        """), encoding="utf-8")
    with pytest.raises(ValueError):
        load_interior("empty", str(path))


def test_the_floor_is_tiled_exactly_where_feet_may_stand(farmhouse):
    tile = farmhouse.tile_size
    cells = {(col, row) for col in range(farmhouse.width) for row in range(farmhouse.height)
             if farmhouse.floor.collidepoint(col * tile + tile // 2, row * tile + tile // 2)}
    assert set(farmhouse.floor_tiles) == cells
    for path, rect in farmhouse.floor_tiles.values():
        assert os.path.basename(path) == "floors.png" and rect[2:] == (tile, tile)


def test_every_piece_of_furniture_has_its_picture_and_footprint(farmhouse):
    catalog = load_catalog()
    furniture = [piece for piece in farmhouse.pieces if piece.kind == "furniture"]
    assert len(furniture) == 13
    for piece in furniture:
        assert piece.image and os.path.isfile(piece.image), piece.name
        key = os.path.splitext(os.path.basename(piece.image))[0]
        fx, fy, fw, fh = catalog["furniture"][key]["foot"]
        assert piece.rect == pygame.Rect(round(piece.image_pos[0] + fx), round(piece.image_pos[1] + fy), fw, fh)
    hearth = farmhouse.piece_used_as("hearth")
    assert hearth.glow and os.path.isfile(hearth.glow), "the fire is a picture of its own"
    assert farmhouse.piece_used_as("table").candle is not None


def test_the_rooms_pictures_are_built(farmhouse):
    for path in (farmhouse.back_wall, farmhouse.wall_tops):
        assert path and os.path.isfile(path)
    assert all(ex.threshold and os.path.isfile(ex.threshold) for ex in farmhouse.exits)
    hurdle = next(piece for piece in farmhouse.pieces if piece.kind == "partition")
    assert hurdle.image and os.path.isfile(hurdle.image)
    wall = pygame.image.load(farmhouse.back_wall)
    assert wall.get_size() == (farmhouse.floor.width, farmhouse.wall_height)
    tops = pygame.image.load(farmhouse.wall_tops)
    assert tops.get_size() == farmhouse.pixel_size


def test_the_catalog_names_only_pictures_that_are_there():
    catalog = load_catalog()
    assert catalog["furniture"], "build_tools/Interior_Painter/paint_interiors.py --write has been run"
    for key, entry in catalog["furniture"].items():
        assert os.path.isfile(os.path.join("assets", "interiors", entry["file"])), key
        x, y, w, h = entry["foot"]
        assert 0 <= x and 0 <= y and x + w <= entry["size"][0] and y + h <= entry["size"][1], key
        if "glow" in entry:
            assert os.path.isfile(os.path.join("assets", "interiors", entry["glow"]["file"])), key

