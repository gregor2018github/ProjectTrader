"""Synthesise the small sounds of a poor house: sparrows in the thatch and mice in the walls, written to
``assets/sound/`` as 16-bit mono WAVs (the Farmhouse's deed sells both with it; docs/interiors.md).

- ``sparrow_thatch_1`` to ``_3``: a few quick chirps, each a short rising and falling whistle with an
  overtone, heard through the thatch (dulled, with a little room).
- ``mouse_squeak_1``, ``_2``: two or three thin, wavering squeaks.
- ``mouse_scurry_1``: tiny claws scratching along a beam, a burst of dry ticks.

Deterministic: every draw is seeded, so running it again writes the same files.

    python build_tools/Sound_Synth/house_critters.py            # write them all
    python build_tools/Sound_Synth/house_critters.py --preview  # write them to build_tools/output/sounds/
"""

import argparse
import os
import wave

import numpy as np

RATE = 44100
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SOUND_DIR = os.path.join(ROOT, "assets", "sound")
PREVIEW_DIR = os.path.join(ROOT, "build_tools", "output", "sounds")


def _lowpass(signal: np.ndarray, cutoff: float) -> np.ndarray:
    """A one-pole low-pass: what comes through straw and plaster."""
    a = np.exp(-2 * np.pi * cutoff / RATE)
    out = np.empty_like(signal)
    y = 0.0
    for i, x in enumerate(signal):
        y = (1 - a) * x + a * y
        out[i] = y
    return out


def _room(signal: np.ndarray, amount: float = 0.25) -> np.ndarray:
    """A small room's few early echoes."""
    out = np.concatenate([signal, np.zeros(int(0.12 * RATE))])
    for delay, gain in ((0.011, 0.5), (0.023, 0.35), (0.041, 0.22), (0.067, 0.12)):
        d = int(delay * RATE)
        out[d:d + len(signal)] += amount * gain * signal
    return out


def _envelope(n: int, attack: float, release: float) -> np.ndarray:
    t = np.arange(n) / RATE
    length = n / RATE
    return np.minimum(1.0, t / attack) * np.clip((length - t) / release, 0.0, 1.0)


def _whistle(freqs, seconds: float, rng: np.random.Generator, overtone: float = 0.3) -> np.ndarray:
    """A short tone gliding through `freqs` (Hz), with an overtone and a little breath."""
    n = int(seconds * RATE)
    t = np.linspace(0, 1, n)
    freq = np.interp(t, np.linspace(0, 1, len(freqs)), freqs)
    phase = 2 * np.pi * np.cumsum(freq) / RATE
    tone = np.sin(phase) + overtone * np.sin(2 * phase) + 0.03 * rng.standard_normal(n)
    return tone * _envelope(n, 0.004, seconds * 0.5)


def sparrows(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    parts = []
    for _ in range(rng.integers(3, 7)):
        top = rng.uniform(3800, 5200)
        chirp = _whistle([top * 0.72, top, top * 0.8], rng.uniform(0.045, 0.09), rng)
        parts += [chirp, np.zeros(int(rng.uniform(0.05, 0.16) * RATE))]
    sound = np.concatenate([np.zeros(int(0.02 * RATE))] + parts)
    return _room(_lowpass(sound, 3000), 0.3) * 0.55


def squeaks(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    parts = []
    for _ in range(rng.integers(2, 4)):
        base = rng.uniform(6200, 7800)
        wobble = [base, base * 1.06, base * 0.97, base * 1.04, base * 0.92]
        parts += [_whistle(wobble, rng.uniform(0.035, 0.07), rng, 0.15), np.zeros(int(rng.uniform(0.06, 0.2) * RATE))]
    sound = np.concatenate([np.zeros(int(0.02 * RATE))] + parts)
    return _room(_lowpass(sound, 5200), 0.2) * 0.35


def scurry(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    seconds = 0.7
    sound = np.zeros(int(seconds * RATE))
    at = 0.03
    while at < seconds - 0.03:
        n = int(rng.uniform(0.002, 0.005) * RATE)
        start = int(at * RATE)
        tick = rng.standard_normal(n) * _envelope(n, 0.0005, n / RATE * 0.8)
        loud = 0.4 + 0.6 * np.sin(np.pi * at / seconds)           # nearest in the middle of the run
        sound[start:start + n] += tick * loud
        at += rng.uniform(0.012, 0.035)
    high = sound - _lowpass(sound, 1500)                           # dry and thin: only the high part
    return _room(_lowpass(high, 6000), 0.15) * 0.45


SOUNDS = {
    "sparrow_thatch_1": lambda: sparrows(11),
    "sparrow_thatch_2": lambda: sparrows(12),
    "sparrow_thatch_3": lambda: sparrows(13),
    "mouse_squeak_1": lambda: squeaks(21),
    "mouse_squeak_2": lambda: squeaks(22),
    "mouse_scurry_1": lambda: scurry(31),
}


def write(path: str, sound: np.ndarray) -> None:
    peak = np.max(np.abs(sound)) or 1.0
    data = (sound / peak * 0.8 * 32767).astype(np.int16)
    with wave.open(path, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(data.tobytes())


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
