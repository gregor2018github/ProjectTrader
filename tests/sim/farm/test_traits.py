"""Inheritance: looks from one parent or the other, stats the parents' mean plus a little mutation."""
import random
import statistics

from src.sim.farm.traits import Genome, describe_stat, inherit, random_genome

from .conftest import make_config


def _parent(config, colour, laying, head="A", tail="fan"):
    stats = {name: 1.0 for name in config.traits}
    stats["laying"] = laying
    return Genome({"head": head, "tail": tail, "colour": colour}, stats)


def test_a_chick_takes_each_part_of_its_look_from_a_parent():
    config = make_config(**{"looks.mutation_chance": 0.0})
    mother, father = _parent(config, "white", 1.2, "A", "fan"), _parent(config, "black", 0.8, "B", "plume")
    rng = random.Random(1)
    looks = [inherit(mother, father, config, rng).look for _ in range(400)]
    assert {l["colour"] for l in looks} == {"white", "black"}
    assert {l["head"] for l in looks} == {"A", "B"}
    share_white = sum(l["colour"] == "white" for l in looks) / len(looks)
    assert 0.4 < share_white < 0.6


def test_mutation_brings_in_new_looks_now_and_then():
    config = make_config(**{"looks.mutation_chance": 0.5})
    mother, father = _parent(config, "white", 1.0), _parent(config, "white", 1.0)
    rng = random.Random(2)
    colours = {inherit(mother, father, config, rng).look["colour"] for _ in range(300)}
    assert len(colours) > 2


def test_stats_are_the_parents_mean_with_a_small_mutation():
    config = make_config()
    mother, father = _parent(config, "white", 1.3), _parent(config, "white", 0.9)
    rng = random.Random(3)
    values = [inherit(mother, father, config, rng).stat("laying") for _ in range(2000)]
    assert abs(statistics.mean(values) - 1.1) < 0.01
    assert abs(statistics.stdev(values) - config.traits["laying"].mutation_sd) < 0.01


def test_stats_stay_within_their_bounds():
    config = make_config()
    trait = config.traits["laying"]
    top = _parent(config, "white", trait.high)
    rng = random.Random(4)
    assert all(inherit(top, top, config, rng).stat("laying") <= trait.high for _ in range(300))


def test_breeding_for_laying_moves_the_flock():
    """Choosing the best layers as parents, generation after generation, raises the laying stat."""
    config = make_config()
    rng = random.Random(5)
    flock = [random_genome(config, rng) for _ in range(30)]
    start = statistics.mean(g.stat("laying") for g in flock)
    for _ in range(8):
        best = sorted(flock, key=lambda g: g.stat("laying"))[-8:]
        flock = [inherit(rng.choice(best), rng.choice(best), config, rng) for _ in range(30)]
    assert statistics.mean(g.stat("laying") for g in flock) > start + 0.1


def test_a_saved_genome_round_trips_and_an_unknown_part_is_drawn_fresh():
    config = make_config()
    genome = random_genome(config, random.Random(6))
    assert Genome.from_dict(genome.to_dict(), config, random.Random(0)).to_dict() == genome.to_dict()
    broken = Genome.from_dict({"look": {"head": "Z"}, "stats": {}}, config, random.Random(0))
    assert broken.look["head"] in config.looks.heads and set(broken.stats) == set(config.traits)


def test_a_new_stat_reads_as_usual_for_a_genome_without_it():
    assert Genome({}, {}).stat("brooding") == 1.0
    assert describe_stat(1.25) == "Excellent" and describe_stat(1.0) == "Average"
