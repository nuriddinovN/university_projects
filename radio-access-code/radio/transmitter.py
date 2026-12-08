"""DSB-SC AM transmitter and noisy channel (the test-signal generator)."""
from __future__ import annotations

import numpy as np

from radio.config import RadioConfig


def carrier(num_samples: int, frequency: float, sample_rate: int,
            phase: float = 0.0) -> np.ndarray:
    """cos(2*pi*f*n/fs + phase), with n = 0 at the first sample."""
    n = np.arange(num_samples)
    return np.cos(2.0 * np.pi * frequency * n / sample_rate + phase)


def modulate(message: np.ndarray, frequency: float, sample_rate: int) -> np.ndarray:
    """DSB-SC AM: s[n] = x[n] * cos(2*pi*fc*n/fs)."""
    return message * carrier(len(message), frequency, sample_rate)


def transmit(alpha: np.ndarray, bravo: np.ndarray, cfg: RadioConfig) -> np.ndarray:
    """Put both stations on their carriers and add them into one signal."""
    if len(alpha) != len(bravo):
        raise ValueError("both messages must have the same length")
    return (modulate(alpha, cfg.alpha_carrier, cfg.sample_rate)
            + modulate(bravo, cfg.bravo_carrier, cfg.sample_rate))


def add_noise(signal: np.ndarray, snr_db: float,
              rng: np.random.Generator) -> np.ndarray:
    """Add white Gaussian noise at a full-band SNR.

    Same definition as the instructor's noisy file: at 0 dB the noise power
    equals the power of the combined clean signal.
    """
    signal_power = np.mean(signal ** 2)
    noise_power = signal_power / 10.0 ** (snr_db / 10.0)
    return signal + rng.normal(0.0, np.sqrt(noise_power), len(signal))
