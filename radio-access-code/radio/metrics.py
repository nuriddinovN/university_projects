"""Spectra and error measurements."""
from __future__ import annotations

import numpy as np


def amplitude_spectrum(signal: np.ndarray,
                       sample_rate: int) -> tuple[np.ndarray, np.ndarray]:
    """One-sided spectrum scaled so a cosine of amplitude A shows a peak of A."""
    magnitude = np.abs(np.fft.rfft(signal)) * 2.0 / len(signal)
    frequencies = np.fft.rfftfreq(len(signal), d=1.0 / sample_rate)
    return frequencies, magnitude


def strongest_peaks(signal: np.ndarray, sample_rate: int, count: int) -> list[float]:
    """Frequencies (Hz) of the `count` largest spectral bins, in ascending order."""
    frequencies, magnitude = amplitude_spectrum(signal, sample_rate)
    top = np.argsort(magnitude)[-count:]
    return sorted(float(f) for f in frequencies[top])


def output_snr_db(target: np.ndarray, estimate: np.ndarray, trim: int = 1000) -> float:
    """10*log10( sum(target^2) / sum((estimate - target)^2) ). Higher is better.

    `trim` samples are dropped at both ends, where the FIR filter has not got a
    full set of input samples.
    """
    t = target[trim:-trim]
    error = estimate[trim:-trim] - t
    return float(10.0 * np.log10(np.sum(t ** 2) / (np.sum(error ** 2) + 1e-30)))
