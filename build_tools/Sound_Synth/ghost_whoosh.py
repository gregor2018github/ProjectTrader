"""Synthesise the churchyard ghost's two sounds: a ghostly whoosh of wind as he gathers (``ghost_appear``)
and as he goes (``ghost_vanish``), written to ``assets/sound/`` as 16-bit stereo WAVs.

Each is wind (white noise through a band-pass whose centre and width sweep with the gust, its loudness
fluttering), a faint hollow moan under it (two detuned sines gliding, up as he comes, down as he goes,
with a slow vibrato), carried across from one side to the other, and a soft reverb tail (a few feedback
delays). Deterministic: the noise is seeded, so running it again writes the same files.

    python build_tools/Sound_Synth/ghost_whoosh.py            # write both
    python build_tools/Sound_Synth/ghost_whoosh.py --preview  # write them to build_tools/output/ instead
"""

import argparse
import os
import wave

import numpy as np

RATE = 44100
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SOUND_DIR = os.path.join(ROOT, "assets", "sound")
PREVIEW_DIR = os.path.join(ROOT, "build_tools", "output", "sounds")


def _curve(t: np.ndarray, points) -> np.ndarray:
    """A smooth curve through (time share, value) points over `t` (0 to 1)."""
    xs, ys = zip(*points)
    return np.interp(t, xs, ys)


def _bandpass(signal: np.ndarray, centre: np.ndarray, q: np.ndarray) -> np.ndarray:
    """A state-variable band-pass whose centre (Hz) and Q change sample by sample."""
    out = np.empty_like(signal)
    low = band = 0.0
    f = 2.0 * np.sin(np.pi * np.clip(centre, 20.0, RATE / 6) / RATE)
    damp = 1.0 / np.maximum(np.broadcast_to(q, signal.shape), 0.3)
    for i, x in enumerate(signal):
        high = x - low - damp[i] * band
        band += f[i] * high
        low += f[i] * band
        out[i] = band
    return out


def _reverb(signal: np.ndarray) -> np.ndarray:
    """A soft, airy tail: a few feedback delays added under the dry sound."""
    wet = np.zeros(len(signal) + RATE)
    wet[:len(signal)] = signal
    tail = np.zeros_like(wet)
    for delay_s, feedback in ((0.0297, 0.72), (0.0371, 0.70), (0.0411, 0.68), (0.0437, 0.66)):
        d = int(delay_s * RATE)
        line = wet.copy()
        for start in range(d, len(line), d):
            end = min(len(line), start + d)
            line[start:end] += feedback * line[start - d:end - d]
        tail += line
    return wet * 0.75 + tail / 4 * 0.35


def whoosh(appear: bool, seconds: float = 2.6, seed: int = 7) -> np.ndarray:
    """One whoosh, stereo (n, 2) floats in -1 to 1."""
    rng = np.random.default_rng(seed + (0 if appear else 1))
    n = int(seconds * RATE)
    t = np.linspace(0.0, 1.0, n)
    time = t * seconds
    # The gust: as he comes it swells slowly and stops short; as he goes it bursts and dies away
    if appear:
        loud = _curve(t, [(0, 0), (0.15, 0.15), (0.55, 0.75), (0.72, 1.0), (0.85, 0.35), (1, 0)])
        centre = _curve(t, [(0, 250), (0.6, 900), (0.75, 1500), (1, 500)])
        glide = _curve(t, [(0, 150), (0.75, 250), (1, 235)])
    else:
        loud = _curve(t, [(0, 0), (0.06, 0.8), (0.16, 1.0), (0.45, 0.5), (0.8, 0.12), (1, 0)])
        centre = _curve(t, [(0, 1300), (0.2, 1600), (0.6, 600), (1, 220)])
        glide = _curve(t, [(0, 260), (0.3, 230), (1, 120)])
    loud = loud ** 1.5
    flutter = 1.0 + 0.25 * np.sin(2 * np.pi * 5.3 * time) * np.sin(2 * np.pi * 0.7 * time)
    noise = rng.standard_normal(n)
    wind = _bandpass(noise, centre, 1.2 + 2.5 * loud) + 0.35 * _bandpass(noise, centre * 2.1, 3.0)
    wind *= loud * flutter
    wind /= np.max(np.abs(wind)) + 1e-9
    # The moan: two sines a little apart, beating, with a slow vibrato, under the wind
    vibrato = 1.0 + 0.012 * np.sin(2 * np.pi * 4.6 * time)
    phase1 = 2 * np.pi * np.cumsum(glide * vibrato) / RATE
    phase2 = 2 * np.pi * np.cumsum(glide * 1.012 * vibrato) / RATE
    moan = (np.sin(phase1) + 0.8 * np.sin(phase2) + 0.25 * np.sin(2 * phase1)) / 2.05
    moan *= _curve(t, [(0, 0), (0.3, 0.6), (0.7, 1.0), (1, 0)] if appear
                   else [(0, 0), (0.12, 1.0), (0.6, 0.5), (1, 0)])
    mono = 0.82 * wind + 0.16 * moan
    mono = _reverb(mono)
    # Carried across: left to right as he comes, right to left as he goes
    m = len(mono)
    pan = np.linspace(-0.6, 0.6, m) if appear else np.linspace(0.6, -0.6, m)
    left = mono * np.sqrt((1 - pan) / 2)
    right = mono * np.sqrt((1 + pan) / 2)
    stereo = np.stack([left, right], axis=1)
    heard = np.nonzero(np.abs(stereo).max(axis=1) > 0.002 * np.abs(stereo).max())[0]
    stereo = stereo[:heard[-1] + int(0.05 * RATE)]     # the reverb's buffer runs on silent; cut it
    m = len(stereo)
    fade = min(m, int(0.3 * RATE))
    stereo[-fade:] *= np.linspace(1.0, 0.0, fade)[:, None]
    return stereo / (np.max(np.abs(stereo)) + 1e-9) * 0.85


def write(path: str, sound: np.ndarray) -> None:
    data = (np.clip(sound, -1.0, 1.0) * 32767).astype("<i2")
    with wave.open(path, "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(data.tobytes())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--preview", action="store_true", help="write to build_tools/output/sounds/ instead")
    args = parser.parse_args()
    folder = PREVIEW_DIR if args.preview else SOUND_DIR
    os.makedirs(folder, exist_ok=True)
    for name, appear in (("ghost_appear", True), ("ghost_vanish", False)):
        path = os.path.join(folder, f"{name}.wav")
        write(path, whoosh(appear))
        print("wrote", path)


if __name__ == "__main__":
    main()
