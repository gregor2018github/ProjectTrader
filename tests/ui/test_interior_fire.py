"""The hearth in a room (ui/layout_modules/interior_view.py): what lies flat is under the player, the flames
are over him only while he stands behind them, and they flicker."""

import datetime

import pygame
import pytest

from src.models.interior.interior_map import interior_named
from src.ui.layout_modules import interior_view as iv

NIGHT = datetime.datetime(1500, 1, 1, 22)
FIGURE = (20, 200, 60)


@pytest.fixture(autouse=True)
def display():
    pygame.init()
    pygame.display.set_mode((1, 1))


def room_with_figure(feet_y_of, seconds=0.0):
    """The Farmhouse drawn with a plain green figure standing over the fire, its feet at `feet_y_of(hearth)`;
    returns the picture, the figure's rect on it and the hearth."""
    room = interior_named("farmhouse")
    art = iv.art_for(room)
    hearth = room.piece_used_as("hearth")
    flame_y, frames = art.flames[0]
    glow = frames[0]
    feet_y = feet_y_of(hearth, flame_y)
    picture = pygame.Surface(room.pixel_size)
    figure = pygame.Surface((8, 60), pygame.SRCALPHA)
    figure.fill(FIGURE + (255,))
    at = (round(glow.pos[0] + glow.surface.get_width() / 2 - 4), round(feet_y - 60))

    def draw_player():
        picture.blit(figure, at)
        return figure, at

    iv._draw_room(picture, picture.get_rect(), room, art, lambda x, y: (round(x), round(y)), 1.0, NIGHT,
                  feet_y, draw_player, seconds=seconds)
    return picture, pygame.Rect(at, figure.get_size()), hearth


def flame_pixels(picture, rect):
    """How many of the figure's pixels show the fire's bright colours instead of it."""
    count = 0
    for x in range(rect.left, rect.right):
        for y in range(rect.top, rect.bottom):
            r, g, b, _ = picture.get_at((x, y))
            if r > 180 and r > g + 40 and b < 140:
                count += 1
    return count


def test_flames_over_the_player_behind_them():
    picture, rect, _ = room_with_figure(lambda hearth, flame_y: hearth.rect.top - 1)
    assert flame_pixels(picture, rect) > 20


def test_player_in_front_covers_the_flames():
    picture, rect, _ = room_with_figure(lambda hearth, flame_y: flame_y + 2)
    assert flame_pixels(picture, rect) == 0


def test_flat_pieces_lie_under_everyone():
    room = interior_named("farmhouse")
    art = iv.art_for(room)
    flat = {piece.image_pos for piece in room.pieces if piece.flat and piece.image}
    assert flat and {sprite.pos for sprite in art.flat} == flat
    assert not flat & {sprite.pos for _, sprite in art.standing}


def test_the_flames_flicker():
    frames = iv.art_for(interior_named("farmhouse")).flames[0][1]
    assert len(frames) == iv.FLAME_FRAMES
    raw = [pygame.image.tobytes(f.surface, "RGBA") for f in frames]
    assert len(set(raw)) == len(raw)
