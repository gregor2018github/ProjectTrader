"""The farm's news told once per drain (summarise_events): the game shows it in one warning box, which a
second box would replace."""
import datetime

from src.sim.farm.farm import FarmEvent, summarise_events

from .conftest import START, add_birds, penned_farm

T = START


def _death(sex, cause):
    words = "died of old age" if cause == "old_age" else "died of neglect"
    return FarmEvent(T, "died", f"One of your {sex}s {words}.", sex, cause)


def test_deaths_of_one_sex_and_cause_are_counted_together():
    events = [_death("hen", "neglect")] * 12 + [_death("rooster", "neglect"), _death("hen", "old_age")]
    told = summarise_events(events)
    assert [e.message for e in told] == ["12 of your hens died of neglect.",
                                         "One of your roosters died of neglect.",
                                         "One of your hens died of old age."]
    assert told[0].count == 12 and told[0].cause == "neglect"


def test_the_same_message_is_told_once_and_the_order_kept():
    events = [FarmEvent(T, "hatched", "Chicks have hatched on your farm."),
              FarmEvent(T, "herder_left", "Your herder left: you could not pay his wage."),
              FarmEvent(T, "hatched", "Chicks have hatched on your farm."),
              FarmEvent(T, "built", "Your Trough is built."),
              FarmEvent(T, "built", "Your Small Coop is built.")]
    told = summarise_events(events)
    assert [e.kind for e in told] == ["hatched", "herder_left", "built", "built"]
    assert told[0].count == 2


def test_summarising_leaves_the_events_given_alone():
    events = [_death("hen", "neglect"), _death("hen", "neglect")]
    summarise_events(events)
    assert all(e.count == 1 and e.message.startswith("One") for e in events)


def test_a_flock_left_without_water_dies_as_one_message(config, owner):
    farm = penned_farm(config, owner)
    add_birds(farm, owner, hens=6)
    farm.update(farm.clock + datetime.timedelta(days=6), owner)
    told = [e for e in summarise_events(farm.drain_events()) if e.kind == "died"]
    assert [e.message for e in told] == ["6 of your hens died of neglect."]
