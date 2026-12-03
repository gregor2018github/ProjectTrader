"""Who comes in and sits down (models/interior/seated_folk.py): the inn by the hour, the church's Sunday mass
and its weekday visitors, the same every time a day is looked at, nobody twice at once, people coming and going
one at a time, and the seats the player keeps left to them without moving anyone already sitting."""
import datetime

import pytest

from src.models.interior.seated_folk import (
    CHURCH, MASS, TAVERN, Crowd, PlayerSitting, TAVERN_BY_HOUR, crowd_pool, day_visits, seated_at,
)
from src.sim.calendar import WEEKDAYS, game_date

SEATS = [(i, 100 + 10 * (i // 4)) for i in range(24)]         # six rows of four, the front first
POOL = [f"commons_person{i}" for i in range(30)]
DAY = datetime.date(1500, 1, 3)


def day_called(name):
    day = DAY
    while game_date(day).weekday != WEEKDAYS.index(name):
        day += datetime.timedelta(days=1)
    return day


def at(day, hour, minute=0):
    return datetime.datetime.combine(day, datetime.time(hour, minute))


def test_a_day_is_the_same_every_time_and_differs_from_the_next():
    one = day_visits(TAVERN, "inn", DAY, SEATS, POOL)
    assert one == day_visits(TAVERN, "inn", DAY, SEATS, POOL)
    assert one != day_visits(TAVERN, "inn", DAY + datetime.timedelta(days=1), SEATS, POOL)
    assert one != day_visits(TAVERN, "other_inn", DAY, SEATS, POOL)


def test_the_inn_is_empty_at_night_and_fullest_of_an_evening():
    crowd = Crowd(TAVERN, "inn", SEATS, POOL)
    counts = {hour: [] for hour in (3, 8, 12, 20)}
    for offset in range(14):
        day = DAY + datetime.timedelta(days=offset)
        for hour in counts:
            counts[hour].append(len(crowd.at(at(day, hour, 30))))
    mean = {hour: sum(values) / len(values) for hour, values in counts.items()}
    assert mean[3] == 0 and 3 not in TAVERN_BY_HOUR
    assert mean[8] < mean[12] < mean[20]
    assert mean[20] <= len(SEATS)


def test_nobody_sits_twice_at_once_and_no_seat_holds_two():
    for offset in range(7):
        visits = day_visits(TAVERN, "inn", DAY + datetime.timedelta(days=offset), SEATS, POOL[:6])
        for quarter in range(24 * 4):
            sitting = seated_at(visits, quarter / 4)
            assert len({seat for seat, _ in sitting}) == len(sitting)
            assert len({who for _, who in sitting}) == len(sitting)


def test_people_come_and_go_one_at_a_time_and_keep_their_seats():
    visits = day_visits(TAVERN, "inn", DAY, SEATS, POOL)
    before = dict(seated_at(visits, 19.0))
    for minute in range(1, 120):
        now = dict(seated_at(visits, 19.0 + minute / 60))
        for seat in set(before) & set(now):
            if before[seat] == now[seat]:
                continue
            # a seat changing hands means one left and another came: never someone moving seats
            assert before[seat] not in now.values()
        before = now


def test_sunday_mass_fills_the_pews_from_the_front_and_weekdays_are_quiet():
    sunday = day_called("Sunday")
    crowd = Crowd(CHURCH, "church", SEATS, POOL)
    mass = crowd.at(at(sunday, 9, 30))
    assert len(mass) >= 0.5 * len(SEATS)
    front = sum(1 for seat, _ in mass if seat < 12)
    assert front > len(mass) - front
    assert crowd.at(at(sunday, int(MASS[0]) - 1)) == []
    assert crowd.at(at(sunday, 12)) == []
    tuesday = day_called("Tuesday")
    weekday = [len(Crowd(CHURCH, "church", SEATS, POOL).at(at(tuesday + datetime.timedelta(days=7 * w), h)))
               for w in range(4) for h in range(7, 19)]
    assert max(weekday) <= 4


def test_the_player_keeps_a_seat_and_nobody_already_sitting_moves():
    visits = day_visits(TAVERN, "inn", DAY, SEATS, POOL)
    sitting = PlayerSitting()
    hour = 19.0
    present = dict(seated_at(visits, hour))
    free = next(i for i, _ in SEATS if i not in present)
    sitting.sit("inn", free, at(DAY, 19))
    blocked = sitting.blocked("inn", DAY)
    for minute in range(0, 180, 5):
        now = seated_at(visits, hour + minute / 60, blocked)
        assert free not in [seat for seat, _ in now]
    # those already in when he sat are where they were
    assert dict(seated_at(visits, hour, blocked)) == present
    sitting.stand("inn", at(DAY, 20))
    assert sitting.blocked("inn", DAY) == [(free, 19.0, 20.0)]
    # standing up later moves nobody who came while he sat
    assert dict(seated_at(visits, 20.0, sitting.blocked("inn", DAY))) == dict(seated_at(visits, 20.0, blocked))


def test_the_crowd_is_the_townsfolk_who_face_every_way():
    tavern, church = crowd_pool(TAVERN), crowd_pool(CHURCH)
    assert tavern and set(tavern) <= set(church)
    assert not any(folder.startswith("nobility_") for folder in tavern)
    assert "commons_innkeeper" not in church and "commons_priest" not in church   # only one standing sprite


@pytest.mark.parametrize("crowd", [TAVERN, CHURCH])
def test_no_seats_or_nobody_to_come_means_nobody(crowd):
    assert day_visits(crowd, "room", DAY, [], POOL) == []
    assert day_visits(crowd, "room", DAY, SEATS, []) == []
    assert day_visits("market", "room", DAY, SEATS, POOL) == []
