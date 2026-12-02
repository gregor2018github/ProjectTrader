"""The church's year (models/interior/church_year.py) and its votive candles (models/interior/votives.py,
their part of models/interior/room_state.py): the frontal's colour and the Lenten veils on the game
calendar; candles burning down, the townsfolk's drawn from the date alone, the player's saved."""
import datetime

from src.models.interior import church_year as cy
from src.models.interior import votives as v
from src.models.interior.room_state import RoomStates

#: The game calendar's first day is the 1st of Spring 1500 (constants.START_DATE), seven days a season
SPRING, SUMMER, AUTUMN, WINTER = (datetime.datetime(1500, 1, 1 + 7 * i, 12) for i in range(4))


def day_of_winter(n, hour=12):
    return WINTER + datetime.timedelta(days=n - 1, hours=hour - 12)


def test_the_frontal_follows_the_year():
    assert cy.frontal(SPRING) == cy.WHITE, "Eastertide"
    assert cy.frontal(SUMMER) == cy.frontal(AUTUMN) == cy.GREEN
    assert cy.frontal(day_of_winter(1)) == cy.frontal(day_of_winter(2)) == cy.WHITE, "the winter's first days"
    assert all(cy.frontal(day_of_winter(n)) == cy.LENT for n in range(3, 7)), "Ash Wednesday to Easter Saturday"
    assert cy.frontal(day_of_winter(7)) == cy.WHITE, "Easter Sunday"


def test_the_statues_are_veiled_in_lent_only():
    assert [cy.veiled(day_of_winter(n)) for n in range(1, 8)] == [False, False, True, True, True, True, False]
    assert not cy.veiled(SUMMER)


def test_a_piece_shows_the_picture_the_day_calls_for():
    altar = ("white", "lent", "purple")
    assert cy.alt_for(altar, SUMMER) is None, "its own picture is the green one"
    assert cy.alt_for(altar, SPRING) == "white"
    assert cy.alt_for(altar, day_of_winter(4)) == "lent"
    statue = ("veiled",)
    assert cy.alt_for(statue, day_of_winter(4)) == "veiled"
    assert cy.alt_for(statue, SPRING) is None


def test_a_candle_burns_down_over_its_hours():
    lit = SUMMER
    out = lit + datetime.timedelta(hours=v.VOTIVE_HOURS)
    assert v.burning(out, lit) == 1.0
    assert abs(v.burning(out, lit + datetime.timedelta(hours=v.VOTIVE_HOURS / 2)) - 0.5) < 1e-9
    assert v.burning(out, out) == 0.0


def test_the_townsfolks_candles_come_from_the_date_alone():
    for hour in range(0, 24, 3):
        moment = SUMMER.replace(hour=hour)
        first = v.town_candles(moment, 7, "church")
        assert first == v.town_candles(moment, 7, "church"), "the same every time it is looked at"
        assert all(0 <= place < 7 and 0 < left <= 1 for place, left in first.items())
    days = [v.town_candles(SPRING + datetime.timedelta(days=d, hours=6), 7, "church") for d in range(28)]
    assert any(days), "some days someone has lit one"
    assert v.town_candles(SUMMER, 0) == {}


def test_the_players_candles_go_where_the_towns_are_not():
    moment = SUMMER
    town = v.town_candles(moment, 7, "church")
    free = v.free_places(town, 7)
    mine = {free[0]: moment + datetime.timedelta(hours=3)}
    lit = v.candles_now(mine, moment, 7, "church")
    assert set(lit) == set(town) | {free[0]}
    assert free[0] not in v.free_places(lit, 7)


def test_the_room_keeps_the_players_candles_and_bell_through_a_save():
    rooms = RoomStates()
    out = SUMMER + datetime.timedelta(hours=10)
    rooms.light_votive("church", 3, out)
    rooms.ring_bell("church", SUMMER.date())
    again = RoomStates()
    again.load(rooms.to_save())
    assert again.votives("church", SUMMER) == {3: out}
    assert again.bell_rung_on("church") == SUMMER.date()
    assert again.votives("church", out) == {}, "burnt out and forgotten"
    assert "church" not in {room for room, state in again.to_save().items() if "votives" in state}
    older = RoomStates()
    older.load({"farmhouse": {"shut": [18], "fire_out": True}})
    assert older.votives("farmhouse", SUMMER) == {} and older.bell_rung_on("farmhouse") is None
