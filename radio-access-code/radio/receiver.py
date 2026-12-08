"""Coherent (synchronous) DSB-SC AM receiver."""
from __future__ import annotations

import numpy as np

from radio.config import RadioConfig
from radio.filters import apply_fir, design_lowpass
from radio.transmitter import carrier


def demodulate(mixture: np.ndarray, carrier_frequency: float, cfg: RadioConfig,
               phase_error: float = 0.0,
               frequency_error: float = 0.0) -> np.ndarray:
    """Recover the message sent on `carrier_frequency`.

    Step 1: multiply by 2*cos (local oscillator) -> wanted message moves to 0 Hz.
    Step 2: low-pass filter -> every other copy is removed.

    phase_error (radians) and frequency_error (Hz) are zero in normal use. They
    exist to demonstrate what happens when the receiver is not synchronised.
    """
    oscillator = carrier(len(mixture), carrier_frequency + frequency_error,
                         cfg.sample_rate, phase_error)
    mixed = 2.0 * mixture * oscillator
    taps = design_lowpass(cfg.cutoff, cfg.sample_rate, cfg.num_taps)
    return apply_fir(mixed, taps)


def receive(mixture: np.ndarray, cfg: RadioConfig, phase_error: float = 0.0,
            frequency_error: float = 0.0) -> dict[str, np.ndarray]:
    """Demodulate both stations: {"alpha": ..., "bravo": ...}."""
    return {
        station: demodulate(mixture, frequency, cfg, phase_error, frequency_error)
        for station, frequency in cfg.carriers.items()
    }
