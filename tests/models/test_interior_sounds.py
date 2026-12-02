"""What the player hears inside a building (models/interior/interior_sounds.py): the hearth by its distance,
and the sparrows and mice now and then."""
import datetime
import random
from types import SimpleNamespace

import pygame

from src.models.interior import interior_sounds as sounds
from src.models.interior.interior_map import interior_named

NOON = datetime.datetime(1450, 3, 1, 12, 0)
MIDNIGHT = datetime.datetime(1450, 3, 1, 0, 0)


def test_the_hearth_is_loudest_beside_it_and_quiet_across_the_room():
    farmhouse = interior_named("farmhouse")
    hearth = farmhouse.piece_used_as("hearth").rect
    beside = sounds.hearth_volume(farmhouse, (hearth.centerx, hearth.bottom + 4))
    far = sounds.hearth_volume(farmhouse, (farmhouse.floor.right - 8, farmhouse.floor.bottom - 8))
    assert beside > far > 0
    assert beside <= sounds.HEARTH_VOLUME_BY_DISTANCE[0][1]
    no_hearth = SimpleNamespace(piece_used_as=lambda use: None, tile_size=32)
    assert sounds.hearth_volume(no_hearth, (0, 0)) == 0.0


def test_sparrows_by_day_mice_likelier_by_night():
    rng = random.Random(4)
    day = [sounds.critter_kind(NOON, rng) for _ in range(400)]
    night = [sounds.critter_kind(MIDNIGHT, rng) for _ in range(400)]
    assert "sparrow" in day and "mouse" in day
    assert night.count("sparrow") == 0, "the sparrows sleep"
    assert day.count("mouse") < night.count("mouse")


def test_the_house_makes_a_small_sound_only_while_the_player_is_inside():
    house = sounds.HouseSounds({}, rng=random.Random(1))
    now = NOON
    house.update(now, True)
    heard = []
    for minutes in range(1, 6 * 60):
        moment = now + datetime.timedelta(minutes=minutes)
        kind = house.update(moment, inside=minutes < 3 * 60)
        if kind:
            heard.append(minutes)
    assert heard, "within three hours inside, something stirs"
    assert all(m < 3 * 60 for m in heard), "nothing once outside"
    gaps = [b - a for a, b in zip(heard, heard[1:])]
    assert all(g >= sounds.CRITTER_EVERY_HOURS[0] * 60 - 1 for g in gaps)


def test_the_synthesised_sounds_are_there():
    import os
    for name in ("sparrow_thatch_1", "sparrow_thatch_2", "sparrow_thatch_3", "mouse_squeak_1", "mouse_squeak_2",
                 "mouse_scurry_1"):
        assert os.path.isfile(os.path.join("assets", "sound", f"{name}.wav")), name
    assert os.path.isfile(os.path.join("assets", "sound", "amb_fire_hearth_loop.wav")) or any(
        f.startswith("amb_fire_hearth_loop") for f in os.listdir(os.path.join("assets", "sound")))


# --- snoring behind the Grey Griffin's common room's door (Snoring, docs/interior_grey_griffin.md)

MIDNIGHT = datetime.datetime(1500, 3, 2, 0, 0)


def test_only_the_common_rooms_door_snores():
    rooms = interior_named("grey_griffin_rooms")
    assert [door.name for door in rooms.doors if door.snores] == ["Room IV"]
    assert not any(door.snores for door in interior_named("grey_griffin").doors)


def test_a_snore_is_loudest_at_the_door_and_not_heard_downstairs():
    rooms = interior_named("grey_griffin_rooms")
    door = next(door for door in rooms.doors if door.snores)
    near, _ = sounds.snore_loudness(rooms, (door.rect.centerx, door.rect.top - 10))
    far, _ = sounds.snore_loudness(rooms, (rooms.floor.right - 10, rooms.floor.top + 40))
    assert near > far
    _, pan = sounds.snore_loudness(rooms, (door.rect.centerx + 100, door.rect.top - 10))
    assert pan < 0, "the door is to the player's left"
    assert sounds.snore_loudness(interior_named("grey_griffin"), (100, 100)) == (0.0, 0.0)
    assert sounds.snore_loudness(None, (0, 0)) == (0.0, 0.0)


def test_the_sleepers_snore_only_by_night():
    assert sounds.snoring_hours(MIDNIGHT) and not sounds.snoring_hours(NOON)


def test_snores_come_now_and_then_at_night_on_the_guest_floor_only():
    rooms = interior_named("grey_griffin_rooms")
    door = next(door for door in rooms.doors if door.snores)
    feet = (door.rect.centerx, door.rect.top - 10)

    def heard(start, interior, inside=True, hours=2):
        snoring = sounds.Snoring({}, rng=random.Random(3))
        snoring.update(start, inside, interior, feet)
        return [m for m in range(1, hours * 60)
                if snoring.update(start + datetime.timedelta(minutes=m), inside, interior, feet)]

    at_night = heard(MIDNIGHT, rooms)
    assert len(at_night) >= 4
    gaps = [b - a for a, b in zip(at_night, at_night[1:])]
    assert all(g >= sounds.SNORE_EVERY_MINUTES[0] - 1 for g in gaps)
    assert heard(NOON, rooms) == [], "by day they are up"
    assert heard(MIDNIGHT, interior_named("grey_griffin")) == [], "not heard in the taproom"
    assert heard(MIDNIGHT, rooms, inside=False) == []


def test_the_snores_are_synthesised():
    import os
    for i in (1, 2, 3):
        assert os.path.isfile(os.path.join("assets", "sound", f"snore_{i}.wav"))
