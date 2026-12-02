"""Synthesise the pigeons in the church's tower, heard from the nave below (docs/interior_church.md, 7),
written to ``assets/sound/`` as 16-bit mono WAVs, like house_critters.py's sparrows and mice:

- ``pigeon_coo_1`` to ``_3``: a rock dove's coo, two or three throaty calls each, "croo-oo", a low tone with
  its overtones gliding up and falling away, fluttering in the throat, high in the stone tower.
- ``pigeon_flap_1``, ``_2``: a pigeon taking off up there, a clatter of wing claps quickening and dying
  away into the tower.

Both are heard through the long echo of a stone tower (`_tower`). The game plays them now and then while
the player is in a room whose `Critters` name pigeons (models/interior/interior_sounds.py).

Deterministic: every draw is seeded, so running it again writes the same files.

    python build_tools/Sound_Synth/church_pigeons.py            # write them all
    python build_tools/Sound_Synth/church_pigeons.py --preview  # write them to build_tools/output/sounds/
"""

import argparse
import os

import numpy as np

from house_critters import PREVIEW_DIR, RATE, SOUND_DIR, _envelope, _lowpass, write


def _tower(signal: np.ndarray, amount: float = 0.45, seconds: float = 1.1, seed: int = 0) -> np.ndarray:
    """A tall stone tower's echo: a few strong early reflections off its walls and a long, dark tail of
    many weaker ones."""
    rng = np.random.default_rng(1000 + seed)
    out = np.concatenate([signal, np.zeros(int(seconds * RATE))])
    for delay, gain in ((0.019, 0.55), (0.037, 0.42), (0.061, 0.33), (0.089, 0.25)):
        d = int(delay * RATE)
        out[d:d + len(signal)] += amount * gain * signal
    for _ in range(48):                                 # the tail: many late echoes, fading
        delay = rng.uniform(0.1, seconds * 0.9)
        gain = 0.22 * np.exp(-3.2 * delay / seconds) * rng.uniform(0.5, 1.0)
        d = int(delay * RATE)
        out[d:d + len(signal)] += amount * gain * signal
    return _lowpass(out, 2400)


def _coo(seconds: float, low: float, rng: np.random.Generator) -> np.ndarray:
    """One call: a short throaty start rising to the call's top, then a long falling 'oo', its harmonics
    dying away, the whole fluttering in the throat."""
    n = int(seconds * RATE)
    t = np.linspace(0, 1, n)
    rise = 0.22
    freq = np.where(t < rise, low * (0.88 + 0.22 * t / rise), low * (1.1 - 0.24 * (t - rise) / (1 - rise)))
    phase = 2 * np.pi * np.cumsum(freq) / RATE
    flutter = 1.0 - 0.35 * (0.5 + 0.5 * np.sin(2 * np.pi * rng.uniform(24, 30) * np.arange(n) / RATE))
    bright = np.clip(1.2 - t, 0.25, 1.0)                # the overtones fade as the 'oo' closes
    tone = np.sin(phase) + 0.45 * bright * np.sin(2 * phase) + 0.18 * bright * np.sin(3 * phase)
    tone += 0.02 * rng.standard_normal(n)
    dip = 1.0 - 0.7 * np.exp(-((t - rise) / 0.03) ** 2)    # the little break between 'croo' and 'oo'
    return tone * flutter * dip * _envelope(n, 0.02, seconds * 0.45)


def coos(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    low = rng.uniform(290, 360)
    parts = [np.zeros(int(0.03 * RATE))]
    for _ in range(rng.integers(2, 4)):
        parts += [_coo(rng.uniform(0.55, 0.85), low * rng.uniform(0.96, 1.04), rng),
                  np.zeros(int(rng.uniform(0.18, 0.4) * RATE))]
    return _tower(_lowpass(np.concatenate(parts), 1800), 0.5, seed=seed) * 0.6


def flap(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    seconds = rng.uniform(1.1, 1.5)
    sound = np.zeros(int(seconds * RATE))
    at, gap = 0.03, rng.uniform(0.11, 0.14)
    loud = 1.0
    while at < seconds - 0.05:
        n = int(rng.uniform(0.018, 0.03) * RATE)
        start = int(at * RATE)
        clap = rng.standard_normal(n) * _envelope(n, 0.001, n / RATE * 0.7)
        sound[start:start + n] += clap * loud
        at += gap
        gap = max(0.07, gap * 0.92)                     # quickening as the bird climbs
        loud *= 0.86                                    # and going up and away into the tower
    band = _lowpass(sound, 3200) - _lowpass(sound, 600)  # the claps' body, neither thud nor hiss
    return _tower(band, 0.55, seed=seed) * 0.7


SOUNDS = {
    "pigeon_coo_1": lambda: coos(41),
    "pigeon_coo_2": lambda: coos(42),
    "pigeon_coo_3": lambda: coos(43),
    "pigeon_flap_1": lambda: flap(51),
    "pigeon_flap_2": lambda: flap(52),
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
