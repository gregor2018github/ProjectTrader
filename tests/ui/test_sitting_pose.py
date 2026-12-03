"""A figure sitting, made from its standing sprite (ui/layout_modules/sitting_pose.py): folded at the same row of
the body every way it faces, shorter than standing, the lap and shins forward seen from the side, cut at the
hips from behind or under a table, and made for every townsperson who comes in to sit."""
import pygame
import pytest

from src.models.interior.seated_folk import CHURCH, crowd_pool
from src.ui.layout_modules import sitting_pose as sp
from src.ui.layout_modules.interior_view import FIGURE_HEIGHT, npc_sprite


@pytest.fixture(autouse=True)
def display():
    pygame.init()
    pygame.display.set_mode((1, 1))


def block_figure(w=40, h=100) -> pygame.Surface:
    """A plain figure: body red, legs (from the hips) blue, two feet sticking out to the left at the bottom."""
    image = pygame.Surface((w + 20, h + 10), pygame.SRCALPHA)
    hip = round(sp.HIP * h)
    image.fill((200, 0, 0, 255), pygame.Rect(10, 5, w, hip))
    image.fill((0, 0, 200, 255), pygame.Rect(20, 5 + hip, w - 20, h - hip))
    return image


def painted_height(surface):
    return surface.get_bounding_rect().height


def test_every_pose_has_its_hips_at_the_same_row_of_the_body():
    image = block_figure()
    rows = []
    for facing in ("front", "left", "right", "back"):
        pose = sp.sitting_pose(image, facing)
        rows.append(pose.hip[1])
        # the row above the hips is still the body (red), the row of the hips the legs or the cut
        x = round(pose.hip[0])
        assert pose.surface.get_at((x, round(pose.hip[1]) - 1))[:3] == (200, 0, 0)
    assert len(set(rows)) == 1 and rows[0] == round(sp.HIP * 100)


def test_sitting_is_shorter_than_standing_and_from_behind_shortest():
    image = block_figure()
    standing = painted_height(image)
    front = painted_height(sp.sitting_pose(image, "front").surface)
    side = painted_height(sp.sitting_pose(image, "left").surface)
    back = painted_height(sp.sitting_pose(image, "back").surface)
    assert back < front < standing and side < standing
    assert back == round(sp.HIP * 100) + round(sp.TAIL * 100)


def test_tucked_is_cut_at_the_hips_like_from_behind():
    image = block_figure()
    tucked = sp.sitting_pose(image, "front", tucked=True)
    back = sp.sitting_pose(image, "back")
    assert tucked.surface.get_size() == back.surface.get_size() and tucked.hip == back.hip


@pytest.mark.parametrize("facing, sign", [("left", -1), ("right", 1)])
def test_from_the_side_the_lap_and_shins_reach_forward(facing, sign):
    image = block_figure()
    pose = sp.sitting_pose(image, facing)
    box = image.get_bounding_rect()
    reach = round((round(sp.KNEE * 100) - round(sp.HIP * 100)) * sp.SIDE_REACH)
    assert pose.surface.get_width() == box.width + reach
    bottom = pose.surface.get_height() - 1
    legs = [x for x in range(pose.surface.get_width()) if pose.surface.get_at((x, bottom)).a]
    middle_of_feet = (legs[0] + legs[-1]) / 2
    assert (middle_of_feet - pose.hip[0]) * sign > reach / 2          # the feet are out in front of the hips


def test_scaled_keeps_the_hips_in_proportion():
    pose = sp.sitting_pose(block_figure(), "front")
    small = sp.scaled_pose(pose, 0.5)
    assert small.surface.get_width() == round(pose.surface.get_width() * 0.5)
    assert small.hip[1] == pytest.approx(pose.hip[1] * small.surface.get_height() / pose.surface.get_height())


def test_every_townsperson_who_may_come_in_can_sit_every_way():
    for folder in crowd_pool(CHURCH):
        for facing in ("front", "back", "left", "right"):
            pose = sp.seated(npc_sprite(folder, facing), facing, False, FIGURE_HEIGHT)
            assert pose is not None, (folder, facing)
            assert FIGURE_HEIGHT * 0.6 < pose.surface.get_height() < FIGURE_HEIGHT
            assert 0 < pose.hip[1] < pose.surface.get_height()


def test_a_missing_sprite_gives_nothing():
    assert sp.seated("assets/no/such/sprite.png", "front", False, FIGURE_HEIGHT) is None
