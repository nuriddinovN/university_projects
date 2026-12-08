"""Test messages with known clean targets."""
from __future__ import annotations

from dataclasses import dataclass
from math import gcd
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

from radio.audio_io import read_wav
from radio.config import MESSAGES_DIR, RadioConfig
from radio.filters import bandlimit

MESSAGE_SECONDS = 4.0
MESSAGE_RMS = 0.1  # every message gets the same power, so levels are comparable


@dataclass
class MessagePair:
    """Two clean messages for one trial."""

    name: str
    alpha: np.ndarray
    bravo: np.ndarray


def tone(frequency: float, seconds: float, sample_rate: int,
         amplitude: float = 0.5) -> np.ndarray:
    n = np.arange(int(round(seconds * sample_rate)))
    return amplitude * np.cos(2.0 * np.pi * frequency * n / sample_rate)


def prepare_message(path: Path, cfg: RadioConfig) -> np.ndarray:
    """Load a recording: resample, cut to length, band-limit, set its power."""
    sample_rate, signal = read_wav(path)
    if sample_rate != cfg.sample_rate:
        common = gcd(sample_rate, cfg.sample_rate)
        signal = resample_poly(signal, cfg.sample_rate // common, sample_rate // common)
    length = int(MESSAGE_SECONDS * cfg.sample_rate)
    signal = np.pad(signal[:length], (0, max(0, length - len(signal))))
    signal = bandlimit(signal, cfg.message_bandwidth, cfg.sample_rate)
    rms = np.sqrt(np.mean(signal ** 2))
    if rms == 0:
        raise ValueError(f"{path.name} is silent")
    return signal * (MESSAGE_RMS / rms)


def load_message_pairs(cfg: RadioConfig,
                       folder: Path = MESSAGES_DIR) -> list[MessagePair]:
    """Pair the WAV files in `folder` in name order: (1,2), (3,4), (5,6)."""
    files = sorted(Path(folder).glob("*.wav"))
    if len(files) < 6:
        raise FileNotFoundError(
            f"Need at least 6 WAV files in {folder} (3 trials x 2 stations), "
            f"found {len(files)}.")
    return [
        MessagePair(f"{a.stem}+{b.stem}", prepare_message(a, cfg), prepare_message(b, cfg))
        for a, b in zip(files[0:6:2], files[1:6:2])
    ]
