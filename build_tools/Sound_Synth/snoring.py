"""Synthesise snoring heard through a door, written to ``assets/sound/`` as 16-bit mono WAVs (the Grey Griffin's
common room by night; docs/interior_grey_griffin.md).

- ``snore_1`` to ``_3``: two or three breaths of a sleeper: each a slow, rattling in-breath (the soft
  palate fluttering 30 to 60 times a second, a gust of breath through it) and a soft out-breath, dulled by
  the door and the wall.

Deterministic: every draw is seeded, so running it again writes the same files.

    python build_tools/Sound_Synth/snoring.py            # write them all
    python build_tools/Sound_Synth/snoring.py --preview  # write them to build_tools/output/sounds/
"""

import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from house_critters import PREVIEW_DIR, RATE, SOUND_DIR, _lowpass, _room, write  # noqa: E402


def _rattle(seconds: float, rng: np.random.Generator) -> np.ndarray:
    """An in-breath snore: a train of short noise bursts, their rate gliding up and down, swelling and fading."""
    n = int(seconds * RATE)
    t = np.linspace(0, 1, n)
    rate = np.interp(t, [0, 0.4, 1], [rng.uniform(30, 38), rng.uniform(46, 60), rng.uniform(32, 40)])
    phase = np.cumsum(rate) / RATE
    pulses = np.clip(np.cos(2 * np.pi * phase), 0, None) ** 6                  # a flap of the palate each cycle
    breath = rng.standard_normal(n)
    swell = np.sin(np.pi * t) ** 1.5
    tone = 0.6 * np.sin(2 * np.pi * np.cumsum(rate * 2) / RATE)               # its hum
    return (pulses * (breath * 0.8 + tone) + 0.15 * breath) * swell


def _sigh(seconds: float, rng: np.random.Generator) -> np.ndarray:
    """An out-breath: soft breath noise, falling away."""
    n = int(seconds * RATE)
    t = np.linspace(0, 1, n)
    return rng.standard_normal(n) * np.sin(np.pi * t) ** 2 * 0.18


def snores(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    parts = [np.zeros(int(0.05 * RATE))]
    for _ in range(rng.integers(2, 4)):
        parts += [_rattle(rng.uniform(0.9, 1.4), rng), np.zeros(int(rng.uniform(0.1, 0.25) * RATE)),
                  _sigh(rng.uniform(0.8, 1.2), rng), np.zeros(int(rng.uniform(0.5, 0.9) * RATE))]
    sound = np.concatenate(parts)
    return _room(_lowpass(_lowpass(sound, 700), 900), 0.3) * 0.6        # through the door and the wall


SOUNDS = {
    "snore_1": lambda: snores(41),
    "snore_2": lambda: snores(42),
    "snore_3": lambda: snores(43),
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--preview", action="store_true", help="write to build_tools/output/sounds/ instead")
    args = parser.parse_args()
    folder = PREVIEW_DIR if args.preview else SOUND_DIR
    os.makedirs(folder, exist_ok=True)
    for name, make in SOUNDS.items():
        path = os.path.join(folder, f"{name}.wav")
        write(path, make())
        print(path)


if __name__ == "__main__":
    main()
